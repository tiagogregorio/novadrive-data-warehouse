{# O DuckDB não tem INITCAP, que existe no Snowflake. Só roda com DuckDB. #}
{% macro preparar_duckdb() %}
  {% if target.type == 'duckdb' %}
    CREATE OR REPLACE MACRO main.initcap(texto) AS
      array_to_string(list_transform(string_split(lower(texto), ' '),
        lambda p: upper(p[1]) || p[2:]), ' ')
  {% endif %}
{% endmacro %}
