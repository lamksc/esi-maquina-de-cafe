"""Testes do login do operador e da dependência que protege as rotas /operador.

A dependência é testada numa aplicação pequena, só para os testes, com uma
rota protegida mínima. Assim estes testes não dependem dos outros módulos.
"""

from collections.abc import Iterator

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core import config
from app.core.database import obter_sessao
from app.core.erros import registrar_tratadores
from app.core.relogio import obter_relogio
from app.operador.autenticacao import exigir_operador
from app.operador.service import VALIDADE_DO_TOKEN, fazer_login

ERRO_SEM_TOKEN = {"erro": "NAO_AUTORIZADO", "mensagem": "Token ausente ou inválido."}

rotas_protegidas = APIRouter(prefix="/operador", dependencies=[Depends(exigir_operador)])


@rotas_protegidas.get("/teste")
def rota_protegida() -> dict[str, str]:
    return {"ok": "sim"}


app_teste = FastAPI()
registrar_tratadores(app_teste)
app_teste.include_router(rotas_protegidas)


@pytest.fixture
def cliente_protegido(engine, relogio) -> Iterator[TestClient]:
    def sessao_de_teste() -> Iterator[Session]:
        with Session(engine) as sessao:
            yield sessao

    app_teste.dependency_overrides[obter_sessao] = sessao_de_teste
    app_teste.dependency_overrides[obter_relogio] = lambda: relogio
    yield TestClient(app_teste)
    app_teste.dependency_overrides.clear()


@pytest.fixture
def token(sessao, relogio) -> str:
    return fazer_login(sessao, relogio, config.OPERADOR_USUARIO, config.OPERADOR_SENHA).token


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_certo_responde_200_com_token(cliente, relogio):
    resposta = cliente.post(
        "/operador/login",
        json={"usuario": config.OPERADOR_USUARIO, "senha": config.OPERADOR_SENHA},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["tipo"] == "bearer"
    assert corpo["token"]
    assert corpo["expira_em"] == (relogio.agora() + VALIDADE_DO_TOKEN).isoformat()


def test_login_errado_responde_401(cliente):
    resposta = cliente.post("/operador/login", json={"usuario": "admin", "senha": "errada"})

    assert resposta.status_code == 401
    assert resposta.json()["erro"] == "NAO_AUTORIZADO"


def test_login_sem_senha_responde_400(cliente):
    resposta = cliente.post("/operador/login", json={"usuario": "admin"})

    assert resposta.status_code == 400


def test_rota_protegida_sem_token_responde_401(cliente_protegido):
    resposta = cliente_protegido.get("/operador/teste")

    assert resposta.status_code == 401
    assert resposta.json() == ERRO_SEM_TOKEN


def test_rota_protegida_com_token_invalido_responde_401(cliente_protegido):
    resposta = cliente_protegido.get("/operador/teste", headers=bearer("inventado"))

    assert resposta.status_code == 401
    assert resposta.json() == ERRO_SEM_TOKEN


def test_rota_protegida_com_outro_esquema_responde_401(cliente_protegido, token):
    resposta = cliente_protegido.get("/operador/teste", headers={"Authorization": f"Basic {token}"})

    assert resposta.status_code == 401


def test_rota_protegida_com_token_expirado_responde_401(cliente_protegido, token, relogio):
    relogio.avancar(VALIDADE_DO_TOKEN.total_seconds())

    resposta = cliente_protegido.get("/operador/teste", headers=bearer(token))

    assert resposta.status_code == 401
    assert resposta.json() == ERRO_SEM_TOKEN


def test_rota_protegida_com_token_valido_responde_200(cliente_protegido, token):
    resposta = cliente_protegido.get("/operador/teste", headers=bearer(token))

    assert resposta.status_code == 200
    assert resposta.json() == {"ok": "sim"}


def test_fixture_cabecalho_operador_traz_um_token_aceito(cliente_protegido, cabecalho_operador):
    resposta = cliente_protegido.get("/operador/teste", headers=cabecalho_operador)

    assert cabecalho_operador["Authorization"].startswith("Bearer ")
    assert resposta.status_code == 200
