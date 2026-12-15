from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Path, status
from pydantic import BaseModel, Field

from app.core.database import MAIOR_ID, SessaoDep
from app.core.dinheiro import centavos_para_reais
from app.core.relogio import RelogioDep
from app.pedidos import service
from app.pedidos.models import StatusPedido

router = APIRouter(prefix="/pedidos", tags=["Pedidos"])

# Id de pedido na rota: de 1 até o maior inteiro que o banco guarda.
PedidoId = Annotated[int, Path(ge=1, le=MAIOR_ID, description="Id do pedido")]


class NovoPedido(BaseModel):
    # strict: só número inteiro do JSON; true, "1" e 1.0 respondem 400.
    produto_id: int = Field(
        ge=1, le=MAIOR_ID, strict=True, description="Id da bebida, de GET /produtos", examples=[4]
    )
    acucar: int = Field(
        ge=0, le=3, strict=True, description="Porções de açúcar, de 0 a 3 (5 g cada)"
    )


class PedidoResposta(BaseModel):
    id: int
    produto_id: int
    produto: str = Field(description="Nome da bebida")
    acucar: int = Field(description="Porções de açúcar")
    status: StatusPedido = Field(description="Calculado na hora da consulta")
    preco: float = Field(description="Preço pago, em reais")
    criado_em: datetime
    previsao_termino: datetime


class PedidoComCreditoResposta(PedidoResposta):
    credito: float = Field(description="Crédito da máquina depois da operação, em reais")


def para_resposta(pedido: service.PedidoConsultado) -> PedidoResposta:
    return PedidoResposta(
        id=pedido.id,
        produto_id=pedido.produto_id,
        produto=pedido.produto,
        acucar=pedido.acucar_porcoes,
        status=pedido.status,
        preco=centavos_para_reais(pedido.preco_centavos),
        criado_em=pedido.criado_em,
        previsao_termino=pedido.previsao_termino,
    )


def com_credito(pedido: service.PedidoConsultado, credito: int) -> PedidoComCreditoResposta:
    return PedidoComCreditoResposta(
        **para_resposta(pedido).model_dump(), credito=centavos_para_reais(credito)
    )


@router.post(
    "", response_model=PedidoComCreditoResposta, status_code=status.HTTP_201_CREATED
)
def criar_pedido(
    novo: NovoPedido, sessao: SessaoDep, relogio: RelogioDep
) -> PedidoComCreditoResposta:
    pedido, credito = service.criar_pedido(sessao, relogio, novo.produto_id, novo.acucar)
    return com_credito(pedido, credito)


@router.get("/{pedido_id}", response_model=PedidoResposta)
def consultar_pedido(
    pedido_id: PedidoId, sessao: SessaoDep, relogio: RelogioDep
) -> PedidoResposta:
    return para_resposta(service.consultar_pedido(sessao, relogio, pedido_id))


@router.post("/{pedido_id}/cancelar", response_model=PedidoComCreditoResposta)
def cancelar_pedido(
    pedido_id: PedidoId, sessao: SessaoDep, relogio: RelogioDep
) -> PedidoComCreditoResposta:
    pedido, credito = service.cancelar_pedido(sessao, relogio, pedido_id)
    return com_credito(pedido, credito)
