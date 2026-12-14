from decimal import Decimal

import pytest

from app.core.dinheiro import (
    centavos_para_reais,
    formatar_reais,
    reais_para_centavos,
    recusar_texto,
)


def test_centavos_para_reais():
    assert centavos_para_reais(350) == 3.5


def test_reais_para_centavos_sem_erro_de_arredondamento():
    assert reais_para_centavos(Decimal("0.50")) == 50
    assert reais_para_centavos(Decimal("19.99")) == 1999


def test_formatar_reais_usa_virgula_e_dois_digitos():
    assert formatar_reais(350) == "R$ 3,50"
    assert formatar_reais(5000) == "R$ 50,00"
    assert formatar_reais(5) == "R$ 0,05"


def test_formatar_reais_negativo():
    assert formatar_reais(-50) == "-R$ 0,50"


@pytest.mark.parametrize("valor", [6.5, 7, Decimal("6.50")])
def test_recusar_texto_deixa_passar_numeros(valor):
    assert recusar_texto(valor) == valor


def test_recusar_texto_recusa_texto():
    with pytest.raises(ValueError, match="texto"):
        recusar_texto("6.50")
