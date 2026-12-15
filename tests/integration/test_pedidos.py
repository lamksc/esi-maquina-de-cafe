import pytest
from sqlmodel import Session, select

from app.core.database import MAIOR_ID
from app.estoque.models import Item, Reservatorio


def zerar_estoque(engine, item: Item) -> None:
    with Session(engine) as sessao:
        reservatorio = sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()
        reservatorio.atual = 0
        sessao.add(reservatorio)
        sessao.commit()


def test_fluxo_completo_do_enunciado(cliente, relogio):
    """Os exemplos 2 a 7 da seção 5 do enunciado, em sequência."""
    assert cliente.post("/credito", json={"valor": 10.00}).json() == {"credito": 10.0}

    resposta = cliente.post("/pedidos", json={"produto_id": 4, "acucar": 2})
    assert resposta.status_code == 201
    assert resposta.json() == {
        "id": 1,
        "produto_id": 4,
        "produto": "Cappuccino",
        "acucar": 2,
        "status": "EM_PREPARO",
        "preco": 6.5,
        "criado_em": "2026-03-10T14:30:00",
        "previsao_termino": "2026-03-10T14:30:12",
        "credito": 3.5,
    }
    assert cliente.get("/status").json() == {"estado": "PREPARANDO", "credito": 3.5}

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})
    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "MAQUINA_OCUPADA",
        "mensagem": "A máquina está preparando outra bebida.",
    }

    relogio.avancar(12)
    resposta = cliente.get("/pedidos/1")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "CONCLUIDO"
    assert cliente.get("/status").json() == {"estado": "PRONTA", "credito": 3.5}

    resposta = cliente.post("/pedidos", json={"produto_id": 5, "acucar": 0})
    assert resposta.status_code == 402
    assert resposta.json() == {
        "erro": "CREDITO_INSUFICIENTE",
        "mensagem": "Crédito de R$ 3,50 não cobre o preço de R$ 7,00.",
    }

    assert cliente.post("/troco").json() == {"valor_devolvido": 3.5, "credito": 0.0}


@pytest.mark.parametrize("acucar", [0, 3])
def test_acucar_nos_limites_de_0_e_3_e_aceito(cliente, acucar):
    cliente.post("/credito", json={"valor": 5})

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": acucar})

    assert resposta.status_code == 201
    assert resposta.json()["acucar"] == acucar


@pytest.mark.parametrize("acucar", [-1, 4, "muito", True, "2", 2.0])
def test_acucar_fora_de_0_a_3_responde_400(cliente, acucar):
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": acucar})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"
    assert "acucar" in resposta.json()["mensagem"]


def test_pedido_sem_produto_responde_400(cliente):
    assert cliente.post("/pedidos", json={"acucar": 0}).status_code == 400


def test_bebida_inexistente_responde_404(cliente):
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/pedidos", json={"produto_id": 99, "acucar": 0})

    assert resposta.status_code == 404
    assert resposta.json() == {
        "erro": "BEBIDA_NAO_ENCONTRADA",
        "mensagem": "Não existe bebida com id 99.",
    }


def test_sem_copo_responde_409(cliente, engine):
    cliente.post("/credito", json={"valor": 10})
    zerar_estoque(engine, Item.COPO)

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "ESTOQUE_INSUFICIENTE",
        "mensagem": "Estoque insuficiente: copo (precisa de 1 un., tem 0 un.).",
    }


def test_sem_acucar_responde_409_e_diz_que_falta_acucar(cliente, engine):
    cliente.post("/credito", json={"valor": 10})
    zerar_estoque(engine, Item.ACUCAR)

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 1})

    assert resposta.status_code == 409
    assert "açúcar" in resposta.json()["mensagem"]


def test_get_pedido_inexistente_responde_404(cliente):
    resposta = cliente.get("/pedidos/99")

    assert resposta.status_code == 404
    assert resposta.json()["erro"] == "PEDIDO_NAO_ENCONTRADO"


def test_cancelar_pedido_em_preparo(cliente, relogio):
    cliente.post("/credito", json={"valor": 10})
    cliente.post("/pedidos", json={"produto_id": 4, "acucar": 0})
    relogio.avancar(5)

    resposta = cliente.post("/pedidos/1/cancelar")

    assert resposta.status_code == 200
    assert resposta.json()["status"] == "CANCELADO"
    assert resposta.json()["credito"] == 10.0
    assert cliente.get("/status").json() == {"estado": "PRONTA", "credito": 10.0}
    assert cliente.get("/pedidos/1").json()["status"] == "CANCELADO"


def test_cancelar_pedido_concluido_responde_409(cliente, relogio):
    cliente.post("/credito", json={"valor": 10})
    cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})
    relogio.avancar(5)

    resposta = cliente.post("/pedidos/1/cancelar")

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "PEDIDO_NAO_CANCELAVEL",
        "mensagem": "Só é possível cancelar pedido EM_PREPARO. Este pedido está CONCLUIDO.",
    }


def test_cancelar_pedido_inexistente_responde_404(cliente):
    assert cliente.post("/pedidos/99/cancelar").status_code == 404


def test_pedido_baixa_o_estoque_e_tira_a_bebida_do_cardapio(cliente, engine, relogio):
    """Com 30 g de chocolate, o primeiro chocolate quente esgota o pó."""
    with Session(engine) as sessao:
        chocolate = sessao.exec(
            select(Reservatorio).where(Reservatorio.item == Item.CHOCOLATE)
        ).one()
        chocolate.atual = 30
        sessao.add(chocolate)
        sessao.commit()
    cliente.post("/credito", json={"valor": 10})

    cliente.post("/pedidos", json={"produto_id": 5, "acucar": 0})

    disponiveis = {b["id"]: b["disponivel"] for b in cliente.get("/produtos").json()}
    assert disponiveis == {1: True, 2: True, 3: True, 4: False, 5: False}


# --- Ids fora do que o banco guarda: 400, e não 500 ---

ID_GIGANTE = 99999999999999999999


@pytest.mark.parametrize("pedido_id", [0, -1, MAIOR_ID + 1, ID_GIGANTE])
@pytest.mark.parametrize("rota", ["/pedidos/{}", "/pedidos/{}/cancelar"])
def test_pedido_id_fora_do_limite_responde_400(cliente, rota, pedido_id):
    metodo = cliente.get if rota == "/pedidos/{}" else cliente.post

    resposta = metodo(rota.format(pedido_id))

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"
    assert "pedido_id" in resposta.json()["mensagem"]


def test_maior_pedido_id_aceito_chega_ao_service(cliente):
    resposta = cliente.get(f"/pedidos/{MAIOR_ID}")

    assert resposta.status_code == 404
    assert resposta.json()["erro"] == "PEDIDO_NAO_ENCONTRADO"


@pytest.mark.parametrize("produto_id", [0, -1, MAIOR_ID + 1, ID_GIGANTE])
def test_produto_id_fora_do_limite_responde_400(cliente, produto_id):
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/pedidos", json={"produto_id": produto_id, "acucar": 0})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"
    assert "produto_id" in resposta.json()["mensagem"]


def test_maior_produto_id_aceito_chega_ao_service(cliente):
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/pedidos", json={"produto_id": MAIOR_ID, "acucar": 0})

    assert resposta.status_code == 404
    assert resposta.json()["erro"] == "BEBIDA_NAO_ENCONTRADA"


@pytest.mark.parametrize("produto_id", [True, "1", 1.0])
def test_produto_id_que_nao_e_inteiro_do_json_responde_400(cliente, produto_id):
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/pedidos", json={"produto_id": produto_id, "acucar": 0})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"
