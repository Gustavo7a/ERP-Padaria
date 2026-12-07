import pandas as pd
from sqlalchemy import text
from database.connection import get_engine


def _query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        rows = result.mappings().all()
        return pd.DataFrame(rows)


def listar_posicao_estoque(tipo: str | None = None, apenas_criticos: bool = False) -> pd.DataFrame:
    condicoes = ["ativo = TRUE"]
    params = {}

    if tipo and tipo != "TODOS":
        condicoes.append("tipo = :tipo")
        params["tipo"] = tipo

    if apenas_criticos:
        condicoes.append("estoque_atual <= estoque_minimo")

    where_clause = f"WHERE {' AND '.join(condicoes)}"
    sql = f"""
        SELECT id,
               nome,
               tipo,
               unidade_medida,
               estoque_atual,
               estoque_minimo,
               custo_unitario,
               preco_venda,
               ROUND(estoque_atual * custo_unitario, 2) AS valor_estoque
        FROM itens
        {where_clause}
        ORDER BY (estoque_atual <= estoque_minimo) DESC, nome ASC;
    """
    return _query_df(sql, params)


def listar_movimentacoes_estoque(
    item_id: int | None = None,
    tipo_movimentacao: str | None = None,
    limite: int = 200,
) -> pd.DataFrame:
    condicoes = []
    params: dict = {"limite": int(limite)}

    if item_id is not None:
        condicoes.append("me.item_id = :item_id")
        params["item_id"] = int(item_id)

    if tipo_movimentacao and tipo_movimentacao != "TODOS":
        condicoes.append("me.tipo_movimentacao = :tipo_movimentacao")
        params["tipo_movimentacao"] = tipo_movimentacao

    where_clause = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
    sql = f"""
        SELECT me.id,
               me.data_movimentacao,
               i.nome AS item,
               i.tipo AS categoria_item,
               i.unidade_medida AS unidade,
               me.tipo_movimentacao,
               me.quantidade,
               me.origem_modulo,
               me.origem_id,
               me.usuario_email
        FROM movimentacoes_estoque me
        JOIN itens i ON i.id = me.item_id
        {where_clause}
        ORDER BY me.data_movimentacao DESC, me.id DESC
        LIMIT :limite;
    """
    return _query_df(sql, params)


def registrar_ajuste_estoque(
    item_id: int,
    tipo_ajuste: str,
    quantidade: float,
    usuario_email: str,
):
    """
    Executa ajuste manual (inventário, perda ou quebra) atualizando `itens`
    e registrando a trilha de auditoria em `movimentacoes_estoque`.
    """
    if tipo_ajuste not in ("AJUSTE_ENTRADA", "AJUSTE_SAIDA"):
        raise ValueError("Tipo de ajuste inválido.")

    qtd = round(float(quantidade), 3)
    if qtd <= 0:
        raise ValueError("A quantidade do ajuste deve ser maior que zero.")

    engine = get_engine()

    with engine.begin() as conn:
        item_db = conn.execute(
            text("""
                SELECT id, nome, unidade_medida, estoque_atual, ativo
                FROM itens
                WHERE id = :id
                FOR UPDATE;
            """),
            {"id": int(item_id)},
        ).mappings().first()

        if not item_db:
            raise ValueError("Item não encontrado.")
        if not item_db["ativo"]:
            raise ValueError(f"O item '{item_db['nome']}' está inativo.")

        saldo_atual = float(item_db["estoque_atual"])

        if tipo_ajuste == "AJUSTE_SAIDA":
            if saldo_atual + 1e-9 < qtd:
                raise ValueError(
                    f"Saldo insuficiente para baixa manual de '{item_db['nome']}'. "
                    f"Disponível: {saldo_atual:g} {item_db['unidade_medida']}."
                )
            sql_update = text("""
                UPDATE itens
                SET estoque_atual = estoque_atual - :qtd
                WHERE id = :id;
            """)
        else:
            sql_update = text("""
                UPDATE itens
                SET estoque_atual = estoque_atual + :qtd
                WHERE id = :id;
            """)

        conn.execute(sql_update, {"id": int(item_id), "qtd": qtd})

        conn.execute(
            text("""
                INSERT INTO movimentacoes_estoque (
                    item_id, tipo_movimentacao, quantidade, origem_modulo, origem_id, usuario_email
                )
                VALUES (
                    :item_id, :tipo_movimentacao, :quantidade, 'AJUSTE_MANUAL', 0, :usuario_email
                );
            """),
            {
                "item_id": int(item_id),
                "tipo_movimentacao": tipo_ajuste,
                "quantidade": qtd,
                "usuario_email": usuario_email,
            },
        )