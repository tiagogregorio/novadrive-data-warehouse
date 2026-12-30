"""Linha de comando: python -m novadrive semear | simular | pipeline"""

import argparse
import os
import sys

import psycopg2

from novadrive import origem
from novadrive.rodar import rodar


def main() -> None:
    parser = argparse.ArgumentParser(prog="novadrive")
    comandos = parser.add_subparsers(dest="comando", required=True)
    comandos.add_parser("semear", help="cria os dados iniciais, se o banco estiver vazio")
    simular = comandos.add_parser("simular", help="cria e altera vendas na origem")
    simular.add_argument("--quantidade", type=int, default=50)
    simular.add_argument("--cenario", choices=origem.CENARIOS, default="normal")
    comandos.add_parser("pipeline", help="executa o pipeline completo")
    args = parser.parse_args()

    if args.comando == "pipeline":
        sys.exit(not rodar("novadrive_pipeline"))
    if args.comando == "simular":
        sys.exit(not rodar("simular_vendas", {"quantidade": args.quantidade, "cenario": args.cenario}))

    conexao = psycopg2.connect(os.environ["ORIGEM_DSN"])
    try:
        print("Dados criados." if origem.semear(conexao) else "O banco já tem dados. Nada a fazer.")
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
