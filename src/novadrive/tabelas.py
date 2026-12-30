"""Contrato das tabelas: o que é extraído da origem e gravado no stage."""

AUDITORIA = ("data_inclusao", "data_atualizacao")
COLUNAS_DE_DATA = {"data_venda", *AUDITORIA}

TABELAS = {
    "estados": ("id_estados", "estado", "sigla", *AUDITORIA),
    "cidades": ("id_cidades", "cidade", "id_estados", *AUDITORIA),
    "concessionarias": ("id_concessionarias", "concessionaria", "id_cidades", *AUDITORIA),
    "vendedores": ("id_vendedores", "nome", "id_concessionarias", *AUDITORIA),
    "clientes": ("id_clientes", "cliente", "endereco", "id_concessionarias", *AUDITORIA),
    "veiculos": ("id_veiculos", "nome", "tipo", "valor", *AUDITORIA),
    "vendas": (
        "id_vendas", "id_veiculos", "id_concessionarias", "id_vendedores", "id_clientes",
        "valor_pago", "data_venda", *AUDITORIA,
    ),
}


def chave(tabela: str) -> str:
    return TABELAS[tabela][0]
