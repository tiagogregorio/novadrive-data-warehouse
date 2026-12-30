# Guia das ferramentas

O papel de cada ferramenta no projeto, os conceitos que sustentam as escolhas e o que muda em produção.

## PostgreSQL

**No projeto:** é o sistema de vendas da empresa. O schema está em [`origem/01_schema.sql`](../origem/01_schema.sql).

**Conceitos**
- **OLTP e OLAP:** o PostgreSQL grava por linha e é ótimo para muitas transações pequenas. Um banco analítico guarda por coluna e é melhor para somar milhões de linhas lendo poucos campos.
- **Integridade:** `PRIMARY KEY`, `FOREIGN KEY` e `CHECK` são garantidos pelo banco.
- **MVCC:** leituras não bloqueiam gravações, porque cada transação enxerga uma versão consistente dos dados.
- **`COPY`:** exporta em lote, muito mais rápido do que buscar linha a linha.

**Em produção**
- Extraia de uma réplica de leitura, para não pesar no sistema da empresa.
- Use um usuário só com permissão de `SELECT`.
- Crie um índice na coluna de data usada pela carga incremental.

**Explore:** `docker compose exec postgres psql -U novadrive`

## Apache Airflow

**No projeto:** duas DAGs. [`novadrive_pipeline`](../dags/novadrive_pipeline.py) executa o fluxo, e [`simular_vendas`](../dags/simular_vendas.py) movimenta a origem.

**Conceitos**
- **DAG:** grafo de tarefas sem ciclos. O Airflow decide quando e em que ordem cada uma roda.
- **Orquestrar não é processar:** o Airflow coordena, e o trabalho pesado fica no banco. As regras do projeto estão em `src/`, e a DAG só as chama. Por isso podem ser testadas sem o Airflow.
- **Componentes:** o *scheduler* agenda, o *executor* roda as tarefas, o *DAG processor* lê os arquivos, a *API* atende a tela e um banco guarda o histórico.
- **Idempotência:** uma tarefa pode ser repetida a qualquer momento, então precisa dar o mesmo resultado.
- **Connections:** guardam endereços e senhas fora do código. Aqui, `postgres_origem` vem de uma variável de ambiente.
- **XCom:** troca de valores pequenos entre tarefas. Não serve para transportar tabelas.
- **`catchup`:** com `True`, o Airflow executa todos os períodos perdidos desde a data inicial.

**Em produção**
- Este projeto usa `airflow standalone` sem login, adequado apenas para uso local. O ambiente real separa os componentes e exige autenticação.
- Guarde segredos em um cofre, como o AWS Secrets Manager.
- Configure alertas de falha e de atraso.

## Docker

**No projeto:** o [`docker-compose.yml`](../docker-compose.yml) sobe o PostgreSQL, a carga inicial, o Airflow e o servidor do dashboard.

**Conceitos**
- **Imagem e contêiner:** a imagem é o pacote imutável, e o contêiner é a sua execução.
- **Volume:** guarda os dados fora do contêiner. `down` mantém os volumes, e `down --volumes` os apaga.
- **Healthcheck:** permite esperar o serviço estar pronto, e não apenas iniciado.
- **Rede interna:** os serviços se encontram pelo nome, como `postgres:5432`. As portas publicadas só abrem em `127.0.0.1`.
- **Camadas:** as dependências vêm antes do código no [`Dockerfile`](../Dockerfile), para que uma mudança no código não reinstale tudo.

**Em produção**
- Fixe versões e verifique vulnerabilidades nas imagens.
- Defina limites de memória. Falta de disco e de memória são causas comuns de queda.

## DuckDB e Snowflake

**No projeto:** são os dois destinos possíveis, com a mesma interface em [`destinos.py`](../src/novadrive/destinos.py).

| | DuckDB | Snowflake |
|---|---|---|
| Onde roda | Dentro do processo, em um arquivo | Serviço gerenciado na nuvem |
| Concorrência | Um processo de escrita | Muitos usuários e warehouses independentes |
| Custo | Nenhum | Por tempo de warehouse ligado e por armazenamento |
| Indicado para | Desenvolvimento, testes e volumes que cabem em uma máquina | Equipes, grandes volumes e governança |

**Conceitos do Snowflake**
- **Armazenamento e processamento separados:** o *virtual warehouse* é só poder de processamento. Pode ser ligado, desligado e redimensionado sem mexer nos dados.
- **Cobrança por segundo**, com mínimo de 60 segundos a cada vez que o warehouse liga. O `AUTO_SUSPEND` evita pagar por ociosidade.
- **Micropartições:** os dados são divididos automaticamente, e filtros permitem ignorar as que não interessam.
- **Chaves são informativas:** em tabelas comuns, `PRIMARY KEY` e `FOREIGN KEY` não são verificadas. Só `NOT NULL` é. Por isso os testes do dbt são necessários.
- **Transações ACID** são suportadas, mas o banco não é feito para muitas gravações pequenas e simultâneas.
- **Time Travel:** permite consultar ou recuperar dados de um momento anterior, por 1 dia na configuração padrão.

**Em produção**
- Não use `ACCOUNTADMIN` no pipeline. Crie um papel com o mínimo de permissões.
- Autentique serviços com par de chaves, e não com senha.
- Crie um *resource monitor* para limitar o consumo de créditos.

## dbt

**No projeto:** 18 modelos e 31 testes, na pasta [`dbt`](../dbt).

**Conceitos**
- **O T do ELT:** o dbt não extrai nem carrega. Ele compila SQL com Jinja e executa dentro do warehouse.
- **`source` e `ref`:** declaram dependências. É com elas que o dbt descobre a ordem e desenha a linhagem.
- **Materializações:** `view` não guarda dados, `table` recria tudo e `incremental` processa só a parte nova.
- **Testes:** um teste é uma consulta que procura erros. Se devolver linhas, falhou.
- **`dbt build`:** roda modelos e testes na ordem da linhagem. Um teste que falha impede a construção do que depende dele.
- **`--full-refresh`:** reconstrói os modelos incrementais do zero, necessário quando a lógica muda.

**Em produção**
- Separe os ambientes de desenvolvimento e produção.
- Rode no pull request só os modelos alterados, com `state:modified+`.
- Monitore o atraso da origem com `dbt source freshness`.

## Dashboard

**No projeto:** uma página gerada por [`dashboard.py`](../src/novadrive/dashboard.py) a partir das tabelas `analise_*`.

**Conceitos**
- **Regra no warehouse, não no gráfico:** as métricas são calculadas no dbt. Assim, qualquer ferramenta que leia essas tabelas mostra o mesmo número.
- **Período incompleto:** meses parciais ficam fora do gráfico, porque pareceriam uma queda que não existiu.

**Em produção:** uma ferramenta de BI, como Looker Studio, Power BI ou Metabase, acrescenta filtros, controle de acesso e agendamento.

## GitHub Actions

**No projeto:** o fluxo [`pipeline.yml`](../.github/workflows/pipeline.yml) verifica o código, testa a carga em um PostgreSQL real, sobe o ambiente Docker e confirma que um dado inválido é barrado.

**Conceitos**
- **Integração contínua:** cada mudança é testada em uma máquina limpa, o que elimina o "funciona no meu computador".
- **Permissões mínimas:** o fluxo só lê o repositório. Apenas a publicação da página recebe permissão extra.
