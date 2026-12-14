import pytest
from sqlmodel import Session, select

from app.core.database import MAIOR_ID
from app.estoque.models import Item, Reservatorio
from app.produtos.models import Produto


def zerar_estoque(engine, item: Item) -> None:
    with Session(engine) as sessao:
        reservatorio = sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()
        reservatorio.atual = 0
        sessao.add(reservatorio)
        sessao.commit()


def test_get_produtos_devolve_o_cardapio_completo(cliente):
    resposta = cliente.get("/produtos")

    assert resposta.status_code == 200
    cardapio = resposta.json()
    assert len(cardapio) == 5
    assert cardapio[0] == {
        "id": 1,
        "nome": "Café expresso",
        "preco": 4.0,
        "preparo_seg": 5,
        "disponivel": True,
    }


def test_get_produtos_mostra_o_preco_em_reais(cliente):
    precos = {bebida["id"]: bebida["preco"] for bebida in cliente.get("/produtos").json()}

    assert precos == {1: 4.0, 2: 4.5, 3: 6.0, 4: 6.5, 5: 7.0}


def test_get_produtos_reflete_a_falta_de_estoque(cliente, engine):
    zerar_estoque(engine, Item.CHOCOLATE)

    cardapio = cliente.get("/produtos").json()
    disponiveis = {bebida["id"]: bebida["disponivel"] for bebida in cardapio}

    assert disponiveis == {1: True, 2: True, 3: True, 4: False, 5: False}


# --- PUT /operador/produtos/{id}/preco (RN10) ---


def alterar_preco(cliente, cabecalho, produto_id, corpo):
    return cliente.put(f"/operador/produtos/{produto_id}/preco", json=corpo, headers=cabecalho)


def test_alterar_preco_sem_token_responde_401(cliente):
    resposta = cliente.put("/operador/produtos/4/preco", json={"preco": 7})

    assert resposta.status_code == 401
    assert resposta.json()["erro"] == "NAO_AUTORIZADO"


def test_sem_token_responde_401_mesmo_com_corpo_invalido(cliente):
    resposta = cliente.put("/operador/produtos/4/preco", json={"preco": "abc"})

    assert resposta.status_code == 401


def test_alterar_preco_devolve_o_preco_anterior_e_o_novo(cliente, cabecalho_operador):
    resposta = alterar_preco(cliente, cabecalho_operador, 4, {"preco": 7.00})

    assert resposta.status_code == 200
    assert resposta.json() == {"id": 4, "nome": "Cappuccino", "preco_anterior": 6.5, "preco": 7.0}


def test_cardapio_mostra_o_preco_novo(cliente, cabecalho_operador):
    alterar_preco(cliente, cabecalho_operador, 1, {"preco": 4.25})

    precos = {bebida["id"]: bebida["preco"] for bebida in cliente.get("/produtos").json()}
    assert precos == {1: 4.25, 2: 4.5, 3: 6.0, 4: 6.5, 5: 7.0}


@pytest.mark.parametrize(
    ("enviado", "centavos"), [(7, 700), (6.55, 655), (0.1, 10), (0.01, 1), (19.99, 1999)]
)
def test_preco_em_reais_vira_centavos_sem_erro_de_arredondamento(
    cliente, cabecalho_operador, enviado, centavos
):
    resposta = alterar_preco(cliente, cabecalho_operador, 4, {"preco": enviado})

    assert resposta.status_code == 200
    assert resposta.json()["preco"] == centavos / 100


def test_novo_pedido_paga_o_preco_novo(cliente, cabecalho_operador):
    alterar_preco(cliente, cabecalho_operador, 1, {"preco": 3.00})
    cliente.post("/credito", json={"valor": 5})

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})

    assert resposta.status_code == 201
    assert resposta.json()["preco"] == 3.0
    assert resposta.json()["credito"] == 2.0


def test_pedido_ja_feito_mantem_o_preco_que_pagou(cliente, cabecalho_operador):
    cliente.post("/credito", json={"valor": 5})
    pedido_id = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0}).json()["id"]

    alterar_preco(cliente, cabecalho_operador, 1, {"preco": 4.80})

    assert cliente.get(f"/pedidos/{pedido_id}").json()["preco"] == 4.0
    cancelado = cliente.post(f"/pedidos/{pedido_id}/cancelar").json()
    assert cancelado["credito"] == 5.0  # o estorno devolve o que foi pago, e não o preço novo


def test_preco_novo_acima_do_credito_responde_402(cliente, cabecalho_operador):
    alterar_preco(cliente, cabecalho_operador, 1, {"preco": 12.00})
    cliente.post("/credito", json={"valor": 10})

    resposta = cliente.post("/pedidos", json={"produto_id": 1, "acucar": 0})

    assert resposta.status_code == 402


@pytest.mark.parametrize("preco", [0, -1, -6.5])
def test_preco_que_nao_e_maior_que_zero_responde_400(cliente, cabecalho_operador, preco):
    resposta = alterar_preco(cliente, cabecalho_operador, 4, {"preco": preco})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "PRECO_INVALIDO"
    assert cliente.get("/produtos").json()[3]["preco"] == 6.5


@pytest.mark.parametrize(
    "corpo",
    [
        {"preco": 6.555},  # mais de 2 casas decimais
        {"preco": "6.50"},  # texto
        {"preco": True},
        {"preco": None},
        {"preco": 1e30},  # não caberia no banco em centavos
        {},
    ],
)
def test_preco_em_formato_invalido_responde_400(cliente, cabecalho_operador, corpo):
    resposta = alterar_preco(cliente, cabecalho_operador, 4, corpo)

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"


def test_maior_preco_que_cabe_no_banco_e_gravado_sem_erro(cliente, cabecalho_operador, engine):
    reais = MAIOR_ID // 100  # inteiro do JSON, sem perda de precisão de float

    resposta = alterar_preco(cliente, cabecalho_operador, 4, {"preco": reais})

    assert resposta.status_code == 200
    with Session(engine) as sessao:
        assert sessao.get(Produto, 4).preco_centavos == reais * 100


def test_alterar_preco_de_bebida_inexistente_responde_404(cliente, cabecalho_operador):
    resposta = alterar_preco(cliente, cabecalho_operador, 99, {"preco": 7})

    assert resposta.status_code == 404
    assert resposta.json() == {
        "erro": "BEBIDA_NAO_ENCONTRADA",
        "mensagem": "Não existe bebida com id 99.",
    }


@pytest.mark.parametrize("produto_id", [0, -1, MAIOR_ID + 1, "abc"])
def test_id_invalido_na_rota_responde_400(cliente, cabecalho_operador, produto_id):
    resposta = alterar_preco(cliente, cabecalho_operador, produto_id, {"preco": 7})

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"


def test_maior_id_na_rota_chega_ao_service_e_responde_404(cliente, cabecalho_operador):
    resposta = alterar_preco(cliente, cabecalho_operador, MAIOR_ID, {"preco": 7})

    assert resposta.status_code == 404


def test_swagger_documenta_os_erros_da_alteracao_de_preco(cliente):
    rota = "/operador/produtos/{produto_id}/preco"
    respostas = cliente.get("/openapi.json").json()["paths"][rota]["put"]["responses"]

    assert set(respostas) == {"200", "400", "401", "404"}
    for status in ["400", "401", "404"]:
        esquema = respostas[status]["content"]["application/json"]["schema"]
        assert esquema == {"$ref": "#/components/schemas/ErroResposta"}
