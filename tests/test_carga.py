from datetime import datetime, timedelta

import pytest

from novadrive import carga, origem
from novadrive.dashboard import meses_completos
from novadrive.destinos import abrir_destino, sql_merge
from novadrive.tabelas import TABELAS


def carregar_tudo(postgres, destino):
    return {tabela: carga.carregar(postgres, destino, tabela) for tabela in TABELAS}


def contar(postgres, tabela):
    with postgres.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM {tabela}")
        return cur.fetchone()[0]


def test_carga_inicial_leva_todas_as_linhas(postgres, destino):
    linhas = carregar_tudo(postgres, destino)
    for tabela in TABELAS:
        assert linhas[tabela] == contar(postgres, tabela)
        assert destino.consultar(f"SELECT COUNT(*) FROM stage.{tabela}")[0][0] == linhas[tabela]


def test_repetir_a_carga_nao_duplica(postgres, destino):
    carregar_tudo(postgres, destino)
    antes = destino.consultar("SELECT * FROM stage.vendas ORDER BY id_vendas")
    carregar_tudo(postgres, destino)
    assert destino.consultar("SELECT * FROM stage.vendas ORDER BY id_vendas") == antes


def test_segunda_carga_e_incremental(postgres, destino):
    carregar_tudo(postgres, destino)
    with postgres, postgres.cursor() as cur:
        cur.execute("""INSERT INTO vendas (id_veiculos, id_concessionarias, id_vendedores, id_clientes,
                       valor_pago, data_venda) SELECT id_veiculos, id_concessionarias, id_vendedores,
                       id_clientes, valor_pago, now() FROM vendas LIMIT 3""")
    assert carga.carregar(postgres, destino, "vendas") < 20
    assert destino.consultar("SELECT COUNT(*) FROM stage.vendas")[0][0] == 203


def test_captura_alteracao_de_registro_antigo(postgres, destino):
    carregar_tudo(postgres, destino)
    with postgres, postgres.cursor() as cur:
        cur.execute("UPDATE vendas SET valor_pago = 12345.67 WHERE id_vendas = 1")
    carga.carregar(postgres, destino, "vendas")
    valor = destino.consultar("SELECT valor_pago FROM stage.vendas WHERE id_vendas = 1")[0][0]
    assert float(valor) == 12345.67


def test_captura_transacao_confirmada_com_atraso(postgres, destino):
    carregar_tudo(postgres, destino)
    atrasada = destino.marca_dagua("vendas") - timedelta(minutes=5)
    with postgres, postgres.cursor() as cur:
        cur.execute("""INSERT INTO vendas (id_veiculos, id_concessionarias, id_vendedores, id_clientes, valor_pago,
                       data_venda, data_inclusao) SELECT id_veiculos, id_concessionarias, id_vendedores,
                       id_clientes, valor_pago, %s, %s FROM vendas LIMIT 1""", (atrasada, atrasada))
    carga.carregar(postgres, destino, "vendas")
    assert destino.consultar("SELECT COUNT(*) FROM stage.vendas")[0][0] == 201


def test_preserva_texto_com_virgula_aspas_e_acento(postgres, destino):
    texto = 'Rua "São João", 10\nFundos'
    with postgres, postgres.cursor() as cur:
        cur.execute("UPDATE clientes SET endereco = %s WHERE id_clientes = 1", (texto,))
    carga.carregar(postgres, destino, "clientes")
    assert destino.consultar("SELECT endereco FROM stage.clientes WHERE id_clientes = 1")[0][0] == texto


def test_conferencia_acusa_divergencia(postgres, destino):
    carregar_tudo(postgres, destino)
    destino.consultar("CREATE SCHEMA dw")
    destino.consultar("CREATE TABLE dw.fct_vendas AS SELECT valor_pago AS valor_venda FROM stage.vendas LIMIT 199")
    with pytest.raises(ValueError, match="Divergência"):
        carga.conferir(postgres, destino)


def test_semear_nao_repete_a_carga(postgres):
    assert origem.semear(postgres) is False
    assert contar(postgres, "vendas") == 200


def test_cenario_de_preco_invalido_e_correcao(postgres):
    assert origem.simular(postgres, cenario="preco_invalido") == {"novas": 1, "alteradas": 0}
    assert origem.simular(postgres, cenario="corrigir")["alteradas"] == 1
    assert origem.simular(postgres, cenario="corrigir")["alteradas"] == 0


def test_cenario_desconhecido():
    with pytest.raises(ValueError, match="Cenário desconhecido"):
        origem.simular(None, cenario="outro")


def test_merge_atualiza_tudo_menos_a_chave():
    comando = sql_merge("estados", "lote")
    assert "UPDATE SET estado = novo.estado" in comando
    assert "SET id_estados" not in comando


def test_destino_invalido(monkeypatch):
    monkeypatch.setenv("DESTINO", "outro")
    with pytest.raises(ValueError, match="DESTINO inválido"):
        abrir_destino()


def test_grafico_ignora_meses_parciais():
    meses = [("jan",), ("fev",), ("mar",)]
    assert meses_completos(meses, datetime(2025, 1, 15)) == [("fev",)]
    assert meses_completos(meses, datetime(2025, 1, 1)) == [("jan",), ("fev",)]
