import sqlite3
from datetime import datetime

DB_NAME = "produtos.db"


def conectar():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def agora():
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


def criar_tabela():
    """Cria as tabelas e migra o banco existente sem apagar os dados."""
    conn = conectar()
    try:
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS produtos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price REAL NOT NULL DEFAULT 0,
                category TEXT NOT NULL,
                estoque INTEGER NOT NULL DEFAULT 0,
                estoque_minimo INTEGER NOT NULL DEFAULT 5,
                custo_medio REAL NOT NULL DEFAULT 0
            )
        """)

        # Migração segura para bancos criados por versões anteriores.
        colunas = {r["name"] for r in cur.execute("PRAGMA table_info(produtos)")}
        if "estoque" not in colunas:
            cur.execute("ALTER TABLE produtos ADD COLUMN estoque INTEGER NOT NULL DEFAULT 0")
        if "estoque_minimo" not in colunas:
            cur.execute("ALTER TABLE produtos ADD COLUMN estoque_minimo INTEGER NOT NULL DEFAULT 5")
        if "custo_medio" not in colunas:
            cur.execute("ALTER TABLE produtos ADD COLUMN custo_medio REAL NOT NULL DEFAULT 0")

        cur.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                produto_id INTEGER NOT NULL,
                tipo TEXT NOT NULL,
                quantidade INTEGER NOT NULL,
                data_hora TEXT NOT NULL,
                custo_unitario REAL NOT NULL DEFAULT 0,
                valor_total REAL NOT NULL DEFAULT 0,
                FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
            )
        """)
        mov_cols = {r["name"] for r in cur.execute("PRAGMA table_info(movimentacoes)")}
        if "custo_unitario" not in mov_cols:
            cur.execute("ALTER TABLE movimentacoes ADD COLUMN custo_unitario REAL NOT NULL DEFAULT 0")
        if "valor_total" not in mov_cols:
            cur.execute("ALTER TABLE movimentacoes ADD COLUMN valor_total REAL NOT NULL DEFAULT 0")

        cur.execute("""
            CREATE TABLE IF NOT EXISTS comandas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Aberta',
                data_abertura TEXT NOT NULL,
                data_fechamento TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS itens_comanda (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                comanda_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                FOREIGN KEY (comanda_id) REFERENCES comandas(id) ON DELETE CASCADE,
                FOREIGN KEY (produto_id) REFERENCES produtos(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS vendas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                comanda_id INTEGER,
                nome_comanda TEXT NOT NULL,
                total REAL NOT NULL,
                forma_pagamento TEXT NOT NULL,
                data_hora TEXT NOT NULL,
                FOREIGN KEY (comanda_id) REFERENCES comandas(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS itens_venda (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venda_id INTEGER NOT NULL,
                produto_id INTEGER,
                nome_produto TEXT NOT NULL,
                quantidade INTEGER NOT NULL,
                custo_unitario REAL NOT NULL,
                preco_unitario REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (venda_id) REFERENCES vendas(id) ON DELETE CASCADE
            )
        """)
        conn.commit()
    finally:
        conn.close()


# Produtos -----------------------------------------------------------------

def cadastrar_produto(nome, preco, categoria, estoque=0, estoque_minimo=5, custo_medio=0):
    with conectar() as conn:
        conn.execute("""
            INSERT INTO produtos (name, price, category, estoque, estoque_minimo, custo_medio)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (nome, float(preco), categoria, int(estoque), int(estoque_minimo), float(custo_medio)))


def listar_produtos():
    """Mantém o formato antigo de 6 campos para compatibilidade com main.py."""
    with conectar() as conn:
        rows = conn.execute("""
            SELECT id, name, price, category, estoque, estoque_minimo
            FROM produtos ORDER BY id
        """).fetchall()
        return [tuple(r) for r in rows]


def listar_produtos_detalhado():
    with conectar() as conn:
        rows = conn.execute("""
            SELECT id, name, price, category, estoque, estoque_minimo, custo_medio
            FROM produtos ORDER BY name
        """).fetchall()
        return [tuple(r) for r in rows]


def editar_produto(id, nome, preco, categoria):
    with conectar() as conn:
        conn.execute("""
            UPDATE produtos SET name = ?, price = ?, category = ? WHERE id = ?
        """, (nome, float(preco), categoria, int(id)))


def atualizar_precos_produto(produto_id, custo_medio=None, preco_venda=None):
    campos, valores = [], []
    if custo_medio is not None:
        campos.append("custo_medio = ?")
        valores.append(float(custo_medio))
    if preco_venda is not None:
        campos.append("price = ?")
        valores.append(float(preco_venda))
    if not campos:
        return
    valores.append(int(produto_id))
    with conectar() as conn:
        conn.execute(f"UPDATE produtos SET {', '.join(campos)} WHERE id = ?", valores)


def atualizar_estoque_minimo(produto_id, quantidade):
    if int(quantidade) < 0:
        raise ValueError("O estoque mínimo não pode ser negativo.")
    with conectar() as conn:
        conn.execute("UPDATE produtos SET estoque_minimo = ? WHERE id = ?",
                     (int(quantidade), int(produto_id)))


def excluir_produto(id):
    with conectar() as conn:
        conn.execute("DELETE FROM produtos WHERE id = ?", (int(id),))


# Movimentações ------------------------------------------------------------

def _movimentar_no_cursor(cur, produto_id, tipo, quantidade, custo_unitario=None):
    if tipo not in ("Entrada", "Saída"):
        raise ValueError("Tipo de movimentação inválido.")
    quantidade = int(quantidade)
    if quantidade <= 0:
        raise ValueError("A quantidade deve ser maior que zero.")

    produto = cur.execute("""
        SELECT estoque, custo_medio FROM produtos WHERE id = ?
    """, (int(produto_id),)).fetchone()
    if produto is None:
        raise ValueError("Produto não encontrado.")

    estoque_atual = int(produto["estoque"])
    custo_atual = float(produto["custo_medio"])

    if tipo == "Entrada":
        if custo_unitario is None or float(custo_unitario) < 0:
            raise ValueError("Informe um custo unitário válido para a entrada.")
        custo_novo = float(custo_unitario)
        novo_estoque = estoque_atual + quantidade
        # Custo médio ponderado: (estoque antigo x custo antigo + entrada x custo novo) / total.
        if novo_estoque:
            novo_custo_medio = (
                estoque_atual * custo_atual + quantidade * custo_novo
            ) / novo_estoque
        else:
            novo_custo_medio = custo_novo
        valor_movimentacao = quantidade * custo_novo
        cur.execute("""
            UPDATE produtos SET estoque = ?, custo_medio = ? WHERE id = ?
        """, (novo_estoque, novo_custo_medio, int(produto_id)))
        custo_registrado = custo_novo
    else:
        if quantidade > estoque_atual:
            raise ValueError(f"Estoque insuficiente para o produto ID {produto_id}.")
        novo_estoque = estoque_atual - quantidade
        valor_movimentacao = quantidade * custo_atual
        custo_registrado = custo_atual
        cur.execute("UPDATE produtos SET estoque = ? WHERE id = ?",
                    (novo_estoque, int(produto_id)))

    cur.execute("""
        INSERT INTO movimentacoes
            (produto_id, tipo, quantidade, data_hora, custo_unitario, valor_total)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (int(produto_id), tipo, quantidade, agora(), custo_registrado, valor_movimentacao))
    return novo_estoque


def registrar_movimentacao(produto_id, tipo, quantidade, custo_unitario=None):
    with conectar() as conn:
        return _movimentar_no_cursor(conn.cursor(), produto_id, tipo, quantidade, custo_unitario)


def registrar_movimentacoes_lote(tipo, itens, custo_unitarios=None):
    """
    Registra uma lista de (produto_id, quantidade) numa única transação.
    custo_unitarios pode ser um dicionário {produto_id: custo} para entradas.
    Se qualquer item falhar, nenhuma movimentação do lote é gravada.
    """
    custo_unitarios = custo_unitarios or {}
    resultados = []
    with conectar() as conn:
        cur = conn.cursor()
        for produto_id, quantidade in itens:
            custo = custo_unitarios.get(int(produto_id)) if tipo == "Entrada" else None
            novo = _movimentar_no_cursor(cur, produto_id, tipo, quantidade, custo)
            resultados.append((int(produto_id), novo))
    return resultados


def listar_movimentacoes():
    with conectar() as conn:
        rows = conn.execute("""
            SELECT m.id, p.name, m.tipo, m.quantidade, m.data_hora,
                   m.custo_unitario, m.valor_total
            FROM movimentacoes m
            INNER JOIN produtos p ON p.id = m.produto_id
            ORDER BY m.id DESC
        """).fetchall()
        return [tuple(r) for r in rows]


# Comandas -----------------------------------------------------------------

def criar_comanda(nome):
    nome = str(nome).strip()
    if not nome:
        raise ValueError("Informe um nome para a comanda.")
    with conectar() as conn:
        cur = conn.execute("""
            INSERT INTO comandas (nome, status, data_abertura)
            VALUES (?, 'Aberta', ?)
        """, (nome, agora()))
        return cur.lastrowid


def listar_comandas(status=None):
    with conectar() as conn:
        if status:
            rows = conn.execute("""
                SELECT id, nome, status, data_abertura, data_fechamento
                FROM comandas WHERE status = ? ORDER BY id DESC
            """, (status,)).fetchall()
        else:
            rows = conn.execute("""
                SELECT id, nome, status, data_abertura, data_fechamento
                FROM comandas ORDER BY id DESC
            """).fetchall()
        return [tuple(r) for r in rows]


def adicionar_item_comanda(comanda_id, produto_id, quantidade):
    quantidade = int(quantidade)
    if quantidade <= 0:
        raise ValueError("A quantidade deve ser maior que zero.")
    with conectar() as conn:
        comanda = conn.execute(
            "SELECT status FROM comandas WHERE id = ?", (int(comanda_id),)
        ).fetchone()
        if not comanda or comanda["status"] != "Aberta":
            raise ValueError("A comanda não está aberta.")
        produto = conn.execute(
            "SELECT estoque FROM produtos WHERE id = ?", (int(produto_id),)
        ).fetchone()
        if not produto:
            raise ValueError("Produto não encontrado.")
        atual = conn.execute("""
            SELECT quantidade FROM itens_comanda
            WHERE comanda_id = ? AND produto_id = ?
        """, (int(comanda_id), int(produto_id))).fetchone()
        nova_qtd = quantidade + (int(atual["quantidade"]) if atual else 0)
        if nova_qtd > int(produto["estoque"]):
            raise ValueError("Quantidade maior que o estoque disponível.")
        if atual:
            conn.execute("""
                UPDATE itens_comanda SET quantidade = ?
                WHERE comanda_id = ? AND produto_id = ?
            """, (nova_qtd, int(comanda_id), int(produto_id)))
        else:
            conn.execute("""
                INSERT INTO itens_comanda (comanda_id, produto_id, quantidade)
                VALUES (?, ?, ?)
            """, (int(comanda_id), int(produto_id), quantidade))


def listar_itens_comanda(comanda_id):
    with conectar() as conn:
        rows = conn.execute("""
            SELECT i.id, i.produto_id, p.name, i.quantidade, p.price,
                   p.custo_medio, (i.quantidade * p.price) AS subtotal
            FROM itens_comanda i
            JOIN produtos p ON p.id = i.produto_id
            WHERE i.comanda_id = ?
            ORDER BY p.name
        """, (int(comanda_id),)).fetchall()
        return [tuple(r) for r in rows]


def remover_item_comanda(item_id):
    with conectar() as conn:
        conn.execute("DELETE FROM itens_comanda WHERE id = ?", (int(item_id),))


def fechar_comanda(comanda_id, forma_pagamento):
    formas = ("Dinheiro", "Pix", "Cartão de crédito", "Cartão de débito")
    if forma_pagamento not in formas:
        raise ValueError("Forma de pagamento inválida.")

    with conectar() as conn:
        cur = conn.cursor()
        comanda = cur.execute("""
            SELECT id, nome, status FROM comandas WHERE id = ?
        """, (int(comanda_id),)).fetchone()
        if not comanda or comanda["status"] != "Aberta":
            raise ValueError("Comanda não encontrada ou já finalizada.")

        itens = cur.execute("""
            SELECT i.produto_id, p.name, i.quantidade, p.price, p.custo_medio, p.estoque
            FROM itens_comanda i JOIN produtos p ON p.id = i.produto_id
            WHERE i.comanda_id = ?
        """, (int(comanda_id),)).fetchall()
        for item in itens:
            if int(item["quantidade"]) > int(item["estoque"]):
                raise ValueError(f"Estoque insuficiente para {item['name']}.")

        total = sum(int(i["quantidade"]) * float(i["price"]) for i in itens)
        cur.execute("""
            INSERT INTO vendas (comanda_id, nome_comanda, total, forma_pagamento, data_hora)
            VALUES (?, ?, ?, ?, ?)
        """, (int(comanda_id), comanda["nome"], total, forma_pagamento, agora()))
        venda_id = cur.lastrowid

        for item in itens:
            qtd = int(item["quantidade"])
            custo = float(item["custo_medio"])
            preco = float(item["price"])
            subtotal = qtd * preco
            cur.execute("""
                INSERT INTO itens_venda
                    (venda_id, produto_id, nome_produto, quantidade,
                     custo_unitario, preco_unitario, subtotal)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (venda_id, item["produto_id"], item["name"], qtd, custo, preco, subtotal))
            novo_estoque = int(item["estoque"]) - qtd
            cur.execute("UPDATE produtos SET estoque = ? WHERE id = ?",
                        (novo_estoque, item["produto_id"]))
            cur.execute("""
                INSERT INTO movimentacoes
                    (produto_id, tipo, quantidade, data_hora, custo_unitario, valor_total)
                VALUES (?, 'Saída', ?, ?, ?, ?)
            """, (item["produto_id"], qtd, agora(), custo, qtd * custo))

        cur.execute("""
            UPDATE comandas SET status = 'Fechada', data_fechamento = ? WHERE id = ?
        """, (agora(), int(comanda_id)))
        return venda_id, total


def listar_vendas():
    with conectar() as conn:
        rows = conn.execute("""
            SELECT id, nome_comanda, total, forma_pagamento, data_hora
            FROM vendas ORDER BY id DESC
        """).fetchall()
        return [tuple(r) for r in rows]


def listar_itens_venda(venda_id):
    with conectar() as conn:
        rows = conn.execute("""
            SELECT nome_produto, quantidade, custo_unitario, preco_unitario, subtotal
            FROM itens_venda WHERE venda_id = ? ORDER BY id
        """, (int(venda_id),)).fetchall()
        return [tuple(r) for r in rows]
