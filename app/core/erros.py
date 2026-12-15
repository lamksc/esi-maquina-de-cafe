"""Erros padronizados da API.

Os services levantam erros de negócio, sem saber nada de HTTP. Este arquivo
define as categorias desses erros (uma por linha da tabela do enunciado) e um
handler único que traduz a categoria para o status HTTP, sempre no formato:

    {"erro": "CODIGO_FIXO", "mensagem": "texto para pessoas"}

Cada módulo cria os seus erros específicos herdando de uma categoria, por exemplo:

    class EstoqueInsuficiente(Conflito):
        codigo = "ESTOQUE_INSUFICIENTE"

O handler só conhece as categorias, então o core não depende de nenhum módulo.
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException


class ErroDeNegocio(Exception):
    """Base de todos os erros de negócio. Use sempre uma das categorias abaixo."""

    codigo = "ERRO_DE_NEGOCIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


# As categorias: uma para cada linha da tabela de erros do enunciado.
class DadosInvalidos(ErroDeNegocio):
    codigo = "DADOS_INVALIDOS"


class NaoAutorizado(ErroDeNegocio):
    codigo = "NAO_AUTORIZADO"


class CreditoInsuficiente(ErroDeNegocio):
    codigo = "CREDITO_INSUFICIENTE"


class NaoEncontrado(ErroDeNegocio):
    codigo = "NAO_ENCONTRADO"


class Conflito(ErroDeNegocio):
    codigo = "CONFLITO"


class AcimaDaCapacidade(ErroDeNegocio):
    codigo = "ACIMA_DA_CAPACIDADE"


class Indisponivel(ErroDeNegocio):
    codigo = "INDISPONIVEL"


# A tradução categoria -> status HTTP (a tabela do enunciado, num lugar só).
STATUS_POR_CATEGORIA: dict[type[ErroDeNegocio], int] = {
    DadosInvalidos: 400,
    NaoAutorizado: 401,
    CreditoInsuficiente: 402,
    NaoEncontrado: 404,
    Conflito: 409,
    AcimaDaCapacidade: 422,
    Indisponivel: 503,
}


def status_http(erro: ErroDeNegocio) -> int:
    """Descobre o status HTTP pela categoria do erro (vale para as subclasses)."""
    for categoria, status in STATUS_POR_CATEGORIA.items():
        if isinstance(erro, categoria):
            return status
    # Erro de negócio sem categoria é falha de programação, não do cliente.
    return 500


class ErroResposta(BaseModel):
    """O formato de todo erro da API, para o Swagger."""

    erro: str = Field(description="Código fixo do erro", examples=["DADOS_INVALIDOS"])
    mensagem: str = Field(description="Explicação para pessoas")


def respostas_de_erro(descricoes: dict[int, str]) -> dict[int | str, dict[str, Any]]:
    """Documenta no Swagger os erros de uma rota, no formato {"erro", "mensagem"}.

    Uso: @router.post(..., responses=respostas_de_erro({409: "Máquina fora de manutenção"}))
    """
    return {
        status: {"model": ErroResposta, "description": descricao}
        for status, descricao in descricoes.items()
    }


def tirar_validation_error_do_swagger(app: FastAPI) -> None:
    """Tira do Swagger o 422 "Validation Error" que o FastAPI põe sozinho em toda rota com dados.

    Nesta API a validação responde 400 (tratar_dados_invalidos), então esse 422 enganava
    quem lia a documentação. Um 422 declarado com respostas_de_erro, como o da
    capacidade do reservatório, tem outra descrição e fica.
    """
    gerar_openapi = app.openapi

    def openapi() -> dict[str, Any]:
        esquema = gerar_openapi()  # o FastAPI guarda o esquema e devolve o mesmo depois
        for caminho in esquema.get("paths", {}).values():
            for operacao in caminho.values():
                respostas = operacao.get("responses", {})
                if respostas.get("422", {}).get("description") == "Validation Error":
                    del respostas["422"]
        return esquema

    app.openapi = openapi  # type: ignore[method-assign]


def resposta_de_erro(status: int, codigo: str, mensagem: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"erro": codigo, "mensagem": mensagem})


async def tratar_erro_de_negocio(_request: Request, erro: ErroDeNegocio) -> JSONResponse:
    return resposta_de_erro(status_http(erro), erro.codigo, erro.mensagem)


async def tratar_dados_invalidos(_request: Request, erro: RequestValidationError) -> JSONResponse:
    """Validação automática do FastAPI: responde 400 (e não 422) no nosso formato."""
    problemas = []
    for detalhe in erro.errors():
        # loc é o caminho do campo, ex.: ("body", "acucar"); o primeiro item é a origem.
        campo = ".".join(str(parte) for parte in detalhe["loc"][1:]) or str(detalhe["loc"][0])
        problemas.append(f"{campo}: {detalhe['msg']}")
    mensagem = "Dados inválidos. " + "; ".join(problemas)
    return resposta_de_erro(400, DadosInvalidos.codigo, mensagem)


async def tratar_erro_http(_request: Request, erro: StarletteHTTPException) -> JSONResponse:
    """Erros do próprio FastAPI (ex.: rota inexistente) também no nosso formato."""
    codigo = "ROTA_NAO_ENCONTRADA" if erro.status_code == 404 else "ERRO_HTTP"
    return resposta_de_erro(erro.status_code, codigo, str(erro.detail))


def registrar_tratadores(app: FastAPI) -> None:
    """Liga os handlers na aplicação (chamado uma vez, no main.py)."""
    app.add_exception_handler(ErroDeNegocio, tratar_erro_de_negocio)
    app.add_exception_handler(RequestValidationError, tratar_dados_invalidos)
    app.add_exception_handler(StarletteHTTPException, tratar_erro_http)
    tirar_validation_error_do_swagger(app)
