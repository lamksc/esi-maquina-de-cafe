from datetime import timedelta

import pytest
from sqlmodel import select

from app.core.erros import CreditoInsuficiente
from app.estoque.erros import EstoqueInsuficiente
from app.estoque.models import Item, Reservatorio
from app.estoque.service import listar_estoque
from app.maquina.erros import MaquinaIndisponivel, MaquinaOcupada
from app.maquina.models import EstadoMaquina, Maquina
from app.pedidos.erros import PedidoNaoCancelavel, PedidoNaoEncontrado
from app.pedidos.models import Pedido, StatusPedido
from app.pedidos.service import cancelar_pedido, consultar_pedido, criar_pedido
from app.produtos.erros import BebidaNaoEncontrada

CAPPUCCINO = 4
CHOCOLATE_QUENTE = 5
EXPRESSO = 1


def mudar_maquina(sessao, estado: EstadoMaquina | None = None, credito: int | None = None) -> None:
    maquina = sessao.exec(select(Maquina)).one()
    if estado is not None:
        maquina.estado = estado
    if credito is not None:
        maquina.credito_centavos = credito
    sessao.add(maquina)
    sessao.commit()


def mudar_estoque(sessao, item: Item, atual: int) -> None:
    reservatorio = sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()
    reservatorio.atual = atual
    sessao.add(reservatorio)
    sessao.commit()


def maquina(sessao) -> Maquina:
    return sessao.exec(select(Maquina)).one()


# --- Criar (RN02, RN03, RN04) ---


def test_criar_pedido_do_exemplo_do_enunciado(sessao, relogio):
    mudar_maquina(sessao, credito=1000)

    pedido, credito = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=2)

    assert credito == 350
    assert pedido.id == 1
    assert pedido.produto == "Cappuccino"
    assert pedido.acucar_porcoes == 2
    assert pedido.preco_centavos == 650
    assert pedido.status == StatusPedido.EM_PREPARO
    assert pedido.criado_em == relogio.agora()
    assert pedido.previsao_termino == relogio.agora() + timedelta(seconds=12)


def test_criar_pedido_desconta_a_receita_o_acucar_e_o_copo(sessao, relogio):
    mudar_maquina(sessao, credito=1000)

    criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=2)

    # Os mesmos números do exemplo 9 do enunciado.
    assert listar_estoque(sessao) == {
        Item.AGUA: 1960,
        Item.CAFE: 492,
        Item.LEITE: 900,
        Item.CHOCOLATE: 395,
        Item.ACUCAR: 290,
        Item.COPO: 49,
    }


def test_criar_pedido_poe_a_maquina_em_preparo(sessao, relogio):
    mudar_maquina(sessao, credito=1000)

    criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)

    assert maquina(sessao).estado == EstadoMaquina.PREPARANDO
    assert maquina(sessao).credito_centavos == 350


def test_criar_pedido_com_credito_exato_zera_o_credito(sessao, relogio):
    mudar_maquina(sessao, credito=400)

    _, credito = criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)

    assert credito == 0


def test_pedido_grava_o_preco_pago(sessao, relogio):
    mudar_maquina(sessao, credito=1000)

    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)

    assert sessao.get(Pedido, pedido.id).preco_centavos == 650


def test_bebida_inexistente(sessao, relogio):
    mudar_maquina(sessao, credito=1000)

    with pytest.raises(BebidaNaoEncontrada):
        criar_pedido(sessao, relogio, 99, acucar_porcoes=0)


def test_credito_insuficiente_nao_muda_nada(sessao, relogio):
    mudar_maquina(sessao, credito=350)

    with pytest.raises(CreditoInsuficiente, match=r"R\$ 3,50 não cobre o preço de R\$ 7,00"):
        criar_pedido(sessao, relogio, CHOCOLATE_QUENTE, acucar_porcoes=0)

    assert maquina(sessao).credito_centavos == 350
    assert maquina(sessao).estado == EstadoMaquina.PRONTA
    assert listar_estoque(sessao)[Item.COPO] == 50
    assert sessao.exec(select(Pedido)).first() is None


def test_maquina_preparando_recusa_novo_pedido(sessao, relogio):
    mudar_maquina(sessao, credito=2000)
    criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)

    with pytest.raises(MaquinaOcupada):
        criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)


@pytest.mark.parametrize("estado", [EstadoMaquina.MANUTENCAO, EstadoMaquina.AGUARDANDO_LIMPEZA])
def test_maquina_indisponivel_recusa_pedido(sessao, relogio, estado):
    mudar_maquina(sessao, estado=estado, credito=1000)

    with pytest.raises(MaquinaIndisponivel):
        criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)


def test_falta_de_ingrediente_nao_cobra_nem_desconta(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    mudar_estoque(sessao, Item.LEITE, 99)

    with pytest.raises(EstoqueInsuficiente, match="leite"):
        criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)

    assert maquina(sessao).credito_centavos == 1000
    assert maquina(sessao).estado == EstadoMaquina.PRONTA
    assert listar_estoque(sessao)[Item.AGUA] == 2000


def test_falta_de_copo_recusa_pedido(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    mudar_estoque(sessao, Item.COPO, 0)

    with pytest.raises(EstoqueInsuficiente, match="copo"):
        criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)


def test_falta_de_acucar_recusa_pedido_e_diz_que_e_o_acucar(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    mudar_estoque(sessao, Item.ACUCAR, 14)

    with pytest.raises(EstoqueInsuficiente, match="açúcar"):
        criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=3)


def test_acucar_exato_no_estoque_e_aceito(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    mudar_estoque(sessao, Item.ACUCAR, 15)

    criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=3)

    assert listar_estoque(sessao)[Item.ACUCAR] == 0


def test_sem_acucar_no_estoque_ainda_aceita_pedido_sem_acucar(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    mudar_estoque(sessao, Item.ACUCAR, 0)

    pedido, _ = criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)

    assert pedido.status == StatusPedido.EM_PREPARO


# --- Consultar (RN04) ---


def test_pedido_continua_em_preparo_um_segundo_antes_do_fim(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)

    relogio.avancar(11)

    assert consultar_pedido(sessao, relogio, pedido.id).status == StatusPedido.EM_PREPARO


def test_pedido_vira_concluido_ao_fim_do_preparo(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)

    relogio.avancar(12)

    assert consultar_pedido(sessao, relogio, pedido.id).status == StatusPedido.CONCLUIDO


def test_depois_do_preparo_a_maquina_aceita_novo_pedido(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)
    relogio.avancar(5)

    pedido, credito = criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)

    assert pedido.id == 2
    assert credito == 200
    assert maquina(sessao).preparos_desde_limpeza == 1


def test_consultar_pedido_inexistente(sessao, relogio):
    with pytest.raises(PedidoNaoEncontrado):
        consultar_pedido(sessao, relogio, 99)


# --- Cancelar (RN05) ---


def test_cancelar_devolve_o_credito_e_libera_a_maquina(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=2)
    relogio.avancar(3)

    cancelado, credito = cancelar_pedido(sessao, relogio, pedido.id)

    assert cancelado.status == StatusPedido.CANCELADO
    assert credito == 1000
    assert maquina(sessao).estado == EstadoMaquina.PRONTA
    assert maquina(sessao).preparos_desde_limpeza == 0


def test_cancelar_nao_devolve_os_ingredientes(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=2)

    cancelar_pedido(sessao, relogio, pedido.id)

    assert listar_estoque(sessao)[Item.LEITE] == 900
    assert listar_estoque(sessao)[Item.COPO] == 49


def test_cancelado_continua_cancelado_depois_do_tempo_de_preparo(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)
    cancelar_pedido(sessao, relogio, pedido.id)

    relogio.avancar(60)

    assert consultar_pedido(sessao, relogio, pedido.id).status == StatusPedido.CANCELADO


def test_depois_de_cancelar_a_maquina_aceita_novo_pedido(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)
    cancelar_pedido(sessao, relogio, pedido.id)

    _, credito = criar_pedido(sessao, relogio, EXPRESSO, acucar_porcoes=0)

    assert credito == 600


def test_nao_cancela_pedido_concluido(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)
    relogio.avancar(12)

    with pytest.raises(PedidoNaoCancelavel, match="CONCLUIDO"):
        cancelar_pedido(sessao, relogio, pedido.id)

    assert maquina(sessao).credito_centavos == 350


def test_nao_cancela_duas_vezes(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    pedido, _ = criar_pedido(sessao, relogio, CAPPUCCINO, acucar_porcoes=0)
    cancelar_pedido(sessao, relogio, pedido.id)

    with pytest.raises(PedidoNaoCancelavel, match="CANCELADO"):
        cancelar_pedido(sessao, relogio, pedido.id)

    assert maquina(sessao).credito_centavos == 1000


def test_cancelar_pedido_inexistente(sessao, relogio):
    with pytest.raises(PedidoNaoEncontrado):
        cancelar_pedido(sessao, relogio, 99)
