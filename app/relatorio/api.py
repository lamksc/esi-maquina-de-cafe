from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.core.dinheiro import centavos_para_reais
from app.core.erros import respostas_de_erro
from app.operador.autenticacao import exigir_operador
from app.relatorio import service

router = APIRouter(
    prefix="/operador",
    tags=["Operador"],
    dependencies=[Depends(exigir_operador)],
    responses=respostas_de_erro({401: "Token ausente, inválido ou expirado"}),
)


class BebidaRelatorio(BaseModel):
    bebida_id: int
    nome: str
    quantidade_vendida: int
    faturamento: float = Field(description="Soma do que foi pago pela bebida, em reais")


class RelatorioResposta(BaseModel):
    inicio: date
    fim: date
    quantidade_total: int = Field(description="Bebidas vendidas no período (sem os cancelados)")
    faturamento_total: float = Field(description="Faturamento do período, em reais")
    bebidas: list[BebidaRelatorio] = Field(description="Da que mais faturou para a que menos")


@router.get(
    "/relatorio",
    response_model=RelatorioResposta,
    responses=respostas_de_erro(
        {400: "Data em formato errado (use AAAA-MM-DD) ou início depois do fim"}
    ),
)
def gerar_relatorio(inicio: date, fim: date, sessao: SessaoDep) -> RelatorioResposta:
    """Vendas e faturamento do período, com os dois dias inclusos (RN12)."""
    relatorio = service.gerar_relatorio(sessao, inicio, fim)
    return RelatorioResposta(
        inicio=relatorio.inicio,
        fim=relatorio.fim,
        quantidade_total=relatorio.quantidade_total,
        faturamento_total=centavos_para_reais(relatorio.faturamento_total_centavos),
        bebidas=[
            BebidaRelatorio(
                bebida_id=bebida.bebida_id,
                nome=bebida.nome,
                quantidade_vendida=bebida.quantidade_vendida,
                faturamento=centavos_para_reais(bebida.faturamento_centavos),
            )
            for bebida in relatorio.bebidas
        ],
    )
