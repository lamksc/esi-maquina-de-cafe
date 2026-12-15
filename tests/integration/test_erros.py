"""Testes do formato padronizado de erros.

Usa uma aplicação pequena, só para os testes, com rotas que levantam cada erro.
Assim os testes do core não dependem de nenhum módulo estar pronto.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.erros import (
    AcimaDaCapacidade,
    Conflito,
    CreditoInsuficiente,
    DadosInvalidos,
    ErroDeNegocio,
    Indisponivel,
    NaoAutorizado,
    NaoEncontrado,
    registrar_tratadores,
)
from app.main import app as app_real


class ErroEspecificoDeTeste(Conflito):
    """Como um módulo faria: um erro específico herdando de uma categoria."""

    codigo = "ESTOQUE_INSUFICIENTE"


class Corpo(BaseModel):
    acucar: int


app_teste = FastAPI()
registrar_tratadores(app_teste)

ERROS = {
    "dados": DadosInvalidos,
    "autorizacao": NaoAutorizado,
    "credito": CreditoInsuficiente,
    "encontrado": NaoEncontrado,
    "conflito": Conflito,
    "capacidade": AcimaDaCapacidade,
    "indisponivel": Indisponivel,
    "especifico": ErroEspecificoDeTeste,
    "sem_categoria": ErroDeNegocio,
}


@app_teste.get("/erro/{nome}")
def levantar(nome: str):
    raise ERROS[nome]("mensagem de teste")


@app_teste.post("/corpo")
def receber(corpo: Corpo):
    return corpo


cliente = TestClient(app_teste)


@pytest.mark.parametrize(
    ("nome", "status", "codigo"),
    [
        ("dados", 400, "DADOS_INVALIDOS"),
        ("autorizacao", 401, "NAO_AUTORIZADO"),
        ("credito", 402, "CREDITO_INSUFICIENTE"),
        ("encontrado", 404, "NAO_ENCONTRADO"),
        ("conflito", 409, "CONFLITO"),
        ("capacidade", 422, "ACIMA_DA_CAPACIDADE"),
        ("indisponivel", 503, "INDISPONIVEL"),
    ],
)
def test_cada_categoria_vira_o_status_da_tabela(nome, status, codigo):
    resposta = cliente.get(f"/erro/{nome}")

    assert resposta.status_code == status
    assert resposta.json() == {"erro": codigo, "mensagem": "mensagem de teste"}


def test_erro_especifico_usa_status_da_categoria_e_codigo_proprio():
    resposta = cliente.get("/erro/especifico")

    assert resposta.status_code == 409
    assert resposta.json()["erro"] == "ESTOQUE_INSUFICIENTE"


def test_erro_sem_categoria_vira_500():
    resposta = cliente.get("/erro/sem_categoria")

    assert resposta.status_code == 500


def test_validacao_do_fastapi_vira_400_no_nosso_formato():
    resposta = cliente.post("/corpo", json={"acucar": "abc"})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"
    assert "acucar" in resposta.json()["mensagem"]


def test_rota_inexistente_da_api_real_vem_no_nosso_formato():
    resposta = TestClient(app_real).get("/nao-existe")

    assert resposta.status_code == 404
    assert resposta.json()["erro"] == "ROTA_NAO_ENCONTRADA"


def operacoes_do_swagger(app_fastapi: FastAPI):
    for caminho in app_fastapi.openapi()["paths"].values():
        yield from caminho.values()


def test_swagger_nao_mostra_o_422_automatico_do_fastapi():
    """A validação responde 400, então o "Validation Error" do FastAPI não vale aqui."""
    respostas = app_teste.openapi()["paths"]["/corpo"]["post"]["responses"]

    assert "422" not in respostas


def test_nenhuma_rota_da_api_real_mostra_validation_error():
    descricoes = [
        resposta["description"]
        for operacao in operacoes_do_swagger(app_real)
        for resposta in operacao["responses"].values()
    ]

    assert "Validation Error" not in descricoes


def test_422_declarado_pela_rota_continua_no_swagger():
    reabastecer = app_real.openapi()["paths"]["/operador/estoque/reabastecer"]["post"]

    assert "capacidade" in reabastecer["responses"]["422"]["description"]
