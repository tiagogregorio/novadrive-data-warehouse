FROM apache/airflow:3.4.1

USER root
RUN mkdir -p /opt/novadrive/dados /opt/novadrive/site && chown -R airflow:0 /opt/novadrive

USER airflow
COPY requirements-dbt.txt /tmp/
RUN pip install --no-cache-dir duckdb==2.0.1 psycopg2-binary==2.9.13 \
    && python -m venv /home/airflow/dbt \
    && PIP_USER=false /home/airflow/dbt/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt

COPY --chown=airflow:0 src /opt/novadrive/src
COPY --chown=airflow:0 warehouse /opt/novadrive/warehouse
COPY --chown=airflow:0 dbt /opt/novadrive/dbt
COPY --chown=airflow:0 dags /opt/airflow/dags

ENV PYTHONPATH=/opt/novadrive/src \
    DBT_BIN=/home/airflow/dbt/bin/dbt \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false \
    DUCKDB_PATH=/opt/novadrive/dados/novadrive.duckdb \
    SITE_PATH=/opt/novadrive/site
