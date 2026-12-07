"""Tabela dos pedidos e os status que um pedido pode ter."""

from datetime import datetime
from enum import StrEnum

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
    status: StatusPedido = StatusPedido.EM_PREPARO
    criado_em: datetime
    previsao_termino: datetime  # criado_em + tempo de preparo (RN04)
