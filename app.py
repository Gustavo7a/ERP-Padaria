import streamlit as st
from database.connection import testar_conexao
from services.auth_service import exigir_autenticacao

st.set_page_config(page_title="ERP Padaria Artesanal", layout="wide")

usuario = exigir_autenticacao()

st.title("ERP Padaria Artesanal")
st.caption("Sistema de Gestão Integrado - UFAPE 2026.2")

try:
    tabelas = testar_conexao()
    st.success(f"Sistema autenticado e conectado ao PostegreSQL! ({len(tabelas)} tabelas ativas)")
except Exception as e: 
    st.error(f"Erro de conexão: {e}")

st.markdown("""
### Fluxo Operacional Integrado
Selecione um módulo no menu lateral para operar o sistema:
1. **Cadastros:** Fornecedores, Clientes, Insumos, Produtos Acabados e Fichas Técnicas.
2. **Compras:** Aquisição de insumos (alimenta o Estoque e gera Contas a Pagar).
3. **Estoque:** Saldo atual e histórico imutável de entradas e saídas.
4. **Operacional:** Ordens de Produção na cozinha baseadas na Ficha Técnica.
5. **Vendas:** Registro de vendas no balcão/encomendas (baixa Estoque e gera Contas a Receber).
6. **Financeiro:** Contas a Pagar, Contas a Receber e Fluxo de Caixa.
""")