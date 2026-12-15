from app.core.erros import Conflito, DadosInvalidos, Indisponivel


class ValorNaoAceito(DadosInvalidos):
    codigo = "VALOR_NAO_ACEITO"


class LimiteDeCreditoExcedido(Conflito):
    codigo = "LIMITE_DE_CREDITO_EXCEDIDO"


class MaquinaOcupada(Conflito):
    codigo = "MAQUINA_OCUPADA"


class MaquinaForaDeManutencao(Conflito):
    codigo = "MAQUINA_FORA_DE_MANUTENCAO"


class MaquinaJaEmManutencao(Conflito):
    codigo = "MAQUINA_JA_EM_MANUTENCAO"


class MaquinaIndisponivel(Indisponivel):
    codigo = "MAQUINA_INDISPONIVEL"
