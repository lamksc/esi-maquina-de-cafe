from datetime import UTC, date, datetime

import pytest

from app.relatorio import service

STATUS_CONCLUIDO = "CONCLUIDO"
STATUS_CANCELADO = "CANCELADO"
AGORA = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)


class RelogioFalso:
    def agora(self):  # AJUSTE para o nome do método do seu Relogio
        return AGORA


@pytest.fixture
def repositorio_falso(monkeypatch):
    """Substitui a consulta e guarda os argumentos recebidos."""
    falso = {"linhas": [], "chamada": None}

    def buscar_bebidas_pedidas(sessao, inicio, fim_exclusivo, status_ignorado):
        falso["chamada"] = (inicio, fim_exclusivo, status_ignorado)
        return falso["linhas"]

    monkeypatch.setattr(service.repository, "buscar_bebidas_pedidas", buscar_bebidas_pedidas)
    return falso


def linha(bebida_id, quantidade, faturamento):
    return {
        "bebida_id": bebida_id,
        "nome": f"Bebida {bebida_id}",
        "quantidade_vendida": quantidade,
        "faturamento_centavos": faturamento,
    }


def gerar(inicio, fim):
    return service.gerar_relatorio(None, RelogioFalso(), inicio, fim)


def test_unidade_soma_o_faturamento_total(repositorio_falso):
    repositorio_falso["linhas"] = [linha(1, 2, 700), linha(2, 1, 600)]

    relatorio = gerar(date(2026, 12, 1), date(2026, 12, 10))

    assert relatorio["faturamento_total_centavos"] == 1300
    assert relatorio["bebidas"] == repositorio_falso["linhas"]


def test_unidade_inclui_o_ultimo_dia_e_ignora_cancelados(repositorio_falso):
    repositorio_falso["linhas"] = [linha(1, 1, 350)]

    gerar(date(2026, 12, 1), date(2026, 12, 10))

    assert repositorio_falso["chamada"] == (
        date(2026, 12, 1),
        date(2026, 12, 11),
        STATUS_CANCELADO,
    )


def test_unidade_relatorio_vazio_dispara_erro(repositorio_falso):
    with pytest.raises(service.NenhumResultado):
        gerar(date(2026, 12, 1), date(2026, 12, 10))


def test_unidade_periodo_invertido_dispara_erro(repositorio_falso):
    with pytest.raises(service.PeriodoInvalido):
        gerar(date(2026, 12, 10), date(2026, 12, 1))

    assert repositorio_falso["chamada"] is None
