"""Regra do relatório de vendas (RN12): quantidade e faturamento por período."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlmodel import Session

from app.relatorio import repository
from app.relatorio.erros import PeriodoInvalido
from app.relatorio.repository import VendasDaBebida


@dataclass(frozen=True)
class Relatorio:
    inicio: date
    fim: date
    quantidade_total: int
    faturamento_total_centavos: int
    bebidas: list[VendasDaBebida]


def gerar_relatorio(sessao: Session, inicio: date, fim: date) -> Relatorio:
    """Monta o relatório de inicio a fim, com os dois dias inteiros.

    Um período sem vendas é um relatório válido, com tudo zerado.
    """
    if inicio > fim:
        raise PeriodoInvalido("A data inicial deve ser anterior ou igual à final.")

    desde = datetime.combine(inicio, time.min)
    ate_antes_de = datetime.combine(fim + timedelta(days=1), time.min)  # inclui o último dia
    bebidas = repository.buscar_bebidas_pedidas(sessao, desde, ate_antes_de)

    return Relatorio(
        inicio=inicio,
        fim=fim,
        quantidade_total=sum(bebida.quantidade_vendida for bebida in bebidas),
        faturamento_total_centavos=sum(bebida.faturamento_centavos for bebida in bebidas),
        bebidas=bebidas,
    )
