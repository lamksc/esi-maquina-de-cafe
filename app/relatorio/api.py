from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import SessaoDep
from app.core.dinheiro import centavos_para_reais
from app.core.relogio import RelogioDep
from app.operador.autenticacao import exigir_operador
from app.relatorio import service

router = APIRouter(prefix="/operador", tags=["Operador"], dependencies=[Depends(exigir_operador)])

class BebidaRelatorio(BaseModel):
    bebida_id: int
    nome: str
    quantidade_vendida: int
    faturamento: Decimal

class RelatorioResposta(BaseModel):
    inicio: date
    fim: date
    faturamento_total: Decimal
    bebidas: list[BebidaRelatorio]

@router.get("/relatorio", response_model=RelatorioResposta)
def gerar_relatorio(
    inicio: date,
    fim: date,
    sessao: SessaoDep,
    relogio:RelogioDep,
) -> RelatorioResposta:
    relatorio = service.gerar_relatorio(sessao, relogio, inicio, fim)
    return RelatorioResposta(
        inicio=relatorio["inicio"],
        fim=relatorio["fim"],
        faturamento_total=centavos_para_reais(relatorio["faturamento_total_centavos"]),
        bebidas=[
            BebidaRelatorio(
                bebida_id=bebida["bebida_id"],
                nome=bebida["nome"],
                quantidade_vendida=bebida["quantidade_vendida"],
                faturamento=centavos_para_reais(bebida["faturamento_centavos"]),
            )
            for bebida in relatorio["bebidas"]
        ],
    )
