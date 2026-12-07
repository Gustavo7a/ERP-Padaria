from datetime import date
import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import financeiro_repo as repo

st.set_page_config(page_title="Financeiro | ERP Padaria", page_icon="💰", layout="wide")
exigir_autenticacao()


def _obter_email_usuario() -> str:
    for chave in ("usuario_email", "user_email", "email"):
        if st.session_state.get(chave):
            return st.session_state[chave]
    for chave_dict in ("user", "usuario", "user_info"):
        dados = st.session_state.get(chave_dict)
        if isinstance(dados, dict) and dados.get("email"):
            return dados["email"]
    return "usuario@padaria.local"


st.title("💰 Gestão Financeira & Fluxo de Caixa")
st.caption("Acompanhamento de receitas, despesas, contas a pagar/receber e baixa de títulos.")

tab_fluxo, tab_lancamento = st.tabs([
    "📊 Fluxo de Caixa & Extrato",
    "➕ Novo Lançamento & Quitar Títulos",
])

# ==============================================================================
# ABA 1: FLUXO DE CAIXA & EXTRATO
# ==============================================================================
with tab_fluxo:
    st.subheader("Resumo de Caixa e Previsão")
    resumo = repo.obter_resumo_financeiro()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Saldo Realizado (Caixa)", f"R$ {resumo['saldo_caixa']:.2f}")
    m2.metric("A Receber (Pendente)", f"R$ {resumo['a_receber']:.2f}")
    m3.metric("A Pagar (Pendente)", f"R$ {resumo['a_pagar']:.2f}")
    m4.metric("Saldo Projetado", f"R$ {resumo['saldo_projetado']:.2f}")

    st.divider()
    col_fin1, col_fin2 = st.columns(2)
    with col_fin1:
        filtro_tipo_fin = st.radio(
            "Natureza",
            options=["TODOS", "RECEITA", "DESPESA"],
            format_func=lambda x: {"TODOS": "Todas", "RECEITA": "🟢 Receitas", "DESPESA": "🔴 Despesas"}[x],
            horizontal=True,
        )
    with col_fin2:
        filtro_status_fin = st.radio(
            "Situação",
            options=["TODOS", "PENDENTE", "PAGO"],
            format_func=lambda x: {"TODOS": "Todos", "PENDENTE": "⏳ Pendentes", "PAGO": "✅ Pagos / Recebidos"}[x],
            horizontal=True,
        )

    df_fin = repo.listar_movimentacoes_financeiras(tipo=filtro_tipo_fin, status=filtro_status_fin)

    if df_fin.empty:
        st.info("Nenhuma movimentação financeira encontrada para os filtros selecionados.")
    else:
        df_fin["natureza"] = df_fin["tipo"].map({"RECEITA": "🟢 Receita", "DESPESA": "🔴 Despesa"})
        df_fin["situacao"] = df_fin["status"].map({"PAGO": "✅ Pago", "PENDENTE": "⏳ Pendente"})
        df_fin["origem_fmt"] = df_fin.apply(
            lambda r: f"{r['origem_modulo']} #{r['origem_id']}" if r["origem_id"] and int(r["origem_id"]) > 0 else r["origem_modulo"],
            axis=1,
        )

        st.dataframe(
            df_fin[["id", "natureza", "categoria", "descricao", "valor", "situacao", "data_vencimento", "data_pagamento", "origem_fmt"]],
            column_config={
                "id": "ID",
                "natureza": "Tipo",
                "categoria": "Categoria",
                "descricao": "Descrição",
                "valor": st.column_config.NumberColumn("Valor", format="R$ %.2f"),
                "situacao": "Status",
                "data_vencimento": st.column_config.DateColumn("Vencimento", format="DD/MM/YYYY"),
                "data_pagamento": st.column_config.DatetimeColumn("Data Pagamento", format="DD/MM/YYYY HH:mm"),
                "origem_fmt": "Origem",
            },
            use_container_width=True,
            hide_index=True,
        )

# ==============================================================================
# ABA 2: NOVO LANÇAMENTO AVULSO & BAIXA DE TÍTULOS PENDENTES
# ==============================================================================
with tab_lancamento:
    col_l1, col_l2 = st.columns([1.05, 1.35], gap="large")

    with col_l1:
        st.subheader("1. Novo Lançamento Avulso")
        tipo_lanc = st.radio(
            "Tipo de Lançamento *",
            options=["DESPESA", "RECEITA"],
            format_func=lambda x: "🔴 Despesa (Custo Fixo / Conta)" if x == "DESPESA" else "🟢 Receita Extra",
            horizontal=True,
        )

        categorias_sugeridas = (
            ["Energia Elétrica", "Gás de Cozinha", "Água e Saneamento", "Aluguel", "Folha / Salários", "Manutenção", "Impostos / Taxas", "Outros"]
            if tipo_lanc == "DESPESA"
            else ["Encomendas / Eventos", "Aporte de Caixa", "Outras Receitas"]
        )

        with st.form("form_lancamento_financeiro", clear_on_submit=True):
            categoria_lanc = st.selectbox("Categoria *", categorias_sugeridas)
            descricao_lanc = st.text_input("Descrição *", placeholder="Ex: Conta de Energia - Mês Atual")
            valor_lanc = st.number_input("Valor (R$) *", min_value=0.01, step=10.0, format="%.2f")
            status_lanc = st.radio(
                "Situação *",
                options=["PAGO", "PENDENTE"],
                format_func=lambda s: "✅ Já Pago / Recebido" if s == "PAGO" else "⏳ A Pagar / A Receber",
                horizontal=True,
            )
            dt_venc_lanc = st.date_input("Data de Vencimento / Pagamento", value=date.today())

            if st.form_submit_button("Salvar Lançamento", type="primary", use_container_width=True):
                try:
                    repo.registrar_lancamento_financeiro(
                        tipo=tipo_lanc,
                        categoria=categoria_lanc,
                        descricao=descricao_lanc,
                        valor=float(valor_lanc),
                        status=status_lanc,
                        data_vencimento=dt_venc_lanc,
                        usuario_email=_obter_email_usuario(),
                    )
                    st.success("Lançamento financeiro registrado com sucesso!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao salvar lançamento: {e}")

    with col_l2:
        st.subheader("2. Quitar Títulos Pendentes")
        df_pendentes = repo.listar_movimentacoes_financeiras(status="PENDENTE")

        if df_pendentes.empty:
            st.success("Nenhum título pendente de pagamento ou recebimento no momento.")
        else:
            df_pendentes["natureza"] = df_pendentes["tipo"].map({"RECEITA": "🟢 A Receber", "DESPESA": "🔴 A Pagar"})
            st.dataframe(
                df_pendentes[["id", "natureza", "descricao", "valor", "data_vencimento"]],
                column_config={
                    "id": "ID",
                    "natureza": "Tipo",
                    "descricao": "Descrição",
                    "valor": st.column_config.NumberColumn("Valor", format="R$ %.2f"),
                    "data_vencimento": st.column_config.DateColumn("Vencimento", format="DD/MM/YYYY"),
                },
                use_container_width=True,
                hide_index=True,
            )

            opcoes_quitar = {
                f"#{r['id']} [{r['tipo']}] — {r['descricao']} (R$ {float(r['valor']):.2f} | Venc: {r['data_vencimento']})": int(r["id"])
                for _, r in df_pendentes.iterrows()
            }
            titulo_sel = st.selectbox("Selecione o título para dar baixa:", list(opcoes_quitar.keys()))

            if st.button("✅ Confirmar Pagamento / Recebimento", type="primary", use_container_width=True):
                try:
                    repo.quitar_titulo_financeiro(opcoes_quitar[titulo_sel])
                    st.success("Título quitado e saldo de caixa atualizado!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao quitar título: {e}")