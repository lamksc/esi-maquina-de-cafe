import pytest
from sqlmodel import select

from app.estoque.erros import EstoqueInsuficiente, ReabastecimentoAcimaDaCapacidade
from app.estoque.models import Item, Reservatorio
from app.estoque.service import (
    consultar_niveis,
    consumir,
    listar_estoque,
    reabastecer,
    verificar_estoque,
)
from app.maquina.erros import MaquinaForaDeManutencao
from app.maquina.models import EstadoMaquina, Maquina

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


# --- Níveis e alerta de nível baixo ---


def nivel_de(sessao, item: Item):
    return next(nivel for nivel in consultar_niveis(sessao) if nivel.item == item)


def test_niveis_vem_na_ordem_do_enunciado_com_capacidade_e_alerta(sessao):
    niveis = consultar_niveis(sessao)

    assert [nivel.item for nivel in niveis] == list(ESTOQUE_CHEIO)
    assert niveis[0].atual == 2000
    assert niveis[0].capacidade == 2000
    assert niveis[0].alerta == 400
    assert not any(nivel.nivel_baixo for nivel in niveis)


def test_exatamente_no_alerta_ainda_nao_e_nivel_baixo(sessao):
    mudar_estoque(sessao, Item.AGUA, 400)

    assert nivel_de(sessao, Item.AGUA).nivel_baixo is False


def test_uma_unidade_abaixo_do_alerta_e_nivel_baixo(sessao):
    mudar_estoque(sessao, Item.AGUA, 399)

    assert nivel_de(sessao, Item.AGUA).nivel_baixo is True


@pytest.mark.parametrize(
    ("item", "alerta"),
    [
        (Item.AGUA, 400),
        (Item.CAFE, 100),
        (Item.LEITE, 200),
        (Item.CHOCOLATE, 80),
        (Item.ACUCAR, 60),
        (Item.COPO, 10),
    ],
)
def test_alerta_de_cada_item_segue_o_enunciado(sessao, item, alerta):
    mudar_estoque(sessao, item, alerta - 1)

    assert nivel_de(sessao, item).nivel_baixo is True
    assert nivel_de(sessao, item).alerta == alerta


# --- Reabastecer (RN09) ---


def mudar_estado(sessao, estado: EstadoMaquina) -> None:
    maquina = sessao.exec(select(Maquina)).one()
    maquina.estado = estado
    sessao.add(maquina)
    sessao.commit()


@pytest.fixture
def em_manutencao(sessao):
    mudar_estado(sessao, EstadoMaquina.MANUTENCAO)


@pytest.mark.usefixtures("em_manutencao")
def test_reabastecer_soma_a_quantidade(sessao, relogio):
    mudar_estoque(sessao, Item.LEITE, 300)

    nivel = reabastecer(sessao, relogio, Item.LEITE, 500)

    assert nivel.atual == 800
    assert listar_estoque(sessao)[Item.LEITE] == 800


@pytest.mark.usefixtures("em_manutencao")
def test_reabastecer_ate_exatamente_a_capacidade(sessao, relogio):
    mudar_estoque(sessao, Item.COPO, 9)

    nivel = reabastecer(sessao, relogio, Item.COPO, 41)

    assert nivel.atual == 50
    assert nivel.nivel_baixo is False


@pytest.mark.usefixtures("em_manutencao")
def test_reabastecer_uma_unidade_acima_da_capacidade_nao_muda_nada(sessao, relogio):
    mudar_estoque(sessao, Item.COPO, 9)

    with pytest.raises(ReabastecimentoAcimaDaCapacidade) as erro:
        reabastecer(sessao, relogio, Item.COPO, 42)

    assert erro.value.mensagem == (
        "Não cabe 42 un. de copo. O reservatório tem 9 de 50 un., "
        "então cabem no máximo mais 41."
    )
    assert listar_estoque(sessao)[Item.COPO] == 9


@pytest.mark.usefixtures("em_manutencao")
def test_reabastecer_reservatorio_cheio_e_recusado(sessao, relogio):
    with pytest.raises(ReabastecimentoAcimaDaCapacidade):
        reabastecer(sessao, relogio, Item.AGUA, 1)


@pytest.mark.parametrize(
    "estado",
    [EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO, EstadoMaquina.AGUARDANDO_LIMPEZA],
)
def test_reabastecer_fora_da_manutencao_e_recusado(sessao, relogio, estado):
    mudar_estado(sessao, estado)
    mudar_estoque(sessao, Item.CAFE, 50)

    with pytest.raises(MaquinaForaDeManutencao, match=estado):
        reabastecer(sessao, relogio, Item.CAFE, 100)

    assert listar_estoque(sessao)[Item.CAFE] == 50
