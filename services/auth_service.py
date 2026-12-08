import streamlit as st
from repositories.usuarios_repo import (
    buscar_usuario_por_email,
    contar_usuarios,
    salvar_usuario,
)


def _obter_admins_iniciais() -> list[str]:
    emails = st.secrets.get("auth", {}).get("admin_emails", [])
    return [e.strip().lower() for e in emails if isinstance(e, str) and e.strip()]


def exigir_autenticacao(perfis_permitidos: list[str] | None = None) -> dict:
    """
    Exige login exclusivo via Google OAuth 2.0 e valida o perfil do usuário no banco.
    - Se `perfis_permitidos` for None, libera para qualquer usuário ativo cadastrado.
    - Se for uma lista (ex.: ['ADMIN']), bloqueia perfis não autorizados na página.
    """
    esta_logado = bool(getattr(st.user, "is_logged_in", False))

    if not esta_logado:
        col_esq, col_centro, col_dir = st.columns([1, 1.4, 1])
        with col_centro:
            st.markdown("## 🥖 ERP — Padaria Artesanal & Cafeteria")
            st.info("Acesso exclusivo via conta Google autorizada.")
            if st.button("🔐 Entrar com Google", type="primary", use_container_width=True):
                st.login()
        st.stop()

    email = (getattr(st.user, "email", "") or "").strip().lower()
    nome_google = (getattr(st.user, "name", "") or email).strip()

    usuario = buscar_usuario_por_email(email)
    admins_iniciais = _obter_admins_iniciais()

    # Promove automaticamente a ADMIN se o banco estiver vazio OU se constar nos Secrets
    if usuario is None and (contar_usuarios() == 0 or email in admins_iniciais):
        salvar_usuario(email=email, nome=nome_google, perfil="ADMIN", ativo=True)
        usuario = buscar_usuario_por_email(email)

    # Bloqueia contas Google não cadastradas pelo Administrador
    if usuario is None:
        col_esq, col_centro, col_dir = st.columns([1, 1.5, 1])
        with col_centro:
            st.error(
                f"⛔ O e-mail **{email}** não está cadastrado no ERP.\n\n"
                "Solicite ao Administrador a liberação do seu acesso."
            )
            if st.button("Sair e trocar conta", type="primary", use_container_width=True):
                st.logout()
        st.stop()

    # Bloqueia colaboradores desativados
    if not usuario["ativo"]:
        col_esq, col_centro, col_dir = st.columns([1, 1.5, 1])
        with col_centro:
            st.error(
                f"⛔ O acesso de **{usuario['nome']}** ({email}) está desativado no sistema."
            )
            if st.button("Sair da conta", type="primary", use_container_width=True):
                st.logout()
        st.stop()

    # Mantém a sessão sincronizada para auditoria nos módulos transacionais
    st.session_state["usuario_email"] = usuario["email"]
    st.session_state["usuario_nome"] = usuario["nome"]
    st.session_state["usuario_perfil"] = usuario["perfil"]

    with st.sidebar:
        st.divider()
        st.caption(f"👤 **{usuario['nome']}**")
        st.caption(f"🛡️ Perfil: **{usuario['perfil']}**")
        st.caption(f"✉️ {usuario['email']}")
        if st.button("Sair da conta", use_container_width=True):
            for chave in ("usuario_email", "usuario_nome", "usuario_perfil"):
                st.session_state.pop(chave, None)
            st.logout()

    if perfis_permitidos and usuario["perfil"] not in perfis_permitidos:
        st.warning(
            f"⛔ **Acesso restrito:** seu perfil (**{usuario['perfil']}**) "
            "não possui permissão para acessar este módulo."
        )
        st.stop()

    return usuario