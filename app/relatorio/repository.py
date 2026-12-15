from datetime import datetime, time

from sqlmodel import Session, func, select

from app.pedidos.models import Pedido
from app.produtos.models import Produto


def buscar_bebidas_pedidas(
    sessao: Session,
    inicio: datetime,
    fim: datetime,
    status_ignorado: str,
) -> list[dict]:
    faturamento = func.sum(Pedido.preco_centavos)

    consulta = (
        select(Produto.id, Produto.nome, func.count(Pedido.id), faturamento)
        .select_from(Pedido)
        .join(Produto, Produto.id == Pedido.produto_id)
        .where(
            Pedido.status != status_ignorado,
            Pedido.criado_em >= datetime.combine(inicio, time.min),
            Pedido.criado_em < datetime.combine(fim, time.min),
        )
        .group_by(Produto.id, Produto.nome)
        .order_by(faturamento.desc())
    )

    return [
        {
            "bebida_id": produto_id,
            "nome": nome,
            "quantidade_vendida": quantidade,
            "faturamento_centavos": total,
        }
        for produto_id, nome, quantidade, total in sessao.exec(consulta).all()
    ]
