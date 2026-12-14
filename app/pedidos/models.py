"""Tabela dos pedidos e os status que um pedido pode ter."""

from enum import StrEnum

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class StatusPedido(StrEnum):
    EM_PREPARO = "EM_PREPARO"
    CONCLUIDO = "CONCLUIDO"
    CANCELADO = "CANCELADO"


class Pedido(SQLModel, table=True):
    """Um pedido feito na máquina (uma linha por pedido)."""

    id: int | None = Field(default=None, primary_key=True)
    produto_id: int = Field(foreign_key="produto.id")
    acucar_porcoes: int  # de 0 a 3, 5 g cada
    # Preço pago na hora do pedido: se o operador mudar o preço depois,
    # o relatório (RN12) continua com o valor que o cliente pagou.
    preco_centavos: int
    # Só guarda EM_PREPARO ou CANCELADO. O CONCLUIDO é calculado na consulta,
    # comparando previsao_termino com a hora atual (RN04): veja pedidos/service.py.
    status: StatusPedido = StatusPedido.EM_PREPARO
    # Naive (sem fuso horário), como em operador/models.py: o relógio devolve a hora local.
    criado_em: NaiveDatetime
    previsao_termino: NaiveDatetime  # criado_em + tempo de preparo (RN04)
