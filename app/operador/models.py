"""Tabela dos tokens de acesso do operador."""

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class TokenOperador(SQLModel, table=True):
    """Um token entregue no login (uma linha por login feito)."""

    __tablename__ = "token_operador"

    id: int | None = Field(default=None, primary_key=True)
    token: str = Field(unique=True)
    # Naive (sem fuso horário) porque o relógio do projeto devolve a hora local sem fuso.
    expira_em: NaiveDatetime
