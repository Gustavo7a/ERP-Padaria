import streamlit as st
from services.auth_service import exigir_autenticacao

st.set_page_config(
    page_title="Fornada ERP | Padaria Artesanal",
    page_icon="🥖",
    layout="wide",
)

usuario = exigir_autenticacao()

st.title("🥖 Fornada ERP — Padaria Artesanal & Cafeteria")
st.caption(
    f"Sistema Integrado de Gestão Empresarial • Bem-vindo(a), **{usuario['nome']}** ({usuario['perfil']})"
)

st.divider()

st.markdown("""
### Fluxo Operacional Integrado
Selecione um módulo no menu lateral para operar o sistema:

1. **📋 Cadastros:** Fornecedores, Clientes, Insumos, Produtos Acabados, Fichas Técnicas e Permissões de Acesso.
2. **🛒 Compras:** Aquisição de insumos com comparativo de preços (alimenta o Estoque e gera Contas a Pagar).
3. **👨‍🍳 Produção:** Ordens de Produção na cozinha baseadas na Ficha Técnica.
4. **🧾 Vendas (PDV):** Registro de vendas no balcão e encomendas (baixa o Estoque e gera Receitas).
5. **📊 Estoque:** Saldo atual, alertas de reposição, ajustes e histórico imutável de entradas e saídas (Kardex).
6. **💰 Financeiro:** Contas a Pagar, Contas a Receber e Fluxo de Caixa.
""")