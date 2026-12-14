"""Conversões de dinheiro: o banco guarda centavos inteiros, a API fala em reais."""

from decimal import Decimal


def centavos_para_reais(centavos: int) -> float:
    return centavos / 100


def reais_para_centavos(reais: Decimal) -> int:
    return int(reais * 100)


def recusar_texto(valor: object) -> object:
    """Para valores em reais vindos do JSON: aceita 6.50, mas não "6.50".

    O Decimal do Pydantic aceita texto mesmo em modo strict, então a recusa é aqui.
    Uso: Annotated[Decimal, BeforeValidator(recusar_texto)].
    """
    if isinstance(valor, str):
        raise ValueError("deve ser um número, e não texto")
    return valor


def formatar_reais(centavos: int) -> str:
    sinal = "-" if centavos < 0 else ""
    reais, resto = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais},{resto:02d}"
