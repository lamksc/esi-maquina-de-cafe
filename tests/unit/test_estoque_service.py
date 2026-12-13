from app.estoque.models import Item
from app.estoque.service import listar_estoque


def test_listar_estoque_devolve_o_nivel_atual_de_cada_item(sessao):
    assert listar_estoque(sessao) == {
        Item.AGUA: 2000,
        Item.CAFE: 500,
        Item.LEITE: 1000,
        Item.CHOCOLATE: 400,
        Item.ACUCAR: 300,
        Item.COPO: 50,
    }
