# Arquitetura e decisões

## Fluxo

A DAG `novadrive_pipeline` roda uma vez por dia e pode ser disparada manualmente.

| Ordem | Tarefa | O que faz | Se falhar |
|---|---|---|---|
| 1 | `preparar_stage` | Cria as tabelas do stage, se não existirem | Tenta mais 2 vezes |
| 2 | `carregar_<tabela>` (7) | Extrai o que mudou e aplica no stage | Tenta mais 2 vezes |
| 3 | `dbt_build` | Constrói e testa os modelos | Para. Repetir não corrige dado ruim |
| 4 | `conferir_totais` | Compara origem, stage e fato | Para |
| 5 | `publicar_dashboard` e `publicar_dbt_docs` | Atualizam as páginas | Tentam mais 2 vezes |

![Grafo das tarefas no Airflow](imagens/airflow-grafo.png)

O padrão é **ELT**: o dado chega cru ao warehouse e só depois é transformado, com SQL, dentro dele.

## Camadas

| Camada | Schema | Materialização | Conteúdo |
|---|---|---|---|
| Stage | `stage` | tabelas | Cópia da origem, sem regra de negócio |
| Staging | `dw` (`stg_*`) | views | Padronização de nomes, textos e tipos |
| Dimensões e fato | `dw` (`dim_*`, `fct_*`) | tabelas e incremental | Modelo dimensional |
| Análises | `dw` (`analise_*`) | tabelas | Agregações prontas para consumo |

![Linhagem dos modelos](imagens/linhagem-dbt.png)

## Modelo de dados

O **grão** de `fct_vendas` é uma venda de um veículo. A geografia fica normalizada (concessionária, cidade, estado), o que torna essa parte um modelo *snowflake*. As demais dimensões se ligam direto ao fato, como em um modelo estrela.

```mermaid
erDiagram
    fct_vendas }o--|| dim_veiculos : veiculo_id
    fct_vendas }o--|| dim_clientes : cliente_id
    fct_vendas }o--|| dim_vendedores : vendedor_id
    fct_vendas }o--|| dim_concessionarias : concessionaria_id
    dim_concessionarias }o--|| dim_cidades : cidade_id
    dim_cidades }o--|| dim_estados : estado_id
```

## Decisões

### Carga incremental pela data de mudança

O critério é `COALESCE(data_atualizacao, data_inclusao)`, e um gatilho no PostgreSQL preenche `data_atualizacao` a cada `UPDATE`.

- **Alternativa descartada, maior ID:** é mais simples, mas não enxerga alterações em linhas antigas.
- **Alternativa mais robusta, CDC** (leitura do log do banco, com Debezium, por exemplo): captura até exclusões, mas exige mais infraestrutura do que este volume justifica.

A marca d'água é lida do próprio stage. Assim, não há um controle separado que possa ficar fora de sincronia com os dados.

### Janela de sobreposição

Uma transação pode ser confirmada depois de outra que começou mais tarde. Se a carga lesse só o que é posterior à última marca, essa linha se perderia. Por isso, cada carga relê os 10 minutos anteriores, e o fato relê 1 dia. O `MERGE` absorve as repetições.

### Lote e MERGE

A extração usa `COPY` do PostgreSQL para CSV. O arquivo entra numa tabela temporária e um `MERGE` atualiza o stage dentro de uma transação. Em bancos analíticos, inserir linha a linha é lento e, no Snowflake, mantém o warehouse ligado por mais tempo.

### DuckDB como padrão, Snowflake como opção

Os dois são analíticos e colunares, com SQL parecido. O DuckDB roda dentro do processo e não custa nada, o que permite que qualquer pessoa avalie o projeto. A diferença de sintaxe encontrada, `INITCAP`, é resolvida por uma macro do dbt.

O DuckDB aceita um único processo de escrita por vez. Por isso a DAG usa `max_active_tasks=1`, limite que pode subir com o Snowflake.

### Dashboard estático

A página não consulta o banco: recebe os dados já agregados quando é gerada. Isso evita disputa pelo arquivo do DuckDB e permite hospedagem gratuita. Em troca, não há filtros sobre o dado bruto. Para exploração livre, o caminho seria uma ferramenta de BI, como o Looker Studio usado no curso.

## Qualidade dos dados

| Controle | O que garante |
|---|---|
| Chaves e restrições no PostgreSQL | A origem não aceita venda sem cliente ou com valor negativo |
| `unique` e `not_null` no dbt | Nenhuma chave repetida ou vazia no modelo |
| `relationships` no dbt | Toda venda aponta para dimensões existentes |
| `venda_dentro_da_faixa_de_preco` | Valor pago entre 95% e 100% do sugerido |
| `conferir_totais` | Quantidade igual na origem, no stage e no fato, e mesma soma no stage e no fato |

Quando um teste falha, o fato já contém a linha inválida, mas as tabelas de análise e o dashboard mantêm a última versão correta.

## Limitações conhecidas

- **Exclusões** na origem não são propagadas. A conferência de totais acusa a diferença, mas a correção é manual.
- **Histórico de preços** não é mantido. Se o valor sugerido de um veículo mudar, vendas antigas serão comparadas ao preço novo. A solução é um *snapshot* do dbt (dimensão SCD tipo 2).
- **Alertas** não estão configurados. Em produção, uma falha deve notificar a equipe.
- **O destino Snowflake** não faz parte dos testes automáticos, porque exigiria uma conta paga.
