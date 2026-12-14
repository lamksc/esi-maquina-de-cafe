from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.core.erros import respostas_de_erro
from app.core.relogio import RelogioDep
from app.estoque import service
from app.estoque.models import Item
from app.operador.autenticacao import exigir_operador

router = APIRouter(
    prefix="/operador/estoque",
    tags=["Operador"],
    dependencies=[Depends(exigir_operador)],
    responses=respostas_de_erro({401: "Token ausente, inválido ou expirado"}),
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
    # strict: só número inteiro do JSON; true, "10" e 10.0 respondem 400.
    quantidade: int = Field(
        gt=0, strict=True, description="Quanto acrescentar (ml, g ou unidades)"
    )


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


@router.post(
    "/reabastecer",
    response_model=ReservatorioResposta,
    responses=respostas_de_erro(
        {
            400: "Dados inválidos: item inexistente ou quantidade que não é inteiro maior que 0",
            409: "A máquina não está em MANUTENCAO (RN09)",
            422: "O reabastecimento passaria da capacidade do reservatório (RN09)",
        }
    ),
)
def reabastecer(
    pedido: Reabastecimento, sessao: SessaoDep, relogio: RelogioDep
) -> ReservatorioResposta:
    nivel = service.reabastecer(sessao, relogio, pedido.item, pedido.quantidade)
    return para_resposta(nivel)
