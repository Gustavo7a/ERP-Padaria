import pandas as pd
from sqlalchemy import text
from database.connection import get_engine


def _query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        rows = result.mappings().all()
        return pd.DataFrame(rows)



# FORNECEDORES

def listar_fornecedores(apenas_ativos: bool = False) -> pd.DataFrame:
    filtro = "WHERE ativo = TRUE" if apenas_ativos else ""
    sql = f"""
        SELECT id, nome, cnpj_cpf, telefone, email, ativo, criado_em
        FROM fornecedores
        {filtro}
        ORDER BY nome;
    """
    return _query_df(sql)


def criar_fornecedor(nome: str, cnpj_cpf: str, telefone: str, email: str):
    engine = get_engine()
    sql = text("""
        INSERT INTO fornecedores (nome, cnpj_cpf, telefone, email)
        VALUES (:nome, :cnpj_cpf, :telefone, :email);
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "nome": nome.strip(),
            "cnpj_cpf": cnpj_cpf.strip() or None,
            "telefone": telefone.strip() or None,
            "email": email.strip() or None,
        })


def atualizar_fornecedor(fornecedor_id: int, nome: str, cnpj_cpf: str, telefone: str, email: str, ativo: bool):
    engine = get_engine()
    sql = text("""
        UPDATE fornecedores
        SET nome = :nome,
            cnpj_cpf = :cnpj_cpf,
            telefone = :telefone,
            email = :email,
            ativo = :ativo
        WHERE id = :id;
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "id": fornecedor_id,
            "nome": nome.strip(),
            "cnpj_cpf": cnpj_cpf.strip() or None,
            "telefone": telefone.strip() or None,
            "email": email.strip() or None,
            "ativo": ativo,
        })



# CLIENTES

def listar_clientes(apenas_ativos: bool = False) -> pd.DataFrame:
    filtro = "WHERE ativo = TRUE" if apenas_ativos else ""
    sql = f"""
        SELECT id, nome, cpf_cnpj, telefone, email, ativo, criado_em
        FROM clientes
        {filtro}
        ORDER BY nome;
    """
    return _query_df(sql)


def criar_cliente(nome: str, cpf_cnpj: str, telefone: str, email: str):
    engine = get_engine()
    sql = text("""
        INSERT INTO clientes (nome, cpf_cnpj, telefone, email)
        VALUES (:nome, :cpf_cnpj, :telefone, :email);
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "nome": nome.strip(),
            "cpf_cnpj": cpf_cnpj.strip() or None,
            "telefone": telefone.strip() or None,
            "email": email.strip() or None,
        })


def atualizar_cliente(cliente_id: int, nome: str, cpf_cnpj: str, telefone: str, email: str, ativo: bool):
    engine = get_engine()
    sql = text("""
        UPDATE clientes
        SET nome = :nome,
            cpf_cnpj = :cpf_cnpj,
            telefone = :telefone,
            email = :email,
            ativo = :ativo
        WHERE id = :id;
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "id": cliente_id,
            "nome": nome.strip(),
            "cpf_cnpj": cpf_cnpj.strip() or None,
            "telefone": telefone.strip() or None,
            "email": email.strip() or None,
            "ativo": ativo,
        })



# ITENS 

def listar_itens(tipo: str | None = None, apenas_ativos: bool = False) -> pd.DataFrame:
    condicoes = []
    params = {}
    if tipo:
        condicoes.append("tipo = :tipo")
        params["tipo"] = tipo
    if apenas_ativos:
        condicoes.append("ativo = TRUE")

    where_clause = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
    sql = f"""
        SELECT id, nome, tipo, unidade_medida, estoque_atual, estoque_minimo,
               custo_unitario, preco_venda, ativo, criado_em
        FROM itens
        {where_clause}
        ORDER BY nome;
    """
    return _query_df(sql, params)


def criar_item(
    nome: str,
    tipo: str,
    unidade_medida: str,
    estoque_atual: float,
    estoque_minimo: float,
    custo_unitario: float,
    preco_venda: float,
):
    engine = get_engine()
    sql = text("""
        INSERT INTO itens (nome, tipo, unidade_medida, estoque_atual, estoque_minimo, custo_unitario, preco_venda)
        VALUES (:nome, :tipo, :unidade_medida, :estoque_atual, :estoque_minimo, :custo_unitario, :preco_venda);
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "nome": nome.strip(),
            "tipo": tipo,
            "unidade_medida": unidade_medida,
            "estoque_atual": estoque_atual,
            "estoque_minimo": estoque_minimo,
            "custo_unitario": custo_unitario,
            "preco_venda": preco_venda,
        })


def atualizar_item(
    item_id: int,
    nome: str,
    unidade_medida: str,
    estoque_atual: float,
    estoque_minimo: float,
    custo_unitario: float,
    preco_venda: float,
    ativo: bool,
):
    engine = get_engine()
    sql = text("""
        UPDATE itens
        SET nome = :nome,
            unidade_medida = :unidade_medida,
            estoque_atual = :estoque_atual,
            estoque_minimo = :estoque_minimo,
            custo_unitario = :custo_unitario,
            preco_venda = :preco_venda,
            ativo = :ativo
        WHERE id = :id;
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "id": item_id,
            "nome": nome.strip(),
            "unidade_medida": unidade_medida,
            "estoque_atual": estoque_atual,
            "estoque_minimo": estoque_minimo,
            "custo_unitario": custo_unitario,
            "preco_venda": preco_venda,
            "ativo": ativo,
        })



# FICHA TÉCNICA 

def _recalcular_custo_produto(conn, produto_id: int):
    """Atualiza o custo_unitario do produto acabado com base na soma dos insumos da receita."""
    sql_custo = text("""
        UPDATE itens
        SET custo_unitario = COALESCE((
            SELECT SUM(ft.quantidade_necessaria * ins.custo_unitario)
            FROM ficha_tecnica ft
            JOIN itens ins ON ins.id = ft.insumo_id
            WHERE ft.produto_id = :produto_id
        ), 0)
        WHERE id = :produto_id;
    """)
    conn.execute(sql_custo, {"produto_id": produto_id})


def listar_ficha_tecnica(produto_id: int) -> pd.DataFrame:
    sql = """
        SELECT ft.id,
               ft.insumo_id,
               ins.nome AS insumo,
               ins.unidade_medida AS unidade,
               ft.quantidade_necessaria,
               ins.custo_unitario AS custo_insumo,
               ROUND(ft.quantidade_necessaria * ins.custo_unitario, 2) AS subtotal_custo
        FROM ficha_tecnica ft
        JOIN itens ins ON ins.id = ft.insumo_id
        WHERE ft.produto_id = :produto_id
        ORDER BY ins.nome;
    """
    return _query_df(sql, {"produto_id": produto_id})


def salvar_ingrediente_ficha(produto_id: int, insumo_id: int, quantidade_necessaria: float):
    engine = get_engine()
    sql = text("""
        INSERT INTO ficha_tecnica (produto_id, insumo_id, quantidade_necessaria)
        VALUES (:produto_id, :insumo_id, :quantidade_necessaria)
        ON CONFLICT (produto_id, insumo_id)
        DO UPDATE SET quantidade_necessaria = EXCLUDED.quantidade_necessaria;
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "produto_id": produto_id,
            "insumo_id": insumo_id,
            "quantidade_necessaria": quantidade_necessaria,
        })
        _recalcular_custo_produto(conn, produto_id)


def remover_ingrediente_ficha(ficha_id: int, produto_id: int):
    engine = get_engine()
    sql = text("DELETE FROM ficha_tecnica WHERE id = :id;")
    with engine.begin() as conn:
        conn.execute(sql, {"id": ficha_id})
        _recalcular_custo_produto(conn, produto_id)


# CATÁLOGO DE ITENS POR FORNECEDOR

def listar_itens_fornecedor(fornecedor_id: int) -> pd.DataFrame:
    sql = """
        SELECT fi.id,
               fi.insumo_id,
               i.nome AS insumo,
               i.unidade_medida AS unidade,
               fi.preco_unitario,
               fi.atualizado_em
        FROM fornecedor_itens fi
        JOIN itens i ON i.id = fi.insumo_id
        WHERE fi.fornecedor_id = :fornecedor_id
        ORDER BY i.nome;
    """
    return _query_df(sql, {"fornecedor_id": fornecedor_id})


def salvar_item_fornecedor(fornecedor_id: int, insumo_id: int, preco_unitario: float):
    engine = get_engine()
    sql = text("""
        INSERT INTO fornecedor_itens (fornecedor_id, insumo_id, preco_unitario, atualizado_em)
        VALUES (:fornecedor_id, :insumo_id, :preco_unitario, CURRENT_TIMESTAMP)
        ON CONFLICT (fornecedor_id, insumo_id)
        DO UPDATE SET preco_unitario = EXCLUDED.preco_unitario,
                      atualizado_em = CURRENT_TIMESTAMP;
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "fornecedor_id": fornecedor_id,
            "insumo_id": insumo_id,
            "preco_unitario": preco_unitario,
        })


def remover_item_fornecedor(vinculo_id: int):
    engine = get_engine()
    sql = text("DELETE FROM fornecedor_itens WHERE id = :id;")
    with engine.begin() as conn:
        conn.execute(sql, {"id": vinculo_id})