"""Confere que as peças de teste do conftest funcionam como esperado."""

from datetime import datetime

from sqlmodel import select

from app.estoque.models import Item, Reservatorio
from app.maquina.models import EstadoMaquina, Maquina
from app.produtos.models import ItemReceita, Produto


def test_banco_de_teste_vem_com_o_seed(sessao):
    assert len(sessao.exec(select(Produto)).all()) == 5
    assert len(sessao.exec(select(ItemReceita)).all()) == 14
    assert len(sessao.exec(select(Reservatorio)).all()) == 6

    maquina = sessao.exec(select(Maquina)).one()
    assert maquina.estado == EstadoMaquina.PRONTA
    assert maquina.credito_centavos == 0


def test_cada_teste_recebe_um_banco_novo_parte_1(sessao):
    agua = sessao.exec(select(Reservatorio).where(Reservatorio.item == Item.AGUA)).one()
    agua.atual = 0
    sessao.add(agua)
    sessao.commit()


def test_cada_teste_recebe_um_banco_novo_parte_2(sessao):
    # Se o banco fosse compartilhado, a água estaria zerada pelo teste anterior.
    agua = sessao.exec(select(Reservatorio).where(Reservatorio.item == Item.AGUA)).one()
    assert agua.atual == 2000


def test_relogio_falso_so_anda_quando_mandado(relogio):
    assert relogio.agora() == datetime(2026, 3, 10, 14, 30, 0)

    relogio.avancar(12)

    assert relogio.agora() == datetime(2026, 3, 10, 14, 30, 12)


def test_cliente_responde_usando_a_api_real(cliente):
    assert cliente.get("/health").json() == {"status": "ok"}
