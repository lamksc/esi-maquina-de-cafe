"""POST /operador/manutencao (RN08) e POST /operador/limpeza (RN07)."""

import pytest
from sqlmodel import Session, select

from app.maquina.models import Maquina
from app.maquina.service import PREPAROS_ATE_A_LIMPEZA


def mudar_preparos(engine, preparos: int) -> None:
    with Session(engine) as sessao:
        maquina = sessao.exec(select(Maquina)).one()
        maquina.preparos_desde_limpeza = preparos
        sessao.add(maquina)
        sessao.commit()


def manutencao(cliente, cabecalho, acao):
    return cliente.post("/operador/manutencao", json={"acao": acao}, headers=cabecalho)


def limpeza(cliente, cabecalho):
    return cliente.post("/operador/limpeza", headers=cabecalho)


def estado(cliente) -> str:
    return cliente.get("/status").json()["estado"]


# --- Autenticação (RN11) ---


def test_manutencao_sem_token_responde_401(cliente):
    resposta = cliente.post("/operador/manutencao", json={"acao": "entrar"})

    assert resposta.status_code == 401
    assert estado(cliente) == "PRONTA"


def test_limpeza_sem_token_responde_401(cliente):
    assert cliente.post("/operador/limpeza").status_code == 401


# --- POST /operador/manutencao ---


def test_entrar_em_manutencao(cliente, cabecalho_operador):
    resposta = manutencao(cliente, cabecalho_operador, "entrar")

    assert resposta.status_code == 200
    assert resposta.json() == {
        "estado": "MANUTENCAO",
        "preparos_desde_limpeza": 0,
        "limpeza_pendente": False,
    }
    assert estado(cliente) == "MANUTENCAO"


def test_em_manutencao_pedidos_respondem_503(cliente, cabecalho_operador):
    cliente.post("/credito", json={"valor": 5})
    manutencao(cliente, cabecalho_operador, "entrar")

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})

    assert resposta.status_code == 503
    assert resposta.json()["erro"] == "MAQUINA_INDISPONIVEL"


def test_em_manutencao_credito_responde_503_e_troco_funciona(cliente, cabecalho_operador):
    cliente.post("/credito", json={"valor": 5})
    manutencao(cliente, cabecalho_operador, "entrar")

    assert cliente.post("/credito", json={"valor": 1}).status_code == 503
    assert cliente.post("/troco").json()["valor_devolvido"] == 5.0


def test_sair_da_manutencao_volta_a_pronta_com_o_credito(cliente, cabecalho_operador):
    cliente.post("/credito", json={"valor": 5})
    manutencao(cliente, cabecalho_operador, "entrar")

    resposta = manutencao(cliente, cabecalho_operador, "sair")

    assert resposta.status_code == 200
    assert resposta.json()["estado"] == "PRONTA"
    assert cliente.get("/status").json() == {"estado": "PRONTA", "credito": 5.0}


def test_entrar_durante_o_preparo_responde_409(cliente, cabecalho_operador, relogio):
    cliente.post("/credito", json={"valor": 5})
    cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})

    resposta = manutencao(cliente, cabecalho_operador, "entrar")

    assert resposta.status_code == 409
    assert resposta.json()["erro"] == "MAQUINA_OCUPADA"

    relogio.avancar(5)  # o expresso leva 5 s
    assert manutencao(cliente, cabecalho_operador, "entrar").status_code == 200


def test_entrar_duas_vezes_responde_409(cliente, cabecalho_operador):
    manutencao(cliente, cabecalho_operador, "entrar")

    resposta = manutencao(cliente, cabecalho_operador, "entrar")

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "MAQUINA_JA_EM_MANUTENCAO",
        "mensagem": "A máquina já está em MANUTENCAO.",
    }


def test_sair_sem_estar_em_manutencao_responde_409(cliente, cabecalho_operador):
    resposta = manutencao(cliente, cabecalho_operador, "sair")

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "MAQUINA_FORA_DE_MANUTENCAO",
        "mensagem": "A máquina está em PRONTA, e não em MANUTENCAO.",
    }


@pytest.mark.parametrize(
    "corpo", [{"acao": "ENTRAR"}, {"acao": "pausar"}, {"acao": True}, {"acao": None}, {}]
)
def test_acao_invalida_responde_400(cliente, cabecalho_operador, corpo):
    resposta = cliente.post("/operador/manutencao", json=corpo, headers=cabecalho_operador)

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"
    assert estado(cliente) == "PRONTA"


# --- POST /operador/limpeza ---


def test_limpeza_fora_da_manutencao_responde_409(cliente, cabecalho_operador, engine):
    mudar_preparos(engine, PREPAROS_ATE_A_LIMPEZA)

    resposta = limpeza(cliente, cabecalho_operador)

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "MAQUINA_FORA_DE_MANUTENCAO",
        "mensagem": "A máquina está em PRONTA. Entre em manutenção antes de registrar a limpeza.",
    }


def test_limpeza_zera_o_contador(cliente, cabecalho_operador, engine):
    mudar_preparos(engine, 12)
    manutencao(cliente, cabecalho_operador, "entrar")

    resposta = limpeza(cliente, cabecalho_operador)

    assert resposta.status_code == 200
    assert resposta.json() == {
        "estado": "MANUTENCAO",
        "preparos_desde_limpeza": 0,
        "limpeza_pendente": False,
    }


# --- Fluxos completos ---


def test_ciclo_completo_da_limpeza_obrigatoria(cliente, cabecalho_operador, engine, relogio):
    """RN07: o 30º preparo bloqueia a máquina até entrar, limpar e sair."""
    mudar_preparos(engine, PREPAROS_ATE_A_LIMPEZA - 1)
    cliente.post("/credito", json={"valor": 10})
    cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})
    relogio.avancar(5)

    assert estado(cliente) == "AGUARDANDO_LIMPEZA"
    assert cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0}).status_code == 503

    entrou = manutencao(cliente, cabecalho_operador, "entrar").json()
    assert entrou == {
        "estado": "MANUTENCAO",
        "preparos_desde_limpeza": PREPAROS_ATE_A_LIMPEZA,
        "limpeza_pendente": True,
    }

    # Sair sem limpar volta a AGUARDANDO_LIMPEZA (RN08).
    assert manutencao(cliente, cabecalho_operador, "sair").json()["estado"] == (
        "AGUARDANDO_LIMPEZA"
    )

    manutencao(cliente, cabecalho_operador, "entrar")
    assert limpeza(cliente, cabecalho_operador).json()["preparos_desde_limpeza"] == 0
    assert manutencao(cliente, cabecalho_operador, "sair").json()["estado"] == "PRONTA"

    pedido = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})
    assert pedido.status_code == 201
    assert pedido.json()["credito"] == 2.0


def test_reabastecer_so_entre_entrar_e_sair(cliente, cabecalho_operador, relogio):
    """RN09 usando os endpoints, sem mexer no banco."""

    def reabastecer():
        return cliente.post(
            "/operador/estoque/reabastecer",
            json={"item": "copo", "quantidade": 1},
            headers=cabecalho_operador,
        )

    cliente.post("/credito", json={"valor": 5})
    cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})  # gasta um copo
    relogio.avancar(5)
    assert reabastecer().status_code == 409

    manutencao(cliente, cabecalho_operador, "entrar")
    assert reabastecer().status_code == 200

    manutencao(cliente, cabecalho_operador, "sair")
    assert reabastecer().status_code == 409


# --- Swagger ---


@pytest.mark.parametrize(
    ("rota", "codigos"),
    [
        ("/operador/manutencao", {"200", "400", "401", "409"}),
        ("/operador/limpeza", {"200", "401", "409"}),
    ],
)
def test_swagger_documenta_os_erros_no_formato_da_api(cliente, rota, codigos):
    respostas = cliente.get("/openapi.json").json()["paths"][rota]["post"]["responses"]

    assert set(respostas) == codigos
    for status in codigos - {"200"}:
        esquema = respostas[status]["content"]["application/json"]["schema"]
        assert esquema == {"$ref": "#/components/schemas/ErroResposta"}
