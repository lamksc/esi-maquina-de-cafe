"""Relatório de vendas por período (RN12), pela API."""

from datetime import datetime, timedelta

import pytest

from app.pedidos.models import Pedido, StatusPedido
from app.produtos.models import Produto

URL = "/operador/relatorio"


def criar_produto(sessao, preco_centavos=350):
    produto = Produto(nome="Bebida de teste", preco_centavos=preco_centavos, preparo_seg=30)
    sessao.add(produto)
    sessao.commit()
    sessao.refresh(produto)
    return produto


def criar_pedido(sessao, produto, criado_em, status=StatusPedido.EM_PREPARO):
    sessao.add(
        Pedido(
            produto_id=produto.id,
            acucar_porcoes=0,
            preco_centavos=produto.preco_centavos,
            status=status,
            criado_em=criado_em,
            previsao_termino=criado_em + timedelta(seconds=produto.preparo_seg),
        )
    )
    sessao.commit()


def pedir_relatorio(cliente, cabecalho, inicio="2020-01-01", fim="2020-01-31"):
    return cliente.get(URL, params={"inicio": inicio, "fim": fim}, headers=cabecalho)


def test_conta_os_dois_dias_das_pontas_e_ignora_cancelados(cliente, sessao, cabecalho_operador):
    produto = criar_produto(sessao)
    criar_pedido(sessao, produto, datetime(2020, 1, 1, 0, 0))  # primeiro instante do início
    criar_pedido(sessao, produto, datetime(2020, 1, 31, 23, 59))  # último minuto do fim
    criar_pedido(sessao, produto, datetime(2019, 12, 31, 23, 59))  # antes do período
    criar_pedido(sessao, produto, datetime(2020, 2, 1, 0, 0))  # depois do período
    criar_pedido(sessao, produto, datetime(2020, 1, 15), StatusPedido.CANCELADO)

    resposta = pedir_relatorio(cliente, cabecalho_operador)

    assert resposta.status_code == 200
    assert resposta.json() == {
        "inicio": "2020-01-01",
        "fim": "2020-01-31",
        "quantidade_total": 2,
        "faturamento_total": 7.0,
        "bebidas": [
            {
                "bebida_id": produto.id,
                "nome": "Bebida de teste",
                "quantidade_vendida": 2,
                "faturamento": 7.0,
            }
        ],
    }


def test_ordena_da_bebida_que_mais_faturou(cliente, sessao, cabecalho_operador):
    barata = criar_produto(sessao, preco_centavos=200)
    cara = criar_produto(sessao, preco_centavos=900)
    criar_pedido(sessao, barata, datetime(2020, 1, 10))
    criar_pedido(sessao, cara, datetime(2020, 1, 11))

    bebidas = pedir_relatorio(cliente, cabecalho_operador).json()["bebidas"]

    assert [bebida["bebida_id"] for bebida in bebidas] == [cara.id, barata.id]


def test_usa_o_preco_gravado_no_pedido(cliente, sessao, cabecalho_operador):
    produto = criar_produto(sessao, preco_centavos=350)
    criar_pedido(sessao, produto, datetime(2020, 1, 15))
    produto.preco_centavos = 999
    sessao.add(produto)
    sessao.commit()

    resposta = pedir_relatorio(cliente, cabecalho_operador)

    assert resposta.json()["faturamento_total"] == 3.5


def test_pedido_feito_pela_api_aparece_no_relatorio_do_dia(cliente, cabecalho_operador):
    """O passo 13 do roteiro do README: o cappuccino pedido hoje, R$ 6,50."""
    cliente.post("/credito", json={"valor": 10.00})
    cliente.post("/pedidos", json={"produto_id": 4, "acucar": 2})

    resposta = pedir_relatorio(cliente, cabecalho_operador, "2026-03-10", "2026-03-10")

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["faturamento_total"] == 6.5
    assert dados["bebidas"] == [
        {"bebida_id": 4, "nome": "Cappuccino", "quantidade_vendida": 1, "faturamento": 6.5}
    ]


def test_periodo_sem_vendas_devolve_relatorio_zerado(cliente, cabecalho_operador):
    resposta = pedir_relatorio(cliente, cabecalho_operador, "2000-01-01", "2000-01-01")

    assert resposta.status_code == 200
    assert resposta.json() == {
        "inicio": "2000-01-01",
        "fim": "2000-01-01",
        "quantidade_total": 0,
        "faturamento_total": 0.0,
        "bebidas": [],
    }


def test_inicio_depois_do_fim_responde_400(cliente, cabecalho_operador):
    resposta = pedir_relatorio(cliente, cabecalho_operador, "2020-02-01", "2020-01-01")

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "PERIODO_INVALIDO"


@pytest.mark.parametrize("parametros", [{"inicio": "01/01/2020", "fim": "2020-01-31"}, {}])
def test_data_mal_formatada_ou_ausente_responde_400(cliente, cabecalho_operador, parametros):
    resposta = cliente.get(URL, params=parametros, headers=cabecalho_operador)

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "DADOS_INVALIDOS"


def test_sem_token_responde_401(cliente):
    resposta = pedir_relatorio(cliente, cabecalho={})

    assert resposta.status_code == 401
    assert resposta.json()["erro"] == "NAO_AUTORIZADO"
