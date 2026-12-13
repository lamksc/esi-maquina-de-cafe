"""Conversões de dinheiro: o banco guarda centavos inteiros, a API fala em reais."""

from decimal import Decimal


def centavos_para_reais(centavos: int) -> float:
    return centavos / 100


def reais_para_centavos(reais: Decimal) -> int:
    return int(reais * 100)


def formatar_reais(centavos: int) -> str:
    sinal = "-" if centavos < 0 else ""
    reais, resto = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais},{resto:02d}"
