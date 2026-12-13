import pytest
from sqlmodel import select

from app.maquina.erros import LimiteDeCreditoExcedido, MaquinaIndisponivel, ValorNaoAceito
from app.maquina.models import EstadoMaquina, Maquina
from app.maquina.service import consultar_maquina, devolver_troco, inserir_credito


def mudar_maquina(sessao, estado: EstadoMaquina | None = None, credito: int | None = None) -> None:
    maquina = sessao.exec(select(Maquina)).one()
    if estado is not None:
        maquina.estado = estado
    if credito is not None:
        maquina.credito_centavos = credito
    sessao.add(maquina)
    sessao.commit()


def test_maquina_comeca_pronta_e_sem_credito(sessao):
    maquina = consultar_maquina(sessao)

    assert maquina.estado == EstadoMaquina.PRONTA
    assert maquina.credito_centavos == 0


@pytest.mark.parametrize("valor", [50, 100, 200, 500, 1000, 2000])
def test_aceita_cada_valor_permitido(sessao, valor):
    assert inserir_credito(sessao, valor) == valor
    assert consultar_maquina(sessao).credito_centavos == valor


@pytest.mark.parametrize("valor", [0, 25, 300, 5000, -50])
def test_recusa_valores_fora_da_lista(sessao, valor):
    with pytest.raises(ValorNaoAceito):
        inserir_credito(sessao, valor)

    assert consultar_maquina(sessao).credito_centavos == 0


def test_credito_se_acumula(sessao):
    inserir_credito(sessao, 1000)

    assert inserir_credito(sessao, 50) == 1050


def test_aceita_chegar_exatamente_ao_limite_de_50_reais(sessao):
    mudar_maquina(sessao, credito=3000)

    assert inserir_credito(sessao, 2000) == 5000


def test_recusa_passar_do_limite_por_50_centavos(sessao):
    mudar_maquina(sessao, credito=5000)

    with pytest.raises(LimiteDeCreditoExcedido):
        inserir_credito(sessao, 50)

    assert consultar_maquina(sessao).credito_centavos == 5000


def test_aceita_credito_durante_o_preparo(sessao):
    mudar_maquina(sessao, estado=EstadoMaquina.PREPARANDO)

    assert inserir_credito(sessao, 100) == 100


@pytest.mark.parametrize("estado", [EstadoMaquina.MANUTENCAO, EstadoMaquina.AGUARDANDO_LIMPEZA])
def test_recusa_credito_com_a_maquina_indisponivel(sessao, estado):
    mudar_maquina(sessao, estado=estado)

    with pytest.raises(MaquinaIndisponivel):
        inserir_credito(sessao, 100)

    assert consultar_maquina(sessao).credito_centavos == 0


def test_troco_devolve_tudo_e_zera_o_credito(sessao):
    mudar_maquina(sessao, credito=350)

    assert devolver_troco(sessao) == 350
    assert consultar_maquina(sessao).credito_centavos == 0


def test_troco_sem_credito_devolve_zero(sessao):
    assert devolver_troco(sessao) == 0


@pytest.mark.parametrize("estado", list(EstadoMaquina))
def test_troco_funciona_em_qualquer_estado(sessao, estado):
    mudar_maquina(sessao, estado=estado, credito=700)

    assert devolver_troco(sessao) == 700
    assert consultar_maquina(sessao).estado == estado
