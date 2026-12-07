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


def obter_resumo_financeiro() -> dict:
    sql = """
        SELECT
            COALESCE(SUM(CASE WHEN tipo = 'RECEITA' AND status = 'PAGO' THEN valor ELSE 0 END), 0) AS receitas_pagas,
            COALESCE(SUM(CASE WHEN tipo = 'DESPESA' AND status = 'PAGO' THEN valor ELSE 0 END), 0) AS despesas_pagas,
            COALESCE(SUM(CASE WHEN tipo = 'RECEITA' AND status = 'PENDENTE' THEN valor ELSE 0 END), 0) AS a_receber,
            COALESCE(SUM(CASE WHEN tipo = 'DESPESA' AND status = 'PENDENTE' THEN valor ELSE 0 END), 0) AS a_pagar
        FROM movimentacoes_financeiras;
    """
    df = _query_df(sql)
    if df.empty:
        return {
            "receitas_pagas": 0.0,
            "despesas_pagas": 0.0,
            "saldo_caixa": 0.0,
            "a_receber": 0.0,
            "a_pagar": 0.0,
            "saldo_projetado": 0.0,
        }

    row = df.iloc[0]
    rec_paga = float(row["receitas_pagas"])
    desp_paga = float(row["despesas_pagas"])
    a_receber = float(row["a_receber"])
    a_pagar = float(row["a_pagar"])
    saldo_caixa = round(rec_paga - desp_paga, 2)
    saldo_projetado = round(saldo_caixa + a_receber - a_pagar, 2)

    return {
        "receitas_pagas": rec_paga,
        "despesas_pagas": desp_paga,
        "saldo_caixa": saldo_caixa,
        "a_receber": a_receber,
        "a_pagar": a_pagar,
        "saldo_projetado": saldo_projetado,
    }


def listar_movimentacoes_financeiras(
    tipo: str | None = None,
    status: str | None = None,
) -> pd.DataFrame:
    condicoes = []
    params = {}

    if tipo and tipo != "TODOS":
        condicoes.append("tipo = :tipo")
        params["tipo"] = tipo

    if status and status != "TODOS":
        condicoes.append("status = :status")
        params["status"] = status

    where_clause = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
    sql = f"""
        SELECT id,
               tipo,
               categoria,
               descricao,
               valor,
               status,
               data_vencimento,
               data_pagamento,
               COALESCE(origem_modulo, 'MANUAL') AS origem_modulo,
               origem_id,
               usuario_email
        FROM movimentacoes_financeiras
        {where_clause}
        ORDER BY
            CASE WHEN status = 'PENDENTE' THEN 0 ELSE 1 END ASC,
            data_vencimento ASC,
            id DESC;
    """
    return _query_df(sql, params)


def registrar_lancamento_financeiro(
    tipo: str,
    categoria: str,
    descricao: str,
    valor: float,
    status: str,
    data_vencimento: date,
    usuario_email: str,
):
    if tipo not in ("RECEITA", "DESPESA"):
        raise ValueError("Tipo financeiro inválido.")
    if status not in ("PENDENTE", "PAGO"):
        raise ValueError("Status financeiro inválido.")
    if not descricao.strip():
        raise ValueError("Informe a descrição do lançamento.")

    val = round(float(valor), 2)
    if val <= 0:
        raise ValueError("O valor deve ser maior que zero.")

    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO movimentacoes_financeiras (
                    tipo, categoria, descricao, valor, status,
                    data_vencimento, data_pagamento, origem_modulo, origem_id, usuario_email
                )
                VALUES (
                    :tipo,
                    :categoria,
                    :descricao,
                    :valor,
                    :status,
                    :data_vencimento,
                    CASE WHEN :status = 'PAGO' THEN CURRENT_TIMESTAMP ELSE NULL END,
                    'FINANCEIRO_MANUAL',
                    0,
                    :usuario_email
                );
            """),
            {
                "tipo": tipo,
                "categoria": categoria.strip(),
                "descricao": descricao.strip(),
                "valor": val,
                "status": status,
                "data_vencimento": data_vencimento,
                "usuario_email": usuario_email,
            },
        )


def quitar_titulo_financeiro(movimentacao_id: int):
    """Marca um título PENDENTE (conta a pagar ou a receber) como PAGO."""
    engine = get_engine()
    with engine.begin() as conn:
        atualizado = conn.execute(
            text("""
                UPDATE movimentacoes_financeiras
                SET status = 'PAGO',
                    data_pagamento = CURRENT_TIMESTAMP
                WHERE id = :id
                  AND status = 'PENDENTE'
                RETURNING id;
            """),
            {"id": int(movimentacao_id)},
        ).scalar_one_or_none()

        if atualizado is None:
            raise ValueError("Título não encontrado ou já quitado anteriormente.")