import os
from pathlib import Path

import psycopg2
import pytest

from novadrive import origem
from novadrive.destinos import DestinoDuckDB

SCHEMA = Path(__file__).parents[1] / "origem" / "01_schema.sql"


@pytest.fixture
def postgres():
    """Origem recriada a cada teste, num schema próprio para não tocar em outros dados."""
    dsn = os.environ.get("TESTE_DSN")
    if not dsn:
        pytest.skip("Defina TESTE_DSN com um PostgreSQL de teste")
    conexao = psycopg2.connect(dsn)
    with conexao, conexao.cursor() as cur:
        cur.execute("DROP SCHEMA IF EXISTS teste CASCADE; CREATE SCHEMA teste; SET search_path TO teste")
        cur.execute(SCHEMA.read_text(encoding="utf-8"))
    origem.semear(conexao, vendas=200)
    yield conexao
    conexao.rollback()
    with conexao, conexao.cursor() as cur:
        cur.execute("DROP SCHEMA teste CASCADE")
    conexao.close()


@pytest.fixture
def destino(tmp_path):
    with DestinoDuckDB(str(tmp_path / "novadrive.duckdb")) as aberto:
        aberto.preparar()
        yield aberto
