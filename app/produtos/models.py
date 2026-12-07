"""Tabelas do cardápio: as bebidas e as receitas de cada uma."""

from sqlmodel import Field, SQLModel

from app.estoque.models import Item


class Produto(SQLModel, table=True):
    """Uma bebida do cardápio (5 linhas, ids 1 a 5 na ordem do enunciado)."""

    id: int | None = Field(default=None, primary_key=True)
    nome: str
    preparo_seg: int  # tempo de preparo simulado
    preco_centavos: int  # dinheiro sempre em centavos


class ItemReceita(SQLModel, table=True):
    """Quanto de um item uma bebida usa (uma linha por ingrediente da bebida).

    O açúcar e o copo não entram aqui: o açúcar depende da escolha do cliente
    e o copo é sempre 1 por bebida.
    """

    __tablename__ = "receita"

    id: int | None = Field(default=None, primary_key=True)
    produto_id: int = Field(foreign_key="produto.id")
    item: Item
    quantidade: int
