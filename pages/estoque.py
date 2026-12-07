import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import cadastros_repo
from repositories import estoque_repo as repo

st.set_page_config(page_title="Estoque | ERP Padaria", page_icon="📦", layout="wide")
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


def _config_input_medida(unidade: str) -> dict:
    if unidade == "un":
        return {"step": 1.0, "min": 1.0, "default": 1.0, "format": "%.0f", "exemplo": "Ex: 5 un"}
    if unidade in ("g", "ml"):
        return {"step": 50.0, "min": 1.0, "default": 100.0, "format": "%.0f", "exemplo": f"Ex: 250 {unidade}"}
    return {"step": 0.25, "min": 0.01, "default": 1.0, "format": "%.2f", "exemplo": f"Ex: 1.50 {unidade}"}


def _formatar_qtd(valor, unidade: str) -> str:
    num = float(valor or 0)
    texto_num = f"{num:.3f}".rstrip("0").rstrip(".")
    return f"{texto_num} {unidade}"


LABELS_MOV_ESTOQUE = {
    "ENTRADA_COMPRA": "🟢 Entrada (Compra)",
    "SAIDA_PRODUCAO": "🟠 Saída (Produção)",
    "ENTRADA_PRODUCAO": "🔵 Entrada (Produção)",
    "SAIDA_VENDA": "🟣 Saída (Venda PDV)",
    "AJUSTE_ENTRADA": "➕ Ajuste (Entrada)",
    "AJUSTE_SAIDA": "➖ Ajuste (Perda/Saída)",
}

st.title("📦 Controle de Estoque & Kardex")
st.caption("Posição atual de insumos e produtos acabados, histórico de movimentações e ajustes de perdas.")

tab_posicao, tab_ajuste = st.tabs([
    "📊 Posição de Estoque & Kardex",
    "⚖️ Ajuste Manual / Perdas",
])

# ==============================================================================
# ABA 1: POSIÇÃO DE ESTOQUE & KARDEX
# ==============================================================================
with tab_posicao:
    st.subheader("Posição Atual de Inventário")

    col_f1, col_f2 = st.columns([1.2, 1])
    with col_f1:
        filtro_tipo_item = st.radio(
            "Filtrar Categoria",
            options=["TODOS", "INSUMO", "PRODUTO_ACABADO"],
            format_func=lambda x: {
                "TODOS": "Todos os Itens",
                "INSUMO": "🌾 Apenas Insumos",
                "PRODUTO_ACABADO": "🥖 Apenas Produtos Acabados",
            }[x],
            horizontal=True,
        )
    with col_f2:
        apenas_criticos = st.checkbox("⚠️ Exibir apenas itens em nível crítico (abaixo ou igual ao mínimo)")

    df_pos = repo.listar_posicao_estoque(tipo=filtro_tipo_item, apenas_criticos=apenas_criticos)

    if df_pos.empty:
        st.info("Nenhum item encontrado para o filtro selecionado.")
    else:
        valor_total_inv = float(df_pos["valor_estoque"].sum())
        qtd_criticos = int((df_pos["estoque_atual"].astype(float) <= df_pos["estoque_minimo"].astype(float)).sum())

        k1, k2, k3 = st.columns(3)
        k1.metric("Itens Listados", f"{len(df_pos)}")
        k2.metric("Itens em Alerta de Reposição", f"{qtd_criticos}")
        k3.metric("Valor Imobilizado em Estoque", f"R$ {valor_total_inv:.2f}")

        df_pos["categoria"] = df_pos["tipo"].map({"INSUMO": "Insumo", "PRODUTO_ACABADO": "Produto Acabado"})
        df_pos["saldo_fmt"] = df_pos.apply(lambda r: _formatar_qtd(r["estoque_atual"], r["unidade_medida"]), axis=1)
        df_pos["min_fmt"] = df_pos.apply(lambda r: _formatar_qtd(r["estoque_minimo"], r["unidade_medida"]), axis=1)
        df_pos["situacao"] = df_pos.apply(
            lambda r: "🔴 Repor" if float(r["estoque_atual"]) <= float(r["estoque_minimo"]) else "🟢 Normal",
            axis=1,
        )

        st.dataframe(
            df_pos[["situacao", "nome", "categoria", "saldo_fmt", "min_fmt", "custo_unitario", "valor_estoque"]],
            column_config={
                "situacao": "Status",
                "nome": "Item",
                "categoria": "Categoria",
                "saldo_fmt": "Saldo Atual",
                "min_fmt": "Estoque Mín.",
                "custo_unitario": st.column_config.NumberColumn("Custo Unit.", format="R$ %.2f"),
                "valor_estoque": st.column_config.NumberColumn("Valor Total", format="R$ %.2f"),
            },
            use_container_width=True,
            hide_index=True,
        )

    st.divider()
    st.subheader("Extrato de Movimentações (Kardex)")

    df_todos_itens = cadastros_repo.listar_itens()
    opcoes_item_kardex: dict[str, int | None] = {"Todos os itens": None}
    for _, r in df_todos_itens.iterrows():
        opcoes_item_kardex[f"#{r['id']} - {r['nome']}"] = int(r["id"])

    col_k1, col_k2 = st.columns(2)
    with col_k1:
        item_kardex_sel = opcoes_item_kardex[st.selectbox("Filtrar por Item", list(opcoes_item_kardex.keys()))]
    with col_k2:
        opcoes_tipo_mov = ["TODOS"] + list(LABELS_MOV_ESTOQUE.keys())
        tipo_mov_sel = st.selectbox(
            "Filtrar por Operação",
            options=opcoes_tipo_mov,
            format_func=lambda x: "Todas as Operações" if x == "TODOS" else LABELS_MOV_ESTOQUE[x],
        )

    df_kardex = repo.listar_movimentacoes_estoque(item_id=item_kardex_sel, tipo_movimentacao=tipo_mov_sel)

    if df_kardex.empty:
        st.info("Nenhuma movimentação de estoque registrada para os filtros selecionados.")
    else:
        df_kardex["operacao"] = df_kardex["tipo_movimentacao"].map(
            lambda t: LABELS_MOV_ESTOQUE.get(t, t)
        )
        df_kardex["qtd_fmt"] = df_kardex.apply(lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1)
        df_kardex["referencia"] = df_kardex.apply(
            lambda r: f"{r['origem_modulo']} #{r['origem_id']}" if int(r["origem_id"]) > 0 else r["origem_modulo"],
            axis=1,
        )

        st.dataframe(
            df_kardex[["data_movimentacao", "operacao", "item", "qtd_fmt", "referencia", "usuario_email"]],
            column_config={
                "data_movimentacao": st.column_config.DatetimeColumn("Data/Hora", format="DD/MM/YYYY HH:mm"),
                "operacao": "Movimentação",
                "item": "Item",
                "qtd_fmt": "Quantidade",
                "referencia": "Origem",
                "usuario_email": "Usuário",
            },
            use_container_width=True,
            hide_index=True,
        )

# ==============================================================================
# ABA 2: AJUSTE MANUAL DE ESTOQUE (PERDAS, QUEBRAS E INVENTÁRIO)
# ==============================================================================
with tab_ajuste:
    st.subheader("Registrar Ajuste de Inventário ou Perda")
    st.caption("Use esta tela para registrar perdas de fornada, insumos vencidos ou acertos de contagem física.")

    df_ativos = cadastros_repo.listar_itens(apenas_ativos=True)

    if df_ativos.empty:
        st.warning("Nenhum item ativo cadastrado.")
    else:
        col_aj1, col_aj2 = st.columns([1.1, 1.3], gap="large")

        with col_aj1:
            mapa_itens_aj = {
                f"{r['nome']} ({'Insumo' if r['tipo'] == 'INSUMO' else 'Produto'} — Atual: {_formatar_qtd(r['estoque_atual'], r['unidade_medida'])})": r
                for _, r in df_ativos.iterrows()
            }
            item_aj_label = st.selectbox("Selecione o Item *", list(mapa_itens_aj.keys()))
            item_aj = mapa_itens_aj[item_aj_label]
            un_aj = item_aj["unidade_medida"]
            cfg_aj = _config_input_medida(un_aj)

            tipo_aj = st.radio(
                "Tipo de Ajuste *",
                options=["AJUSTE_SAIDA", "AJUSTE_ENTRADA"],
                format_func=lambda x: "➖ Baixa / Perda / Quebra" if x == "AJUSTE_SAIDA" else "➕ Sobra / Acerto de Entrada",
                horizontal=True,
            )

            with st.form("form_ajuste_estoque", clear_on_submit=True):
                qtd_aj = st.number_input(
                    f"Quantidade do Ajuste ({un_aj}) — {cfg_aj['exemplo']}",
                    min_value=cfg_aj["min"],
                    value=cfg_aj["default"],
                    step=cfg_aj["step"],
                    format=cfg_aj["format"],
                )

                if st.form_submit_button("Confirmar Ajuste de Estoque", type="primary", use_container_width=True):
                    try:
                        repo.registrar_ajuste_estoque(
                            item_id=int(item_aj["id"]),
                            tipo_ajuste=tipo_aj,
                            quantidade=float(qtd_aj),
                            usuario_email=_obter_email_usuario(),
                        )
                        st.success(
                            f"Ajuste de {_formatar_qtd(qtd_aj, un_aj)} registrado com sucesso para **{item_aj['nome']}**!"
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao registrar ajuste: {e}")

        with col_aj2:
            st.markdown("#### Últimos Ajustes Manuais")
            df_ultimos_ajustes = repo.listar_movimentacoes_estoque(limite=30)
            if not df_ultimos_ajustes.empty:
                df_ultimos_ajustes = df_ultimos_ajustes[
                    df_ultimos_ajustes["tipo_movimentacao"].isin(["AJUSTE_ENTRADA", "AJUSTE_SAIDA"])
                ].copy()

            if df_ultimos_ajustes.empty:
                st.info("Nenhum ajuste manual registrado até o momento.")
            else:
                df_ultimos_ajustes["direcao"] = df_ultimos_ajustes["tipo_movimentacao"].map(LABELS_MOV_ESTOQUE)
                df_ultimos_ajustes["qtd_fmt"] = df_ultimos_ajustes.apply(
                    lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1
                )
                st.dataframe(
                    df_ultimos_ajustes[["data_movimentacao", "direcao", "item", "qtd_fmt", "usuario_email"]],
                    column_config={
                        "data_movimentacao": st.column_config.DatetimeColumn("Data/Hora", format="DD/MM/YYYY HH:mm"),
                        "direcao": "Tipo",
                        "item": "Item",
                        "qtd_fmt": "Quantidade",
                        "usuario_email": "Responsável",
                    },
                    use_container_width=True,
                    hide_index=True,
                )