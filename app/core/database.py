"""Ligação com o banco de dados: conexão, criação das tabelas e sessão."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

from app.core import config

# A conexão com o banco, criada uma única vez.
# check_same_thread=False: o FastAPI pode atender requisições em threads diferentes,
# e por padrão o SQLite só aceita a thread que abriu a conexão.
engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})


def criar_tabelas() -> None:
    """Cria no banco as tabelas dos models que ainda não existem."""
    SQLModel.metadata.create_all(engine)


def obter_sessao() -> Iterator[Session]:
    """Entrega uma sessão nova para cada requisição e a fecha no final.

    Quem confirma as alterações (commit) é o service, ao terminar a operação.
    Se der erro antes disso, nada é confirmado e a sessão é descartada.
    """
    with Session(engine) as sessao:
        yield sessao


SessaoDep = Annotated[Session, Depends(obter_sessao)]
