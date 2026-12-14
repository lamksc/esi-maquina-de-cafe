from app.core.erros import Conflito


class EstoqueInsuficiente(Conflito):
    codigo = "ESTOQUE_INSUFICIENTE"
