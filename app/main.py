from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from sqlmodel import Session

from app.core import database
from app.core.erros import registrar_tratadores
from app.core.seed import popular_banco

# Importar os models registra as tabelas no SQLModel: o criar_tabelas()
# só cria as tabelas dos models que já foram importados em algum lugar.
from app.estoque import models as _modelos_estoque  # noqa: F401
from app.estoque.api import router as estoque_router
from app.maquina import models as _modelos_maquina  # noqa: F401
from app.maquina.api import router as maquina_router
from app.maquina.api import router_operador as maquina_operador_router
from app.operador import models as _modelos_operador  # noqa: F401
from app.operador.api import router as operador_router
from app.pedidos import models as _modelos_pedidos  # noqa: F401
from app.pedidos.api import router as pedidos_router
from app.produtos import models as _modelos_produtos  # noqa: F401
from app.produtos.api import router as produtos_router
from app.produtos.api import router_operador as produtos_operador_router
from app.relatorio.api import router as relatorio_router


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
registrar_tratadores(app)

app.include_router(maquina_router)
app.include_router(produtos_router)
app.include_router(pedidos_router)
app.include_router(operador_router)
app.include_router(estoque_router)
app.include_router(produtos_operador_router)
app.include_router(maquina_operador_router)
app.include_router(relatorio_router)


@app.get("/", include_in_schema=False)
def raiz() -> RedirectResponse:
    """Leva quem abre a raiz da API direto para a documentação Swagger."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict[str, str]:
    """Confirma que a API está no ar."""
    return {"status": "ok"}
