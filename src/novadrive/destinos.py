"""Destinos da carga. DuckDB (local, sem custo) e Snowflake seguem a mesma lógica.

Nos dois, o arquivo entra em lote numa tabela temporária e um MERGE atualiza o stage.
O MERGE torna a carga idempotente: repetir a mesma carga não duplica linhas.
"""

import os
from pathlib import Path

from novadrive.tabelas import TABELAS, chave

RAIZ = Path(__file__).resolve().parents[2]


def sql_merge(tabela: str, temporaria: str) -> str:
    colunas = TABELAS[tabela]
    pk = chave(tabela)
    atualizar = ", ".join(f"{c} = novo.{c}" for c in colunas if c != pk)
    return (
        f"MERGE INTO stage.{tabela} AS atual USING {temporaria} AS novo ON atual.{pk} = novo.{pk} "
        f"WHEN MATCHED THEN UPDATE SET {atualizar} "
        f"WHEN NOT MATCHED THEN INSERT ({', '.join(colunas)}) "
        f"VALUES ({', '.join(f'novo.{c}' for c in colunas)})"
    )


class Destino:
    """Interface comum. As subclasses definem a conexão e a carga em lote."""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.conexao.close()

    def consultar(self, sql: str) -> list[tuple]:
        raise NotImplementedError

    def preparar(self) -> None:
        raise NotImplementedError

    def gravar(self, tabela: str, arquivo: Path) -> None:
        raise NotImplementedError

    def marca_dagua(self, tabela: str):
        """Momento da última mudança já carregada, ou None na primeira carga."""
        return self.consultar(
            f"SELECT MAX(COALESCE(data_atualizacao, data_inclusao)) FROM stage.{tabela}"
        )[0][0]


class DestinoDuckDB(Destino):
    def __init__(self, caminho: str):
        import duckdb

        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self.conexao = duckdb.connect(caminho)
        # O dia e o mês de uma venda seguem o horário da empresa, e não o do servidor.
        self.conexao.execute("SET TimeZone = 'America/Sao_Paulo'")

    def consultar(self, sql):
        return self.conexao.execute(sql).fetchall()

    def preparar(self):
        self.conexao.execute((RAIZ / "warehouse" / "duckdb.sql").read_text(encoding="utf-8"))
        self.conexao.execute("USE main")

    def gravar(self, tabela, arquivo):
        con = self.conexao
        con.execute("BEGIN")
        try:
            con.execute(f"CREATE OR REPLACE TEMP TABLE lote AS SELECT * FROM stage.{tabela} LIMIT 0")
            con.execute(f"COPY lote FROM '{arquivo.as_posix()}' (FORMAT csv, HEADER)")
            con.execute(sql_merge(tabela, "lote"))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


class DestinoSnowflake(Destino):
    def __init__(self):
        import snowflake.connector

        credencial = (
            {"private_key_file": os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"]}
            if os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH")
            else {"password": os.environ["SNOWFLAKE_PASSWORD"]}
        )
        self.conexao = snowflake.connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            role=os.environ.get("SNOWFLAKE_ROLE") or "ACCOUNTADMIN",
            warehouse="DEFAULT_WH",
            database="NOVADRIVE",
            autocommit=False,
            session_parameters={"TIMEZONE": "America/Sao_Paulo"},
            **credencial,
        )

    def consultar(self, sql):
        with self.conexao.cursor() as cur:
            return cur.execute(sql).fetchall()

    def preparar(self):
        self.conexao.execute_string((RAIZ / "warehouse" / "snowflake.sql").read_text(encoding="utf-8"))

    def gravar(self, tabela, arquivo):
        with self.conexao.cursor() as cur:
            cur.execute("USE SCHEMA novadrive.stage")
            cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE lote_{tabela} LIKE stage.{tabela}")
            cur.execute(f"PUT 'file://{arquivo.as_posix()}' @%lote_{tabela} OVERWRITE = TRUE")
            cur.execute("BEGIN")
            try:
                cur.execute(
                    f"COPY INTO lote_{tabela} FROM @%lote_{tabela} FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1 "
                    "FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = TRUE)"
                )
                cur.execute(sql_merge(tabela, f"lote_{tabela}"))
                cur.execute("COMMIT")
            except Exception:
                cur.execute("ROLLBACK")
                raise


def abrir_destino() -> Destino:
    """Escolhe o destino pela variável DESTINO: duckdb (padrão) ou snowflake."""
    destino = os.environ.get("DESTINO", "duckdb")
    if destino == "duckdb":
        return DestinoDuckDB(os.environ.get("DUCKDB_PATH", str(RAIZ / "dados" / "novadrive.duckdb")))
    if destino == "snowflake":
        return DestinoSnowflake()
    raise ValueError(f"DESTINO inválido: {destino}. Use duckdb ou snowflake.")
