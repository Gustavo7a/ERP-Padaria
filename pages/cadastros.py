import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import cadastros_repo as repo

st.set_page_config(page_title="Cadastros", page_icon= "📋", layout="wide")
exigir_autenticacao()

st.title("📋 Cadastros")
st.caption("Gerenciamento de insumos, produtos acabads, fichas tecnicas, fornecedores e clientes.")

tab_itens, tab_ficha, tab_fornecedores, tab_clientes = st.tabs([
    "Insumos & Produtos",
    "Fichas Técnicas",
    "Fornecedores", 
    "Clientes"
])

# ABA 1 - INSUMOS & PRODUTOS

with tab_itens:
    col_form, col_lista = st.columns([1, 2], gap="large")

    with col_form:
        st.subheader("Novo Item")
        tipo_item = st.radio(
            "Categoria do Item", 
            options=["INSUMO", "PRODUTO_ACABADO"],
            format_func=lambda x: "Insumo" if x == "INSUMO" else "Produto Acabado", 
            horizontal=True
        )

        with st.form("form_novo_item", clear_on_submit=True):
            nome_item = st.text_input("Nome *", placeholder="Ex: Farinha de Trigo Tipo 1 ou Pão Francês")
            unidade = st.selectbox("Unidade de Medida *", ["kg", "g", "L", "ml", "un"])
            estoque_min = st.number_input("Estoque Mínimo de Alerta", min_value=0.0, step=0.1, format="%.3f")

            if tipo_item == "INSUMO":
                custo_unit = st.number_input("Custo Unitário Estimado (R$)", min_value=0.0, step=0.50, format="%.2f")
                preco_venda = 0.0
            else:
                st.info("O custo de produção será calculado automaticamente pela Ficha Técnica.")
                custo_unit = 0.0
                preco_venda = st.number_input("Preço de Venda (R$) *", min_value=0.0, step=0.50, format="%.2f")

            submitted_item = st.form_submit_button("Salvar Item", type="primary", use_container_width=True)
            if submitted_item: 
                if not nome_item.strip():
                    st.warning("Informe o nome do item.")
                elif tipo_item == "PRODUTO ACABADO" and preco_venda <= 0:
                    st.warning("Infome um preço de venda maior que zero para o produto acabado.")
                else: 
                    try:
                        repo.criar_item(nome_item, tipo_item, unidade, estoque_min, custo_unit, preco_venda)
                        st.success(f"Item '{nome_item}' cadastrado com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao cadastrar item: {e}")

    with col_lista:
        st.subheader("Itens Cadastrados")
        df_itens = repo.listar_itens()

        if df_itens.empty:
            st.info("Nenhum insumo ou produto cadastrado ainda.")
        else: 
            sub_insumos, sub_produtos = st.tabs(["Insumos", "Produtos Acabados"])

            with sub_insumos:
                df_ins = df_itens[df_itens["tipo"] == "INSUMO"]
                st.dataframe(
                    df_ins[["id", "nome", "unidade_medida", "estoque_atual", "estoque_minimo", "custo_unitario", "ativo"]],
                    use_container_width=True,
                    hide_index=True,
                )

            with sub_produtos:
                df_prod = df_itens[df_itens["tipo"] == "PRODUTO_ACABADO"]
                st.dataframe(
                    df_prod[["id", "nome", "unidade_medida", "estoque_atual", "estoque_minimo", "custo_unitario", "preco_venda", "ativo"]],
                    use_container_width=True,
                    hide_index=True,
                )

            with st.expander("Editar ou Inativar Item"):
                opcoes_itens = {f"#{row['id']} - {row['nome']} ({row['tipo']})": row for _, row in df_itens.iterrows()}
                escolha_item = st.selectbox("Selecione o item", list(opcoes_itens.keys()), key="sel_edit_item")
                item_sel = opcoes_itens[escolha_item]

                with st.form("form_edit_item"):
                    e_nome = st.text_input("Nome", value=item_sel["nome"])
                    unidades = ["kg", "g", "L", "ml", "un"]
                    idx_un = unidades.index(item_sel["unidade_medida"]) if item_sel["unidade_medida"] in unidades else 0
                    e_un = st.selectbox("Unidade", unidades, index=idx_un)
                    e_min = st.number_input("Estoque Mínimo", min_value=0.0, value=float(item_sel["estoque_minimo"]), format="%.3f")
                    e_custo = st.number_input("Custo Unitário (R$)", min_value=0.0, value=float(item_sel["custo_unitario"]), format="%.2f")
                    e_preco = st.number_input("Preço de Venda (R$)", min_value=0.0, value=float(item_sel["preco_venda"]), format="%.2f")
                    e_ativo = st.checkbox("Item Ativo", value=bool(item_sel["ativo"]))

                    if st.form_submit_button("Atualizar Item"):
                        try:
                            repo.atualizar_item(int(item_sel["id"]), e_nome, e_un, e_min, e_custo, e_preco, e_ativo)
                            st.success("Item atualizado com sucesso!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao atualizar item: {e}")



# ABA 2: FICHA TÉCNICA 

with tab_ficha:
    st.subheader("Composição de Receitas (Insumos por 1 Unidade Produzida)")
    df_produtos_ativos = repo.listar_itens(tipo="PRODUTO_ACABADO", apenas_ativos=True)
    df_insumos_ativos = repo.listar_itens(tipo="INSUMO", apenas_ativos=True)

    if df_produtos_ativos.empty or df_insumos_ativos.empty:
        st.warning("Cadastre pelo menos um Produto Acabado e um Insumo na aba anterior para montar a Ficha Técnica.")
    else:
        mapa_produtos = {f"{r['nome']} (un: {r['unidade_medida']})": r for _, r in df_produtos_ativos.iterrows()}
        prod_escolhido_label = st.selectbox("Selecione o Produto Acabado", list(mapa_produtos.keys()))
        produto_atual = mapa_produtos[prod_escolhido_label]
        produto_id = int(produto_atual["id"])

        col_rec_form, col_rec_tab = st.columns([1, 2], gap="large")

        with col_rec_form:
            st.markdown("#### Adicionar / Alterar Ingrediente")
            mapa_insumos = {
                f"{r['nome']} (R$ {float(r['custo_unitario']):.2f}/{r['unidade_medida']})": r
                for _, r in df_insumos_ativos.iterrows()
            }
            ins_escolhido_label = st.selectbox("Insumo", list(mapa_insumos.keys()))
            insumo_atual = mapa_insumos[ins_escolhido_label]

            with st.form("form_ficha_tecnica", clear_on_submit=True):
                qtd_nec = st.number_input(
                    f"Quantidade necessária ({insumo_atual['unidade_medida']}) para 1 {produto_atual['unidade_medida']}",
                    min_value=0.001,
                    step=0.050,
                    format="%.3f",
                )
                if st.form_submit_button("Salvar na Receita", type="primary", use_container_width=True):
                    try:
                        repo.salvar_ingrediente_ficha(produto_id, int(insumo_atual["id"]), qtd_nec)
                        st.success("Ingrediente salvo e custo do produto recalculado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao salvar ficha técnica: {e}")

        with col_rec_tab:
            st.markdown(f"#### Receita Atual: **{produto_atual['nome']}**")
            df_receita = repo.listar_ficha_tecnica(produto_id)

            if df_receita.empty:
                st.info("Este produto ainda não possui ingredientes vinculados.")
            else:
                st.dataframe(
                    df_receita[["insumo", "unidade", "quantidade_necessaria", "custo_insumo", "subtotal_custo"]],
                    use_container_width=True,
                    hide_index=True,
                )

                custo_total_receita = float(df_receita["subtotal_custo"].sum())
                preco_venda_atual = float(produto_atual["preco_venda"])
                margem = preco_venda_atual - custo_total_receita

                m1, m2, m3 = st.columns(3)
                m1.metric("Custo de Produção (1 un)", f"R$ {custo_total_receita:.2f}")
                m2.metric("Preço de Venda", f"R$ {preco_venda_atual:.2f}")
                m3.metric("Margem Bruta Unitária", f"R$ {margem:.2f}")

                with st.expander("🗑️ Remover Ingrediente da Receita"):
                    opcoes_rem = {f"{r['insumo']} ({r['quantidade_necessaria']} {r['unidade']})": int(r["id"]) for _, r in df_receita.iterrows()}
                    ing_rem = st.selectbox("Selecione o ingrediente para remover", list(opcoes_rem.keys()))
                    if st.button("Remover Ingrediente", type="secondary"):
                        try:
                            repo.remover_ingrediente_ficha(opcoes_rem[ing_rem], produto_id)
                            st.success("Ingrediente removido!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao remover: {e}")



# ABA 3: FORNECEDORES

with tab_fornecedores:
    col_f1, col_f2 = st.columns([1, 2], gap="large")

    with col_f1:
        st.subheader("Novo Fornecedor")
        with st.form("form_fornecedor", clear_on_submit=True):
            f_nome = st.text_input("Razão Social / Nome *")
            f_doc = st.text_input("CNPJ / CPF")
            f_tel = st.text_input("Telefone")
            f_email = st.text_input("E-mail")
            if st.form_submit_button("Cadastrar Fornecedor", type="primary", use_container_width=True):
                if not f_nome.strip():
                    st.warning("Informe o nome do fornecedor.")
                else:
                    try:
                        repo.criar_fornecedor(f_nome, f_doc, f_tel, f_email)
                        st.success("Fornecedor cadastrado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao cadastrar fornecedor: {e}")

    with col_f2:
        st.subheader("Fornecedores Cadastrados")
        df_forn = repo.listar_fornecedores()
        if df_forn.empty:
            st.info("Nenhum fornecedor cadastrado.")
        else:
            st.dataframe(df_forn.drop(columns=["criado_em"]), use_container_width=True, hide_index=True)

            with st.expander("✏️ Editar Fornecedor"):
                op_forn = {f"#{r['id']} - {r['nome']}": r for _, r in df_forn.iterrows()}
                sel_forn = op_forn[st.selectbox("Fornecedor", list(op_forn.keys()))]
                with st.form("form_edit_forn"):
                    ef_nome = st.text_input("Nome", value=sel_forn["nome"])
                    ef_doc = st.text_input("CNPJ / CPF", value=sel_forn["cnpj_cpf"] or "")
                    ef_tel = st.text_input("Telefone", value=sel_forn["telefone"] or "")
                    ef_email = st.text_input("E-mail", value=sel_forn["email"] or "")
                    ef_ativo = st.checkbox("Ativo", value=bool(sel_forn["ativo"]))
                    if st.form_submit_button("Salvar Alterações"):
                        try:
                            repo.atualizar_fornecedor(int(sel_forn["id"]), ef_nome, ef_doc, ef_tel, ef_email, ef_ativo)
                            st.success("Fornecedor atualizado!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao atualizar: {e}")



# ABA 4: CLIENTES

with tab_clientes:
    col_c1, col_c2 = st.columns([1, 2], gap="large")

    with col_c1:
        st.subheader("Novo Cliente")
        with st.form("form_cliente", clear_on_submit=True):
            c_nome = st.text_input("Nome Completo / Empresa *")
            c_doc = st.text_input("CPF / CNPJ")
            c_tel = st.text_input("Telefone / WhatsApp")
            c_email = st.text_input("E-mail")
            if st.form_submit_button("Cadastrar Cliente", type="primary", use_container_width=True):
                if not c_nome.strip():
                    st.warning("Informe o nome do cliente.")
                else:
                    try:
                        repo.criar_cliente(c_nome, c_doc, c_tel, c_email)
                        st.success("Cliente cadastrado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao cadastrar cliente: {e}")

    with col_c2:
        st.subheader("Clientes Cadastrados")
        df_cli = repo.listar_clientes()
        if df_cli.empty:
            st.info("Nenhum cliente cadastrado.")
        else:
            st.dataframe(df_cli.drop(columns=["criado_em"]), use_container_width=True, hide_index=True)

            with st.expander("Editar Cliente"):
                op_cli = {f"#{r['id']} - {r['nome']}": r for _, r in df_cli.iterrows()}
                sel_cli = op_cli[st.selectbox("Cliente", list(op_cli.keys()))]
                with st.form("form_edit_cli"):
                    ec_nome = st.text_input("Nome", value=sel_cli["nome"])
                    ec_doc = st.text_input("CPF / CNPJ", value=sel_cli["cpf_cnpj"] or "")
                    ec_tel = st.text_input("Telefone", value=sel_cli["telefone"] or "")
                    ec_email = st.text_input("E-mail", value=sel_cli["email"] or "")
                    ec_ativo = st.checkbox("Ativo", value=bool(sel_cli["ativo"]))
                    if st.form_submit_button("Salvar Alterações"):
                        try:
                            repo.atualizar_cliente(int(sel_cli["id"]), ec_nome, ec_doc, ec_tel, ec_email, ec_ativo)
                            st.success("Cliente atualizado!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao atualizar: {e}") 