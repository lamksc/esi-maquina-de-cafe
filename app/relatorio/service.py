from datetime import date, datetime, time, timedelta, timezone

from sqlmodel import Session

from app.core.dinheiro import formatar_reais
from app.core.relogio import Relogio
from app.relatorio import repository
from app.relatorio.erros import PeriodoInvalido, NenhumResultado

STATUS_CANCELADO = "CANCELADO"

def gerar_relatorio(sessao: Session, relogio: Relogio, inicio: datetime, fim: datetime):
    if inicio > fim:
        raise PeriodoInvalido(
            "A data inicial deve ser anterior ou igual à final.")

    bebidas = repository.buscar_bebidas_pedidas(
        sessao, inicio, 
        fim + timedelta(days=1), # inclui o último dia inteiro
        STATUS_CANCELADO
    )

    if not bebidas:
        raise NenhumResultado(
            "Nenhuma venda encontrada no período."
        )

    return {
        "inicio": inicio,
        "fim": fim,
        "faturamento_total_centavos": sum(
            bebida["faturamento_centavos"] for bebida in bebidas
        ),
        "bebidas": bebidas,
    }