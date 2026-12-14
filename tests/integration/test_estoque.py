import pytest
from sqlmodel import Session, select

from app.estoque.models import Item, Reservatorio
from app.maquina.models import EstadoMaquina, Maquina

ERRO_SEM_TOKEN = {"erro": "NAO_AUTORIZADO", "mensagem": "Token ausente ou inválido."}


def mudar_estado(engine, estado: EstadoMaquina) -> None:
    with Session(engine) as sessao:
        maquina = sessao.exec(select(Maquina)).one()
        maquina.estado = estado
        sessao.add(maquina)
        sessao.commit()


def mudar_estoque(engine, item: Item, atual: int) -> None:
    with Session(engine) as sessao:
        reservatorio = sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()
        reservatorio.atual = atual
        sessao.add(reservatorio)
        sessao.commit()


# --- Autenticação (RN11) ---


def test_get_estoque_sem_token_responde_401(cliente):
    resposta = cliente.get("/operador/estoque")

    assert resposta.status_code == 401
    assert resposta.json() == ERRO_SEM_TOKEN


def test_reabastecer_sem_token_responde_401(cliente):
    resposta = cliente.post(
        "/operador/estoque/reabastecer", json={"item": "agua", "quantidade": 10}
    )

    assert resposta.status_code == 401


# --- GET /operador/estoque ---


def test_estoque_depois_do_cappuccino_do_enunciado(cliente, cabecalho_operador):
    """O exemplo 9 da seção 5 do enunciado."""
    cliente.post("/credito", json={"valor": 10})
    cliente.post("/pedidos", json={"produto_id": 4, "acucar": 2})

    resposta = cliente.get("/operador/estoque", headers=cabecalho_operador)

    assert resposta.status_code == 200
    niveis = {r["item"]: (r["atual"], r["capacidade"], r["nivel_baixo"])
              for r in resposta.json()["reservatorios"]}
    assert niveis == {
        "agua": (1960, 2000, False),
        "cafe": (492, 500, False),
        "leite": (900, 1000, False),
        "chocolate": (395, 400, False),
        "acucar": (290, 300, False),
        "copo": (49, 50, False),
    }


def test_estoque_mostra_o_alerta_de_nivel_baixo(cliente, cabecalho_operador, engine):
    mudar_estoque(engine, Item.COPO, 9)

    reservatorios = cliente.get("/operador/estoque", headers=cabecalho_operador).json()[
        "reservatorios"
    ]

    copo = next(r for r in reservatorios if r["item"] == "copo")
    assert copo == {"item": "copo", "atual": 9, "capacidade": 50, "alerta": 10, "nivel_baixo": True}


# --- POST /operador/estoque/reabastecer ---


def test_reabastecer_em_manutencao(cliente, cabecalho_operador, engine):
    mudar_estoque(engine, Item.LEITE, 150)
    mudar_estado(engine, EstadoMaquina.MANUTENCAO)

    resposta = cliente.post(
        "/operador/estoque/reabastecer",
        json={"item": "leite", "quantidade": 850},
        headers=cabecalho_operador,
    )

    assert resposta.status_code == 200
    assert resposta.json() == {
        "item": "leite",
        "atual": 1000,
        "capacidade": 1000,
        "alerta": 200,
        "nivel_baixo": False,
    }


def test_reabastecer_fora_da_manutencao_responde_409(cliente, cabecalho_operador, engine):
    mudar_estoque(engine, Item.LEITE, 150)

    resposta = cliente.post(
        "/operador/estoque/reabastecer",
        json={"item": "leite", "quantidade": 100},
        headers=cabecalho_operador,
    )

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "MAQUINA_FORA_DE_MANUTENCAO",
        "mensagem": "A máquina está em PRONTA. Entre em manutenção antes de reabastecer.",
    }


def test_reabastecer_acima_da_capacidade_responde_422(cliente, cabecalho_operador, engine):
    mudar_estado(engine, EstadoMaquina.MANUTENCAO)

    resposta = cliente.post(
        "/operador/estoque/reabastecer",
        json={"item": "agua", "quantidade": 1},
        headers=cabecalho_operador,
    )

    assert resposta.status_code == 422
    assert resposta.json()["erro"] == "REABASTECIMENTO_ACIMA_DA_CAPACIDADE"


@pytest.mark.parametrize(
    "corpo",
    [
        {"item": "agua", "quantidade": 0},
        {"item": "agua", "quantidade": -10},
        {"item": "agua", "quantidade": "muito"},
        {"item": "agua", "quantidade": True},
        {"item": "agua", "quantidade": "10"},
        {"item": "agua", "quantidade": 10.0},
        {"item": "cerveja", "quantidade": 10},
        {"item": "agua"},
        {"quantidade": 10},
    ],
)
def test_reabastecer_com_dados_invalidos_responde_400(cliente, cabecalho_operador, engine, corpo):
    mudar_estado(engine, EstadoMaquina.MANUTENCAO)

    resposta = cliente.post(
        "/operador/estoque/reabastecer", json=corpo, headers=cabecalho_operador
    )

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"


def test_quantidade_gigante_responde_422_e_nao_500(cliente, cabecalho_operador, engine):
    mudar_estado(engine, EstadoMaquina.MANUTENCAO)

    resposta = cliente.post(
        "/operador/estoque/reabastecer",
        json={"item": "agua", "quantidade": 99999999999999999999},
        headers=cabecalho_operador,
    )

    assert resposta.status_code == 422


def test_reabastecer_tira_o_alerta_e_volta_a_bebida_ao_cardapio(
    cliente, cabecalho_operador, engine
):
    mudar_estoque(engine, Item.CHOCOLATE, 0)
    mudar_estado(engine, EstadoMaquina.MANUTENCAO)

    cliente.post(
        "/operador/estoque/reabastecer",
        json={"item": "chocolate", "quantidade": 400},
        headers=cabecalho_operador,
    )

    disponiveis = {b["id"]: b["disponivel"] for b in cliente.get("/produtos").json()}
    assert disponiveis[5] is True


# --- Documentação no Swagger ---


def test_swagger_documenta_os_erros_do_reabastecimento_no_formato_da_api(cliente):
    respostas = cliente.get("/openapi.json").json()["paths"]["/operador/estoque/reabastecer"][
        "post"
    ]["responses"]

    assert set(respostas) == {"200", "400", "401", "409", "422"}
    for status in ["400", "401", "409", "422"]:
        esquema = respostas[status]["content"]["application/json"]["schema"]
        assert esquema == {"$ref": "#/components/schemas/ErroResposta"}
    assert "capacidade" in respostas["422"]["description"]
