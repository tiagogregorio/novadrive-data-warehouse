# Execução na nuvem

O projeto não precisa de nuvem. Este guia mostra como usar os mesmos serviços do curso.

> **Atenção ao custo.** Snowflake e AWS são pagos fora do período de teste. Desligue os recursos ao terminar.

## Snowflake

O pipeline cria o banco `NOVADRIVE`, os schemas e o warehouse `DEFAULT_WH`, X-Small e com pausa após 1 minuto.

1. Copie `.env.example` para `.env` e preencha. O `.env` é ignorado pelo Git.
2. A conta sai do endereço do Snowflake, com `-` no lugar de `/`. Em `app.snowflake.com/abcdefg/xy12345`, use `abcdefg-xy12345`.
3. Reinicie e execute:

```bash
docker compose up --detach
docker compose exec airflow python -m novadrive pipeline
```

Se a conta não permitir login de serviço por senha, use um par de chaves: monte o arquivo da chave privada no contêiner e informe o caminho em `SNOWFLAKE_PRIVATE_KEY_PATH`.

Para voltar ao modo sem custo, remova o `.env` e repita `docker compose up --detach`.

Se o banco já existir com as tabelas do curso, confira antes se o schema `STAGE` tem dados de outra origem. O `MERGE` misturaria os registros. O mais seguro é começar com o banco vazio.

## AWS EC2

1. Crie uma instância Ubuntu com pelo menos **8 GB de memória e 30 GB de disco**. Com os 8 GB de disco padrão, as imagens ocupam tudo e o PostgreSQL não inicia.
2. No security group, libere só a porta 22, e apenas para o seu IP.
3. Instale o Docker, clone o repositório e siga o README.
4. Acesse por um túnel SSH, sem abrir o Airflow para a internet:

```bash
ssh -i chave.pem -L 8080:localhost:8080 -L 8081:localhost:8081 ubuntu@ENDERECO_DA_INSTANCIA
```

Depois, abra `http://localhost:8080` no seu computador.

**Ao terminar:** interromper a instância encerra a cobrança da máquina, mas o disco continua sendo cobrado. Para zerar, encerre a instância e confira se não restaram volumes, snapshots e IPs elásticos.
