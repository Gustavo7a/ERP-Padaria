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


def _obter_ou_criar_consumidor_final(conn) -> tuple[int, str]:
    """Garante um registro padrão em `clientes` para vendas rápidas de balcão."""
    nome_padrao = "Consumidor Final (Balcão)"
    existente = conn.execute(
        text("SELECT id, nome FROM clientes WHERE nome = :nome LIMIT 1;"),
        {"nome": nome_padrao},
    ).mappings().first()

    if existente:
        return int(existente["id"]), existente["nome"]

    novo_id = conn.execute(
        text("INSERT INTO clientes (nome, ativo) VALUES (:nome, TRUE) RETURNING id;"),
        {"nome": nome_padrao},
    ).scalar_one()
    return int(novo_id), nome_padrao


def registrar_venda(
    cliente_id: int | None,
    itens_carrinho: list[dict],
    forma_pagamento: str,
    status_pagamento: str,
    data_vencimento: date,
    usuario_email: str,
) -> int:
    """
    Registra a venda no PDV e integra baixa de estoque, trilha de movimentação
    e lançamento de receita financeira em uma única transação atômica.
    """
    if not itens_carrinho:
        raise ValueError("Adicione pelo menos um produto ao carrinho antes de finalizar a venda.")

    # Consolida quantidades por produto caso haja itens repetidos
    consolidado: dict[int, dict] = {}
    for item in itens_carrinho:
        pid = int(item["produto_id"])
        qtd = round(float(item["quantidade"]), 3)
        preco = round(float(item["preco_unitario"]), 2)
        if qtd <= 0:
            raise ValueError(f"Quantidade inválida para o produto '{item['nome']}'.")

        if pid in consolidado:
            consolidado[pid]["quantidade"] = round(consolidado[pid]["quantidade"] + qtd, 3)
            consolidado[pid]["preco_unitario"] = preco
        else:
            consolidado[pid] = {
                "produto_id": pid,
                "nome": item["nome"],
                "quantidade": qtd,
                "preco_unitario": preco,
            }

    valor_total = round(
        sum(i["quantidade"] * i["preco_unitario"] for i in consolidado.values()),
        2,
    )
    if valor_total <= 0:
        raise ValueError("O valor total da venda deve ser maior que zero.")

    engine = get_engine()

    with engine.begin() as conn:
        # 1. Resolve cliente (selecionado ou Consumidor Final)
        if cliente_id is not None:
            cli_row = conn.execute(
                text("SELECT id, nome FROM clientes WHERE id = :id;"),
                {"id": int(cliente_id)},
            ).mappings().first()
            if not cli_row:
                raise ValueError("Cliente selecionado não encontrado.")
            cliente_final_id = int(cli_row["id"])
            cliente_nome = cli_row["nome"]
        else:
            cliente_final_id, cliente_nome = _obter_ou_criar_consumidor_final(conn)

        # 2. Bloqueia e valida estoque de todos os produtos vendidos
        insuficientes = []
        for pid in sorted(consolidado.keys()):
            item = consolidado[pid]
            prod_db = conn.execute(
                text("""
                    SELECT id, nome, unidade_medida, estoque_atual, ativo
                    FROM itens
                    WHERE id = :id AND tipo = 'PRODUTO_ACABADO'
                    FOR UPDATE;
                """),
                {"id": pid},
            ).mappings().first()

            if not prod_db:
                raise ValueError(f"Produto '{item['nome']}' não encontrado.")
            if not prod_db["ativo"]:
                raise ValueError(f"O produto '{prod_db['nome']}' está inativo.")

            disp = float(prod_db["estoque_atual"])
            if disp + 1e-9 < item["quantidade"]:
                insuficientes.append(
                    f"{prod_db['nome']} (solicitado: {item['quantidade']:g} {prod_db['unidade_medida']}, "
                    f"disponível: {disp:g} {prod_db['unidade_medida']})"
                )

        if insuficientes:
            raise ValueError("Estoque insuficiente na vitrine:\n- " + "\n- ".join(insuficientes))

        # 3. Cria o cabeçalho da venda
        venda_id = conn.execute(
            text("""
                INSERT INTO vendas (
                    cliente_id, valor_total, forma_pagamento, usuario_email
                )
                VALUES (
                    :cliente_id, :valor_total, :forma_pagamento, :usuario_email
                )
                RETURNING id;
            """),
            {
                "cliente_id": cliente_final_id,
                "valor_total": valor_total,
                "forma_pagamento": forma_pagamento,
                "usuario_email": usuario_email,
            },
        ).scalar_one()

        sql_item_venda = text("""
            INSERT INTO itens_venda (vanda_id, produto_id, quantidade, preco_unitario)
            VALUES (:vanda_id, :produto_id, :quantidade, :preco_unitario);
        """)

        sql_baixa_estoque = text("""
            UPDATE itens
            SET estoque_atual = estoque_atual - :quantidade
            WHERE id = :produto_id;
        """)

        sql_mov_estoque = text("""
            INSERT INTO movimentacoes_estoque (
                item_id, tipo_movimentacao, quantidade, origem_modulo, origem_id, usuario_email
            )
            VALUES (
                :item_id, 'SAIDA_VENDA', :quantidade, 'VENDAS', :origem_id, :usuario_email
            );
        """)

        # 4. Grava itens da venda, baixa vitrine e registra movimentação de estoque
        for item in consolidado.values():
            conn.execute(sql_item_venda, {
                "vanda_id": venda_id,
                "produto_id": item["produto_id"],
                "quantidade": item["quantidade"],
                "preco_unitario": item["preco_unitario"],
            })

            conn.execute(sql_baixa_estoque, {
                "produto_id": item["produto_id"],
                "quantidade": item["quantidade"],
            })

            conn.execute(sql_mov_estoque, {
                "item_id": item["produto_id"],
                "quantidade": item["quantidade"],
                "origem_id": venda_id,
                "usuario_email": usuario_email,
            })

        # 5. Lança receita no financeiro
        conn.execute(
            text("""
                INSERT INTO movimentacoes_financeiras (
                    tipo, categoria, descricao, valor, status,
                    data_vencimento, data_pagamento, origem_modulo, origem_id, usuario_email
                )
                VALUES (
                    'RECEITA',
                    'Vendas PDV',
                    :descricao,
                    :valor,
                    :status,
                    :data_vencimento,
                    CASE WHEN :status = 'PAGO' THEN CURRENT_TIMESTAMP ELSE NULL END,
                    'VENDAS',
                    :origem_id,
                    :usuario_email
                );
            """),
            {
                "descricao": f"Venda #{venda_id} - {cliente_nome} ({forma_pagamento})",
                "valor": valor_total,
                "status": status_pagamento,
                "data_vencimento": data_vencimento,
                "origem_id": venda_id,
                "usuario_email": usuario_email,
            },
        )

    return int(venda_id)


def listar_vendas() -> pd.DataFrame:
    sql = """
        SELECT v.id,
               v.data_venda,
               COALESCE(c.nome, 'Consumidor Final (Balcão)') AS cliente,
               v.forma_pagamento,
               v.valor_total,
               COALESCE(mf.status, 'PAGO') AS status_pagamento,
               mf.data_vencimento,
               v.usuario_email
        FROM vendas v
        LEFT JOIN clientes c ON c.id = v.cliente_id
        LEFT JOIN movimentacoes_financeiras mf
               ON mf.origem_modulo = 'VENDAS' AND mf.origem_id = v.id
        ORDER BY v.data_venda DESC, v.id DESC;
    """
    return _query_df(sql)


def listar_itens_venda(venda_id: int) -> pd.DataFrame:
    sql = """
        SELECT iv.id,
               i.nome AS produto,
               i.unidade_medida AS unidade,
               iv.quantidade,
               iv.preco_unitario,
               ROUND(iv.quantidade * iv.preco_unitario, 2) AS subtotal
        FROM itens_venda iv
        JOIN itens i ON i.id = iv.produto_id
        WHERE iv.vanda_id = :venda_id
        ORDER BY i.nome;
    """
    return _query_df(sql, {"venda_id": venda_id})