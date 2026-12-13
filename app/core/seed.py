"""Dados iniciais do banco: cardápio, reservatórios cheios e a máquina.

O seed é idempotente: confere cada tabela e só preenche a que estiver vazia.
Assim, religar a API não zera o crédito, o estoque nem o contador de limpeza.

Como monta o banco inteiro, este arquivo conhece os models de todos os módulos
(é código de montagem da aplicação, como o main.py, e não regra de negócio).
"""

from sqlmodel import Session, select

from app.estoque.models import Item, Reservatorio
from app.maquina.models import Maquina
from app.produtos.models import ItemReceita, Produto

# Cardápio do enunciado, na ordem dos ids 1 a 5:
# (nome, preparo em segundos, preço em centavos, receita)
CARDAPIO = [
    ("Café expresso", 5, 400, {Item.AGUA: 40, Item.CAFE: 8}),
    ("Café longo", 8, 450, {Item.AGUA: 120, Item.CAFE: 8}),
    ("Café com leite", 10, 600, {Item.AGUA: 40, Item.CAFE: 8, Item.LEITE: 150}),
    ("Cappuccino",12,650, {Item.AGUA: 40, Item.CAFE: 8, Item.LEITE: 100, Item.CHOCOLATE: 5}),
    ("Chocolate quente", 12, 700, {Item.AGUA: 50, Item.LEITE: 120, Item.CHOCOLATE: 30}),
]

# Reservatórios do enunciado: item -> (capacidade, nível de alerta)
RESERVATORIOS = {
    Item.AGUA: (2000, 400),
    Item.CAFE: (500, 100),
    Item.LEITE: (1000, 200),
    Item.CHOCOLATE: (400, 80),
    Item.ACUCAR: (300, 60),
    Item.COPO: (50, 10),
}


def popular_banco(sessao: Session) -> None:
    """Preenche as tabelas vazias com os dados iniciais."""
    if sessao.exec(select(Produto)).first() is None:
        for id_produto, (nome, preparo_seg, preco, receita) in enumerate(CARDAPIO, start=1):
            sessao.add(
                Produto(id=id_produto, nome=nome, preparo_seg=preparo_seg, preco_centavos=preco)
            )
            for item, quantidade in receita.items():
                sessao.add(ItemReceita(produto_id=id_produto, item=item, quantidade=quantidade))

    if sessao.exec(select(Reservatorio)).first() is None:
        for item, (capacidade, alerta) in RESERVATORIOS.items():
            # Na primeira vez, todos os reservatórios começam cheios.
            sessao.add(
                Reservatorio(item=item, atual=capacidade, capacidade=capacidade, alerta=alerta)
            )

    if sessao.exec(select(Maquina)).first() is None:
        sessao.add(Maquina())  # PRONTA, crédito 0, contador 0

    sessao.commit()
