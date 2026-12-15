from app.core.erros import AcimaDaCapacidade, Conflito


class EstoqueInsuficiente(Conflito):
    codigo = "ESTOQUE_INSUFICIENTE"


class ReabastecimentoAcimaDaCapacidade(AcimaDaCapacidade):
    codigo = "REABASTECIMENTO_ACIMA_DA_CAPACIDADE"
