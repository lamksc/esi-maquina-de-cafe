"""Regras dos pedidos: criar (RN02, RN03, RN04), consultar e cancelar (RN05).

O pedido coordena três módulos, sempre pelos services deles: produtos (preço e
receita), maquina (estado e crédito) e estoque (ingredientes). Primeiro tudo é
conferido; só depois algo muda, e tudo é gravado num único commit no final.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlmodel import Session

from app.core.relogio import Relogio
from app.core.trava import uma_operacao_por_vez
from app.estoque import service as estoque_service
from app.maquina import service as maquina_service
from app.pedidos import repository
from app.pedidos.erros import PedidoNaoCancelavel, PedidoNaoEncontrado
from app.pedidos.models import Pedido, StatusPedido
from app.produtos import service as produtos_service


@dataclass(frozen=True)
class PedidoConsultado:
    """O pedido como o cliente vê: com o nome da bebida e o status de agora."""

    id: int
    produto_id: int
    produto: str
    acucar_porcoes: int
    preco_centavos: int
    status: StatusPedido
    criado_em: datetime
    previsao_termino: datetime


def status_no_momento(pedido: Pedido, agora: datetime) -> StatusPedido:
    """O banco guarda EM_PREPARO; passado o tempo de preparo, ele já é CONCLUIDO (RN04)."""
    if pedido.status == StatusPedido.EM_PREPARO and agora >= pedido.previsao_termino:
        return StatusPedido.CONCLUIDO
    return pedido.status


def montar_consulta(sessao: Session, pedido: Pedido, agora: datetime) -> PedidoConsultado:
    produto = produtos_service.buscar_bebida(sessao, pedido.produto_id)
    return PedidoConsultado(
        id=pedido.id,
        produto_id=pedido.produto_id,
        produto=produto.nome,
        acucar_porcoes=pedido.acucar_porcoes,
        preco_centavos=pedido.preco_centavos,
        status=status_no_momento(pedido, agora),
        criado_em=pedido.criado_em,
        previsao_termino=pedido.previsao_termino,
    )


@uma_operacao_por_vez
def criar_pedido(
    sessao: Session, relogio: Relogio, produto_id: int, acucar_porcoes: int
) -> tuple[PedidoConsultado, int]:
    """Cria o pedido e devolve (pedido, crédito restante em centavos)."""
    produto = produtos_service.buscar_bebida(sessao, produto_id)  # 404
    maquina_service.verificar_pedido(sessao, relogio, produto.preco_centavos)  # 409, 503, 402
    necessario = produtos_service.ingredientes_do_pedido(sessao, produto_id, acucar_porcoes)
    estoque_service.verificar_estoque(sessao, necessario)  # 409

    # Tudo conferido: daqui para baixo nada mais é recusado.
    agora = relogio.agora()
    termino = agora + timedelta(seconds=produto.preparo_seg)
    credito_restante = maquina_service.iniciar_preparo(
        sessao, relogio, produto.preco_centavos, termino
    )
    estoque_service.consumir(sessao, necessario)
    pedido = Pedido(
        produto_id=produto_id,
        acucar_porcoes=acucar_porcoes,
        preco_centavos=produto.preco_centavos,
        criado_em=agora,
        previsao_termino=termino,
    )
    repository.salvar_pedido(sessao, pedido)
    sessao.commit()
    sessao.refresh(pedido)
    return montar_consulta(sessao, pedido, agora), credito_restante


def buscar_pedido(sessao: Session, pedido_id: int) -> Pedido:
    pedido = repository.buscar_pedido(sessao, pedido_id)
    if pedido is None:
        raise PedidoNaoEncontrado(f"Não existe pedido com id {pedido_id}.")
    return pedido


def consultar_pedido(sessao: Session, relogio: Relogio, pedido_id: int) -> PedidoConsultado:
    return montar_consulta(sessao, buscar_pedido(sessao, pedido_id), relogio.agora())


@uma_operacao_por_vez
def cancelar_pedido(
    sessao: Session, relogio: Relogio, pedido_id: int
) -> tuple[PedidoConsultado, int]:
    """Cancela um pedido em preparo (RN05) e devolve (pedido, crédito em centavos).

    O preço volta para o crédito, mas os ingredientes gastos não voltam ao estoque.
    """
    pedido = buscar_pedido(sessao, pedido_id)
    agora = relogio.agora()
    status = status_no_momento(pedido, agora)
    if status != StatusPedido.EM_PREPARO:
        raise PedidoNaoCancelavel(
            f"Só é possível cancelar pedido EM_PREPARO. Este pedido está {status}."
        )

    credito = maquina_service.cancelar_preparo(sessao, pedido.preco_centavos)
    pedido.status = StatusPedido.CANCELADO
    repository.salvar_pedido(sessao, pedido)
    sessao.commit()
    return montar_consulta(sessao, pedido, agora), credito
