from datetime import datetime, timedelta
from decimal import Decimal

from app.pedidos.models import Pedido
from app.produtos.models import Produto

STATUS_CONCLUIDO = "CONCLUIDO"
STATUS_CANCELADO = "CANCELADO"
HTTP_RELATORIO_VAZIO = 404
HTTP_PERIODO_INVALIDO = 400

URL = "/operador/relatorio"


def criar_produto(sessao, preco_centavos=350):
    produto = Produto(
        nome="Bebida do teste de relatorio",
        preco_centavos=preco_centavos,
        preparo_seg=30,
        disponivel=True,
    )
    sessao.add(produto)
    sessao.commit()
    sessao.refresh(produto)
    return produto


def criar_pedido(sessao, produto, criado_em, status=STATUS_CONCLUIDO):
    # AJUSTE os campos ao modelo Pedido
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


def test_integracao_relatorio_por_periodo(cliente, sessao, cabecalho_operador):
    produto = criar_produto(sessao)
    criar_pedido(sessao, produto, datetime(2020, 1, 1, 0, 0))
    criar_pedido(sessao, produto, datetime(2020, 1, 31, 23, 59))
    criar_pedido(sessao, produto, datetime(2019, 12, 31, 23, 59))  # antes
    criar_pedido(sessao, produto, datetime(2020, 2, 1, 0, 0))  # depois
    criar_pedido(sessao, produto, datetime(2020, 1, 15), STATUS_CANCELADO)

    resposta = pedir_relatorio(cliente, cabecalho_operador)

    assert resposta.status_code == 200
    dados = resposta.json()
    assert Decimal(str(dados["faturamento_total"])) == Decimal("7.00")
    assert len(dados["bebidas"]) == 1
    assert dados["bebidas"][0]["bebida_id"] == produto.id
    assert dados["bebidas"][0]["quantidade_vendida"] == 2


def test_integracao_usa_o_preco_gravado_no_pedido(cliente, sessao, cabecalho_operador):
    produto = criar_produto(sessao, preco_centavos=350)
    criar_pedido(sessao, produto, datetime(2020, 1, 15))
    produto.preco_centavos = 999
    sessao.add(produto)
    sessao.commit()

    resposta = pedir_relatorio(cliente, cabecalho_operador)

    assert resposta.status_code == 200
    assert Decimal(str(resposta.json()["faturamento_total"])) == Decimal("3.50")


def test_integracao_periodo_sem_vendas(cliente, cabecalho_operador):
    resposta = pedir_relatorio(cliente, cabecalho_operador, "2000-01-01", "2000-01-01")

    assert resposta.status_code == HTTP_RELATORIO_VAZIO


def test_integracao_periodo_invertido(cliente, cabecalho_operador):
    resposta = pedir_relatorio(cliente, cabecalho_operador, "2020-02-01", "2020-01-01")

    assert resposta.status_code == HTTP_PERIODO_INVALIDO


def test_integracao_data_mal_formatada(cliente, cabecalho_operador):
    resposta = pedir_relatorio(cliente, cabecalho_operador, "01/01/2020")

    assert resposta.status_code == 400


def test_integracao_exige_operador(cliente):
    resposta = pedir_relatorio(cliente, cabecalho={})

    assert resposta.status_code in (401, 403)
