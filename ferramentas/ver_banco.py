"""Mostra no terminal o conteúdo das tabelas do banco (só leitura).

Uso (pela raiz do projeto):
    py dev.py db            mostra todas as tabelas
    py dev.py db produto    mostra só as tabelas pedidas
"""

import sys

from sqlalchemy import inspect, text

from app.core import config, database


def imprimir_tabela(conexao, nome: str) -> None:
    linhas = conexao.execute(text(f'SELECT * FROM "{nome}"'))
    colunas = list(linhas.keys())
    valores = [[str(v) for v in linha] for linha in linhas]

    # Largura de cada coluna: o maior texto entre o título e os valores.
    larguras = [max([len(c), *(len(linha[i]) for linha in valores)]) for i, c in enumerate(colunas)]

    print(f"\n== {nome} ({len(valores)} linhas) ==")
    print("  ".join(c.ljust(larguras[i]) for i, c in enumerate(colunas)))
    for linha in valores:
        print("  ".join(v.ljust(larguras[i]) for i, v in enumerate(linha)))


def main() -> int:
    existentes = inspect(database.engine).get_table_names()
    if not existentes:
        print(f"O banco ({config.DATABASE_URL}) ainda não tem tabelas.")
        print("Rode a API uma vez com `py dev.py` para criá-las e preencher os dados iniciais.")
        return 1

    pedidas = sys.argv[1:] or existentes
    desconhecidas = [t for t in pedidas if t not in existentes]
    if desconhecidas:
        print(f"Tabela(s) não encontrada(s): {', '.join(desconhecidas)}")
        print(f"Tabelas existentes: {', '.join(existentes)}")
        return 1

    with database.engine.connect() as conexao:
        for nome in pedidas:
            imprimir_tabela(conexao, nome)
    return 0


if __name__ == "__main__":
    sys.exit(main())
