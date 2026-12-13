import pytest
from sqlmodel import Session, select

from app.maquina.models import EstadoMaquina, Maquina


def mudar_estado(engine, estado: EstadoMaquina) -> None:
    with Session(engine) as sessao:
        maquina = sessao.exec(select(Maquina)).one()
        maquina.estado = estado
        sessao.add(maquina)
        sessao.commit()


def test_get_status_inicial(cliente):
    resposta = cliente.get("/status")

    assert resposta.status_code == 200
    assert resposta.json() == {"estado": "PRONTA", "credito": 0.0}


def test_post_credito_soma_e_aparece_no_status(cliente):
    resposta = cliente.post("/credito", json={"valor": 10.00})

    assert resposta.status_code == 200
    assert resposta.json() == {"credito": 10.0}

    cliente.post("/credito", json={"valor": 0.50})
    assert cliente.get("/status").json()["credito"] == 10.5


def test_post_credito_aceita_valor_como_texto(cliente):
    resposta = cliente.post("/credito", json={"valor": "2.00"})

    assert resposta.json() == {"credito": 2.0}


def test_post_credito_com_valor_nao_aceito(cliente):
    resposta = cliente.post("/credito", json={"valor": 3})

    assert resposta.status_code == 400
    assert resposta.json() == {
        "erro": "VALOR_NAO_ACEITO",
        "mensagem": "Valor não aceito: R$ 3,00. Valores aceitos: "
        "R$ 0,50, R$ 1,00, R$ 2,00, R$ 5,00, R$ 10,00, R$ 20,00.",
    }


@pytest.mark.parametrize("valor", [0.505, "abc", None])
def test_post_credito_com_valor_invalido_responde_400(cliente, valor):
    resposta = cliente.post("/credito", json={"valor": valor})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"


def test_post_credito_sem_corpo_responde_400(cliente):
    assert cliente.post("/credito").status_code == 400


def test_post_credito_acima_do_limite_responde_409(cliente):
    for _ in range(2):
        cliente.post("/credito", json={"valor": 20})
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/credito", json={"valor": 0.50})

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "LIMITE_DE_CREDITO_EXCEDIDO",
        "mensagem": "O crédito não pode passar de R$ 50,00. Crédito atual: R$ 50,00.",
    }


@pytest.mark.parametrize("estado", [EstadoMaquina.MANUTENCAO, EstadoMaquina.AGUARDANDO_LIMPEZA])
def test_post_credito_com_maquina_indisponivel_responde_503(cliente, engine, estado):
    mudar_estado(engine, estado)

    resposta = cliente.post("/credito", json={"valor": 5})

    assert resposta.status_code == 503
    assert resposta.json()["erro"] == "MAQUINA_INDISPONIVEL"


def test_post_troco_devolve_e_zera(cliente):
    cliente.post("/credito", json={"valor": 2})
    cliente.post("/credito", json={"valor": 1})
    cliente.post("/credito", json={"valor": 0.5})

    resposta = cliente.post("/troco")

    assert resposta.status_code == 200
    assert resposta.json() == {"valor_devolvido": 3.5, "credito": 0.0}
    assert cliente.get("/status").json() == {"estado": "PRONTA", "credito": 0.0}


def test_post_troco_funciona_em_manutencao(cliente, engine):
    cliente.post("/credito", json={"valor": 5})
    mudar_estado(engine, EstadoMaquina.MANUTENCAO)

    resposta = cliente.post("/troco")

    assert resposta.json() == {"valor_devolvido": 5.0, "credito": 0.0}
    assert cliente.get("/status").json() == {"estado": "MANUTENCAO", "credito": 0.0}
