from decimal import Decimal
from enum import StrEnum

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.core.dinheiro import centavos_para_reais, reais_para_centavos
from app.core.erros import respostas_de_erro
from app.core.relogio import RelogioDep
from app.maquina import service
from app.maquina.models import EstadoMaquina, Maquina
from app.operador.autenticacao import exigir_operador

router = APIRouter(tags=["Máquina"])
router_operador = APIRouter(
    prefix="/operador",
    tags=["Operador"],
    dependencies=[Depends(exigir_operador)],
    responses=respostas_de_erro({401: "Token ausente, inválido ou expirado"}),
)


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


class AcaoManutencao(StrEnum):
    ENTRAR = "entrar"
    SAIR = "sair"


class PedidoDeManutencao(BaseModel):
    acao: AcaoManutencao = Field(examples=[AcaoManutencao.ENTRAR])


class MaquinaDoOperadorResposta(BaseModel):
    estado: EstadoMaquina
    preparos_desde_limpeza: int = Field(description="Preparos concluídos desde a última limpeza")
    limpeza_pendente: bool = Field(description="Se já chegou aos 30 preparos sem limpeza (RN07)")


def para_resposta_do_operador(maquina: Maquina) -> MaquinaDoOperadorResposta:
    return MaquinaDoOperadorResposta(
        estado=maquina.estado,
        preparos_desde_limpeza=maquina.preparos_desde_limpeza,
        limpeza_pendente=service.limpeza_pendente(maquina),
    )


@router_operador.post(
    "/manutencao",
    response_model=MaquinaDoOperadorResposta,
    responses=respostas_de_erro(
        {
            400: 'Ação diferente de "entrar" ou "sair"',
            409: "Entrar com a máquina preparando ou já em MANUTENCAO, "
            "ou sair com ela fora de MANUTENCAO (RN08)",
        }
    ),
)
def manutencao(
    pedido: PedidoDeManutencao, sessao: SessaoDep, relogio: RelogioDep
) -> MaquinaDoOperadorResposta:
    if pedido.acao == AcaoManutencao.ENTRAR:
        maquina = service.entrar_em_manutencao(sessao, relogio)
    else:
        maquina = service.sair_da_manutencao(sessao, relogio)
    return para_resposta_do_operador(maquina)


@router_operador.post(
    "/limpeza",
    response_model=MaquinaDoOperadorResposta,
    responses=respostas_de_erro({409: "A máquina não está em MANUTENCAO (RN07)"}),
)
def limpeza(sessao: SessaoDep, relogio: RelogioDep) -> MaquinaDoOperadorResposta:
    return para_resposta_do_operador(service.registrar_limpeza(sessao, relogio))
