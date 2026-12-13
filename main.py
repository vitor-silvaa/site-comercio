import streamlit as st
import pandas as pd
import db

st.set_page_config(
    page_title="Adega Filho Da Mãe",
    page_icon="🍻",
    layout="wide"
)


# Inicializa as tabelas apenas uma vez por processo, não a cada interação.
@st.cache_resource
def inicializar_banco():
    db.criar_tabela()
    return True


inicializar_banco()


# ==================================
# SISTEMA DE NOTIFICAÇÕES
# ==================================

def notificacao_sucesso(mensagem):
    st.session_state["mensagem_sucesso"] = mensagem


if "mensagem_sucesso" in st.session_state:
    st.success(f"✅ {st.session_state.mensagem_sucesso}")
    del st.session_state["mensagem_sucesso"]


# ==================================
# CONTROLE DE ACESSO
# ==================================

if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = False

if "tipo_usuario" not in st.session_state:
    st.session_state.tipo_usuario = "cliente"


# ==================================
# MENU LATERAL
# ==================================

st.sidebar.title("🍻 Adega Filho Da Mãe")
st.sidebar.divider()

if st.session_state.usuario_logado:
    st.sidebar.success("Administrador conectado")

    if st.sidebar.button("🚪 Sair do painel"):
        st.session_state.usuario_logado = False
        st.session_state.tipo_usuario = "cliente"
        st.rerun()

    pagina = st.sidebar.radio(
        "Painel administrativo",
        [
            "Dashboard",
            "Produtos",
            "Cadastrar",
            "Editar",
            "Excluir",
            "Gerenciar Estoque",
            "Comandas",
            "Vendas"
        ]
    )
else:
    pagina = st.sidebar.radio(
        "Navegação",
        ["Início", "Produtos", "Login administrativo"]
    )


# ==================================
# CARREGAMENTO SOB DEMANDA
# ==================================

# Só consulta o catálogo nas páginas que realmente precisam dos produtos.
paginas_com_produtos = {
    "Produtos",
    "Dashboard",
    "Cadastrar",
    "Editar",
    "Excluir",
    "Gerenciar Estoque",
    "Comandas",
}

produtos = db.listar_produtos() if pagina in paginas_com_produtos else []


def filtrar_produtos(lista_produtos):
    busca = st.text_input("🔎 Pesquisar produto")
    categorias = sorted(set(p[3] for p in lista_produtos))

    categoria = st.selectbox(
        "📂 Categoria",
        ["Todas"] + categorias
    )

    filtrados = lista_produtos

    if busca:
        filtrados = [
            p for p in filtrados
            if busca.casefold() in p[1].casefold()
        ]

    if categoria != "Todas":
        filtrados = [p for p in filtrados if p[3] == categoria]

    return filtrados


# ==================================
# ÁREA DO CLIENTE
# ==================================

if not st.session_state.usuario_logado:

    # INÍCIO
    if pagina == "Início":
        st.title("🍻 Adega Filho Da Mãe")
        st.subheader("Bem-vindo à nossa loja!")
        st.write(
            "Encontre seus produtos favoritos "
            "de maneira rápida e prática."
        )
        st.info("Acesse a aba Produtos para visualizar nosso catálogo.")

    # PRODUTOS
    elif pagina == "Produtos":
        st.title("🛍️ Nosso catálogo")

        if produtos:
            filtrados = filtrar_produtos(produtos)
            st.divider()
            st.write(f"**{len(filtrados)} produto(s) encontrado(s)**")

            if filtrados:
                for produto in filtrados:
                    id, nome, preco, categoria, estoque, estoque_minimo = produto

                    with st.container(border=True):
                        col1, col2, col3 = st.columns([4, 2, 2])
                        with col1:
                            st.markdown(f"**{nome}**")
                        with col2:
                            st.write(f"R$ {preco:.2f}")
                        with col3:
                            st.caption(f"📂 {categoria}")
            else:
                st.warning("Nenhum produto encontrado.")
        else:
            st.info("Nenhum produto disponível no momento.")

    # LOGIN ADMINISTRATIVO
    elif pagina == "Login administrativo":
        st.title("🔐 Login administrativo")
        st.write("Entre com suas credenciais para acessar o painel da loja.")

        with st.form("form_login_admin"):
            usuario = st.text_input("Usuário")
            senha = st.text_input("Senha", type="password")
            entrar = st.form_submit_button("Entrar", use_container_width=True)

        if entrar:
            try:
                credenciais = st.secrets["admin"]
                usuario_correto = credenciais["usuario"]
                senha_correta = credenciais["senha"]

                if usuario == usuario_correto and senha == senha_correta:
                    st.session_state.usuario_logado = True
                    st.session_state.tipo_usuario = "admin"
                    notificacao_sucesso("Login realizado com sucesso!")
                    st.rerun()
                else:
                    st.error("Usuário ou senha incorretos.")
            except (KeyError, FileNotFoundError):
                st.error(
                    "Credenciais administrativas não configuradas. "
                    "Verifique o arquivo .streamlit/secrets.toml."
                )


# ==================================
# ÁREA ADMINISTRATIVA
# ==================================

else:

    # DASHBOARD
    if pagina == "Dashboard":
        st.title("⚙️ Painel administrativo")
        st.subheader("Visão geral da loja")

        categorias = set(p[3] for p in produtos)
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total de produtos", len(produtos))
        with col2:
            st.metric("Categorias", len(categorias))
        with col3:
            st.metric(
                "Valor total do catálogo",
                f"R$ {sum(p[2] for p in produtos):.2f}"
            )

        st.divider()
        st.subheader("Últimos produtos cadastrados")

        for produto in produtos[-5:]:
            id, nome, preco, categoria, estoque, estoque_minimo = produto
            st.write(f"**{nome}** | R$ {preco:.2f} | {categoria}")

    # VISUALIZAR PRODUTOS
    elif pagina == "Produtos":
        st.title("📦 Gerenciar catálogo")

        if produtos:
            filtrados = filtrar_produtos(produtos)

            for produto in filtrados:
                id, nome, preco, categoria, estoque, estoque_minimo = produto

                with st.container(border=True):
                    st.write(f"**{nome}**")
                    st.write(f"R$ {preco:.2f}")
                    st.caption(categoria)
        else:
            st.info("Nenhum produto cadastrado.")

    # CADASTRAR
    elif pagina == "Cadastrar":
        st.title("➕ Cadastrar produto")
        categorias = sorted(set(p[3] for p in produtos))

        with st.form("cadastro"):
            nome = st.text_input("Nome do produto")
            preco = st.number_input("Preço de venda", min_value=0.01, step=0.50)
            custo_inicial = st.number_input(
                "Custo de compra unitário (R$)",
                min_value=0.0,
                value=0.0,
                step=0.50,
                help="Informe o custo pago por unidade. Pode deixar zero se ainda não souber."
            )
            estoque_inicial = st.number_input(
                "Quantidade inicial em estoque", min_value=0, step=1
            )
            estoque_minimo_inicial = st.number_input(
                "Estoque mínimo", min_value=0, value=5, step=1
            )
            categoria_escolhida = st.selectbox(
                "Categoria",
                ["Selecionar categoria"] + categorias + ["Nova categoria"]
            )
            categoria_nova = ""
            if categoria_escolhida == "Nova categoria":
                categoria_nova = st.text_input("Digite a nova categoria")

            cadastrar = st.form_submit_button("Cadastrar produto")

            if cadastrar:
                if not nome.strip():
                    st.error("Preencha o nome do produto!")
                elif categoria_escolhida == "Selecionar categoria":
                    st.error("Selecione ou cadastre uma categoria!")
                elif categoria_escolhida == "Nova categoria" and not categoria_nova.strip():
                    st.error("Digite o nome da nova categoria!")
                else:
                    categoria = (
                        categoria_nova.strip()
                        if categoria_escolhida == "Nova categoria"
                        else categoria_escolhida
                    )
                    duplicado = any(
                        p[1].strip().casefold() == nome.strip().casefold()
                        for p in produtos
                    )

                    if duplicado:
                        st.error("Este produto já está cadastrado!")
                    else:
                        db.cadastrar_produto(
                            nome.strip(),
                            preco,
                            categoria,
                            estoque=int(estoque_inicial),
                            estoque_minimo=int(estoque_minimo_inicial),
                            custo_medio=float(custo_inicial)
                        )
                        notificacao_sucesso("Produto cadastrado com sucesso!")
                        st.rerun()

    # EDITAR
    elif pagina == "Editar":
        st.title("✏️ Editar produtos")

        if produtos:
            filtrados = filtrar_produtos(produtos)

            if filtrados:
                selecionado = st.selectbox(
                    "Selecione o produto",
                    filtrados,
                    format_func=lambda p: f"{p[1]} | R$ {p[2]:.2f}"
                )

                id, nome, preco, categoria, estoque, estoque_minimo = selecionado

                with st.form("editar"):
                    novo_nome = st.text_input("Nome", value=nome)
                    novo_preco = st.number_input(
                        "Preço", min_value=0.01, value=float(preco)
                    )
                    nova_categoria = st.text_input("Categoria", value=categoria)
                    salvar = st.form_submit_button("Salvar alterações")

                    if salvar:
                        if not novo_nome.strip() or not nova_categoria.strip():
                            st.error("Preencha todos os campos!")
                        else:
                            duplicado = any(
                                p[1].strip().casefold() == novo_nome.strip().casefold()
                                and p[0] != id
                                for p in produtos
                            )

                            if duplicado:
                                st.error("Já existe outro produto com esse nome!")
                            else:
                                db.editar_produto(
                                    id,
                                    novo_nome.strip(),
                                    novo_preco,
                                    nova_categoria.strip()
                                )
                                notificacao_sucesso("Produto atualizado com sucesso!")
                                st.rerun()

    # EXCLUIR
    elif pagina == "Excluir":
        st.title("🗑️ Excluir produtos")

        if produtos:
            filtrados = filtrar_produtos(produtos)

            if filtrados:
                selecionado = st.selectbox(
                    "Selecione o produto",
                    filtrados,
                    format_func=lambda p: f"{p[1]} | R$ {p[2]:.2f}"
                )

                id, nome, preco, categoria, estoque, estoque_minimo = selecionado
                st.warning(f"Você está prestes a excluir: **{nome}**")
                confirmar = st.checkbox("Confirmo a exclusão deste produto.")

                if st.button("🗑️ Excluir produto", disabled=not confirmar):
                    try:
                        db.excluir_produto(id)
                        notificacao_sucesso("Produto excluído com sucesso!")
                        st.rerun()
                    except Exception as erro:
                        st.error(
                            "Não foi possível excluir. Verifique se o produto "
                            f"já possui movimentações ou vendas. Detalhe: {erro}"
                        )
        else:
            st.info("Nenhum produto cadastrado.")

    # ==================================
    # GERENCIAR ESTOQUE
    # ==================================
    elif pagina == "Gerenciar Estoque":
        st.title("📦 Gerenciamento de Estoque")
        # A consulta simples já foi feita no carregamento sob demanda.
        produtos_detalhados = db.listar_produtos_detalhado()

        if produtos:
            total_itens = sum(p[4] for p in produtos)
            valor_total_estoque = sum(
                float(p[6]) * int(p[4]) for p in produtos_detalhados
            )
            estoque_baixo = sum(1 for p in produtos if 0 < p[4] <= p[5])
            esgotados = sum(1 for p in produtos if p[4] == 0)

            valor_formatado = (
                f"R$ {valor_total_estoque:,.2f}"
                .replace(",", "X").replace(".", ",").replace("X", ".")
            )

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("📦 Itens em estoque", total_itens)
            col2.metric("💰 Custo total do estoque", valor_formatado)
            col3.metric("⚠️ Estoque baixo", estoque_baixo)
            col4.metric("❌ Esgotados", esgotados)

            st.caption(
                "O valor total do estoque considera o custo médio de compra, "
                "não o preço de venda."
            )

            st.divider()
            st.subheader("🎯 Atualizar estoque mínimo")

            opcoes_minimo = {
                f"{p[1]} | Atual: {p[5]}": p for p in produtos
            }
            escolhido_minimo = st.selectbox(
                "Produto para alterar o estoque mínimo",
                list(opcoes_minimo.keys()),
                key="produto_estoque_minimo"
            )
            produto_minimo = opcoes_minimo[escolhido_minimo]

            with st.form("form_estoque_minimo"):
                novo_minimo = st.number_input(
                    "Nova quantidade mínima",
                    min_value=0,
                    value=int(produto_minimo[5]),
                    step=1
                )
                salvar_minimo = st.form_submit_button("Salvar estoque mínimo")

            if salvar_minimo:
                db.atualizar_estoque_minimo(
                    produto_minimo[0], int(novo_minimo)
                )
                notificacao_sucesso(
                    f"Estoque mínimo de {produto_minimo[1]} atualizado."
                )
                st.rerun()

            st.divider()
            st.subheader("🔄 Registrar movimentações")

            tipo_lote = st.radio(
                "Tipo de movimentação",
                ["Entrada", "Saída"],
                horizontal=True,
                key="tipo_movimentacao_lote"
            )

            produtos_selecionados = st.multiselect(
                "Selecione um ou mais produtos",
                produtos,
                format_func=lambda p: f"{p[1]} | Estoque atual: {p[4]}",
                key="produtos_movimentacao_lote"
            )

            if produtos_selecionados:
                with st.form("form_movimentacao_lote"):
                    itens_lote = []
                    custos_lote = {}

                    for produto in produtos_selecionados:
                        pid, nome, preco, categoria, estoque, minimo = produto
                        col_qtd, col_custo = st.columns(2)

                        with col_qtd:
                            quantidade = st.number_input(
                                f"Quantidade: {nome}",
                                min_value=1,
                                value=1,
                                step=1,
                                key=f"qtd_lote_{pid}"
                            )

                        custo = None
                        if tipo_lote == "Entrada":
                            with col_custo:
                                custo = st.number_input(
                                    f"Custo unitário de {nome} (R$)",
                                    min_value=0.0,
                                    value=0.0,
                                    step=0.50,
                                    key=f"custo_lote_{pid}"
                                )

                        itens_lote.append((pid, int(quantidade)))
                        if custo is not None:
                            custos_lote[pid] = float(custo)

                    registrar_lote = st.form_submit_button(
                        f"Registrar {tipo_lote.lower()} dos produtos",
                        use_container_width=True
                    )

                if registrar_lote:
                    try:
                        if tipo_lote == "Entrada" and any(
                            custo <= 0 for custo in custos_lote.values()
                        ):
                            st.error("Informe um custo unitário maior que zero para cada entrada.")
                        else:
                            db.registrar_movimentacoes_lote(
                                tipo_lote, itens_lote, custos_lote
                            )
                            notificacao_sucesso(
                                f"{tipo_lote} registrada para "
                                f"{len(itens_lote)} produto(s)!"
                            )
                            st.rerun()
                    except ValueError as erro:
                        st.error(str(erro))

            st.divider()
            st.subheader("📋 Estoque atual")

            for p in produtos:
                id_produto, nome, preco, categoria, estoque, estoque_minimo = p

                if estoque == 0:
                    status = "🔴 Esgotado"
                elif estoque <= estoque_minimo:
                    status = "🟡 Estoque baixo"
                else:
                    status = "🟢 Disponível"

                with st.container(border=True):
                    col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
                    col1.write(f"**{nome}**")
                    col2.write(f"📦 {estoque} unidades")
                    col3.write(f"Mínimo: {estoque_minimo}")
                    col4.write(status)

            st.divider()
            st.subheader("📜 Histórico de movimentações")
            movimentacoes = db.listar_movimentacoes()

            if movimentacoes:
                st.dataframe(
                    [
                        {
                            "Produto": m[1],
                            "Tipo": m[2],
                            "Quantidade": m[3],
                            "Data e horário": m[4],
                            "Custo unitário": f"R$ {m[5]:.2f}",
                            "Valor da movimentação": f"R$ {m[6]:.2f}"
                        }
                        for m in movimentacoes
                    ],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("Nenhuma movimentação registrada.")
        else:
            st.warning("Cadastre produtos antes de movimentar o estoque.")

    # ==================================
    # COMANDAS
    # ==================================
    elif pagina == "Comandas":
        st.title("🧾 Comandas")
        st.write("Crie comandas independentes para clientes, mesas ou pedidos.")

        with st.form("form_criar_comanda"):
            nome_comanda = st.text_input(
                "Nome da comanda (ex.: Mesa 1, João, Pedido balcão)"
            )
            criar = st.form_submit_button("➕ Abrir comanda")

        if criar:
            try:
                db.criar_comanda(nome_comanda)
                notificacao_sucesso(f"Comanda '{nome_comanda.strip()}' aberta!")
                st.rerun()
            except ValueError as erro:
                st.error(str(erro))

        comandas_abertas = db.listar_comandas("Aberta")
        st.divider()
        st.subheader("📂 Comandas em aberto")

        if comandas_abertas:
            mapa_comandas = {
                f"#{c[0]} | {c[1]} | Aberta desde {c[3]}": c
                for c in comandas_abertas
            }
            chave_comanda = st.selectbox(
                "Selecione uma comanda",
                list(mapa_comandas.keys()),
                key="comanda_selecionada"
            )
            comanda = mapa_comandas[chave_comanda]
            comanda_id = comanda[0]

            st.subheader(f"Comanda: {comanda[1]}")

            if produtos:
                with st.form("form_adicionar_item_comanda"):
                    produto_escolhido = st.selectbox(
                        "Produto",
                        produtos,
                        format_func=lambda p: (
                            f"{p[1]} | R$ {p[2]:.2f} | Estoque: {p[4]}"
                        )
                    )
                    quantidade_item = st.number_input(
                        "Quantidade", min_value=1, value=1, step=1
                    )
                    adicionar = st.form_submit_button("Adicionar à comanda")

                if adicionar:
                    try:
                        db.adicionar_item_comanda(
                            comanda_id, produto_escolhido[0], int(quantidade_item)
                        )
                        notificacao_sucesso("Produto adicionado à comanda!")
                        st.rerun()
                    except ValueError as erro:
                        st.error(str(erro))

            itens = db.listar_itens_comanda(comanda_id)

            st.divider()
            st.subheader("🛒 Itens da comanda")

            if itens:
                dados_itens = [
                    {
                        "Produto": item[2],
                        "Quantidade": item[3],
                        "Valor unitário": f"R$ {item[4]:.2f}",
                        "Subtotal": f"R$ {item[6]:.2f}"
                    }
                    for item in itens
                ]
                st.dataframe(
                    dados_itens,
                    use_container_width=True,
                    hide_index=True
                )
                total_comanda = sum(float(item[6]) for item in itens)
                st.metric("Total da comanda", f"R$ {total_comanda:.2f}")

                mapa_itens = {
                    f"{item[2]} | Quantidade: {item[3]}": item
                    for item in itens
                }
                item_remover_label = st.selectbox(
                    "Item para remover",
                    ["Não remover"] + list(mapa_itens.keys()),
                    key="item_remover_comanda"
                )

                if st.button(
                    "🗑️ Remover item selecionado",
                    disabled=item_remover_label == "Não remover"
                ):
                    item_remover = mapa_itens[item_remover_label]
                    db.remover_item_comanda(item_remover[0])
                    notificacao_sucesso("Item removido da comanda.")
                    st.rerun()
            else:
                st.info("Esta comanda ainda não possui produtos.")
                st.metric("Total da comanda", "R$ 0,00")

            st.divider()
            st.subheader("💳 Fechar comanda")

            forma_pagamento = st.selectbox(
                "Forma de pagamento",
                ["Dinheiro", "Pix", "Cartão de crédito", "Cartão de débito"],
                key="forma_pagamento_comanda"
            )

            if st.button("Finalizar venda e fechar comanda", type="primary"):
                try:
                    venda_id, total = db.fechar_comanda(
                        comanda_id, forma_pagamento
                    )
                    notificacao_sucesso(
                        f"Comanda fechada! Venda #{venda_id} registrada "
                        f"no valor de R$ {total:.2f}."
                    )
                    st.rerun()
                except ValueError as erro:
                    st.error(str(erro))
        else:
            st.info("Não há comandas abertas no momento.")

        with st.expander("📚 Consultar comandas anteriores"):
            todas_comandas = db.listar_comandas()
            if todas_comandas:
                st.dataframe(
                    [
                        {
                            "Comanda": c[1],
                            "Status": c[2],
                            "Abertura": c[3],
                            "Fechamento": c[4] or "-"
                        }
                        for c in todas_comandas
                    ],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("Nenhuma comanda registrada.")

    # ==================================
    # VENDAS
    # ==================================
    elif pagina == "Vendas":
        st.title("💰 Histórico de vendas")
        vendas = db.listar_vendas()

        if vendas:
            st.dataframe(
                [
                    {
                        "Venda": venda[0],
                        "Comanda / Cliente": venda[1],
                        "Total": f"R$ {venda[2]:.2f}",
                        "Forma de pagamento": venda[3],
                        "Data e horário": venda[4]
                    }
                    for venda in vendas
                ],
                use_container_width=True,
                hide_index=True
            )

            opcoes_vendas = {
                f"Venda #{v[0]} | {v[1]} | R$ {v[2]:.2f}": v
                for v in vendas
            }
            venda_label = st.selectbox(
                "Selecione uma venda para ver os detalhes",
                list(opcoes_vendas.keys())
            )
            venda = opcoes_vendas[venda_label]
            st.subheader(f"Detalhes da venda #{venda[0]}")

            itens_venda = db.listar_itens_venda(venda[0])
            if itens_venda:
                st.dataframe(
                    [
                        {
                            "Produto": item[0],
                            "Quantidade": item[1],
                            "Custo unitário": f"R$ {item[2]:.2f}",
                            "Preço unitário": f"R$ {item[3]:.2f}",
                            "Subtotal": f"R$ {item[4]:.2f}"
                        }
                        for item in itens_venda
                    ],
                    use_container_width=True,
                    hide_index=True
                )

                custo_total = sum(item[1] * item[2] for item in itens_venda)
                receita = float(venda[2])
                st.metric("Receita da venda", f"R$ {receita:.2f}")
                st.metric("Custo dos produtos vendidos", f"R$ {custo_total:.2f}")
                st.metric("Resultado bruto", f"R$ {receita - custo_total:.2f}")
        else:
            st.info("Nenhuma venda finalizada foi registrada.")
