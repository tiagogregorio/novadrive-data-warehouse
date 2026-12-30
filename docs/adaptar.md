# Como adaptar para outro negócio

A estrutura serve para qualquer origem em PostgreSQL: loja, clínica, escola, logística. O que muda são as tabelas, as regras e os indicadores.

## Antes de programar

Responda a estas perguntas. Elas definem o modelo.

1. **Que decisão os dados vão apoiar?** Exemplo: em quais horários faltam atendentes.
2. **Qual é o fato e o seu grão?** O fato é o evento medido, e o grão é o que uma linha representa. Exemplo: uma consulta agendada.
3. **Quais são as dimensões?** Por onde se quer filtrar ou agrupar: paciente, médico, unidade, data.
4. **Como saber que uma linha mudou?** A carga incremental precisa de uma data de inclusão e uma de alteração.
5. **O que é um dado errado?** Cada resposta vira um teste.

## Passo a passo

| Passo | O que fazer | Arquivo |
|---|---|---|
| 1 | Criar as tabelas da origem. Todas precisam de uma chave numérica única, `data_inclusao` e `data_atualizacao` | `origem/01_schema.sql` |
| 2 | Listar as tabelas e colunas a extrair, com a **chave em primeiro lugar**. Incluir as colunas de data e hora em `COLUNAS_DE_DATA` | `src/novadrive/tabelas.py` |
| 3 | Criar as mesmas tabelas no stage, com as colunas na **mesma ordem** da lista | `warehouse/duckdb.sql` e `warehouse/snowflake.sql` |
| 4 | Declarar as tabelas para o dbt | `dbt/models/staging/source.yml` |
| 5 | Criar um `stg_` por tabela, só com limpeza e padronização | `dbt/models/staging/` |
| 6 | Criar as dimensões e o fato | `dbt/models/dimensions/` e `dbt/models/facts/` |
| 7 | Testar chaves, relacionamentos e regras do negócio | arquivos `schema.yml` e `dbt/tests/` |
| 8 | Criar as tabelas que respondem à pergunta inicial | `dbt/models/analysis/` |
| 9 | Trocar a tabela e a coluna de valor da conferência | função `conferir`, em `src/novadrive/carga.py` |
| 10 | Trocar as consultas e os gráficos | `src/novadrive/dashboard.py` e `dashboard.html` |
| 11 | Trocar os dados fictícios e os cenários de teste | `src/novadrive/origem.py`, `dags/simular_vendas.py` e `tests/` |

As DAGs não precisam mudar para incluir tabelas: as tarefas de carga são criadas a partir da lista do passo 2.

Depois de cada mudança, recomece do zero. O comando apaga os dados locais:

```bash
docker compose down --volumes
docker compose up --build --detach
docker compose exec airflow python -m novadrive pipeline
```

Avance aos poucos. Leve uma única tabela da origem até o dashboard e só então inclua as outras.

## Usar um banco que já existe

1. Peça um usuário **somente leitura**, de preferência em uma réplica.
2. Coloque o endereço em `AIRFLOW_CONN_POSTGRES_ORIGEM`, lendo a senha do arquivo `.env`. Nunca escreva a senha no `docker-compose.yml`.
3. Retire o serviço `dados-iniciais` e a DAG `simular_vendas`, para não gravar dados fictícios em um banco real. O `airflow` passa a depender do `postgres`.
4. Confirme que `data_atualizacao` muda em **toda** alteração. Se não mudar, carregue a tabela inteira a cada execução.

Para outra origem, como planilha, API ou MySQL, reescreva a função `extrair`, em `src/novadrive/carga.py`. Ela só precisa gerar um CSV com as colunas na ordem da lista. O restante continua igual.

## Cuidados com dados reais

- Dados pessoais estão sujeitos à LGPD. Extraia só o necessário e evite nome, documento e endereço quando um código basta.
- Não publique dados, senhas nem prints de uma empresa em repositório público.
- Ative o login do Airflow antes de permitir o acesso de outras pessoas.
