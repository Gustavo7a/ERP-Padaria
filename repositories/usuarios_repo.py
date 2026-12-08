import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text


@st.cache_resource
def _get_engine():
    return create_engine(st.secrets["DATABASE_URL"], pool_pre_ping=True)


def contar_usuarios() -> int:
    query = text("SELECT COUNT(*) FROM usuarios")
    with _get_engine().connect() as conn:
        return int(conn.execute(query).scalar() or 0)


def contar_admins_ativos() -> int:
    query = text("SELECT COUNT(*) FROM usuarios WHERE perfil = 'ADMIN' AND ativo = TRUE")
    with _get_engine().connect() as conn:
        return int(conn.execute(query).scalar() or 0)


def buscar_usuario_por_email(email: str) -> dict | None:
    query = text("""
        SELECT id, email, nome, perfil, ativo, criado_em
        FROM usuarios
        WHERE LOWER(email) = LOWER(:email)
        LIMIT 1
    """)
    with _get_engine().connect() as conn:
        row = conn.execute(query, {"email": email.strip()}).mappings().first()
        return dict(row) if row else None


def listar_usuarios() -> pd.DataFrame:
    query = text("""
        SELECT id, nome, email, perfil, ativo, criado_em
        FROM usuarios
        ORDER BY
            CASE perfil WHEN 'ADMIN' THEN 1 WHEN 'PRODUCAO' THEN 2 ELSE 3 END,
            nome ASC
    """)
    with _get_engine().connect() as conn:
        return pd.read_sql(query, conn)


def salvar_usuario(email: str, nome: str, perfil: str, ativo: bool = True) -> None:
    query = text("""
        INSERT INTO usuarios (email, nome, perfil, ativo)
        VALUES (:email, :nome, :perfil, :ativo)
        ON CONFLICT (email) DO UPDATE SET
            nome = EXCLUDED.nome,
            perfil = EXCLUDED.perfil,
            ativo = EXCLUDED.ativo
    """)
    with _get_engine().begin() as conn:
        conn.execute(
            query,
            {
                "email": email.strip().lower(),
                "nome": nome.strip(),
                "perfil": perfil,
                "ativo": ativo,
            },
        )


def atualizar_permissao_usuario(usuario_id: int, perfil: str, ativo: bool) -> None:
    query = text("""
        UPDATE usuarios
        SET perfil = :perfil, ativo = :ativo
        WHERE id = :id
    """)
    with _get_engine().begin() as conn:
        conn.execute(query, {"id": usuario_id, "perfil": perfil, "ativo": ativo})