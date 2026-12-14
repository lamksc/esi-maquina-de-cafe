from app.core.erros import Conflito, NaoEncontrado


class PedidoNaoEncontrado(NaoEncontrado):
    codigo = "PEDIDO_NAO_ENCONTRADO"


class PedidoNaoCancelavel(Conflito):
    codigo = "PEDIDO_NAO_CANCELAVEL"
