"""Gera o dashboard como uma página HTML única, a partir das tabelas de análise."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from novadrive.destinos import RAIZ, Destino

MODELO = Path(__file__).with_name("dashboard.html")


def meses_completos(meses: list[tuple], primeira_venda: datetime) -> list[tuple]:
    """Descarta o mês em andamento e o primeiro, se as vendas não começaram no dia 1.

    Um mês parcial pareceria uma queda ou um crescimento que não existiu.
    """
    return meses[0 if primeira_venda.day == 1 else 1 : -1]


def coletar(destino: Destino) -> dict:
    total, vendas, desconto, primeira, ultima = destino.consultar("""
        SELECT SUM(f.valor_venda), COUNT(*),
               1 - SUM(f.valor_venda) / SUM(v.valor_sugerido), MIN(f.data_venda), MAX(f.data_venda)
        FROM dw.fct_vendas f JOIN dw.dim_veiculos v ON v.veiculo_id = f.veiculo_id
    """)[0]
    meses = destino.consultar(
        "SELECT mes_venda, total_vendas, numero_vendas FROM dw.analise_vendas_temporal ORDER BY mes_venda"
    )
    return {
        "total": float(total),
        "vendas": vendas,
        "desconto": float(desconto),
        "ultima_venda": ultima.strftime("%d/%m/%Y"),
        "gerado_em": datetime.now(UTC).strftime("%d/%m/%Y %H:%M UTC"),
        "meses": [[m.strftime("%Y-%m"), float(t), n] for m, t, n in meses_completos(meses, primeira)],
        "veiculos": [[n, float(t), q] for n, t, q in destino.consultar(
            "SELECT veiculo, total, quantidade FROM dw.analise_vendas_veiculo ORDER BY total DESC")],
        "concessionarias": [[n, float(t), q] for n, t, q in destino.consultar(
            "SELECT cidade, total, quantidade FROM dw.analise_vendas_concessionaria ORDER BY total DESC")],
        "vendedores": [[v, c, q, float(t)] for v, c, q, t in destino.consultar(
            "SELECT vendedor, concessionaria, quantidade, total FROM dw.analise_vendas_vendedor "
            "ORDER BY total DESC LIMIT 10")],
    }


def publicar(destino: Destino, pasta: str | None = None) -> Path:
    pasta = Path(pasta or os.environ.get("SITE_PATH", RAIZ / "site"))
    pasta.mkdir(parents=True, exist_ok=True)
    # "<" escapado impede que um texto do banco feche a tag <script>.
    dados = json.dumps(coletar(destino), ensure_ascii=False).replace("<", "\\u003c")
    pagina = pasta / "index.html"
    pagina.write_text(MODELO.read_text(encoding="utf-8").replace("__DADOS__", dados), encoding="utf-8")
    return pagina
