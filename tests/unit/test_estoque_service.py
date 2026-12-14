import pytest
from sqlmodel import select

from app.estoque.erros import EstoqueInsuficiente
from app.estoque.models import Item, Reservatorio
from app.estoque.service import consumir, listar_estoque, verificar_estoque

ESTOQUE_CHEIO = {
    Item.AGUA: 2000,
    Item.CAFE: 500,
    Item.LEITE: 1000,
    Item.CHOCOLATE: 400,
    Item.ACUCAR: 300,
    Item.COPO: 50,
}


def mudar_estoque(sessao, item: Item, atual: int) -> None:
    reservatorio = sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()
    reservatorio.atual = atual
    sessao.add(reservatorio)
    sessao.commit()


def test_listar_estoque_devolve_o_nivel_atual_de_cada_item(sessao):
    assert listar_estoque(sessao) == ESTOQUE_CHEIO


def test_verificar_aceita_quantidade_exatamente_igual_ao_estoque(sessao):
    mudar_estoque(sessao, Item.ACUCAR, 15)

    verificar_estoque(sessao, {Item.ACUCAR: 15})  # não levanta erro


def test_verificar_avisa_a_falta_de_acucar_na_mensagem(sessao):
    mudar_estoque(sessao, Item.ACUCAR, 10)

    with pytest.raises(EstoqueInsuficiente) as erro:
        verificar_estoque(sessao, {Item.AGUA: 40, Item.ACUCAR: 15})

    assert erro.value.mensagem == "Estoque insuficiente: açúcar (precisa de 15 g, tem 10 g)."


def test_verificar_lista_todos_os_itens_que_faltam(sessao):
    mudar_estoque(sessao, Item.LEITE, 50)
    mudar_estoque(sessao, Item.COPO, 0)

    with pytest.raises(EstoqueInsuficiente) as erro:
        verificar_estoque(sessao, {Item.LEITE: 100, Item.COPO: 1})

    assert "leite (precisa de 100 ml, tem 50 ml)" in erro.value.mensagem
    assert "copo (precisa de 1 un., tem 0 un.)" in erro.value.mensagem


def test_consumir_desconta_so_os_itens_pedidos(sessao):
    consumir(sessao, {Item.AGUA: 40, Item.CAFE: 8, Item.COPO: 1})
    sessao.commit()

    assert listar_estoque(sessao) == {
        **ESTOQUE_CHEIO,
        Item.AGUA: 1960,
        Item.CAFE: 492,
        Item.COPO: 49,
    }


def test_consumir_sem_estoque_nao_desconta_nada(sessao):
    mudar_estoque(sessao, Item.COPO, 0)

    with pytest.raises(EstoqueInsuficiente):
        consumir(sessao, {Item.AGUA: 40, Item.COPO: 1})

    assert listar_estoque(sessao) == {**ESTOQUE_CHEIO, Item.COPO: 0}
