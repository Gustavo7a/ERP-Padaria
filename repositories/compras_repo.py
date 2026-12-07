from collections import defaultdict
from datetime import date
import pandas as pd
from sqlalchemy import text
from database.connection import get_engine


def _query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        rows = result.mappings().all()
        return pd.DataFrame(rows)


def listar_fornecedores_do_insumo(insumo_id: int) -> pd.DataFrame:
    """Retorna os fornecedores ativos que oferecem o insumo, ordenados do menor para o maior preço."""
    sql = """
        SELECT fi.fornecedor_id,
               f.nome AS fornecedor,
               f.telefone,
               fi.preco_unitario,
               fi.atualizado_em
        FROM fornecedor_itens fi
        JOIN fornecedores f ON f.id = fi.fornecedor_id
        WHERE fi.insumo_id = :insumo_id
          AND f.ativo = TRUE
        ORDER BY fi.preco_unitario ASC, f.nome ASC;
    """
    return _query_df(sql, {"insumo_id": insumo_id})


def _recalcular_custos_produtos_afetados(conn, insumo_id: int):
    """Recalcula o custo_unitario de todos os produtos acabados que utilizam o insumo comprado."""
    sql = text("""
        UPDATE itens p
        SET custo_unitario = COALESCE((
            SELECT SUM(ft.quantidade_necessaria * ins.custo_unitario)
            FROM ficha_tecnica ft
            JOIN itens ins ON ins.id = ft.insumo_id
            WHERE ft.produto_id = p.id
        ), 0)
        WHERE p.id IN (
            SELECT DISTINCT produto_id
            FROM ficha_tecnica
            WHERE insumo_id = :insumo_id
        );
    """)
    conn.execute(sql, {"insumo_id": insumo_id})


def registrar_compra(
    itens_carrinho: list[dict],
    status_pagamento: str,
    data_vencimento: date,
    usuario_email: str,
) -> list[int]:
    """
    Agrupa os itens por fornecedor e registra cada pedido de compra integrando
    Estoque, Custo Médio, Catálogo do Fornecedor, Ficha Técnica e Financeiro.
    """
    if not itens_carrinho:
        raise ValueError("Adicione pelo menos um insumo à compra antes de finalizar.")

    grupos_fornecedor: dict[int, list[dict]] = defaultdict(list)
    for item in itens_carrinho:
        grupos_fornecedor[int(item["fornecedor_id"])].append(item)

    engine = get_engine()
    compras_geradas: list[int] = []

    with engine.begin() as conn:
        sql_compra = text("""
            INSERT INTO compras (fornecedor_id, valor_total, usuario_email)
            VALUES (:fornecedor_id, :valor_total, :usuario_email)
            RETURNING id;
        """)

        sql_item_compra = text("""
            INSERT INTO itens_compra (compra_id, insumo_id, quantidade, custo_unitario)
            VALUES (:compra_id, :insumo_id, :quantidade, :custo_unitario);
        """)

        sql_atualiza_insumo = text("""
            UPDATE itens
            SET custo_unitario = ROUND(
                    ((estoque_atual * custo_unitario) + (:quantidade * :custo_unitario))
                    / NULLIF(estoque_atual + :quantidade, 0),
                    2
                ),
                estoque_atual = estoque_atual + :quantidade
            WHERE id = :insumo_id;
        """)

        sql_atualiza_catalogo = text("""
            INSERT INTO fornecedor_itens (fornecedor_id, insumo_id, preco_unitario, atualizado_em)
            VALUES (:fornecedor_id, :insumo_id, :preco_unitario, CURRENT_TIMESTAMP)
            ON CONFLICT (fornecedor_id, insumo_id)
            DO UPDATE SET preco_unitario = EXCLUDED.preco_unitario,
                          atualizado_em = CURRENT_TIMESTAMP;
        """)

        sql_mov_estoque = text("""
            INSERT INTO movimentacoes_estoque (
                item_id, tipo_movimentacao, quantidade, origem_modulo, origem_id, usuario_email
            )
            VALUES (
                :item_id, 'ENTRADA_COMPRA', :quantidade, 'COMPRAS', :origem_id, :usuario_email
            );
        """)

        sql_financeiro = text("""
            INSERT INTO movimentacoes_financeiras (
                tipo, categoria, descricao, valor, status,
                data_vencimento, data_pagamento, origem_modulo, origem_id, usuario_email
            )
            VALUES (
                'DESPESA',
                'Compra de Insumos',
                :descricao,
                :valor,
                :status,
                :data_vencimento,
                CASE WHEN :status = 'PAGO' THEN CURRENT_TIMESTAMP ELSE NULL END,
                'COMPRAS',
                :origem_id,
                :usuario_email
            );
        """)

        for fornecedor_id, itens in grupos_fornecedor.items():
            fornecedor_nome = itens[0]["fornecedor_nome"]
            valor_total = round(sum(float(i["quantidade"]) * float(i["custo_unitario"]) for i in itens), 2)

            compra_id = conn.execute(sql_compra, {
                "fornecedor_id": fornecedor_id,
                "valor_total": valor_total,
                "usuario_email": usuario_email,
            }).scalar_one()

            for item in itens:
                insumo_id = int(item["insumo_id"])
                qtd = float(item["quantidade"])
                custo = float(item["custo_unitario"])

                conn.execute(sql_item_compra, {
                    "compra_id": compra_id,
                    "insumo_id": insumo_id,
                    "quantidade": qtd,
                    "custo_unitario": custo,
                })

                conn.execute(sql_atualiza_insumo, {
                    "insumo_id": insumo_id,
                    "quantidade": qtd,
                    "custo_unitario": custo,
                })

                conn.execute(sql_atualiza_catalogo, {
                    "fornecedor_id": fornecedor_id,
                    "insumo_id": insumo_id,
                    "preco_unitario": custo,
                })

                conn.execute(sql_mov_estoque, {
                    "item_id": insumo_id,
                    "quantidade": qtd,
                    "origem_id": compra_id,
                    "usuario_email": usuario_email,
                })

                _recalcular_custos_produtos_afetados(conn, insumo_id)

            conn.execute(sql_financeiro, {
                "descricao": f"Compra #{compra_id} - {fornecedor_nome}",
                "valor": valor_total,
                "status": status_pagamento,
                "data_vencimento": data_vencimento,
                "origem_id": compra_id,
                "usuario_email": usuario_email,
            })

            compras_geradas.append(int(compra_id))

    return compras_geradas


def listar_compras() -> pd.DataFrame:
    sql = """
        SELECT c.id,
               c.data_compra,
               f.nome AS fornecedor,
               c.valor_total,
               COALESCE(mf.status, 'PENDENTE') AS status_pagamento,
               mf.data_vencimento,
               c.usuario_email
        FROM compras c
        JOIN fornecedores f ON f.id = c.fornecedor_id
        LEFT JOIN movimentacoes_financeiras mf
               ON mf.origem_modulo = 'COMPRAS' AND mf.origem_id = c.id
        ORDER BY c.data_compra DESC, c.id DESC;
    """
    return _query_df(sql)


def listar_itens_compra(compra_id: int) -> pd.DataFrame:
    sql = """
        SELECT ic.id,
               i.nome AS insumo,
               i.unidade_medida AS unidade,
               ic.quantidade,
               ic.custo_unitario,
               ROUND(ic.quantidade * ic.custo_unitario, 2) AS subtotal
        FROM itens_compra ic
        JOIN itens i ON i.id = ic.insumo_id
        WHERE ic.compra_id = :compra_id
        ORDER BY i.nome;
    """
    return _query_df(sql, {"compra_id": compra_id})