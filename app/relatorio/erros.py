from app.core.erros import DadosInvalidos, NaoAutorizado, NaoEncontrado


class PeriodoInvalido(DadosInvalidos):
    codigo = "PERIODO_INVALIDO"

class AcessoNegado(NaoAutorizado):
    codigo = "ACESSO_NEGADO"

class NenhumResultado(NaoEncontrado):
    codigo = "NENHUM_RESULTADO"
