CREATE DATABASE IF NOT EXISTS novadrive;
CREATE SCHEMA IF NOT EXISTS novadrive.stage;

-- X-Small e pausa após 1 minuto: o warehouse só consome créditos enquanto está ligado.
CREATE WAREHOUSE IF NOT EXISTS default_wh
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE;

USE SCHEMA novadrive.stage;

CREATE TABLE IF NOT EXISTS estados (
    id_estados INTEGER NOT NULL,
    estado VARCHAR(100) NOT NULL,
    sigla VARCHAR(2) NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS cidades (
    id_cidades INTEGER NOT NULL,
    cidade VARCHAR(255) NOT NULL,
    id_estados INTEGER NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS concessionarias (
    id_concessionarias INTEGER NOT NULL,
    concessionaria VARCHAR(255) NOT NULL,
    id_cidades INTEGER NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS vendedores (
    id_vendedores INTEGER NOT NULL,
    nome VARCHAR(255) NOT NULL,
    id_concessionarias INTEGER NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS clientes (
    id_clientes INTEGER NOT NULL,
    cliente VARCHAR(255) NOT NULL,
    endereco VARCHAR NOT NULL,
    id_concessionarias INTEGER NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS veiculos (
    id_veiculos INTEGER NOT NULL,
    nome VARCHAR(255) NOT NULL,
    tipo VARCHAR(100) NOT NULL,
    valor DECIMAL(10, 2) NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS vendas (
    id_vendas INTEGER NOT NULL,
    id_veiculos INTEGER NOT NULL,
    id_concessionarias INTEGER NOT NULL,
    id_vendedores INTEGER NOT NULL,
    id_clientes INTEGER NOT NULL,
    valor_pago DECIMAL(10, 2) NOT NULL,
    data_venda TIMESTAMP_LTZ NOT NULL,
    data_inclusao TIMESTAMP_LTZ NOT NULL,
    data_atualizacao TIMESTAMP_LTZ
);
