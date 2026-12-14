import pytest
from sqlmodel import select

from app.estoque.models import Item, Reservatorio
from app.produtos.erros import BebidaNaoEncontrada
from app.produtos.service import (
    buscar_bebida,
    esta_disponivel,
    ingredientes_do_pedido,
    ingredientes_necessarios,
    listar_cardapio,
)

RECEITA_CAPPUCCINO = {Item.AGUA: 40, Item.CAFE: 8, Item.LEITE: 100, Item.CHOCOLATE: 5}
ESTOQUE_EXATO_PARA_CAPPUCCINO = {**RECEITA_CAPPUCCINO, Item.COPO: 1, Item.ACUCAR: 0}


def mudar_estoque(sessao, item: Item, atual: int) -> None:
    reservatorio = sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()
    reservatorio.atual = atual
    sessao.add(reservatorio)
    sessao.commit()


def test_disponivel_com_estoque_exatamente_igual_a_receita():
    assert esta_disponivel(RECEITA_CAPPUCCINO, ESTOQUE_EXATO_PARA_CAPPUCCINO) is True


def test_indisponivel_quando_falta_uma_unidade_de_um_ingrediente():
    estoque = {**ESTOQUE_EXATO_PARA_CAPPUCCINO, Item.LEITE: 99}

    assert esta_disponivel(RECEITA_CAPPUCCINO, estoque) is False


def test_indisponivel_sem_copo():
    estoque = {**ESTOQUE_EXATO_PARA_CAPPUCCINO, Item.COPO: 0}

    assert esta_disponivel(RECEITA_CAPPUCCINO, estoque) is False


def test_falta_de_acucar_nao_deixa_a_bebida_indisponivel():
    estoque_sem_acucar = {**ESTOQUE_EXATO_PARA_CAPPUCCINO, Item.ACUCAR: 0}

    assert esta_disponivel(RECEITA_CAPPUCCINO, estoque_sem_acucar) is True


def test_item_ausente_do_estoque_conta_como_zero():
    estoque_so_com_agua_e_copo = {Item.AGUA: 1000, Item.COPO: 10}

    assert esta_disponivel(RECEITA_CAPPUCCINO, estoque_so_com_agua_e_copo) is False


def test_cardapio_tem_as_5_bebidas_em_ordem_de_id(sessao):
    cardapio = listar_cardapio(sessao)

    assert [bebida.id for bebida in cardapio] == [1, 2, 3, 4, 5]
    assert cardapio[3].nome == "Cappuccino"
    assert cardapio[3].preco_centavos == 650
    assert cardapio[3].preparo_seg == 12


def test_com_estoque_cheio_todas_estao_disponiveis(sessao):
    assert all(bebida.disponivel for bebida in listar_cardapio(sessao))


def test_sem_leite_so_os_cafes_sem_leite_ficam_disponiveis(sessao):
    mudar_estoque(sessao, Item.LEITE, 0)

    disponiveis = {bebida.id: bebida.disponivel for bebida in listar_cardapio(sessao)}

    assert disponiveis == {1: True, 2: True, 3: False, 4: False, 5: False}


def test_sem_copos_nenhuma_bebida_fica_disponivel(sessao):
    mudar_estoque(sessao, Item.COPO, 0)

    assert not any(bebida.disponivel for bebida in listar_cardapio(sessao))


def test_ingredientes_somam_acucar_em_porcoes_de_5_gramas_e_um_copo():
    assert ingredientes_necessarios(RECEITA_CAPPUCCINO, acucar_porcoes=2) == {
        **RECEITA_CAPPUCCINO,
        Item.ACUCAR: 10,
        Item.COPO: 1,
    }


def test_ingredientes_sem_acucar_nao_pedem_acucar():
    assert Item.ACUCAR not in ingredientes_necessarios(RECEITA_CAPPUCCINO, acucar_porcoes=0)


def test_ingredientes_nao_alteram_a_receita_original():
    receita = dict(RECEITA_CAPPUCCINO)

    ingredientes_necessarios(receita, acucar_porcoes=3)

    assert receita == RECEITA_CAPPUCCINO


def test_ingredientes_do_pedido_leem_a_receita_do_banco(sessao):
    assert ingredientes_do_pedido(sessao, produto_id=5, acucar_porcoes=3) == {
        Item.AGUA: 50,
        Item.LEITE: 120,
        Item.CHOCOLATE: 30,
        Item.ACUCAR: 15,
        Item.COPO: 1,
    }


def test_buscar_bebida_existente(sessao):
    assert buscar_bebida(sessao, 4).nome == "Cappuccino"


@pytest.mark.parametrize("produto_id", [0, 6, -1])
def test_buscar_bebida_inexistente(sessao, produto_id):
    with pytest.raises(BebidaNaoEncontrada):
        buscar_bebida(sessao, produto_id)
