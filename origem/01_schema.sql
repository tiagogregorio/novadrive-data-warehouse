-- Banco transacional (OLTP) da montadora fictícia NovaDrive.
CREATE TABLE estados (
    id_estados SERIAL PRIMARY KEY,
    estado VARCHAR(100) NOT NULL,
    sigla CHAR(2) NOT NULL UNIQUE,
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

CREATE TABLE cidades (
    id_cidades SERIAL PRIMARY KEY,
    cidade VARCHAR(255) NOT NULL,
    id_estados INTEGER NOT NULL REFERENCES estados,
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

CREATE TABLE concessionarias (
    id_concessionarias SERIAL PRIMARY KEY,
    concessionaria VARCHAR(255) NOT NULL,
    id_cidades INTEGER NOT NULL REFERENCES cidades,
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

CREATE TABLE vendedores (
    id_vendedores SERIAL PRIMARY KEY,
    nome VARCHAR(255) NOT NULL,
    id_concessionarias INTEGER NOT NULL REFERENCES concessionarias,
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

CREATE TABLE clientes (
    id_clientes SERIAL PRIMARY KEY,
    cliente VARCHAR(255) NOT NULL,
    endereco TEXT NOT NULL,
    id_concessionarias INTEGER NOT NULL REFERENCES concessionarias,
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

CREATE TABLE veiculos (
    id_veiculos SERIAL PRIMARY KEY,
    nome VARCHAR(255) NOT NULL,
    tipo VARCHAR(100) NOT NULL,
    valor DECIMAL(10, 2) NOT NULL CHECK (valor > 0),
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

CREATE TABLE vendas (
    id_vendas SERIAL PRIMARY KEY,
    id_veiculos INTEGER NOT NULL REFERENCES veiculos,
    id_concessionarias INTEGER NOT NULL REFERENCES concessionarias,
    id_vendedores INTEGER NOT NULL REFERENCES vendedores,
    id_clientes INTEGER NOT NULL REFERENCES clientes,
    valor_pago DECIMAL(10, 2) NOT NULL CHECK (valor_pago > 0),
    data_venda TIMESTAMPTZ NOT NULL,
    data_inclusao TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_atualizacao TIMESTAMPTZ
);

-- Toda alteração carimba data_atualizacao. É isso que permite a carga incremental.
CREATE FUNCTION carimbar_atualizacao() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.data_atualizacao := clock_timestamp();
    RETURN NEW;
END $$;

DO $$
DECLARE tabela text;
BEGIN
    FOREACH tabela IN ARRAY ARRAY['estados','cidades','concessionarias','vendedores','clientes','veiculos','vendas']
    LOOP
        EXECUTE format('CREATE TRIGGER atualizacao BEFORE UPDATE ON %I
                        FOR EACH ROW EXECUTE FUNCTION carimbar_atualizacao()', tabela);
    END LOOP;
END $$;
