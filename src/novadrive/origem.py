"""Gera e movimenta os dados fictícios do PostgreSQL de origem."""

import random
from datetime import UTC, datetime, timedelta

import psycopg2
from psycopg2.extras import execute_values

ESTADOS = [("Minas Gerais", "MG"), ("São Paulo", "SP"), ("Paraná", "PR"), ("Bahia", "BA"),
           ("Santa Catarina", "SC"), ("Goiás", "GO")]
CIDADES = [("belo horizonte", 1, 9), ("uberlândia", 1, 5), ("campinas", 2, 10), ("santos", 2, 6),
           ("curitiba", 3, 8), ("salvador", 4, 7), ("joinville", 5, 4), ("goiânia", 6, 5)]
VEICULOS = [("Aurora", "Hatch", 82900, 30), ("Brisa", "Sedan", 109900, 22), ("Cerrado", "SUV", 164900, 25),
            ("Dakar", "Picape", 219900, 13), ("Elo", "Elétrico", 249900, 10)]
NOMES = ["ana", "bruno", "carla", "diego", "elisa", "felipe", "gabriela", "hugo", "isabela", "joão",
         "karina", "lucas", "marina", "nelson", "olívia", "paulo", "renata", "sérgio", "tatiana", "vitor"]
SOBRENOMES = ["almeida", "barbosa", "cardoso", "dias", "esteves", "ferreira", "gomes", "lima",
              "moraes", "nunes", "oliveira", "pereira", "ramos", "santos", "teixeira", "vieira"]

CENARIOS = ("normal", "preco_invalido", "corrigir")


def conectar_pelo_airflow():
    """Abre a origem com a Connection postgres_origem, sem senha no código.

    O PostgresHook pode devolver psycopg 3, que não tem o copy_expert usado na extração.
    """
    from airflow.sdk import Connection

    return psycopg2.connect(Connection.get("postgres_origem").get_uri())


def _nome(rng: random.Random) -> str:
    return f"{rng.choice(NOMES)} {rng.choice(SOBRENOMES)}"


def _preco(rng: random.Random, sugerido: float) -> float:
    """Regra do negócio: o desconto máximo é de 5% sobre o valor sugerido."""
    return round(sugerido * rng.uniform(0.951, 1), 2)


def semear(conexao, vendas: int = 6000, agora: datetime | None = None) -> bool:
    """Cria a carga inicial. Não faz nada se o banco já tiver vendas."""
    rng = random.Random(42)
    agora = agora or datetime.now(UTC)
    inicio = agora - timedelta(days=730)
    with conexao, conexao.cursor() as cur:
        cur.execute("SELECT EXISTS (SELECT 1 FROM vendas)")
        if cur.fetchone()[0]:
            return False

        def inserir(tabela, colunas, linhas):
            execute_values(cur, f"INSERT INTO {tabela} ({colunas}) VALUES %s", linhas, page_size=1000)

        inserir("estados", "estado, sigla, data_inclusao", [(*e, inicio) for e in ESTADOS])
        inserir("cidades", "cidade, id_estados, data_inclusao", [(c, e, inicio) for c, e, _ in CIDADES])
        inserir("concessionarias", "concessionaria, id_cidades, data_inclusao",
                [(f" NovaDrive {c.title()} ", i, inicio) for i, (c, _, _) in enumerate(CIDADES, 1)])
        inserir("veiculos", "nome, tipo, valor, data_inclusao", [(n, t, v, inicio) for n, t, v, _ in VEICULOS])

        lojas = range(1, len(CIDADES) + 1)
        inserir("vendedores", "nome, id_concessionarias, data_inclusao",
                [(_nome(rng), loja, inicio) for _ in range(5) for loja in lojas])
        clientes = [(_nome(rng), f" Rua Fictícia, {i} ", rng.choice(lojas), inicio) for i in range(1, 2001)]
        inserir("clientes", "cliente, endereco, id_concessionarias, data_inclusao", clientes)

        clientes_da_loja = {loja: [i for i, c in enumerate(clientes, 1) if c[2] == loja] for loja in lojas}
        linhas = []
        for _ in range(vendas):
            loja = rng.choices(lojas, weights=[c[2] for c in CIDADES])[0]
            veiculo = rng.choices(range(len(VEICULOS)), weights=[v[3] for v in VEICULOS])[0]
            # A raiz concentra mais vendas no fim do período, simulando crescimento.
            data = inicio + (agora - inicio) * rng.random() ** 0.75
            vendedor = loja + len(CIDADES) * rng.randrange(5)
            linhas.append((veiculo + 1, loja, vendedor, rng.choice(clientes_da_loja[loja]),
                           _preco(rng, VEICULOS[veiculo][2]), data, data))
        linhas.sort(key=lambda linha: linha[5])
        inserir("vendas", "id_veiculos, id_concessionarias, id_vendedores, id_clientes, valor_pago, "
                          "data_venda, data_inclusao", linhas)
    return True


def simular(conexao, quantidade: int = 50, cenario: str = "normal") -> dict:
    """Movimenta a origem como o sistema da empresa faria.

    normal: novas vendas e a alteração de vendas e clientes antigos.
    preco_invalido: uma venda com 30% de desconto, que o teste do dbt deve barrar.
    corrigir: ajusta as vendas fora da regra.
    """
    if cenario not in CENARIOS:
        raise ValueError(f"Cenário desconhecido: {cenario}. Use um de {CENARIOS}.")
    rng = random.Random()
    with conexao, conexao.cursor() as cur:
        if cenario == "corrigir":
            cur.execute("""UPDATE vendas v SET valor_pago = ROUND(c.valor * 0.97, 2) FROM veiculos c
                           WHERE c.id_veiculos = v.id_veiculos
                             AND v.valor_pago NOT BETWEEN c.valor * 0.95 AND c.valor""")
            return {"novas": 0, "alteradas": cur.rowcount}

        novas = 1 if cenario == "preco_invalido" else quantidade
        cur.execute("SELECT id_veiculos, valor FROM veiculos")
        veiculos = cur.fetchall()
        cur.execute("""SELECT c.id_clientes, c.id_concessionarias, v.id_vendedores
                       FROM clientes c JOIN LATERAL (
                           SELECT id_vendedores FROM vendedores
                           WHERE id_concessionarias = c.id_concessionarias ORDER BY random() LIMIT 1) v ON TRUE
                       ORDER BY random() LIMIT %s""", (novas,))
        linhas = []
        for cliente, loja, vendedor in cur.fetchall():
            veiculo, valor = rng.choice(veiculos)
            pago = float(valor) * 0.7 if cenario == "preco_invalido" else _preco(rng, float(valor))
            linhas.append((veiculo, loja, vendedor, cliente, round(pago, 2)))
        execute_values(cur, """INSERT INTO vendas (id_veiculos, id_concessionarias, id_vendedores, id_clientes,
                               valor_pago, data_venda) VALUES %s""", linhas,
                       template="(%s, %s, %s, %s, %s, now())")
        if cenario == "preco_invalido":
            return {"novas": len(linhas), "alteradas": 0}

        cur.execute("""UPDATE vendas v SET valor_pago = ROUND(c.valor * 0.96, 2) FROM veiculos c
                       WHERE c.id_veiculos = v.id_veiculos
                         AND v.id_vendas IN (SELECT id_vendas FROM vendas ORDER BY random() LIMIT 5)""")
        alteradas = cur.rowcount
        cur.execute("""UPDATE clientes SET endereco = 'Avenida Nova, ' || id_clientes
                       WHERE id_clientes IN (SELECT id_clientes FROM clientes ORDER BY random() LIMIT 5)""")
        return {"novas": len(linhas), "alteradas": alteradas + cur.rowcount}
