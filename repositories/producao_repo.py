import math
import pandas as pd
from sqlalchemy import text
from database.connection import get_engine


def _query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        rows = result.mappings().all()
        return pd.DataFrame(rows)


def listar_explosao_insumos(produto_id: int) -> pd.DataFrame:
    """Retorna os ingredientes da ficha técnica do produto com saldo atual e custo."""
    sql = """
        SELECT ft.insumo_id,
               ins.nome AS insumo,
               ins.unidade_medida AS unidade,
               ft.quantidade_necessaria,
               ins.estoque_atual,
               ins.custo_unitario
        FROM ficha_tecnica ft
        JOIN itens ins ON ins.id = ft.insumo_id
        WHERE ft.produto_id = :produto_id
        ORDER BY ins.nome;
    """
    return _query_df(sql, {"produto_id": produto_id})


def calcular_capacidade_maxima(df_explosao: pd.DataFrame, unidade_produto: str) -> float:
    """Calcula quanto do produto acabado pode ser produzido com o estoque atual dos insumos."""
    if df_explosao.empty:
        return 0.0

    limites = []
    for _, row in df_explosao.iterrows():
        necessario = float(row["quantidade_necessaria"])
        disponivel = float(row["estoque_atual"])
        if necessario > 0:
            limites.append(disponivel / necessario)

    if not limites:
        return 0.0

    capacidade = min(limites)
    if unidade_produto == "un":
        return float(math.floor(capacidade + 1e-9))
    return round(capacidade, 3)


def registrar_ordem_producao(produto_id: int, quantidade_produzida: float, usuario_email: str) -> dict:
    """
    Executa a Ordem de Produção de forma atômica:
    1. Bloqueia e valida saldo de todos os insumos da ficha técnica.
    2. Registra a ordem em `ordens_producao`.
    3. Baixa insumos (`SAIDA_PRODUCAO`) e incrementa produto acabado (`ENTRADA_PRODUCAO`).
    """
    qtd_lote = round(float(quantidade_produzida), 3)
    if qtd_lote <= 0:
        raise ValueError("A quantidade a produzir deve ser maior que zero.")

    engine = get_engine()

    with engine.begin() as conn:
        # 1. Bloqueia o produto acabado para evitar concorrência
        produto = conn.execute(
            text("""
                SELECT id, nome, unidade_medida, ativo
                FROM itens
                WHERE id = :produto_id AND tipo = 'PRODUTO_ACABADO'
                FOR UPDATE;
            """),
            {"produto_id": produto_id},
        ).mappings().first()

        if not produto:
            raise ValueError("Produto acabado não encontrado.")
        if not produto["ativo"]:
            raise ValueError(f"O produto '{produto['nome']}' está inativo.")

        # 2. Busca e bloqueia os insumos da ficha técnica
        ingredientes = conn.execute(
            text("""
                SELECT ft.insumo_id,
                       ft.quantidade_necessaria,
                       ins.nome AS insumo_nome,
                       ins.unidade_medida,
                       ins.estoque_atual,
                       ins.custo_unitario
                FROM ficha_tecnica ft
                JOIN itens ins ON ins.id = ft.insumo_id
                WHERE ft.produto_id = :produto_id
                ORDER BY ins.id
                FOR UPDATE OF ins;
            """),
            {"produto_id": produto_id},
        ).mappings().all()

        if not ingredientes:
            raise ValueError(
                f"O produto '{produto['nome']}' não possui Ficha Técnica cadastrada. "
                "Cadastre os ingredientes antes de produzir."
            )

        # 3. Valida estoque suficiente de cada ingrediente e calcula custo total
        insuficientes = []
        consumos = []
        custo_total_producao = 0.0

        for ing in ingredientes:
            consumo_necessario = round(float(ing["quantidade_necessaria"]) * qtd_lote, 3)
            estoque_disp = float(ing["estoque_atual"])
            custo_ing = float(ing["custo_unitario"])

            if estoque_disp + 1e-9 < consumo_necessario:
                faltante = round(consumo_necessario - estoque_disp, 3)
                insuficientes.append(
                    f"{ing['insumo_nome']} (precisa de {consumo_necessario:g} {ing['unidade_medida']}, "
                    f"tem {estoque_disp:g} {ing['unidade_medida']}, faltam {faltante:g} {ing['unidade_medida']})"
                )

            custo_total_producao += consumo_necessario * custo_ing
            consumos.append({
                "insumo_id": int(ing["insumo_id"]),
                "consumo": consumo_necessario,
            })

        if insuficientes:
            raise ValueError("Estoque insuficiente para produzir este lote:\n- " + "\n- ".join(insuficientes))

        custo_total_producao = round(custo_total_producao, 2)
        custo_unitario_real = round(custo_total_producao / qtd_lote, 2)

        # 4. Cria a Ordem de Produção
        ordem_id = conn.execute(
            text("""
                INSERT INTO ordens_producao (
                    produto_id, quantidade_produzida, custo_total_producao, usuario_email
                )
                VALUES (
                    :produto_id, :quantidade_produzida, :custo_total_producao, :usuario_email
                )
                RETURNING id;
            """),
            {
                "produto_id": produto_id,
                "quantidade_produzida": qtd_lote,
                "custo_total_producao": custo_total_producao,
                "usuario_email": usuario_email,
            },
        ).scalar_one()

        sql_baixa_insumo = text("""
            UPDATE itens
            SET estoque_atual = estoque_atual - :consumo
            WHERE id = :insumo_id;
        """)

        sql_mov_estoque = text("""
            INSERT INTO movimentacoes_estoque (
                item_id, tipo_movimentacao, quantidade, origem_modulo, origem_id, usuario_email
            )
            VALUES (
                :item_id, :tipo_movimentacao, :quantidade, 'PRODUCAO', :origem_id, :usuario_email
            );
        """)

        # 5. Baixa estoque dos insumos e registra SAIDA_PRODUCAO
        for item in consumos:
            conn.execute(sql_baixa_insumo, {
                "insumo_id": item["insumo_id"],
                "consumo": item["consumo"],
            })
            conn.execute(sql_mov_estoque, {
                "item_id": item["insumo_id"],
                "tipo_movimentacao": "SAIDA_PRODUCAO",
                "quantidade": item["consumo"],
                "origem_id": ordem_id,
                "usuario_email": usuario_email,
            })

        # 6. Incrementa estoque do produto acabado e registra ENTRADA_PRODUCAO
        conn.execute(
            text("""
                UPDATE itens
                SET estoque_atual = estoque_atual + :quantidade_produzida,
                    custo_unitario = :custo_unitario
                WHERE id = :produto_id;
            """),
            {
                "produto_id": produto_id,
                "quantidade_produzida": qtd_lote,
                "custo_unitario": custo_unitario_real,
            },
        )

        conn.execute(sql_mov_estoque, {
            "item_id": produto_id,
            "tipo_movimentacao": "ENTRADA_PRODUCAO",
            "quantidade": qtd_lote,
            "origem_id": ordem_id,
            "usuario_email": usuario_email,
        })

    return {
        "ordem_id": int(ordem_id),
        "custo_total": custo_total_producao,
        "custo_unitario": custo_unitario_real,
    }


def listar_ordens_producao() -> pd.DataFrame:
    sql = """
        SELECT op.id,
               op.data_producao,
               i.nome AS produto,
               i.unidade_medida AS unidade,
               op.quantidade_produzida,
               op.custo_total_producao,
               ROUND(op.custo_total_producao / NULLIF(op.quantidade_produzida, 0), 2) AS custo_unitario,
               op.usuario_email
        FROM ordens_producao op
        JOIN itens i ON i.id = op.produto_id
        ORDER BY op.data_producao DESC, op.id DESC;
    """
    return _query_df(sql)


def listar_movimentacoes_ordem(ordem_id: int) -> pd.DataFrame:
    sql = """
        SELECT me.id,
               i.nome AS item,
               i.unidade_medida AS unidade,
               me.tipo_movimentacao,
               me.quantidade,
               me.data_movimentacao
        FROM movimentacoes_estoque me
        JOIN itens i ON i.id = me.item_id
        WHERE me.origem_modulo = 'PRODUCAO'
          AND me.origem_id = :ordem_id
        ORDER BY me.tipo_movimentacao ASC, i.nome ASC;
    """
    return _query_df(sql, {"ordem_id": ordem_id})