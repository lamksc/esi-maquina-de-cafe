from app.core.erros import DadosInvalidos, NaoEncontrado


class BebidaNaoEncontrada(NaoEncontrado):
    codigo = "BEBIDA_NAO_ENCONTRADA"


class PrecoInvalido(DadosInvalidos):
    codigo = "PRECO_INVALIDO"
