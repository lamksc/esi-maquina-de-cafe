"""Peças de teste (fixtures) disponíveis para todos os testes.

Cada teste ganha um banco SQLite novo, em memória, já com as tabelas e o seed.
Nenhum teste enxerga o que outro gravou, e o maquina.db de verdade nunca é tocado.

Fixtures:
    engine              o banco em memória do teste
    sessao              uma sessão nesse banco (para testes de unidade)
    relogio             um RelogioFalso, que o teste adianta com relogio.avancar(segundos)
    cliente             a API real, usando o banco em memória e o relógio falso
    cabecalho_operador  faz login no cliente e devolve {"Authorization": "Bearer <token>"}
"""

from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core import config
from app.core.database import obter_sessao
from app.core.relogio import obter_relogio
from app.core.seed import popular_banco
from app.main import app


class RelogioFalso:
    """Relógio parado, que só anda quando o teste manda."""

    def __init__(self, inicio: datetime) -> None:
        self.momento = inicio

    def agora(self) -> datetime:
        return self.momento

    def avancar(self, segundos: float) -> None:
        self.momento += timedelta(seconds=segundos)


@pytest.fixture
def engine():
    # "sqlite://" sem arquivo = banco em memória. O StaticPool faz todas as
    # conexões usarem o mesmo banco (sem ele, cada conexão veria um banco vazio).
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)  # o import do app.main já registrou os models
    with Session(engine) as sessao:
        popular_banco(sessao)
    yield engine
    engine.dispose()


@pytest.fixture
def sessao(engine) -> Iterator[Session]:
    with Session(engine) as sessao:
        yield sessao


@pytest.fixture
def relogio() -> RelogioFalso:
    return RelogioFalso(datetime(2026, 3, 10, 14, 30, 0))


@pytest.fixture
def cliente(engine, relogio) -> Iterator[TestClient]:
    def sessao_de_teste() -> Iterator[Session]:
        with Session(engine) as sessao:
            yield sessao

    app.dependency_overrides[obter_sessao] = sessao_de_teste
    app.dependency_overrides[obter_relogio] = lambda: relogio
    # Sem "with TestClient(...)": o lifespan não roda, então o banco real não é criado.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def cabecalho_operador(cliente) -> dict[str, str]:
    resposta = cliente.post(
        "/operador/login",
        json={"usuario": config.OPERADOR_USUARIO, "senha": config.OPERADOR_SENHA},
    )
    return {"Authorization": f"Bearer {resposta.json()['token']}"}
