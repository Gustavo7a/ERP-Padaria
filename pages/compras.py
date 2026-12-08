from datetime import date
import pandas as pd
import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import cadastros_repo
from repositories import compras_repo as repo

st.set_page_config(page_title="Compras | ERP Padaria", page_icon="🛒", layout="wide")
usuario = exigir_autenticacao(["ADMIN"])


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
        return {"step": 1.0, "min": 1.0, "format": "%.0f", "exemplo": "Ex: 10 un"}
    if unidade in ("g", "ml"):
        return {"step": 50.0, "min": 1.0, "format": "%.0f", "exemplo": f"Ex: 500 {unidade}"}
    return {"step": 0.5, "min": 0.01, "format": "%.2f", "exemplo": f"Ex: 5.00 {unidade}"}


def _formatar_qtd(valor, unidade: str) -> str:
    num = float(valor or 0)
    texto_num = f"{num:.3f}".rstrip("0").rstrip(".")
    return f"{texto_num} {unidade}"


if "carrinho_compras" not in st.session_state:
    st.session_state["carrinho_compras"] = []

st.title("🛒 Módulo de Compras e Cotação de Insumos")
st.caption("Compare preços entre fornecedores cadastrados, monte o pedido e atualize estoque e financeiro automaticamente.")

tab_nova, tab_historico = st.tabs(["➕ Nova Compra & Cotação", "📜 Histórico de Compras"])


# ABA 1: REGISTRAR NOVA COMPRA

with tab_nova:
    df_insumos = cadastros_repo.listar_itens(tipo="INSUMO", apenas_ativos=True)

    if df_insumos.empty:
        st.warning("Cadastre pelo menos um **Insumo** ativo no módulo de Cadastros antes de registrar compras.")
    else:
        col_add, col_resumo = st.columns([1.1, 1.4], gap="large")

        
        # COLUNA ESQUERDA: SELECIONAR INSUMO E COMPARAR FORNECEDORES
        
        with col_add:
            st.subheader("1. Escolher Insumo & Fornecedor")
            mapa_insumos = {
                f"{r['nome']} (Estoque: {_formatar_qtd(r['estoque_atual'], r['unidade_medida'])})": r
                for _, r in df_insumos.iterrows()
            }
            ins_label = st.selectbox("Insumo desejado", list(mapa_insumos.keys()))
            ins_sel = mapa_insumos[ins_label]
            insumo_id = int(ins_sel["id"])
            un = ins_sel["unidade_medida"]
            cfg = _config_input_medida(un)

            df_cotacoes = repo.listar_fornecedores_do_insumo(insumo_id)

            if df_cotacoes.empty:
                st.warning(
                    f"Nenhum fornecedor possui **{ins_sel['nome']}** vinculado no catálogo ainda. "
                    "Vá em **Cadastros → Fornecedores → Catálogo de Insumos Fornecidos** para cadastrar quem entrega este item e o preço."
                )
            else:
                melhor_row = df_cotacoes.iloc[0]
                melhor_preco = float(melhor_row["preco_unitario"])
                st.success(
                    f"🏆 **Melhor Preço:** {melhor_row['fornecedor']} — **R$ {melhor_preco:.2f}/{un}**"
                )

                if len(df_cotacoes) > 1:
                    df_comp = df_cotacoes[["fornecedor", "preco_unitario"]].copy()
                    df_comp["diferenca"] = df_comp["preco_unitario"].astype(float) - melhor_preco
                    st.dataframe(
                        df_comp,
                        column_config={
                            "fornecedor": "Fornecedor",
                            "preco_unitario": st.column_config.NumberColumn(f"Preço/{un}", format="R$ %.2f"),
                            "diferenca": st.column_config.NumberColumn("Dif. p/ Melhor", format="+ R$ %.2f"),
                        },
                        use_container_width=True,
                        hide_index=True,
                    )

                opcoes_forn = {}
                for idx, r in df_cotacoes.iterrows():
                    prefixo = "🏆 " if idx == 0 else ""
                    label = f"{prefixo}{r['fornecedor']} — R$ {float(r['preco_unitario']):.2f}/{un}"
                    opcoes_forn[label] = r

                forn_label = st.selectbox("Selecione o Fornecedor", list(opcoes_forn.keys()))
                forn_sel = opcoes_forn[forn_label]
                forn_id = int(forn_sel["fornecedor_id"])
                preco_cotado = float(forn_sel["preco_unitario"])

                with st.form(f"form_add_item_{insumo_id}_{forn_id}", clear_on_submit=True):
                    qtd_compra = st.number_input(
                        f"Quantidade Comprada ({un}) — {cfg['exemplo']}",
                        min_value=cfg["min"],
                        step=cfg["step"],
                        format=cfg["format"],
                    )
                    custo_compra = st.number_input(
                        f"Preço Unitário Negociado por {un} (R$)",
                        min_value=0.01,
                        value=max(preco_cotado, 0.01),
                        step=0.50,
                        format="%.2f",
                    )

                    if st.form_submit_button("Adicionar Item à Lista", type="secondary", use_container_width=True):
                        carrinho = list(st.session_state["carrinho_compras"])

                        existente = next(
                            (i for i in carrinho if i["insumo_id"] == insumo_id and i["fornecedor_id"] == forn_id),
                            None,
                        )
                        if existente:
                            existente["quantidade"] += float(qtd_compra)
                            existente["custo_unitario"] = float(custo_compra)
                            existente["subtotal"] = round(existente["quantidade"] * existente["custo_unitario"], 2)
                        else:
                            carrinho.append({
                                "insumo_id": insumo_id,
                                "nome": ins_sel["nome"],
                                "unidade": un,
                                "fornecedor_id": forn_id,
                                "fornecedor_nome": forn_sel["fornecedor"],
                                "quantidade": float(qtd_compra),
                                "custo_unitario": float(custo_compra),
                                "subtotal": round(float(qtd_compra) * float(custo_compra), 2),
                            })

                        st.session_state["carrinho_compras"] = carrinho
                        st.rerun()

        
        # COLUNA DIREITA: RESUMO DA COMPRA E FECHAMENTO
        
        with col_resumo:
            st.subheader("2. Itens Selecionados & Fechamento")
            carrinho = st.session_state["carrinho_compras"]

            if not carrinho:
                st.info("Nenhum item adicionado ainda. Escolha um insumo e o fornecedor ao lado.")
            else:
                df_car = pd.DataFrame(carrinho)
                df_car["qtd_fmt"] = df_car.apply(lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1)

                st.dataframe(
                    df_car[["nome", "fornecedor_nome", "qtd_fmt", "custo_unitario", "subtotal"]],
                    column_config={
                        "nome": "Insumo",
                        "fornecedor_nome": "Fornecedor",
                        "qtd_fmt": "Quantidade",
                        "custo_unitario": st.column_config.NumberColumn("Preço Unit.", format="R$ %.2f"),
                        "subtotal": st.column_config.NumberColumn("Subtotal", format="R$ %.2f"),
                    },
                    use_container_width=True,
                    hide_index=True,
                )

                col_rm1, col_rm2 = st.columns([2.5, 1])
                with col_rm1:
                    op_rm = {
                        f"{item['nome']} — {item['fornecedor_nome']} ({_formatar_qtd(item['quantidade'], item['unidade'])})": idx
                        for idx, item in enumerate(carrinho)
                    }
                    idx_rm = op_rm[st.selectbox("Remover item", list(op_rm.keys()), label_visibility="collapsed")]
                with col_rm2:
                    if st.button("🗑️ Remover", use_container_width=True):
                        carrinho.pop(idx_rm)
                        st.session_state["carrinho_compras"] = carrinho
                        st.rerun()

                fornecedores_distintos = df_car["fornecedor_nome"].nunique()
                total_compra = sum(item["subtotal"] for item in carrinho)

                m1, m2 = st.columns(2)
                m1.metric("Valor Total", f"R$ {total_compra:.2f}")
                m2.metric("Pedidos a Gerar", f"{fornecedores_distintos} fornecedor(es)")

                if fornecedores_distintos > 1:
                    st.caption("ℹ️ Como há itens de fornecedores diferentes, o sistema gerará um pedido de compra separado para cada fornecedor.")

                st.divider()

                with st.form("form_finalizar_compra"):
                    col_pag1, col_pag2 = st.columns(2)
                    with col_pag1:
                        status_pag = st.radio(
                            "Condição Financeira *",
                            options=["PAGO", "PENDENTE"],
                            format_func=lambda s: "✅ Pago à Vista" if s == "PAGO" else "⏳ A Prazo (Contas a Pagar)",
                        )
                    with col_pag2:
                        dt_venc = st.date_input("Data de Vencimento / Pagamento", value=date.today())

                    if st.form_submit_button("Finalizar Compra e Atualizar Estoque", type="primary", use_container_width=True):
                        try:
                            ids_gerados = repo.registrar_compra(
                                itens_carrinho=carrinho,
                                status_pagamento=status_pag,
                                data_vencimento=dt_venc,
                                usuario_email=_obter_email_usuario(),
                            )
                            st.session_state["carrinho_compras"] = []
                            pedidos_txt = ", ".join(f"#{cid}" for cid in ids_gerados)
                            st.success(
                                f"Pedido(s) {pedidos_txt} registrado(s)! Estoque, custos das receitas e financeiro atualizados."
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao finalizar compra: {e}")


# ABA 2: HISTÓRICO DE COMPRAS

with tab_historico:
    st.subheader("Compras Registradas")
    df_compras = repo.listar_compras()

    if df_compras.empty:
        st.info("Nenhuma compra registrada até o momento.")
    else:
        st.dataframe(
            df_compras,
            column_config={
                "id": "Compra #",
                "data_compra": st.column_config.DatetimeColumn("Data/Hora", format="DD/MM/YYYY HH:mm"),
                "fornecedor": "Fornecedor",
                "valor_total": st.column_config.NumberColumn("Valor Total", format="R$ %.2f"),
                "status_pagamento": "Financeiro",
                "data_vencimento": st.column_config.DateColumn("Vencimento", format="DD/MM/YYYY"),
                "usuario_email": "Registrado por",
            },
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        opcoes_compras = {
            f"Compra #{r['id']} — {r['fornecedor']} (R$ {float(r['valor_total']):.2f})": int(r["id"])
            for _, r in df_compras.iterrows()
        }
        compra_escolhida = st.selectbox("Inspecionar itens da compra:", list(opcoes_compras.keys()))
        df_detalhes = repo.listar_itens_compra(opcoes_compras[compra_escolhida])

        if not df_detalhes.empty:
            df_detalhes["qtd_fmt"] = df_detalhes.apply(lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1)
            st.dataframe(
                df_detalhes[["insumo", "qtd_fmt", "custo_unitario", "subtotal"]],
                column_config={
                    "insumo": "Insumo",
                    "qtd_fmt": "Quantidade",
                    "custo_unitario": st.column_config.NumberColumn("Custo Unit.", format="R$ %.2f"),
                    "subtotal": st.column_config.NumberColumn("Subtotal", format="R$ %.2f"),
                },
                use_container_width=True,
                hide_index=True,
            )