"""Extração incremental do PostgreSQL e conferência do resultado."""

import logging
import tempfile
from datetime import timedelta
from pathlib import Path

from psycopg2 import sql

from novadrive.destinos import Destino
from novadrive.tabelas import COLUNAS_DE_DATA, TABELAS

log = logging.getLogger(__name__)

# Relê uma pequena janela para não perder transações confirmadas com atraso.
# As linhas repetidas não duplicam, porque o destino usa MERGE.
SOBREPOSICAO = timedelta(minutes=10)


def extrair(origem, tabela: str, desde, arquivo: Path) -> int:
    """Copia para CSV as linhas criadas ou alteradas a partir de `desde`."""

    def expressao(coluna):
        if coluna not in COLUNAS_DE_DATA:
            return sql.Identifier(coluna)
        return sql.SQL("""to_char({c} AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"+00:00"') AS {c}""").format(
            c=sql.Identifier(coluna)
        )

    consulta = sql.SQL("SELECT {} FROM {}").format(
        sql.SQL(", ").join(map(expressao, TABELAS[tabela])), sql.Identifier(tabela)
    )
    if desde is not None:
        consulta += sql.SQL(" WHERE COALESCE(data_atualizacao, data_inclusao) >= {}").format(
            sql.Literal(desde - SOBREPOSICAO)
        )
    with origem.cursor() as cur, arquivo.open("w", encoding="utf-8", newline="") as saida:
        cur.copy_expert(sql.SQL("COPY ({}) TO STDOUT WITH (FORMAT csv, HEADER)").format(consulta), saida)
        return cur.rowcount


def carregar(origem, destino: Destino, tabela: str) -> int:
    """Leva para o stage o que mudou na tabela desde a última carga."""
    desde = destino.marca_dagua(tabela)
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / f"{tabela}.csv"
        linhas = extrair(origem, tabela, desde, arquivo)
        if linhas:
            destino.gravar(tabela, arquivo)
    log.info("%s: %s linhas processadas (desde %s)", tabela, linhas, desde or "o início")
    return linhas


def conferir(origem, destino: Destino) -> dict:
    """Confirma que nenhuma venda se perdeu ou mudou entre origem, stage e fato."""
    stage = destino.consultar("SELECT COUNT(*), SUM(valor_pago), MAX(id_vendas) FROM stage.vendas")[0]
    fato = destino.consultar("SELECT COUNT(*), SUM(valor_venda) FROM dw.fct_vendas")[0]
    with origem.cursor() as cur:
        # Ignora vendas criadas depois da carga: a origem continua recebendo dados.
        cur.execute("SELECT COUNT(*) FROM vendas WHERE id_vendas <= %s", (stage[2],))
        na_origem = cur.fetchone()[0]
    if not (na_origem == stage[0] == fato[0] and stage[1] == fato[1]):
        raise ValueError(f"Divergência: origem={na_origem}, stage={stage[:2]}, fato={fato}")
    log.info("Conferido: %s vendas, R$ %s", fato[0], fato[1])
    return {"vendas": fato[0], "total": str(fato[1])}
