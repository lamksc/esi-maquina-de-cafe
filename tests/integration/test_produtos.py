from sqlmodel import Session, select

from app.estoque.models import Item, Reservatorio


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
