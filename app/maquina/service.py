from sqlmodel import Session

from app.core.dinheiro import formatar_reais
from app.maquina import repository
from app.maquina.erros import LimiteDeCreditoExcedido, MaquinaIndisponivel, ValorNaoAceito
from app.maquina.models import EstadoMaquina, Maquina

VALORES_ACEITOS_CENTAVOS = (50, 100, 200, 500, 1000, 2000)
LIMITE_DE_CREDITO_CENTAVOS = 5000
# Durante o preparo o cliente pode ir inserindo crédito para a próxima bebida.
ESTADOS_QUE_ACEITAM_CREDITO = (EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO)


def consultar_maquina(sessao: Session) -> Maquina:
    return repository.buscar_maquina(sessao)


def inserir_credito(sessao: Session, valor_centavos: int) -> int:
    if valor_centavos not in VALORES_ACEITOS_CENTAVOS:
        aceitos = ", ".join(formatar_reais(valor) for valor in VALORES_ACEITOS_CENTAVOS)
        raise ValorNaoAceito(
            f"Valor não aceito: {formatar_reais(valor_centavos)}. Valores aceitos: {aceitos}."
        )

    maquina = repository.buscar_maquina(sessao)
    if maquina.estado not in ESTADOS_QUE_ACEITAM_CREDITO:
        raise MaquinaIndisponivel(f"A máquina está em {maquina.estado} e não aceita crédito.")

    novo_credito = maquina.credito_centavos + valor_centavos
    if novo_credito > LIMITE_DE_CREDITO_CENTAVOS:
        raise LimiteDeCreditoExcedido(
            f"O crédito não pode passar de {formatar_reais(LIMITE_DE_CREDITO_CENTAVOS)}. "
            f"Crédito atual: {formatar_reais(maquina.credito_centavos)}."
        )

    maquina.credito_centavos = novo_credito
    repository.salvar_maquina(sessao, maquina)
    sessao.commit()
    return novo_credito


def devolver_troco(sessao: Session) -> int:
    maquina = repository.buscar_maquina(sessao)
    valor_devolvido = maquina.credito_centavos
    maquina.credito_centavos = 0
    repository.salvar_maquina(sessao, maquina)
    sessao.commit()
    return valor_devolvido
