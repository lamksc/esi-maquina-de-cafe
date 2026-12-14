from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.core.relogio import RelogioDep
from app.estoque import service
from app.estoque.models import Item
from app.operador.autenticacao import exigir_operador

router = APIRouter(
    prefix="/operador/estoque", tags=["Operador"], dependencies=[Depends(exigir_operador)]
)


class ReservatorioResposta(BaseModel):
    item: Item
    atual: int = Field(description="Quanto tem agora (ml, g ou unidades)")
    capacidade: int = Field(description="Máximo que cabe")
    alerta: int = Field(description="Abaixo disso, o nível é considerado baixo")
    nivel_baixo: bool = Field(description="Se atual está abaixo do alerta")


class EstoqueResposta(BaseModel):
    reservatorios: list[ReservatorioResposta]


class Reabastecimento(BaseModel):
    item: Item = Field(examples=[Item.AGUA])
    quantidade: int = Field(gt=0, description="Quanto acrescentar (ml, g ou unidades)")


def para_resposta(nivel: service.NivelDoReservatorio) -> ReservatorioResposta:
    return ReservatorioResposta(
        item=nivel.item,
        atual=nivel.atual,
        capacidade=nivel.capacidade,
        alerta=nivel.alerta,
        nivel_baixo=nivel.nivel_baixo,
    )


@router.get("", response_model=EstoqueResposta)
def consultar_estoque(sessao: SessaoDep) -> EstoqueResposta:
    return EstoqueResposta(
        reservatorios=[para_resposta(nivel) for nivel in service.consultar_niveis(sessao)]
    )


@router.post("/reabastecer", response_model=ReservatorioResposta)
def reabastecer(
    pedido: Reabastecimento, sessao: SessaoDep, relogio: RelogioDep
) -> ReservatorioResposta:
    nivel = service.reabastecer(sessao, relogio, pedido.item, pedido.quantidade)
    return para_resposta(nivel)
