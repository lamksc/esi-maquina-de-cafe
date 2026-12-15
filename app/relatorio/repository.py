"""Consulta das vendas por período (só leitura, nas tabelas pedido e produto)."""

from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session, func, select

from app.pedidos.models import Pedido, StatusPedido
from app.produtos.models import Produto


@dataclass(frozen=True)
class VendasDaBebida:
    bebida_id: int
    nome: str
    quantidade_vendida: int
    faturamento_centavos: int


def buscar_bebidas_pedidas(
    sessao: Session, desde: datetime, ate_antes_de: datetime
) -> list[VendasDaBebida]:
    """Agrupa por bebida os pedidos feitos em [desde, ate_antes_de), sem os cancelados.

    Usa o preço gravado no pedido, e não o preço atual da bebida (RN12).
    """
    faturamento = func.sum(Pedido.preco_centavos)
    consulta = (
        select(Produto.id, Produto.nome, func.count(Pedido.id), faturamento)
        .select_from(Pedido)
        .join(Produto, Produto.id == Pedido.produto_id)
        .where(
            Pedido.status != StatusPedido.CANCELADO,
            Pedido.criado_em >= desde,
            Pedido.criado_em < ate_antes_de,
        )
        .group_by(Produto.id, Produto.nome)
        .order_by(faturamento.desc(), Produto.id)
    )
    return [
        VendasDaBebida(produto_id, nome, quantidade, total)
        for produto_id, nome, quantidade, total in sessao.exec(consulta).all()
    ]
