"""Tabela da máquina e os estados em que ela pode estar."""

from enum import StrEnum

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class EstadoMaquina(StrEnum):
    PRONTA = "PRONTA"
    PREPARANDO = "PREPARANDO"
    AGUARDANDO_LIMPEZA = "AGUARDANDO_LIMPEZA"
    MANUTENCAO = "MANUTENCAO"


class Maquina(SQLModel, table=True):
    """A máquina (uma linha só): estado, crédito atual e contador de limpeza."""

    id: int | None = Field(default=None, primary_key=True)
    estado: EstadoMaquina = EstadoMaquina.PRONTA
    credito_centavos: int = 0
    preparos_desde_limpeza: int = 0  # ao chegar a 30, exige limpeza (RN07)
    # Quando o preparo atual termina (só preenchido em PREPARANDO). Com ele a
    # máquina sabe sozinha que voltou a PRONTA, sem timer e sem ler os pedidos (RN04).
    preparo_termina_em: NaiveDatetime | None = None
