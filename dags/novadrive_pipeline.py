"""PostgreSQL -> stage -> dbt -> conferência -> dashboard."""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

from novadrive.tabelas import TABELAS

DBT = "cd /opt/novadrive/dbt && $DBT_BIN {comando} --profiles-dir ."


@dag(
    dag_id="novadrive_pipeline",
    description="Carga incremental, transformação, testes e dashboard",
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    # O DuckDB aceita um único processo de escrita. Com Snowflake, este limite pode subir.
    max_active_tasks=1,
    default_args={"owner": "dados", "retries": 2, "retry_delay": timedelta(seconds=30)},
    tags=["novadrive"],
    doc_md=__doc__,
)
def novadrive_pipeline():
    @task
    def preparar_stage():
        from novadrive.destinos import abrir_destino

        with abrir_destino() as destino:
            destino.preparar()

    @task
    def carregar(tabela: str) -> int:
        from novadrive.carga import carregar as executar
        from novadrive.destinos import abrir_destino
        from novadrive.origem import conectar_pelo_airflow

        origem = conectar_pelo_airflow()
        try:
            with abrir_destino() as destino:
                return executar(origem, destino, tabela)
        finally:
            origem.close()

    @task(retries=0)
    def conferir_totais() -> dict:
        from novadrive.carga import conferir
        from novadrive.destinos import abrir_destino
        from novadrive.origem import conectar_pelo_airflow

        origem = conectar_pelo_airflow()
        try:
            with abrir_destino() as destino:
                return conferir(origem, destino)
        finally:
            origem.close()

    @task
    def publicar_dashboard() -> str:
        from novadrive.dashboard import publicar
        from novadrive.destinos import abrir_destino

        with abrir_destino() as destino:
            return str(publicar(destino))

    # Um teste de qualidade que falha não passa ao repetir, por isso retries=0.
    dbt_build = BashOperator(task_id="dbt_build", bash_command=DBT.format(comando="build"), retries=0)
    dbt_docs = BashOperator(
        task_id="publicar_dbt_docs",
        bash_command=DBT.format(comando="docs generate --static")
        + ' && mkdir -p "$SITE_PATH/dbt" && cp target/static_index.html "$SITE_PATH/dbt/index.html"',
    )

    cargas = [carregar.override(task_id=f"carregar_{tabela}")(tabela) for tabela in TABELAS]
    preparar_stage() >> cargas >> dbt_build >> conferir_totais() >> [publicar_dashboard(), dbt_docs]


novadrive_pipeline()
