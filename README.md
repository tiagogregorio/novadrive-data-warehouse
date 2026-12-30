# NovaDrive: pipeline de dados de vendas

[![pipeline](https://github.com/tiagogregorio/novadrive-data-warehouse/actions/workflows/pipeline.yml/badge.svg)](https://github.com/tiagogregorio/novadrive-data-warehouse/actions/workflows/pipeline.yml)

Pipeline completo que leva as vendas de uma montadora fictícia do PostgreSQL até um dashboard, com carga incremental, modelo dimensional e testes que impedem a publicação de dados errados. Roda inteiro no Docker, sem conta em nuvem e sem custo.

**[Ver o dashboard](https://tiagogregorio.github.io/novadrive-data-warehouse/)** · **[Ver a linhagem dos dados](https://tiagogregorio.github.io/novadrive-data-warehouse/dbt/)**

![Dashboard de vendas](docs/imagens/dashboard.png)

## Arquitetura

```mermaid
flowchart LR
    PG[(PostgreSQL<br/>sistema de vendas)] -->|carga incremental| ST[(stage)]
    subgraph DW[Data warehouse: DuckDB ou Snowflake]
        ST -->|dbt| STG[staging] --> DIM[dimensões e fato] --> AN[análises]
    end
    AN --> OK{conferência<br/>de totais} --> DASH[dashboard]
    AF[Airflow] -.->|orquestra| DW
```

| Etapa | Ferramenta | Papel no projeto |
|---|---|---|
| Origem | PostgreSQL 16 | Banco transacional com 7 tabelas e integridade referencial |
| Orquestração | Airflow 3.4 | Agenda, ordem das tarefas, novas tentativas e histórico |
| Data warehouse | DuckDB (padrão) ou Snowflake | Banco analítico que guarda o stage e o modelo dimensional |
| Transformação | dbt | Modelos SQL versionados, testes e documentação |
| Visualização | HTML e SVG | Dashboard estático gerado ao fim do pipeline |
| Ambiente | Docker Compose e GitHub Actions | Execução local e teste de ponta a ponta a cada push |

## Como executar

Requisitos: [Docker](https://www.docker.com/products/docker-desktop/) com pelo menos 4 GB de memória e cerca de 5 GB livres em disco.

```bash
git clone https://github.com/tiagogregorio/novadrive-data-warehouse.git
cd novadrive-data-warehouse
docker compose up --build --detach
```

A primeira subida baixa as imagens e demora alguns minutos. Quando `docker compose ps` mostrar o `airflow` como `healthy`, execute:

```bash
docker compose exec airflow python -m novadrive pipeline
```

| Endereço | O que mostra |
|---|---|
| http://localhost:8081 | Dashboard |
| http://localhost:8081/dbt/ | Documentação e linhagem do dbt |
| http://localhost:8080 | Airflow, sem login |
| `localhost:5433` | PostgreSQL. Banco, usuário e senha: `novadrive` |

Para desligar, use `docker compose down`. Para apagar também os dados, `docker compose down --volumes`.

## Roteiro de testes

Os três cenários mostram o que diferencia um pipeline confiável de uma cópia de dados. As mesmas ações podem ser feitas na tela do Airflow, com a DAG `simular_vendas`.

**1. Carga incremental.** Cria 50 vendas e altera registros antigos. A segunda carga processa só o que mudou, e o dashboard passa de 6.000 para 6.050 vendas.

```bash
docker compose exec airflow python -m novadrive simular
docker compose exec airflow python -m novadrive pipeline
```

**2. Dado inválido.** Registra uma venda com 30% de desconto, quando o máximo é 5%. O pipeline **deve falhar** em `dbt_build`, e o dashboard continua com a última versão correta.

```bash
docker compose exec airflow python -m novadrive simular --cenario preco_invalido
docker compose exec airflow python -m novadrive pipeline
```

**3. Correção na origem.** Ajusta a venda no PostgreSQL. A carga captura a alteração e o pipeline volta a passar.

```bash
docker compose exec airflow python -m novadrive simular --cenario corrigir
docker compose exec airflow python -m novadrive pipeline
```

Resultado no Airflow, uma coluna por execução. A quarta foi bloqueada pelo teste e a quinta passou após a correção:

![Histórico de execuções no Airflow](docs/imagens/airflow-execucoes.png)

### Testes automáticos

A cada push, o GitHub Actions executa os testes unitários e de integração, sobe o ambiente Docker e repete os três cenários acima. Para rodar os testes em Python 3.13, com o Docker ligado:

```bash
pip install -r requirements-dev.txt
docker compose exec postgres createdb -U novadrive teste
```

```bash
# Linux e macOS
TESTE_DSN=postgresql://novadrive:novadrive@localhost:5433/teste pytest
```

```powershell
# Windows
$env:TESTE_DSN = "postgresql://novadrive:novadrive@localhost:5433/teste"; pytest
```

## Decisões principais

- **Captura de alterações, não só de novas linhas.** A carga usa a data da última mudança. Comparar apenas o maior ID perderia correções em vendas antigas.
- **Carga idempotente.** Os dados entram em lote e um `MERGE` atualiza o stage. Repetir uma execução não duplica nada.
- **Falhar antes de publicar.** O dashboard só é gerado depois dos testes do dbt e da conferência de totais entre origem, stage e fato.
- **Mesmo código em dois bancos.** Uma variável troca DuckDB por Snowflake, então o projeto pode ser avaliado sem custo.

O raciocínio completo, com alternativas e limites, está em [Arquitetura e decisões](docs/arquitetura.md).

## Documentação

- [Arquitetura e decisões](docs/arquitetura.md): fluxo, modelo de dados, qualidade e limitações
- [Guia das ferramentas](docs/ferramentas.md): como cada uma é usada aqui e os cuidados em produção
- [Como adaptar para outro negócio](docs/adaptar.md): passo a passo para reutilizar a estrutura
- [Execução na nuvem](docs/nuvem.md): Snowflake e AWS EC2
- [Solução de problemas](docs/problemas.md)

## Estrutura

```text
dags/              DAGs do Airflow
src/novadrive/     extração, carga, conferência, dashboard e simulador
dbt/               modelos, testes e documentação das transformações
origem/            schema do PostgreSQL
warehouse/         tabelas do stage em DuckDB e Snowflake
tests/             testes unitários e de integração
.github/workflows/ teste de ponta a ponta e publicação da página
```

## Origem do projeto

O ponto de partida foi o **Bootcamp Engenharia de Dados**, do professor Fernando Amaral. Esta versão troca os serviços pagos por equivalentes locais:

| Etapa | No curso | Neste repositório |
|---|---|---|
| Origem | PostgreSQL do curso | PostgreSQL próprio, com dados gerados |
| Servidor do Airflow | AWS EC2 com Ubuntu e Docker | Docker no próprio computador |
| Data warehouse | Snowflake | DuckDB, com Snowflake opcional |
| dbt | Plataforma na nuvem, com *environment* e *job* | dbt Core, executado pelo Airflow |
| Dashboard | Looker Studio | Página HTML gerada pelo pipeline |

A modelagem do curso (staging, dimensões, fato, análises e a regra de preço) foi mantida. Além dela, esta versão acrescenta:

- captura de alterações, carga em lote e `MERGE`, no lugar da inserção linha a linha por maior ID;
- testes de integridade no dbt, conferência de totais e bloqueio de publicação;
- simulador de vendas, testes automatizados e integração contínua.

A empresa, as pessoas e os dados são fictícios.
