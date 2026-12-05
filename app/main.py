from fastapi import FastAPI
from fastapi.responses import RedirectResponse

app = FastAPI(
    title="Máquina de Café",
    description="API REST de uma máquina de café automática (projeto de ESI).",
    version="0.1.0",
)


@app.get("/", include_in_schema=False)
def raiz() -> RedirectResponse:
    """Leva quem abre a raiz da API direto para a documentação Swagger."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict[str, str]:
    """Confirma que a API está no ar."""
    return {"status": "ok"}
