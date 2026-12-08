import streamlit as st
from repositories.usuarios_repo import (
    buscar_usuario_por_email,
    contar_usuarios,
    salvar_usuario,
)

MODULOS_RESTRITOS_POR_PERFIL = {
    "ADMIN": [],
    "CAIXA": ["cadastros", "compras", "producao", "estoque", "financeiro"],
    "PRODUCAO": ["cadastros", "compras", "vendas", "financeiro"],
}


def _obter_admins_iniciais() -> list[str]:
    emails = st.secrets.get("auth", {}).get("admin_emails", [])
    return [e.strip().lower() for e in emails if isinstance(e, str) and e.strip()]


def _injetar_estilo_tela_login() -> None:
    """Centraliza e estiliza a tela de login do Fornada ERP."""
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

            [data-testid="stSidebar"],
            [data-testid="stSidebarNav"],
            [data-testid="collapsedControl"],
            [data-testid="stSidebarCollapsedControl"],
            [data-testid="stToolbar"],
            #MainMenu,
            footer {
                display: none !important;
            }

            header[data-testid="stHeader"] {
                background: transparent !important;
            }

            [data-testid="stAppViewContainer"],
            .stApp {
                background:
                    radial-gradient(circle at 18% 20%, rgba(217, 119, 6, 0.12), transparent 42%),
                    radial-gradient(circle at 82% 80%, rgba(180, 83, 9, 0.10), transparent 42%),
                    #f3ede2 !important;
                font-family: 'Plus Jakarta Sans', sans-serif !important;
            }

            [data-testid="stMainBlockContainer"] {
                min-height: 100vh !important;
                max-width: 100% !important;
                display: flex !important;
                flex-direction: column !important;
                justify-content: center !important;
                align-items: center !important;
                padding: 2rem 1rem !important;
            }

            [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
                width: 100% !important;
                display: flex !important;
                flex-direction: column !important;
                align-items: center !important;
            }

            /* Cartão principal centralizado */
            .st-key-login_card {
                max-width: 500px !important;
                width: 100% !important;
                margin: 0 auto !important;
                background: linear-gradient(165deg, #241d19 0%, #161210 100%) !important;
                border: 1px solid rgba(245, 158, 11, 0.30) !important;
                border-radius: 26px !important;
                padding: 3rem 2.75rem 2.5rem 2.75rem !important;
                box-shadow: 0 28px 64px rgba(22, 18, 16, 0.25) !important;
            }

            /* Botão de autenticação */
            .st-key-login_card button[kind="primary"],
            .st-key-login_card [data-testid="stBaseButton-primary"] {
                background: linear-gradient(135deg, #d97706 0%, #f59e0b 100%) !important;
                border: none !important;
                border-radius: 14px !important;
                padding: 0.85rem 1.5rem !important;
                min-height: 52px !important;
                box-shadow: 0 10px 26px rgba(217, 119, 6, 0.32) !important;
                transition: transform 0.18s ease, box-shadow 0.18s ease !important;
                margin-top: 0.35rem !important;
            }

            .st-key-login_card button[kind="primary"]:hover,
            .st-key-login_card [data-testid="stBaseButton-primary"]:hover {
                transform: translateY(-1px) !important;
                box-shadow: 0 14px 32px rgba(245, 158, 11, 0.45) !important;
            }

            .st-key-login_card button[kind="primary"] p,
            .st-key-login_card [data-testid="stBaseButton-primary"] p {
                color: #161210 !important;
                font-family: 'Plus Jakarta Sans', sans-serif !important;
                font-weight: 700 !important;
                font-size: 1.03rem !important;
                margin: 0 !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _aplicar_visibilidade_menu_por_perfil(perfil: str) -> None:
    """Oculta no menu lateral os links de módulos não autorizados para o perfil."""
    restritos = MODULOS_RESTRITOS_POR_PERFIL.get(perfil, [])
    if not restritos:
        return

    regras_css = "\n".join(
        f"""
        [data-testid="stSidebarNav"] li:has(a[href*="{modulo}"]),
        [data-testid="stSidebarNav"] a[href*="{modulo}"] {{
            display: none !important;
        }}
        """
        for modulo in restritos
    )
    st.markdown(f"<style>{regras_css}</style>", unsafe_allow_html=True)


def _renderizar_marca_login(descricao: str) -> None:
    st.markdown(
        f"""
        <div style="text-align: center; margin-bottom: 1.75rem;">
            <div style="
                display: inline-block;
                background: rgba(245, 158, 11, 0.14);
                border: 1px solid rgba(245, 158, 11, 0.32);
                color: #fbbf24;
                font-size: 0.75rem;
                font-weight: 700;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                padding: 0.3rem 0.85rem;
                border-radius: 999px;
                margin-bottom: 1rem;
            ">
                Padaria Artesanal &amp; Cafeteria
            </div>
            <div style="
                font-family: 'Plus Jakarta Sans', sans-serif;
                font-size: 2.85rem;
                font-weight: 800;
                letter-spacing: -0.03em;
                line-height: 1.1;
                color: #fdf8f3;
                margin-bottom: 0.75rem;
            ">
                Fornada <span style="color: #f59e0b;">ERP</span>
            </div>
            <p style="
                margin: 0;
                color: #d6ccc2;
                font-size: 0.98rem;
                line-height: 1.5;
            ">
                {descricao}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def exigir_autenticacao(perfis_permitidos: list[str] | None = None) -> dict:
    """
    Exige login exclusivo via Google OAuth 2.0 e valida o perfil do usuário no banco.
    """
    esta_logado = bool(getattr(st.user, "is_logged_in", False))

    if not esta_logado:
        _injetar_estilo_tela_login()
        with st.container(border=True, key="login_card"):
            _renderizar_marca_login(
                "Controle integrado de produção, vitrine, estoque e financeiro."
            )
            if st.button("🔐 Entrar com Google", type="primary", use_container_width=True):
                st.login()
            st.markdown(
                """
                <p style="
                    text-align: center;
                    color: #9c8f85;
                    font-size: 0.82rem;
                    line-height: 1.45;
                    margin: 1.25rem 0 0 0;
                ">
                    Acesso restrito a gestores e colaboradores cadastrados.
                </p>
                """,
                unsafe_allow_html=True,
            )
        st.stop()

    email = (getattr(st.user, "email", "") or "").strip().lower()
    nome_google = (getattr(st.user, "name", "") or email).strip()

    usuario = buscar_usuario_por_email(email)
    admins_iniciais = _obter_admins_iniciais()

    if usuario is None and (contar_usuarios() == 0 or email in admins_iniciais):
        salvar_usuario(email=email, nome=nome_google, perfil="ADMIN", ativo=True)
        usuario = buscar_usuario_por_email(email)

    if usuario is None:
        _injetar_estilo_tela_login()
        with st.container(border=True, key="login_card"):
            _renderizar_marca_login("Acesso não autorizado para esta conta.")
            st.markdown(
                f"""
                <div style="
                    background: rgba(239, 68, 68, 0.14);
                    border: 1px solid rgba(239, 68, 68, 0.35);
                    border-radius: 14px;
                    padding: 0.9rem 1rem;
                    color: #fca5a5;
                    font-size: 0.88rem;
                    text-align: center;
                    margin-bottom: 1.1rem;
                ">
                    O e-mail <strong>{email}</strong> não possui cadastro ativo no Fornada ERP.
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Trocar conta Google", type="primary", use_container_width=True):
                st.logout()
        st.stop()

    if not usuario["ativo"]:
        _injetar_estilo_tela_login()
        with st.container(border=True, key="login_card"):
            _renderizar_marca_login("Perfil temporariamente desativado.")
            st.markdown(
                f"""
                <div style="
                    background: rgba(239, 68, 68, 0.14);
                    border: 1px solid rgba(239, 68, 68, 0.35);
                    border-radius: 14px;
                    padding: 0.9rem 1rem;
                    color: #fca5a5;
                    font-size: 0.88rem;
                    text-align: center;
                    margin-bottom: 1.1rem;
                ">
                    O acesso de <strong>{usuario['nome']}</strong> está inativo. Contate o administrador.
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Sair da conta", type="primary", use_container_width=True):
                st.logout()
        st.stop()

    _aplicar_visibilidade_menu_por_perfil(usuario["perfil"])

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