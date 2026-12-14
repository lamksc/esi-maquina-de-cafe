from datetime import datetime

from sqlmodel import Session

from app.core.dinheiro import formatar_reais
from app.core.erros import CreditoInsuficiente
from app.core.relogio import Relogio
from app.core.trava import uma_operacao_por_vez
from app.maquina import repository
from app.maquina.erros import (
    LimiteDeCreditoExcedido,
    MaquinaForaDeManutencao,
    MaquinaIndisponivel,
    MaquinaOcupada,
    ValorNaoAceito,
)
from app.maquina.models import EstadoMaquina, Maquina

VALORES_ACEITOS_CENTAVOS = (50, 100, 200, 500, 1000, 2000)
LIMITE_DE_CREDITO_CENTAVOS = 5000
PREPAROS_ATE_A_LIMPEZA = 30  # RN07
# Durante o preparo o cliente pode ir inserindo crédito para a próxima bebida.
ESTADOS_QUE_ACEITAM_CREDITO = (EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO)


def concluir_preparo_se_terminou(maquina: Maquina, agora: datetime) -> bool:
    """Se o preparo já acabou, volta a máquina a PRONTA e conta o preparo (RN04, RN07).

    Não há timer: quem lê a máquina chama esta função, que confere a hora.
    Devolve True se mudou alguma coisa.
    """
    if maquina.estado != EstadoMaquina.PREPARANDO or maquina.preparo_termina_em is None:
        return False
    if agora < maquina.preparo_termina_em:
        return False

    maquina.preparo_termina_em = None
    maquina.preparos_desde_limpeza += 1
    if maquina.preparos_desde_limpeza >= PREPAROS_ATE_A_LIMPEZA:
        maquina.estado = EstadoMaquina.AGUARDANDO_LIMPEZA
    else:
        maquina.estado = EstadoMaquina.PRONTA
    return True


def buscar_maquina_atualizada(sessao: Session, relogio: Relogio) -> Maquina:
    """A máquina com o estado de agora. Não confirma no banco: isso fica com quem chamou."""
    maquina = repository.buscar_maquina(sessao)
    if concluir_preparo_se_terminou(maquina, relogio.agora()):
        repository.salvar_maquina(sessao, maquina)
    return maquina


@uma_operacao_por_vez
def consultar_maquina(sessao: Session, relogio: Relogio) -> Maquina:
    maquina = buscar_maquina_atualizada(sessao, relogio)
    sessao.commit()  # grava a conclusão do preparo, se houve
    return maquina


@uma_operacao_por_vez
def inserir_credito(sessao: Session, relogio: Relogio, valor_centavos: int) -> int:
    if valor_centavos not in VALORES_ACEITOS_CENTAVOS:
        aceitos = ", ".join(formatar_reais(valor) for valor in VALORES_ACEITOS_CENTAVOS)
        raise ValorNaoAceito(
            f"Valor não aceito: {formatar_reais(valor_centavos)}. Valores aceitos: {aceitos}."
        )

    maquina = buscar_maquina_atualizada(sessao, relogio)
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


@uma_operacao_por_vez
def devolver_troco(sessao: Session) -> int:
    maquina = repository.buscar_maquina(sessao)
    valor_devolvido = maquina.credito_centavos
    maquina.credito_centavos = 0
    repository.salvar_maquina(sessao, maquina)
    sessao.commit()
    return valor_devolvido


def verificar_pedido(sessao: Session, relogio: Relogio, preco_centavos: int) -> None:
    """Confere se a máquina aceita um pedido desse preço agora (RN02). Não muda nada."""
    maquina = buscar_maquina_atualizada(sessao, relogio)
    if maquina.estado == EstadoMaquina.PREPARANDO:
        raise MaquinaOcupada("A máquina está preparando outra bebida.")
    if maquina.estado != EstadoMaquina.PRONTA:
        raise MaquinaIndisponivel(f"A máquina está em {maquina.estado} e não aceita pedidos.")
    if maquina.credito_centavos < preco_centavos:
        raise CreditoInsuficiente(
            f"Crédito de {formatar_reais(maquina.credito_centavos)} não cobre o preço de "
            f"{formatar_reais(preco_centavos)}."
        )


def iniciar_preparo(
    sessao: Session, relogio: Relogio, preco_centavos: int, termina_em: datetime
) -> int:
    """Cobra o pedido e põe a máquina em PREPARANDO (RN03, RN04). Devolve o crédito restante.

    Não confirma no banco: o pedido só é gravado junto com a baixa do estoque.
    """
    verificar_pedido(sessao, relogio, preco_centavos)
    maquina = repository.buscar_maquina(sessao)
    maquina.credito_centavos -= preco_centavos
    maquina.estado = EstadoMaquina.PREPARANDO
    maquina.preparo_termina_em = termina_em
    repository.salvar_maquina(sessao, maquina)
    return maquina.credito_centavos


def cancelar_preparo(sessao: Session, estorno_centavos: int) -> int:
    """Interrompe o preparo e devolve o valor ao crédito (RN05). Devolve o novo crédito.

    O estorno pode deixar o crédito acima de R$ 50: o limite da RN01 vale para o
    dinheiro inserido, e este valor já era do cliente. O preparo cancelado não
    conta para a limpeza (RN07 fala em preparos concluídos).
    Não confirma no banco: isso fica com quem cancela o pedido.
    """
    maquina = repository.buscar_maquina(sessao)
    maquina.credito_centavos += estorno_centavos
    maquina.estado = EstadoMaquina.PRONTA
    maquina.preparo_termina_em = None
    repository.salvar_maquina(sessao, maquina)
    return maquina.credito_centavos


def verificar_em_manutencao(sessao: Session, relogio: Relogio) -> None:
    """Confere se a máquina está em MANUTENCAO, como pede o reabastecimento (RN09)."""
    maquina = buscar_maquina_atualizada(sessao, relogio)
    if maquina.estado != EstadoMaquina.MANUTENCAO:
        raise MaquinaForaDeManutencao(
            f"A máquina está em {maquina.estado}. Entre em manutenção antes de reabastecer."
        )
