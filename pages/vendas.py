from datetime import date
import pandas as pd
import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import cadastros_repo
from repositories import vendas_repo as repo

st.set_page_config(page_title="Vendas (PDV) | ERP Padaria", page_icon="🛍️", layout="wide")
usuario = exigir_autenticacao(["ADMIN"], ["CAIXA"])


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
        return {"step": 1.0, "min": 1.0, "default": 1.0, "format": "%.0f", "exemplo": "Ex: 4 un"}
    if unidade == "g":
        return {"step": 50.0, "min": 10.0, "default": 200.0, "format": "%.0f", "exemplo": "Ex: 250 g"}
    return {"step": 0.1, "min": 0.05, "default": 0.5, "format": "%.2f", "exemplo": "Ex: 0.50 kg"}


def _formatar_qtd(valor, unidade: str) -> str:
    num = float(valor or 0)
    texto_num = f"{num:.3f}".rstrip("0").rstrip(".")
    return f"{texto_num} {unidade}"


if "carrinho_vendas" not in st.session_state:
    st.session_state["carrinho_vendas"] = []

st.title("🛍️ Ponto de Venda & Faturamento")
st.caption("Registro de vendas de balcão e encomendas com baixa automática na vitrine e lançamento de receitas.")

tab_pdv, tab_historico = st.tabs(["💳 Novo Atendimento (PDV)", "📜 Histórico de Vendas"])

# ABA 1: PONTO DE VENDA 

with tab_pdv:
    df_produtos = cadastros_repo.listar_itens(tipo="PRODUTO_ACABADO", apenas_ativos=True)

    if df_produtos.empty:
        st.warning("Cadastre pelo menos um **Produto Acabado** ativo no módulo de Cadastros antes de registrar vendas.")
    else:
        df_disponiveis = df_produtos[df_produtos["estoque_atual"].astype(float) > 0].copy()

        if df_disponiveis.empty:
            st.warning(
                "Nenhum produto acabado possui saldo disponível na vitrine no momento. "
                "Registre uma **Ordem de Produção** no módulo de Produção antes de vender."
            )
        else:
            col_prod, col_cupom = st.columns([1.05, 1.45], gap="large")

            
            # COLUNA ESQUERDA: SELEÇÃO DE PRODUTOS DA VITRINE
            
            with col_prod:
                st.subheader("1. Selecionar Produto")
                carrinho = st.session_state["carrinho_vendas"]

                mapa_produtos = {}
                for _, r in df_disponiveis.iterrows():
                    pid = int(r["id"])
                    qtd_no_carrinho = sum(i["quantidade"] for i in carrinho if i["produto_id"] == pid)
                    saldo_livre = max(float(r["estoque_atual"]) - qtd_no_carrinho, 0.0)
                    label = (
                        f"{r['nome']} — R$ {float(r['preco_venda']):.2f}/{r['unidade_medida']} "
                        f"(Disp.: {_formatar_qtd(saldo_livre, r['unidade_medida'])})"
                    )
                    mapa_produtos[label] = (r, saldo_livre)

                prod_label = st.selectbox("Produto na Vitrine", list(mapa_produtos.keys()))
                prod_sel, saldo_livre = mapa_produtos[prod_label]
                produto_id = int(prod_sel["id"])
                un = prod_sel["unidade_medida"]
                preco_tabela = float(prod_sel["preco_venda"])
                cfg = _config_input_medida(un)

                if saldo_livre <= 0:
                    st.info("Todo o estoque disponível deste item já foi adicionado ao carrinho.")
                else:
                    qtd_padrao = min(cfg["default"], saldo_livre) if un != "un" else min(1.0, saldo_livre)
                    with st.form(f"form_add_venda_{produto_id}", clear_on_submit=True):
                        qtd_venda = st.number_input(
                            f"Quantidade ({un}) — {cfg['exemplo']}",
                            min_value=min(cfg["min"], saldo_livre),
                            max_value=float(saldo_livre),
                            value=float(qtd_padrao),
                            step=cfg["step"],
                            format=cfg["format"],
                        )
                        preco_venda = st.number_input(
                            f"Preço Unitário (R$ / {un})",
                            min_value=0.01,
                            value=max(preco_tabela, 0.01),
                            step=0.50,
                            format="%.2f",
                        )

                        if st.form_submit_button("Adicionar ao Carrinho", type="secondary", use_container_width=True):
                            novo_carrinho = list(st.session_state["carrinho_vendas"])
                            existente = next((i for i in novo_carrinho if i["produto_id"] == produto_id), None)

                            if existente:
                                existente["quantidade"] = round(existente["quantidade"] + float(qtd_venda), 3)
                                existente["preco_unitario"] = float(preco_venda)
                                existente["subtotal"] = round(existente["quantidade"] * existente["preco_unitario"], 2)
                            else:
                                novo_carrinho.append({
                                    "produto_id": produto_id,
                                    "nome": prod_sel["nome"],
                                    "unidade": un,
                                    "quantidade": round(float(qtd_venda), 3),
                                    "preco_unitario": float(preco_venda),
                                    "subtotal": round(float(qtd_venda) * float(preco_venda), 2),
                                })

                            st.session_state["carrinho_vendas"] = novo_carrinho
                            st.rerun()

            
            # COLUNA DIREITA: CARRINHO E PAGAMENTO
            
            with col_cupom:
                st.subheader("2. Resumo da Venda & Pagamento")
                carrinho = st.session_state["carrinho_vendas"]

                if not carrinho:
                    st.info("Carrinho vazio. Adicione os produtos desejados ao lado.")
                else:
                    df_car = pd.DataFrame(carrinho)
                    df_car["qtd_fmt"] = df_car.apply(lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1)

                    st.dataframe(
                        df_car[["nome", "qtd_fmt", "preco_unitario", "subtotal"]],
                        column_config={
                            "nome": "Produto",
                            "qtd_fmt": "Qtd.",
                            "preco_unitario": st.column_config.NumberColumn("Preço Unit.", format="R$ %.2f"),
                            "subtotal": st.column_config.NumberColumn("Subtotal", format="R$ %.2f"),
                        },
                        use_container_width=True,
                        hide_index=True,
                    )

                    col_rm1, col_rm2 = st.columns([2.5, 1])
                    with col_rm1:
                        op_rm = {
                            f"{item['nome']} ({_formatar_qtd(item['quantidade'], item['unidade'])})": idx
                            for idx, item in enumerate(carrinho)
                        }
                        idx_rm = op_rm[st.selectbox("Remover item", list(op_rm.keys()), label_visibility="collapsed")]
                    with col_rm2:
                        if st.button("🗑️ Remover", use_container_width=True):
                            carrinho.pop(idx_rm)
                            st.session_state["carrinho_vendas"] = carrinho
                            st.rerun()

                    total_venda = round(sum(item["subtotal"] for item in carrinho), 2)
                    st.metric("Total a Pagar", f"R$ {total_venda:.2f}")
                    st.divider()

                    df_clientes = cadastros_repo.listar_clientes(apenas_ativos=True)
                    opcoes_clientes: dict[str, int | None] = {"🧑 Consumidor Final (Balcão)": None}
                    for _, c in df_clientes.iterrows():
                        if c["nome"] != "Consumidor Final (Balcão)":
                            opcoes_clientes[f"#{c['id']} - {c['nome']}"] = int(c["id"])

                    cliente_label = st.selectbox("Cliente", list(opcoes_clientes.keys()))
                    cliente_selecionado_id = opcoes_clientes[cliente_label]

                    forma_pag = st.selectbox(
                        "Forma de Pagamento *",
                        options=["PIX", "Dinheiro", "Cartão de Débito", "Cartão de Crédito", "Fiado / A Prazo"],
                    )

                    if forma_pag == "Fiado / A Prazo":
                        status_pag = "PENDENTE"
                        dt_venc = st.date_input("Data de Vencimento (Contas a Receber)", value=date.today())
                    else:
                        status_pag = "PAGO"
                        dt_venc = date.today()

                    if st.button("Finalizar Venda e Baixar Estoque", type="primary", use_container_width=True):
                        try:
                            venda_id = repo.registrar_venda(
                                cliente_id=cliente_selecionado_id,
                                itens_carrinho=carrinho,
                                forma_pagamento=forma_pag,
                                status_pagamento=status_pag,
                                data_vencimento=dt_venc,
                                usuario_email=_obter_email_usuario(),
                            )
                            st.session_state["carrinho_vendas"] = []
                            st.success(
                                f"Venda #{venda_id} concluída (R$ {total_venda:.2f})! "
                                "Vitrine atualizada e receita lançada no financeiro."
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao finalizar venda: {e}")


# ABA 2: HISTÓRICO DE VENDAS

with tab_historico:
    st.subheader("Vendas Realizadas")
    df_vendas = repo.listar_vendas()

    if df_vendas.empty:
        st.info("Nenhuma venda registrada até o momento.")
    else:
        faturamento_total = float(df_vendas["valor_total"].sum())
        qtd_vendas = len(df_vendas)
        ticket_medio = faturamento_total / qtd_vendas if qtd_vendas else 0.0

        k1, k2, k3 = st.columns(3)
        k1.metric("Faturamento Acumulado", f"R$ {faturamento_total:.2f}")
        k2.metric("Total de Vendas", f"{qtd_vendas}")
        k3.metric("Ticket Médio", f"R$ {ticket_medio:.2f}")

        st.dataframe(
            df_vendas,
            column_config={
                "id": "Venda #",
                "data_venda": st.column_config.DatetimeColumn("Data/Hora", format="DD/MM/YYYY HH:mm"),
                "cliente": "Cliente",
                "forma_pagamento": "Pagamento",
                "valor_total": st.column_config.NumberColumn("Valor Total", format="R$ %.2f"),
                "status_pagamento": "Status Fin.",
                "data_vencimento": st.column_config.DateColumn("Vencimento", format="DD/MM/YYYY"),
                "usuario_email": "Operador",
            },
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        opcoes_vendas = {
            f"Venda #{r['id']} — {r['cliente']} (R$ {float(r['valor_total']):.2f})": int(r["id"])
            for _, r in df_vendas.iterrows()
        }
        venda_escolhida = st.selectbox("Inspecionar itens da venda:", list(opcoes_vendas.keys()))
        df_detalhes = repo.listar_itens_venda(opcoes_vendas[venda_escolhida])

        if not df_detalhes.empty:
            df_detalhes["qtd_fmt"] = df_detalhes.apply(lambda r: _formatar_qtd(r["quantidade"], r["unidade"]), axis=1)
            st.dataframe(
                df_detalhes[["produto", "qtd_fmt", "preco_unitario", "subtotal"]],
                column_config={
                    "produto": "Produto",
                    "qtd_fmt": "Quantidade",
                    "preco_unitario": st.column_config.NumberColumn("Preço Unit.", format="R$ %.2f"),
                    "subtotal": st.column_config.NumberColumn("Subtotal", format="R$ %.2f"),
                },
                use_container_width=True,
                hide_index=True,
            )