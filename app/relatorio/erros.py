"""Erros do relatório de vendas."""

from app.core.erros import DadosInvalidos


class PeriodoInvalido(DadosInvalidos):
    codigo = "PERIODO_INVALIDO"
