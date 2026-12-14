"""Requisições simultâneas não podem passar umas por cima das outras.

O banco em memória do conftest usa uma conexão só, que não serve para
requisições em paralelo. Aqui cada teste usa um SQLite em arquivo, como a API
de verdade, e dispara várias requisições ao mesmo tempo em threads.
"""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.core import config
from app.core.database import obter_sessao
from app.core.relogio import obter_relogio
from app.core.seed import popular_banco
from app.estoque.models import Item, Reservatorio
from app.main import app
from app.maquina.models import EstadoMaquina, Maquina
from app.pedidos.models import Pedido
from app.produtos.models import Produto

REQUISICOES = 8


@pytest.fixture
def engine_em_arquivo(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'maquina.db'}", connect_args={"check_same_thread": False}
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as sessao:
        popular_banco(sessao)
    yield engine
    engine.dispose()


@pytest.fixture
def cliente_em_arquivo(engine_em_arquivo, relogio) -> Iterator[TestClient]:
    def sessao_de_teste() -> Iterator[Session]:
        with Session(engine_em_arquivo) as sessao:
            yield sessao

    app.dependency_overrides[obter_sessao] = sessao_de_teste
    app.dependency_overrides[obter_relogio] = lambda: relogio
    yield TestClient(app)
    app.dependency_overrides.clear()


def ao_mesmo_tempo(requisicao, vezes: int = REQUISICOES) -> list:
    """Roda a requisição em várias threads, todas largando juntas."""
    largada = Barrier(vezes)

    def rodar(_):
        largada.wait()
        return requisicao()

    with ThreadPoolExecutor(max_workers=vezes) as executor:
        return list(executor.map(rodar, range(vezes)))


def ler(engine, modelo):
    with Session(engine) as sessao:
        return sessao.exec(select(modelo)).all()


def test_pedidos_simultaneos_aceitam_um_so(cliente_em_arquivo, engine_em_arquivo):
    cliente_em_arquivo.post("/credito", json={"valor": 10})

    respostas = ao_mesmo_tempo(
        lambda: cliente_em_arquivo.post("/pedidos", json={"produto_id": 1, "acucar": 0})
    )

    codigos = sorted(resposta.status_code for resposta in respostas)
    assert codigos == [201] + [409] * (REQUISICOES - 1)
    assert len(ler(engine_em_arquivo, Pedido)) == 1
    assert ler(engine_em_arquivo, Maquina)[0].credito_centavos == 600
    copos = [r for r in ler(engine_em_arquivo, Reservatorio) if r.item == Item.COPO]
    assert copos[0].atual == 49


def test_creditos_simultaneos_somam_todos(cliente_em_arquivo, engine_em_arquivo):
    ao_mesmo_tempo(lambda: cliente_em_arquivo.post("/credito", json={"valor": 5}))

    assert ler(engine_em_arquivo, Maquina)[0].credito_centavos == REQUISICOES * 500


def test_trocos_simultaneos_devolvem_o_credito_uma_vez_so(cliente_em_arquivo):
    cliente_em_arquivo.post("/credito", json={"valor": 10})

    respostas = ao_mesmo_tempo(lambda: cliente_em_arquivo.post("/troco"))

    devolvido = sum(resposta.json()["valor_devolvido"] for resposta in respostas)
    assert devolvido == 10.0


def test_cancelamentos_simultaneos_estornam_uma_vez_so(cliente_em_arquivo, engine_em_arquivo):
    cliente_em_arquivo.post("/credito", json={"valor": 10})
    cliente_em_arquivo.post("/pedidos", json={"produto_id": 4, "acucar": 0})

    respostas = ao_mesmo_tempo(lambda: cliente_em_arquivo.post("/pedidos/1/cancelar"))

    codigos = sorted(resposta.status_code for resposta in respostas)
    assert codigos == [200] + [409] * (REQUISICOES - 1)
    assert ler(engine_em_arquivo, Maquina)[0].credito_centavos == 1000


def test_status_simultaneo_ao_pedido_nao_desfaz_o_preparo(
    cliente_em_arquivo, engine_em_arquivo, relogio
):
    """O /status grava a conclusão do preparo; não pode apagar um preparo novo."""
    cliente_em_arquivo.post("/credito", json={"valor": 20})
    cliente_em_arquivo.post("/pedidos", json={"produto_id": 1, "acucar": 0})
    relogio.avancar(5)  # o primeiro preparo acabou, mas ninguém gravou isso ainda

    def status_ou_pedido(indice):
        if indice == 0:
            return cliente_em_arquivo.post("/pedidos", json={"produto_id": 1, "acucar": 0})
        return cliente_em_arquivo.get("/status")

    largada = Barrier(REQUISICOES)

    def rodar(indice):
        largada.wait()
        return status_ou_pedido(indice)

    with ThreadPoolExecutor(max_workers=REQUISICOES) as executor:
        respostas = list(executor.map(rodar, range(REQUISICOES)))

    assert respostas[0].status_code == 201
    maquina = ler(engine_em_arquivo, Maquina)[0]
    assert maquina.estado == "PREPARANDO"
    assert maquina.preparos_desde_limpeza == 1


def test_reabastecimentos_simultaneos_somam_todos(cliente_em_arquivo, engine_em_arquivo):
    with Session(engine_em_arquivo) as sessao:
        maquina = sessao.exec(select(Maquina)).one()
        maquina.estado = EstadoMaquina.MANUTENCAO
        sessao.add(maquina)
        agua = sessao.exec(select(Reservatorio).where(Reservatorio.item == Item.AGUA)).one()
        agua.atual = 0
        sessao.add(agua)
        sessao.commit()
    login = cliente_em_arquivo.post(
        "/operador/login",
        json={"usuario": config.OPERADOR_USUARIO, "senha": config.OPERADOR_SENHA},
    )
    cabecalho = {"Authorization": f"Bearer {login.json()['token']}"}

    respostas = ao_mesmo_tempo(
        lambda: cliente_em_arquivo.post(
            "/operador/estoque/reabastecer",
            json={"item": "agua", "quantidade": 100},
            headers=cabecalho,
        )
    )

    assert all(resposta.status_code == 200 for resposta in respostas)
    agua = [r for r in ler(engine_em_arquivo, Reservatorio) if r.item == Item.AGUA]
    assert agua[0].atual == REQUISICOES * 100


def test_alteracoes_de_preco_simultaneas_formam_uma_sequencia(
    cliente_em_arquivo, engine_em_arquivo
):
    """Cada alteração vê como preço anterior o que a alteração de antes gravou."""
    login = cliente_em_arquivo.post(
        "/operador/login",
        json={"usuario": config.OPERADOR_USUARIO, "senha": config.OPERADOR_SENHA},
    )
    cabecalho = {"Authorization": f"Bearer {login.json()['token']}"}
    precos_novos = Queue()
    for reais in range(1, REQUISICOES + 1):
        precos_novos.put(reais)

    respostas = ao_mesmo_tempo(
        lambda: cliente_em_arquivo.put(
            "/operador/produtos/4/preco", json={"preco": precos_novos.get()}, headers=cabecalho
        )
    )

    assert all(resposta.status_code == 200 for resposta in respostas)
    anteriores = [resposta.json()["preco_anterior"] for resposta in respostas]
    novos = {resposta.json()["preco"] for resposta in respostas}
    final = next(p for p in ler(engine_em_arquivo, Produto) if p.id == 4).preco_centavos / 100
    assert sorted(anteriores) == sorted({6.5} | (novos - {final}))


def test_entradas_em_manutencao_simultaneas_aceitam_uma_so(cliente_em_arquivo):
    login = cliente_em_arquivo.post(
        "/operador/login",
        json={"usuario": config.OPERADOR_USUARIO, "senha": config.OPERADOR_SENHA},
    )
    cabecalho = {"Authorization": f"Bearer {login.json()['token']}"}

    respostas = ao_mesmo_tempo(
        lambda: cliente_em_arquivo.post(
            "/operador/manutencao", json={"acao": "entrar"}, headers=cabecalho
        )
    )

    codigos = sorted(resposta.status_code for resposta in respostas)
    assert codigos == [200] + [409] * (REQUISICOES - 1)


def test_manutencao_simultanea_ao_pedido_nao_interrompe_o_preparo(
    cliente_em_arquivo, engine_em_arquivo
):
    """Ou o pedido entra e a manutenção é recusada, ou a manutenção entra e o pedido é recusado."""
    login = cliente_em_arquivo.post(
        "/operador/login",
        json={"usuario": config.OPERADOR_USUARIO, "senha": config.OPERADOR_SENHA},
    )
    cabecalho = {"Authorization": f"Bearer {login.json()['token']}"}
    cliente_em_arquivo.post("/credito", json={"valor": 5})
    vez = Queue()
    for i in range(REQUISICOES):
        vez.put(i % 2)

    def pedido_ou_manutencao():
        if vez.get() == 0:
            return cliente_em_arquivo.post("/pedidos", json={"produto_id": 1, "acucar": 0})
        return cliente_em_arquivo.post(
            "/operador/manutencao", json={"acao": "entrar"}, headers=cabecalho
        )

    ao_mesmo_tempo(pedido_ou_manutencao)

    maquina = ler(engine_em_arquivo, Maquina)[0]
    pedidos = ler(engine_em_arquivo, Pedido)
    if pedidos:
        assert len(pedidos) == 1
        assert maquina.estado == EstadoMaquina.PREPARANDO
    else:
        assert maquina.estado == EstadoMaquina.MANUTENCAO
        assert maquina.credito_centavos == 500
