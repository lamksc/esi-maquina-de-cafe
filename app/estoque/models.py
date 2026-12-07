"""Tabela dos reservatórios e a lista de itens que a máquina guarda."""

from enum import StrEnum

from sqlmodel import Field, SQLModel


class Item(StrEnum):
    """Os itens do estoque. As receitas usam os mesmos nomes."""

    AGUA = "agua"  # ml
    CAFE = "cafe"  # g
    LEITE = "leite"  # ml
    CHOCOLATE = "chocolate"  # g
    ACUCAR = "acucar"  # g
    COPO = "copo"  # unidades


class Reservatorio(SQLModel, table=True):
    """Um reservatório da máquina (6 linhas, uma por item)."""

    id: int | None = Field(default=None, primary_key=True)
    item: Item = Field(unique=True)
    atual: int  # quanto tem agora
    capacidade: int  # máximo que cabe (RN09)
    alerta: int  # abaixo disso, o nível é considerado baixo
