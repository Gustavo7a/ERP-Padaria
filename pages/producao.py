import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import cadastros_repo
from repositories import producao_repo as repo

st.set_page_config(page_title="Produção | ERP Padaria", page_icon="🏭", layout="wide")
usuario = exigir_autenticacao(["ADMIN"],["PRODUCAO"])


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
        return {"step": 1.0, "min": 1.0, "default": 10.0, "format": "%.0f", "exemplo": "Ex: 20 un"}
    if unidade in ("g", "ml"):
        return {"step": 50.0, "min": 1.0, "default": 500.0, "format": "%.0f", "exemplo": f"Ex: 500 {unidade}"}
    return {"step": 0.5, "min": 0.1, "default": 1.0, "format": "%.2f", "exemplo": f"Ex: 2.00 {unidade}"}


def _formatar_qtd(valor, unidade: str) -> str:
    num = float(valor or 0)
    texto_num = f"{num:.3f}".rstrip("0").rstrip(".")
    return f"{texto_num} {unidade}"


st.title("🏭 Módulo de Produção e Controle de Fornadas")
st.caption("Apontamento de ordens de produção com explosão da ficha técnica, baixa de insumos e entrada na vitrine.")

tab_nova, tab_historico = st.tabs(["🔥 Nova Ordem de Produção", "📜 Histórico de Produção"])


# ABA 1: NOVA ORDEM DE PRODUÇÃO

with tab_nova:
    df_produtos = cadastros_repo.listar_itens(tipo="PRODUTO_ACABADO", apenas_ativos=True)

    if df_produtos.empty:
        st.warning("Cadastre pelo menos um **Produto Acabado** ativo no módulo de Cadastros antes de iniciar a produção.")
    else:
        col_cfg, col_preview = st.columns([1, 1.5], gap="large")

        with col_cfg:
            st.subheader("1. Configurar Lote")
            mapa_produtos = {
                f"{r['nome']} (Vitrine: {_formatar_qtd(r['estoque_atual'], r['unidade_medida'])})": r
                for _, r in df_produtos.iterrows()
            }
            prod_label = st.selectbox("Produto a Produzir *", list(mapa_produtos.keys()))
            prod_sel = mapa_produtos[prod_label]
            produto_id = int(prod_sel["id"])
            un_prod = prod_sel["unidade_medida"]
            cfg = _config_input_medida(un_prod)

            df_explosao = repo.listar_explosao_insumos(produto_id)
            capacidade_max = repo.calcular_capacidade_maxima(df_explosao, un_prod)

            qtd_produzir = st.number_input(
                f"Quantidade a Produzir ({un_prod}) — {cfg['exemplo']}",
                min_value=cfg["min"],
                value=cfg["default"],
                step=cfg["step"],
                format=cfg["format"],
            )

            st.metric(
                "Capacidade Máxima c/ Estoque Atual",
                _formatar_qtd(capacidade_max, un_prod),
            )

        with col_preview:
            st.subheader("2. Explosão de Insumos & Disponibilidade")

            if df_explosao.empty:
                st.error(
                    f"**{prod_sel['nome']}** ainda não possui Ficha Técnica cadastrada. "
                    "Vá em **Cadastros → Ficha Técnica (Receitas)** para definir os ingredientes."
                )
            else:
                df_prev = df_explosao.copy()
                df_prev["consumo_lote"] = df_prev["quantidade_necessaria"].astype(float) * float(qtd_produzir)
                df_prev["saldo_pos"] = df_prev["estoque_atual"].astype(float) - df_prev["consumo_lote"]
                df_prev["custo_lote"] = df_prev["consumo_lote"] * df_prev["custo_unitario"].astype(float)
                df_prev["suficiente"] = df_prev["saldo_pos"] >= -1e-9

                df_prev["necessario_fmt"] = df_prev.apply(lambda r: _formatar_qtd(r["consumo_lote"], r["unidade"]), axis=1)
                df_prev["disponivel_fmt"] = df_prev.apply(lambda r: _formatar_qtd(r["estoque_atual"], r["unidade"]), axis=1)
                df_prev["saldo_fmt"] = df_prev.apply(
                    lambda r: _formatar_qtd(max(r["saldo_pos"], 0.0), r["unidade"])
                    if r["suficiente"]
                    else f"-{_formatar_qtd(abs(r['saldo_pos']), r['unidade'])}",
                    axis=1,
                )
                df_prev["status"] = df_prev["suficiente"].map(lambda ok: "✅ OK" if ok else "❌ Insuficiente")

                st.dataframe(
                    df_prev[["insumo", "necessario_fmt", "disponivel_fmt", "saldo_fmt", "custo_lote", "status"]],
                    column_config={
                        "insumo": "Insumo",
                        "necessario_fmt": "Consumo Lote",
                        "disponivel_fmt": "Em Estoque",
                        "saldo_fmt": "Saldo Pós-Prod.",
                        "custo_lote": st.column_config.NumberColumn("Custo Insumo", format="R$ %.2f"),
                        "status": "Status",
                    },
                    use_container_width=True,
                    hide_index=True,
                )

                custo_estimado = float(df_prev["custo_lote"].sum())
                receita_estimada = float(prod_sel["preco_venda"]) * float(qtd_produzir)
                tudo_disponivel = bool(df_prev["suficiente"].all())

                m1, m2 = st.columns(2)
                m1.metric("Custo Total do Lote", f"R$ {custo_estimado:.2f}")
                m2.metric("Valor de Venda Estimado", f"R$ {receita_estimada:.2f}")

                if not tudo_disponivel:
                    st.warning("Há insumos com saldo insuficiente para este tamanho de lote. Reduza a quantidade ou registre uma compra.")

                if st.button(
                    "Confirmar Produção e Baixar Insumos",
                    type="primary",
                    disabled=not tudo_disponivel,
                    use_container_width=True,
                ):
                    try:
                        resultado = repo.registrar_ordem_producao(
                            produto_id=produto_id,
                            quantidade_produzida=float(qtd_produzir),
                            usuario_email=_obter_email_usuario(),
                        )
                        st.success(
                            f"Ordem de Produção #{resultado['ordem_id']} concluída! "
                            f"+{_formatar_qtd(qtd_produzir, un_prod)} de **{prod_sel['nome']}** adicionados à vitrine "
                            f"(Custo total: R$ {resultado['custo_total']:.2f} | Custo unitário: R$ {resultado['custo_unitario']:.2f})."
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao registrar produção: {e}")


# ABA 2: HISTÓRICO DE ORDENS DE PRODUÇÃO

with tab_historico:
    st.subheader("Ordens de Produção Realizadas")
    df_ordens = repo.listar_ordens_producao()

    if df_ordens.empty:
        st.info("Nenhuma ordem de produção registrada até o momento.")
    else:
        df_ordens["qtd_fmt"] = df_ordens.apply(
            lambda r: _formatar_qtd(r["quantidade_produzida"], r["unidade"]), axis=1
        )
        st.dataframe(
            df_ordens[["id", "data_producao", "produto", "qtd_fmt", "custo_total_producao", "custo_unitario", "usuario_email"]],
            column_config={
                "id": "OP #",
                "data_producao": st.column_config.DatetimeColumn("Data/Hora", format="DD/MM/YYYY HH:mm"),
                "produto": "Produto Acabado",
                "qtd_fmt": "Qtd. Produzida",
                "custo_total_producao": st.column_config.NumberColumn("Custo do Lote", format="R$ %.2f"),
                "custo_unitario": st.column_config.NumberColumn("Custo Unit.", format="R$ %.2f"),
                "usuario_email": "Responsável",
            },
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        opcoes_ops = {
            f"OP #{r['id']} — {r['produto']} ({_formatar_qtd(r['quantidade_produzida'], r['unidade'])})": int(r["id"])
            for _, r in df_ordens.iterrows()
        }
        op_escolhida = st.selectbox("Inspecionar movimentações de estoque da ordem:", list(opcoes_ops.keys()))
        df_movs = repo.listar_movimentacoes_ordem(opcoes_ops[op_escolhida])

        if not df_movs.empty:
            df_movs["qtd_fmt"] = df_movs.apply(lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1)
            df_movs["direcao"] = df_movs["tipo_movimentacao"].map({
                "ENTRADA_PRODUCAO": "🟢 Entrada (Vitrine)",
                "SAIDA_PRODUCAO": "🔴 Baixa (Insumo)",
            })
            st.dataframe(
                df_movs[["direcao", "item", "qtd_fmt", "data_movimentacao"]],
                column_config={
                    "direcao": "Movimentação",
                    "item": "Item",
                    "qtd_fmt": "Quantidade",
                    "data_movimentacao": st.column_config.DatetimeColumn("Registrado em", format="DD/MM/YYYY HH:mm"),
                },
                use_container_width=True,
                hide_index=True,
            )