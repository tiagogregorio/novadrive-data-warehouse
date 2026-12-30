"""Movimenta o PostgreSQL de origem, como faria o sistema de vendas da empresa.

- **normal**: cria vendas e altera registros antigos.
- **preco_invalido**: cria uma venda com 30% de desconto. O próximo pipeline deve falhar no dbt.
- **corrigir**: ajusta a venda inválida. O próximo pipeline volta a passar.
"""

from datetime import datetime

from airflow.sdk import Param, dag, task


@dag(
    dag_id="simular_vendas",
    description="Gera movimento na origem para testar a carga incremental",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    params={
        "quantidade": Param(50, type="integer", minimum=1, maximum=1000),
        "cenario": Param("normal", enum=["normal", "preco_invalido", "corrigir"]),
    },
    tags=["novadrive", "simulação"],
    doc_md=__doc__,
)
def simular_vendas():
    @task
    def movimentar(params: dict | None = None) -> dict:
        from novadrive.origem import conectar_pelo_airflow, simular

        origem = conectar_pelo_airflow()
        try:
            return simular(origem, params["quantidade"], params["cenario"])
        finally:
            origem.close()

    movimentar()


simular_vendas()
