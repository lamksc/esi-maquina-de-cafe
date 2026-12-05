from fastapi import FastAPI

app = FastAPI(
    title="Máquina de Café",
    description="API REST de uma máquina de café automática (projeto de ESI).",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Confirma que a API está no ar."""
    return {"status": "ok"}
