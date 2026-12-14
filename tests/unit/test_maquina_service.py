from datetime import timedelta

import pytest
from sqlmodel import select

from app.core.erros import CreditoInsuficiente
from app.maquina.erros import (
    LimiteDeCreditoExcedido,
    MaquinaForaDeManutencao,
    MaquinaIndisponivel,
    MaquinaJaEmManutencao,
    MaquinaOcupada,
    ValorNaoAceito,
)
from app.maquina.models import EstadoMaquina, Maquina
from app.maquina.service import (
    PREPAROS_ATE_A_LIMPEZA,
    cancelar_preparo,
    consultar_maquina,
    devolver_troco,
    entrar_em_manutencao,
    iniciar_preparo,
    inserir_credito,
    registrar_limpeza,
    sair_da_manutencao,
    verificar_em_manutencao,
    verificar_pedido,
)


def mudar_maquina(
    sessao,
    estado: EstadoMaquina | None = None,
    credito: int | None = None,
    preparos: int | None = None,
) -> None:
    maquina = sessao.exec(select(Maquina)).one()
    if estado is not None:
        maquina.estado = estado
    if credito is not None:
        maquina.credito_centavos = credito
    if preparos is not None:
        maquina.preparos_desde_limpeza = preparos
    sessao.add(maquina)
    sessao.commit()


def test_maquina_comeca_pronta_e_sem_credito(sessao, relogio):
    maquina = consultar_maquina(sessao, relogio)

    assert maquina.estado == EstadoMaquina.PRONTA
    assert maquina.credito_centavos == 0
    assert maquina.preparo_termina_em is None


@pytest.mark.parametrize("valor", [50, 100, 200, 500, 1000, 2000])
def test_aceita_cada_valor_permitido(sessao, relogio, valor):
    assert inserir_credito(sessao, relogio, valor) == valor
    assert consultar_maquina(sessao, relogio).credito_centavos == valor


@pytest.mark.parametrize("valor", [0, 25, 300, 5000, -50])
def test_recusa_valores_fora_da_lista(sessao, relogio, valor):
    with pytest.raises(ValorNaoAceito):
        inserir_credito(sessao, relogio, valor)

    assert consultar_maquina(sessao, relogio).credito_centavos == 0


def test_credito_se_acumula(sessao, relogio):
    inserir_credito(sessao, relogio, 1000)

    assert inserir_credito(sessao, relogio, 50) == 1050


def test_aceita_chegar_exatamente_ao_limite_de_50_reais(sessao, relogio):
    mudar_maquina(sessao, credito=3000)

    assert inserir_credito(sessao, relogio, 2000) == 5000


def test_recusa_passar_do_limite_por_50_centavos(sessao, relogio):
    mudar_maquina(sessao, credito=5000)

    with pytest.raises(LimiteDeCreditoExcedido):
        inserir_credito(sessao, relogio, 50)

    assert consultar_maquina(sessao, relogio).credito_centavos == 5000


def test_aceita_credito_durante_o_preparo(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.PREPARANDO)

    assert inserir_credito(sessao, relogio, 100) == 100


@pytest.mark.parametrize("estado", [EstadoMaquina.MANUTENCAO, EstadoMaquina.AGUARDANDO_LIMPEZA])
def test_recusa_credito_com_a_maquina_indisponivel(sessao, relogio, estado):
    mudar_maquina(sessao, estado=estado)

    with pytest.raises(MaquinaIndisponivel):
        inserir_credito(sessao, relogio, 100)

    assert consultar_maquina(sessao, relogio).credito_centavos == 0


def test_troco_devolve_tudo_e_zera_o_credito(sessao, relogio):
    mudar_maquina(sessao, credito=350)

    assert devolver_troco(sessao) == 350
    assert consultar_maquina(sessao, relogio).credito_centavos == 0


def test_troco_sem_credito_devolve_zero(sessao):
    assert devolver_troco(sessao) == 0


@pytest.mark.parametrize("estado", list(EstadoMaquina))
def test_troco_funciona_em_qualquer_estado(sessao, estado):
    mudar_maquina(sessao, estado=estado, credito=700)

    assert devolver_troco(sessao) == 700
    assert sessao.exec(select(Maquina)).one().estado == estado


# --- Pedido: verificar, iniciar e cancelar o preparo (RN02 a RN05) ---


def preparar(sessao, relogio, preco=400, segundos=5) -> None:
    termino = relogio.agora() + timedelta(seconds=segundos)
    iniciar_preparo(sessao, relogio, preco, termino)
    sessao.commit()


def test_verificar_pedido_aceita_credito_igual_ao_preco(sessao, relogio):
    mudar_maquina(sessao, credito=650)

    verificar_pedido(sessao, relogio, 650)  # não levanta erro


def test_verificar_pedido_recusa_credito_um_centavo_abaixo(sessao, relogio):
    mudar_maquina(sessao, credito=649)

    with pytest.raises(CreditoInsuficiente, match=r"R\$ 6,49 não cobre o preço de R\$ 6,50"):
        verificar_pedido(sessao, relogio, 650)


def test_verificar_pedido_recusa_com_a_maquina_preparando(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.PREPARANDO, credito=1000)

    with pytest.raises(MaquinaOcupada):
        verificar_pedido(sessao, relogio, 400)


@pytest.mark.parametrize("estado", [EstadoMaquina.MANUTENCAO, EstadoMaquina.AGUARDANDO_LIMPEZA])
def test_verificar_pedido_recusa_com_a_maquina_indisponivel(sessao, relogio, estado):
    mudar_maquina(sessao, estado=estado, credito=1000)

    with pytest.raises(MaquinaIndisponivel):
        verificar_pedido(sessao, relogio, 400)


def test_iniciar_preparo_cobra_e_passa_a_preparando(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    termino = relogio.agora() + timedelta(seconds=12)

    assert iniciar_preparo(sessao, relogio, 650, termino) == 350

    maquina = sessao.exec(select(Maquina)).one()
    assert maquina.estado == EstadoMaquina.PREPARANDO
    assert maquina.credito_centavos == 350
    assert maquina.preparo_termina_em == termino


def test_iniciar_preparo_sem_credito_nao_muda_nada(sessao, relogio):
    with pytest.raises(CreditoInsuficiente):
        iniciar_preparo(sessao, relogio, 400, relogio.agora())

    assert sessao.exec(select(Maquina)).one().estado == EstadoMaquina.PRONTA


def test_continua_preparando_um_segundo_antes_do_fim(sessao, relogio):
    mudar_maquina(sessao, credito=400)
    preparar(sessao, relogio, segundos=5)

    relogio.avancar(4)

    assert consultar_maquina(sessao, relogio).estado == EstadoMaquina.PREPARANDO


def test_volta_a_pronta_no_fim_do_preparo_e_conta_o_preparo(sessao, relogio):
    mudar_maquina(sessao, credito=400)
    preparar(sessao, relogio, segundos=5)

    relogio.avancar(5)
    maquina = consultar_maquina(sessao, relogio)

    assert maquina.estado == EstadoMaquina.PRONTA
    assert maquina.preparos_desde_limpeza == 1
    assert maquina.preparo_termina_em is None


def test_o_preparo_so_e_contado_uma_vez(sessao, relogio):
    mudar_maquina(sessao, credito=400)
    preparar(sessao, relogio)
    relogio.avancar(60)

    consultar_maquina(sessao, relogio)
    consultar_maquina(sessao, relogio)

    assert consultar_maquina(sessao, relogio).preparos_desde_limpeza == 1


def test_preparo_anterior_ao_limite_volta_a_pronta(sessao, relogio):
    mudar_maquina(sessao, credito=400, preparos=PREPAROS_ATE_A_LIMPEZA - 2)
    preparar(sessao, relogio)
    relogio.avancar(5)

    assert consultar_maquina(sessao, relogio).estado == EstadoMaquina.PRONTA


def test_trigesimo_preparo_exige_limpeza(sessao, relogio):
    mudar_maquina(sessao, credito=400, preparos=PREPAROS_ATE_A_LIMPEZA - 1)
    preparar(sessao, relogio)
    relogio.avancar(5)

    maquina = consultar_maquina(sessao, relogio)

    assert maquina.estado == EstadoMaquina.AGUARDANDO_LIMPEZA
    assert maquina.preparos_desde_limpeza == PREPAROS_ATE_A_LIMPEZA


def test_credito_e_recusado_se_o_preparo_que_acabou_exigiu_limpeza(sessao, relogio):
    mudar_maquina(sessao, credito=400, preparos=PREPAROS_ATE_A_LIMPEZA - 1)
    preparar(sessao, relogio)
    relogio.avancar(5)

    with pytest.raises(MaquinaIndisponivel):
        inserir_credito(sessao, relogio, 100)


def test_cancelar_preparo_devolve_o_credito_e_volta_a_pronta(sessao, relogio):
    mudar_maquina(sessao, credito=1000)
    preparar(sessao, relogio, preco=650, segundos=12)

    assert cancelar_preparo(sessao, 650) == 1000

    maquina = sessao.exec(select(Maquina)).one()
    assert maquina.estado == EstadoMaquina.PRONTA
    assert maquina.preparo_termina_em is None
    assert maquina.preparos_desde_limpeza == 0  # cancelado não conta (RN07)


def test_cancelar_preparo_pode_passar_do_limite_de_credito(sessao, relogio):
    mudar_maquina(sessao, credito=5000)
    preparar(sessao, relogio, preco=700)
    inserir_credito(sessao, relogio, 500)  # 43 + 5 = 48 reais

    assert cancelar_preparo(sessao, 700) == 5500


# --- Manutenção (RN08) ---


def maquina_no_banco(sessao) -> Maquina:
    sessao.expire_all()
    return sessao.exec(select(Maquina)).one()


@pytest.mark.parametrize("estado", [EstadoMaquina.PRONTA, EstadoMaquina.AGUARDANDO_LIMPEZA])
def test_entra_em_manutencao_a_partir_dos_estados_permitidos(sessao, relogio, estado):
    mudar_maquina(sessao, estado=estado)

    assert entrar_em_manutencao(sessao, relogio).estado == EstadoMaquina.MANUTENCAO
    assert maquina_no_banco(sessao).estado == EstadoMaquina.MANUTENCAO


def test_nao_entra_em_manutencao_durante_o_preparo(sessao, relogio):
    mudar_maquina(sessao, credito=400)
    preparar(sessao, relogio)

    with pytest.raises(MaquinaOcupada, match="Espere terminar"):
        entrar_em_manutencao(sessao, relogio)

    assert maquina_no_banco(sessao).estado == EstadoMaquina.PREPARANDO


def test_entra_em_manutencao_quando_o_preparo_ja_terminou(sessao, relogio):
    mudar_maquina(sessao, credito=400)
    preparar(sessao, relogio)
    relogio.avancar(5)

    maquina = entrar_em_manutencao(sessao, relogio)

    assert maquina.estado == EstadoMaquina.MANUTENCAO
    assert maquina.preparos_desde_limpeza == 1  # o preparo foi contado antes


def test_trigesimo_preparo_que_terminou_permite_entrar_em_manutencao(sessao, relogio):
    mudar_maquina(sessao, credito=400, preparos=PREPAROS_ATE_A_LIMPEZA - 1)
    preparar(sessao, relogio)
    relogio.avancar(5)

    maquina = entrar_em_manutencao(sessao, relogio)

    assert maquina.estado == EstadoMaquina.MANUTENCAO
    assert maquina.preparos_desde_limpeza == PREPAROS_ATE_A_LIMPEZA


def test_nao_entra_em_manutencao_duas_vezes(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.MANUTENCAO)

    with pytest.raises(MaquinaJaEmManutencao):
        entrar_em_manutencao(sessao, relogio)


def test_sair_da_manutencao_volta_a_pronta(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.MANUTENCAO, preparos=PREPAROS_ATE_A_LIMPEZA - 1)

    assert sair_da_manutencao(sessao, relogio).estado == EstadoMaquina.PRONTA
    assert maquina_no_banco(sessao).estado == EstadoMaquina.PRONTA


def test_sair_sem_limpar_volta_a_aguardando_limpeza(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.MANUTENCAO, preparos=PREPAROS_ATE_A_LIMPEZA)

    assert sair_da_manutencao(sessao, relogio).estado == EstadoMaquina.AGUARDANDO_LIMPEZA


@pytest.mark.parametrize(
    "estado",
    [EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO, EstadoMaquina.AGUARDANDO_LIMPEZA],
)
def test_nao_sai_da_manutencao_sem_estar_nela(sessao, relogio, estado):
    mudar_maquina(sessao, estado=estado)

    with pytest.raises(MaquinaForaDeManutencao):
        sair_da_manutencao(sessao, relogio)

    assert maquina_no_banco(sessao).estado == estado


def test_manutencao_nao_mexe_no_credito(sessao, relogio):
    mudar_maquina(sessao, credito=350)

    entrar_em_manutencao(sessao, relogio)
    sair_da_manutencao(sessao, relogio)

    assert maquina_no_banco(sessao).credito_centavos == 350


# --- Limpeza (RN07) ---


def test_limpeza_zera_o_contador_e_continua_em_manutencao(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.MANUTENCAO, preparos=PREPAROS_ATE_A_LIMPEZA)

    maquina = registrar_limpeza(sessao, relogio)

    assert maquina.preparos_desde_limpeza == 0
    assert maquina.estado == EstadoMaquina.MANUTENCAO
    assert maquina_no_banco(sessao).preparos_desde_limpeza == 0


def test_limpeza_antes_do_limite_tambem_zera(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.MANUTENCAO, preparos=7)

    assert registrar_limpeza(sessao, relogio).preparos_desde_limpeza == 0


def test_depois_da_limpeza_sair_volta_a_pronta(sessao, relogio):
    mudar_maquina(sessao, estado=EstadoMaquina.MANUTENCAO, preparos=PREPAROS_ATE_A_LIMPEZA)
    registrar_limpeza(sessao, relogio)

    assert sair_da_manutencao(sessao, relogio).estado == EstadoMaquina.PRONTA


@pytest.mark.parametrize(
    "estado",
    [EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO, EstadoMaquina.AGUARDANDO_LIMPEZA],
)
def test_limpeza_fora_da_manutencao_e_recusada(sessao, relogio, estado):
    mudar_maquina(sessao, estado=estado, preparos=PREPAROS_ATE_A_LIMPEZA)

    with pytest.raises(MaquinaForaDeManutencao, match="antes de registrar a limpeza"):
        registrar_limpeza(sessao, relogio)

    assert maquina_no_banco(sessao).preparos_desde_limpeza == PREPAROS_ATE_A_LIMPEZA


def test_verificar_em_manutencao_fala_do_reabastecimento(sessao, relogio):
    with pytest.raises(MaquinaForaDeManutencao, match="antes de reabastecer"):
        verificar_em_manutencao(sessao, relogio)
