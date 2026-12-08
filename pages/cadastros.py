import streamlit as st
from services.auth_service import exigir_autenticacao
from repositories import cadastros_repo as repo
from repositories import usuarios_repo

st.set_page_config(page_title="Cadastros | ERP Padaria", page_icon="📋", layout="wide")
usuario = exigir_autenticacao(["ADMIN"])

LABELS_UNIDADE = {
    "kg": "kg (Quilograma)",
    "g": "g (Grama)",
    "L": "L (Litro)",
    "ml": "ml (Mililitro)",
    "un": "un (Unidade)",
}


def _config_input_medida(unidade: str) -> dict:
    """Define passo, formato numérico e exemplo amigável conforme a unidade selecionada."""
    if unidade == "un":
        return {"step": 1.0, "min": 1.0, "format": "%.0f", "exemplo": "Ex: 10 un"}
    if unidade in ("g", "ml"):
        return {"step": 50.0, "min": 1.0, "format": "%.0f", "exemplo": f"Ex: 250 {unidade}"}
    return {"step": 0.25, "min": 0.01, "format": "%.2f", "exemplo": f"Ex: 1.50 {unidade}"}


def _formatar_qtd(valor, unidade: str) -> str:
    num = float(valor or 0)
    texto_num = f"{num:.3f}".rstrip("0").rstrip(".")
    return f"{texto_num} {unidade}"


st.title("📋 Módulo de Cadastros Base")
st.caption("Gerenciamento de insumos, produtos acabados, fichas técnicas, fornecedores, clientes e permissões de acesso.")

tab_itens, tab_ficha, tab_fornecedores, tab_clientes, tab_usuarios = st.tabs([
    "🌾 Insumos & Produtos",
    "📜 Ficha Técnica (Receitas)",
    "🚚 Fornecedores",
    "👥 Clientes",
    "🔐 Usuários & Permissões",
])


# ABA 1: INSUMOS E PRODUTOS ACABADOS

with tab_itens:
    col_form, col_lista = st.columns([1, 2], gap="large")

    with col_form:
        st.subheader("Novo Cadastro")
        tipo_item = st.radio(
            "O que deseja cadastrar?",
            options=["INSUMO", "PRODUTO_ACABADO"],
            format_func=lambda x: "🌾 Insumo (Matéria-Prima)" if x == "INSUMO" else "🥖 Produto Acabado (Vitrine)",
            horizontal=True,
        )

        unidades_disponiveis = ["kg", "g", "L", "ml", "un"] if tipo_item == "INSUMO" else ["un", "kg", "g"]
        unidade = st.selectbox(
            "Unidade de Medida *",
            options=unidades_disponiveis,
            format_func=lambda u: LABELS_UNIDADE[u],
        )
        cfg = _config_input_medida(unidade)

        if tipo_item == "INSUMO":
            with st.form("form_novo_insumo", clear_on_submit=True):
                nome_item = st.text_input("Nome do Insumo *", placeholder="Ex: Farinha de Trigo Tipo 1, Fermento")
                custo_unit = st.number_input(
                    f"Custo de Compra por {unidade} (R$) *",
                    min_value=0.0,
                    step=0.50,
                    format="%.2f",
                )
                estoque_inicial = st.number_input(
                    f"Quantidade Disponível Agora ({unidade}) — {cfg['exemplo']}",
                    min_value=0.0,
                    step=cfg["step"],
                    format=cfg["format"],
                )
                estoque_min = st.number_input(
                    f"Estoque Mínimo para Reposição ({unidade})",
                    min_value=0.0,
                    step=cfg["step"],
                    format=cfg["format"],
                )

                if st.form_submit_button("Salvar Insumo", type="primary", use_container_width=True):
                    if not nome_item.strip():
                        st.warning("Informe o nome do insumo.")
                    else:
                        try:
                            repo.criar_item(
                                nome=nome_item,
                                tipo="INSUMO",
                                unidade_medida=unidade,
                                estoque_atual=estoque_inicial,
                                estoque_minimo=estoque_min,
                                custo_unitario=custo_unit,
                                preco_venda=0.0,
                            )
                            st.success(f"Insumo '{nome_item}' cadastrado com {_formatar_qtd(estoque_inicial, unidade)} em estoque!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao cadastrar insumo: {e}")

        else:
            with st.form("form_novo_produto", clear_on_submit=True):
                nome_item = st.text_input("Nome do Produto *", placeholder="Ex: Pão Francês, Bolo de Cenoura")
                preco_venda = st.number_input(
                    f"Preço de Venda por {unidade} (R$) *",
                    min_value=0.0,
                    step=0.50,
                    format="%.2f",
                )
                estoque_inicial = st.number_input(
                    f"Quantidade Pronta na Vitrine Agora ({unidade}) — {cfg['exemplo']}",
                    min_value=0.0,
                    step=cfg["step"],
                    format=cfg["format"],
                )
                estoque_min = st.number_input(
                    f"Estoque Mínimo na Vitrine ({unidade})",
                    min_value=0.0,
                    step=cfg["step"],
                    format=cfg["format"],
                )
                st.caption("💡 O custo unitário será calculado automaticamente ao vincular os ingredientes na aba Ficha Técnica.")

                if st.form_submit_button("Salvar Produto Acabado", type="primary", use_container_width=True):
                    if not nome_item.strip():
                        st.warning("Informe o nome do produto.")
                    elif preco_venda <= 0:
                        st.warning("Informe um preço de venda maior que zero.")
                    else:
                        try:
                            repo.criar_item(
                                nome=nome_item,
                                tipo="PRODUTO_ACABADO",
                                unidade_medida=unidade,
                                estoque_atual=estoque_inicial,
                                estoque_minimo=estoque_min,
                                custo_unitario=0.0,
                                preco_venda=preco_venda,
                            )
                            st.success(f"Produto '{nome_item}' cadastrado com {_formatar_qtd(estoque_inicial, unidade)} disponíveis!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao cadastrar produto: {e}")

    with col_lista:
        st.subheader("Itens Cadastrados")
        df_itens = repo.listar_itens()

        if df_itens.empty:
            st.info("Nenhum insumo ou produto cadastrado ainda.")
        else:
            sub_insumos, sub_produtos = st.tabs(["🌾 Insumos (Matéria-Prima)", "🥖 Produtos Acabados (Vitrine)"])

            with sub_insumos:
                df_ins = df_itens[df_itens["tipo"] == "INSUMO"].copy()
                if df_ins.empty:
                    st.info("Nenhum insumo cadastrado.")
                else:
                    df_ins["disponivel"] = df_ins.apply(lambda r: _formatar_qtd(r["estoque_atual"], r["unidade_medida"]), axis=1)
                    df_ins["minimo"] = df_ins.apply(lambda r: _formatar_qtd(r["estoque_minimo"], r["unidade_medida"]), axis=1)
                    st.dataframe(
                        df_ins[["id", "nome", "disponivel", "minimo", "custo_unitario", "ativo"]],
                        column_config={
                            "id": "ID",
                            "nome": "Insumo",
                            "disponivel": "Em Estoque",
                            "minimo": "Estoque Mín.",
                            "custo_unitario": st.column_config.NumberColumn("Custo Unit.", format="R$ %.2f"),
                            "ativo": "Ativo",
                        },
                        use_container_width=True,
                        hide_index=True,
                    )

            with sub_produtos:
                df_prod = df_itens[df_itens["tipo"] == "PRODUTO_ACABADO"].copy()
                if df_prod.empty:
                    st.info("Nenhum produto acabado cadastrado.")
                else:
                    df_prod["disponivel"] = df_prod.apply(lambda r: _formatar_qtd(r["estoque_atual"], r["unidade_medida"]), axis=1)
                    df_prod["minimo"] = df_prod.apply(lambda r: _formatar_qtd(r["estoque_minimo"], r["unidade_medida"]), axis=1)
                    st.dataframe(
                        df_prod[["id", "nome", "disponivel", "minimo", "custo_unitario", "preco_venda", "ativo"]],
                        column_config={
                            "id": "ID",
                            "nome": "Produto",
                            "disponivel": "Disponível",
                            "minimo": "Mín. Vitrine",
                            "custo_unitario": st.column_config.NumberColumn("Custo Receita", format="R$ %.2f"),
                            "preco_venda": st.column_config.NumberColumn("Preço Venda", format="R$ %.2f"),
                            "ativo": "Ativo",
                        },
                        use_container_width=True,
                        hide_index=True,
                    )

            with st.expander("✏️ Editar Item ou Ajustar Estoque"):
                opcoes_itens = {
                    f"#{row['id']} - {row['nome']} ({'Insumo' if row['tipo'] == 'INSUMO' else 'Produto'})": row
                    for _, row in df_itens.iterrows()
                }
                escolha_item = st.selectbox("Selecione o item", list(opcoes_itens.keys()), key="sel_edit_item")
                item_sel = opcoes_itens[escolha_item]

                unidades_edit = ["kg", "g", "L", "ml", "un"] if item_sel["tipo"] == "INSUMO" else ["un", "kg", "g"]
                idx_un = unidades_edit.index(item_sel["unidade_medida"]) if item_sel["unidade_medida"] in unidades_edit else 0
                e_un = st.selectbox(
                    "Unidade de Medida",
                    unidades_edit,
                    index=idx_un,
                    format_func=lambda u: LABELS_UNIDADE[u],
                    key="edit_un_item",
                )
                cfg_edit = _config_input_medida(e_un)

                with st.form("form_edit_item"):
                    e_nome = st.text_input("Nome", value=item_sel["nome"])
                    e_atual = st.number_input(
                        f"Quantidade Disponível em Estoque ({e_un})",
                        min_value=0.0,
                        value=float(item_sel["estoque_atual"]),
                        step=cfg_edit["step"],
                        format=cfg_edit["format"],
                    )
                    e_min = st.number_input(
                        f"Estoque Mínimo ({e_un})",
                        min_value=0.0,
                        value=float(item_sel["estoque_minimo"]),
                        step=cfg_edit["step"],
                        format=cfg_edit["format"],
                    )

                    if item_sel["tipo"] == "INSUMO":
                        e_custo = st.number_input("Custo de Compra (R$)", min_value=0.0, value=float(item_sel["custo_unitario"]), format="%.2f")
                        e_preco = 0.0
                    else:
                        e_custo = float(item_sel["custo_unitario"])
                        st.info(f"Custo atual calculado pela Ficha Técnica: **R$ {e_custo:.2f}**")
                        e_preco = st.number_input("Preço de Venda (R$)", min_value=0.0, value=float(item_sel["preco_venda"]), format="%.2f")

                    e_ativo = st.checkbox("Item Ativo", value=bool(item_sel["ativo"]))

                    if st.form_submit_button("Salvar Alterações", type="primary"):
                        try:
                            repo.atualizar_item(int(item_sel["id"]), e_nome, e_un, e_atual, e_min, e_custo, e_preco, e_ativo)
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
        mapa_produtos = {f"{r['nome']} (unid. venda: {r['unidade_medida']})": r for _, r in df_produtos_ativos.iterrows()}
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
            un_insumo = insumo_atual["unidade_medida"]
            cfg_rec = _config_input_medida(un_insumo)

            with st.form("form_ficha_tecnica", clear_on_submit=True):
                qtd_nec = st.number_input(
                    f"Quantidade necessária ({un_insumo}) — {cfg_rec['exemplo']}",
                    min_value=cfg_rec["min"],
                    step=cfg_rec["step"],
                    format=cfg_rec["format"],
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
                df_receita["qtd_formatada"] = df_receita.apply(
                    lambda r: _formatar_qtd(r["quantidade_necessaria"], r["unidade"]), axis=1
                )
                st.dataframe(
                    df_receita[["insumo", "qtd_formatada", "custo_insumo", "subtotal_custo"]],
                    column_config={
                        "insumo": "Ingrediente",
                        "qtd_formatada": "Quantidade",
                        "custo_insumo": st.column_config.NumberColumn("Custo Base", format="R$ %.2f"),
                        "subtotal_custo": st.column_config.NumberColumn("Custo na Receita", format="R$ %.2f"),
                    },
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
                    opcoes_rem = {
                        f"{r['insumo']} ({_formatar_qtd(r['quantidade_necessaria'], r['unidade'])})": int(r["id"])
                        for _, r in df_receita.iterrows()
                    }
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
                sel_forn = op_forn[st.selectbox("Fornecedor", list(op_forn.keys()), key="sel_edit_forn")]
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

    # CATÁLOGO DE INSUMOS OFERECIDOS PELO FORNECEDOR
    st.divider()
    st.subheader("📦 Catálogo de Insumos Fornecidos & Preços")
    df_forn_ativos = repo.listar_fornecedores(apenas_ativos=True)
    df_ins_ativos = repo.listar_itens(tipo="INSUMO", apenas_ativos=True)

    if df_forn_ativos.empty or df_ins_ativos.empty:
        st.info("Cadastre pelo menos um fornecedor e um insumo ativos para vincular preços de fornecimento.")
    else:
        mapa_forn_cat = {f"#{r['id']} - {r['nome']}": r for _, r in df_forn_ativos.iterrows()}
        forn_cat_label = st.selectbox("Selecione o Fornecedor para gerenciar o catálogo", list(mapa_forn_cat.keys()))
        forn_cat_atual = mapa_forn_cat[forn_cat_label]
        forn_cat_id = int(forn_cat_atual["id"])

        col_cat1, col_cat2 = st.columns([1, 2], gap="large")

        with col_cat1:
            st.markdown("#### Vincular / Atualizar Preço")
            mapa_ins_cat = {f"{r['nome']} ({r['unidade_medida']})": r for _, r in df_ins_ativos.iterrows()}
            ins_cat_label = st.selectbox("Insumo fornecido", list(mapa_ins_cat.keys()), key="sel_ins_cat")
            ins_cat_atual = mapa_ins_cat[ins_cat_label]

            with st.form("form_catalogo_fornecedor", clear_on_submit=True):
                preco_forn = st.number_input(
                    f"Preço cobrado por {ins_cat_atual['unidade_medida']} (R$) *",
                    min_value=0.01,
                    value=max(float(ins_cat_atual["custo_unitario"]), 0.01),
                    step=0.50,
                    format="%.2f",
                )
                if st.form_submit_button("Salvar no Catálogo", type="primary", use_container_width=True):
                    try:
                        repo.salvar_item_fornecedor(forn_cat_id, int(ins_cat_atual["id"]), preco_forn)
                        st.success(f"Preço de '{ins_cat_atual['nome']}' vinculado a {forn_cat_atual['nome']}!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao salvar catálogo: {e}")

        with col_cat2:
            st.markdown(f"#### Itens fornecidos por **{forn_cat_atual['nome']}**")
            df_cat = repo.listar_itens_fornecedor(forn_cat_id)

            if df_cat.empty:
                st.info("Este fornecedor ainda não possui insumos vinculados.")
            else:
                st.dataframe(
                    df_cat[["insumo", "unidade", "preco_unitario", "atualizado_em"]],
                    column_config={
                        "insumo": "Insumo",
                        "unidade": "Unid.",
                        "preco_unitario": st.column_config.NumberColumn("Preço Ofertado", format="R$ %.2f"),
                        "atualizado_em": st.column_config.DatetimeColumn("Atualizado em", format="DD/MM/YYYY HH:mm"),
                    },
                    use_container_width=True,
                    hide_index=True,
                )

                with st.expander("🗑️ Remover Insumo do Catálogo"):
                    op_rem_cat = {
                        f"{r['insumo']} (R$ {float(r['preco_unitario']):.2f}/{r['unidade']})": int(r["id"])
                        for _, r in df_cat.iterrows()
                    }
                    item_rem_cat = st.selectbox("Selecione o item para remover", list(op_rem_cat.keys()))
                    if st.button("Remover do Catálogo", type="secondary"):
                        try:
                            repo.remover_item_fornecedor(op_rem_cat[item_rem_cat])
                            st.success("Item removido do catálogo do fornecedor!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao remover: {e}")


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

            with st.expander("✏️ Editar Cliente"):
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


# ABA 5: USUÁRIOS & PERMISSÕES

with tab_usuarios:
    col_u1, col_u2 = st.columns([1, 2], gap="large")

    with col_u1:
        st.subheader("Liberar Acesso")
        with st.form("form_novo_usuario", clear_on_submit=True):
            u_nome = st.text_input("Nome do Colaborador *", placeholder="Ex: Maria Silva")
            u_email = st.text_input("E-mail Google *", placeholder="colaborador@gmail.com")
            u_perfil = st.selectbox(
                "Perfil de Acesso *",
                options=["CAIXA", "PRODUCAO", "ADMIN"],
                format_func=lambda p: {
                    "ADMIN": "ADMIN (Acesso Total)",
                    "CAIXA": "CAIXA (Vendas / PDV)",
                    "PRODUCAO": "PRODUCAO (Produção / Estoque)",
                }[p],
            )
            st.caption("💡 O colaborador deve acessar o sistema usando exatamente esta conta Google.")

            if st.form_submit_button("Cadastrar / Atualizar Usuário", type="primary", use_container_width=True):
                if not u_nome.strip() or "@" not in u_email:
                    st.warning("Informe um nome válido e um endereço de e-mail Google.")
                else:
                    try:
                        usuarios_repo.salvar_usuario(u_email, u_nome, u_perfil, ativo=True)
                        st.success(f"Acesso liberado para {u_nome.strip()} ({u_perfil})!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao salvar usuário: {e}")

    with col_u2:
        st.subheader("Colaboradores Cadastrados")
        df_usuarios = usuarios_repo.listar_usuarios()

        if df_usuarios.empty:
            st.info("Nenhum colaborador cadastrado.")
        else:
            st.dataframe(
                df_usuarios[["id", "nome", "email", "perfil", "ativo"]],
                column_config={
                    "id": "ID",
                    "nome": "Colaborador",
                    "email": "E-mail Google",
                    "perfil": "Perfil",
                    "ativo": st.column_config.CheckboxColumn("Ativo"),
                },
                use_container_width=True,
                hide_index=True,
            )

            with st.expander("✏️ Alterar Perfil ou Status"):
                op_usuarios = {
                    f"#{r['id']} - {r['nome']} ({r['email']}) [{r['perfil']}]": r
                    for _, r in df_usuarios.iterrows()
                }
                sel_u_label = st.selectbox("Selecione o colaborador", list(op_usuarios.keys()), key="sel_edit_usuario")
                u_sel = op_usuarios[sel_u_label]

                with st.form("form_edit_usuario"):
                    eu_perfil = st.selectbox(
                        "Perfil de Acesso",
                        options=["ADMIN", "CAIXA", "PRODUCAO"],
                        index=["ADMIN", "CAIXA", "PRODUCAO"].index(u_sel["perfil"]),
                        format_func=lambda p: {
                            "ADMIN": "ADMIN (Acesso Total)",
                            "CAIXA": "CAIXA (Vendas / PDV)",
                            "PRODUCAO": "PRODUCAO (Produção / Estoque)",
                        }[p],
                    )
                    eu_ativo = st.checkbox("Acesso Ativo", value=bool(u_sel["ativo"]))

                    if st.form_submit_button("Salvar Alterações", type="primary"):
                        era_admin_ativo = u_sel["perfil"] == "ADMIN" and bool(u_sel["ativo"])
                        vai_deixar_de_ser_admin = eu_perfil != "ADMIN" or not eu_ativo
                        eh_proprio_usuario = u_sel["email"].strip().lower() == usuario["email"].strip().lower()

                        if eh_proprio_usuario and not eu_ativo:
                            st.error("Você não pode desativar o seu próprio acesso enquanto está logado.")
                        elif era_admin_ativo and vai_deixar_de_ser_admin and usuarios_repo.contar_admins_ativos() <= 1:
                            st.error("Não é possível remover ou desativar o único Administrador ativo do sistema.")
                        else:
                            try:
                                usuarios_repo.atualizar_permissao_usuario(int(u_sel["id"]), eu_perfil, eu_ativo)
                                st.success("Permissões atualizadas com sucesso!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Erro ao atualizar permissões: {e}")