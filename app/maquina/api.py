from decimal import Decimal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.core.dinheiro import centavos_para_reais, reais_para_centavos
from app.core.relogio import RelogioDep
from app.maquina import service
from app.maquina.models import EstadoMaquina

router = APIRouter(tags=["Máquina"])


class StatusResposta(BaseModel):
    estado: EstadoMaquina
    credito: float = Field(description="Crédito atual em reais, por exemplo 3.5 para R$ 3,50")


class CreditoPedido(BaseModel):
    valor: Decimal = Field(
        decimal_places=2,
        description="Valor inserido em reais: 0.50, 1, 2, 5, 10 ou 20",
        examples=[10.00],
    )


class CreditoResposta(BaseModel):
    credito: float = Field(description="Crédito acumulado em reais")


class TrocoResposta(BaseModel):
    valor_devolvido: float = Field(description="Quanto foi devolvido, em reais")
    credito: float = Field(description="Crédito depois do troco (sempre 0)")


@router.get("/status", response_model=StatusResposta)
def consultar_status(sessao: SessaoDep, relogio: RelogioDep) -> StatusResposta:
    maquina = service.consultar_maquina(sessao, relogio)
    return StatusResposta(
        estado=maquina.estado, credito=centavos_para_reais(maquina.credito_centavos)
    )


@router.post("/credito", response_model=CreditoResposta)
def inserir_credito(
    pedido: CreditoPedido, sessao: SessaoDep, relogio: RelogioDep
) -> CreditoResposta:
    credito = service.inserir_credito(sessao, relogio, reais_para_centavos(pedido.valor))
    return CreditoResposta(credito=centavos_para_reais(credito))


@router.post("/troco", response_model=TrocoResposta)
def devolver_troco(sessao: SessaoDep) -> TrocoResposta:
    valor_devolvido = service.devolver_troco(sessao)
    return TrocoResposta(valor_devolvido=centavos_para_reais(valor_devolvido), credito=0.0)
