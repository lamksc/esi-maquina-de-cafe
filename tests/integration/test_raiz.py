from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_raiz_redireciona_para_swagger():
    resposta = client.get("/", follow_redirects=False)

    assert resposta.status_code == 307
    assert resposta.headers["location"] == "/docs"


def test_raiz_nao_aparece_no_swagger():
    rotas_documentadas = client.get("/openapi.json").json()["paths"]

    assert "/" not in rotas_documentadas
