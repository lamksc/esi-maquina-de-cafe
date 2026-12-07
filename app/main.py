from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from sqlmodel import Session

from app.core import database
from app.core.seed import popular_banco


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Roda uma vez ao ligar a API: cria as tabelas e preenche os dados iniciais."""
    database.criar_tabelas()
    with Session(database.engine) as sessao:
        popular_banco(sessao)
    yield


app = FastAPI(
    title="Máquina de Café",
    description="API REST de uma máquina de café automática (projeto de ESI).",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/", include_in_schema=False)
def raiz() -> RedirectResponse:
    """Leva quem abre a raiz da API direto para a documentação Swagger."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict[str, str]:
    """Confirma que a API está no ar."""
    return {"status": "ok"}
