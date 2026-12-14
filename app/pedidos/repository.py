from sqlmodel import Session

from app.pedidos.models import Pedido


def salvar_pedido(sessao: Session, pedido: Pedido) -> None:
    sessao.add(pedido)


def buscar_pedido(sessao: Session, pedido_id: int) -> Pedido | None:
    return sessao.get(Pedido, pedido_id)
