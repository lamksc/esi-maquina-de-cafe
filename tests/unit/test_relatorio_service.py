"""Regras do relatório de vendas (RN12), com a consulta ao banco trocada por uma falsa."""

from datetime import date, datetime

import pytest

from app.relatorio import service
from app.relatorio.erros import PeriodoInvalido
from app.relatorio.repository import VendasDaBebida


@pytest.fixture
def repositorio_falso(monkeypatch):
    """Substitui a consulta e guarda os argumentos recebidos."""
    falso = {"linhas": [], "chamada": None}

    def buscar_bebidas_pedidas(_sessao, desde, ate_antes_de):
        falso["chamada"] = (desde, ate_antes_de)
        return falso["linhas"]

    monkeypatch.setattr(service.repository, "buscar_bebidas_pedidas", buscar_bebidas_pedidas)
    return falso


def linha(bebida_id, quantidade, faturamento_centavos):
    return VendasDaBebida(bebida_id, f"Bebida {bebida_id}", quantidade, faturamento_centavos)


def test_soma_quantidade_e_faturamento_das_bebidas(repositorio_falso):
    repositorio_falso["linhas"] = [linha(1, 2, 700), linha(2, 1, 600)]

    relatorio = service.gerar_relatorio(None, date(2026, 12, 1), date(2026, 12, 10))

    assert relatorio.quantidade_total == 3
    assert relatorio.faturamento_total_centavos == 1300
    assert relatorio.bebidas == repositorio_falso["linhas"]


def test_consulta_do_inicio_do_primeiro_dia_ao_fim_do_ultimo(repositorio_falso):
    service.gerar_relatorio(None, date(2026, 12, 1), date(2026, 12, 10))

    assert repositorio_falso["chamada"] == (datetime(2026, 12, 1), datetime(2026, 12, 11))


def test_um_dia_so_quando_inicio_e_fim_sao_iguais(repositorio_falso):
    service.gerar_relatorio(None, date(2026, 12, 1), date(2026, 12, 1))

    assert repositorio_falso["chamada"] == (datetime(2026, 12, 1), datetime(2026, 12, 2))


def test_periodo_sem_vendas_fica_zerado(repositorio_falso):
    relatorio = service.gerar_relatorio(None, date(2026, 12, 1), date(2026, 12, 10))

    assert relatorio.quantidade_total == 0
    assert relatorio.faturamento_total_centavos == 0
    assert relatorio.bebidas == []


def test_inicio_depois_do_fim_dispara_erro_sem_consultar(repositorio_falso):
    with pytest.raises(PeriodoInvalido):
        service.gerar_relatorio(None, date(2026, 12, 10), date(2026, 12, 1))

    assert repositorio_falso["chamada"] is None
