import streamlit as st 

def exigir_autenticacao(): 
    if not st.user.is_logged_in: 
        st.title("ERP Padaria Artesanal")
        st.subheader("Aceso Restrito ao Sistema de Gestão")
        st.info("Faça login com sua conta Google para acessar os modulos operacionais.")
        if st.button("Entrar com Google", type="primary"):
            st.login()
        st.stop()

    emails_permitidos = [
        e.lower().strip() for e in st.secrets["auth"].get("allowed_emails", [])
    ]
    email_atual = (st.user.email or ""). lower().strip()

    if emails_permitidos and email_atual not in emails_permitidos: 
        st.error(f"Acesso Negado: A conta **{st.user.email}** não possui permissão para acessar este sistema.")
        st.warning("Saia e entre com uma conta Google autorizada.")
        if st.button("Sair"): 
            st.logout()
        st.stop()

    with st.sidebar: 
        st.success(f"Logado como:\n**{st.user.name}**")
        st.caption(st.user.email)
        if st.button("Sair", key="btn_logout_global"): 
            st.logout()