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
    MaquinaJaEmManutencao,
    MaquinaOcupada,
    ValorNaoAceito,
)
from app.maquina.models import EstadoMaquina, Maquina

VALORES_ACEITOS_CENTAVOS = (50, 100, 200, 500, 1000, 2000)
LIMITE_DE_CREDITO_CENTAVOS = 5000
PREPAROS_ATE_A_LIMPEZA = 30  # RN07
# Durante o preparo o cliente pode ir inserindo crédito para a próxima bebida.
ESTADOS_QUE_ACEITAM_CREDITO = (EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO)
# RN08: não dá para entrar em manutenção no meio de um preparo.
ESTADOS_QUE_ENTRAM_EM_MANUTENCAO = (EstadoMaquina.PRONTA, EstadoMaquina.AGUARDANDO_LIMPEZA)


def limpeza_pendente(maquina: Maquina) -> bool:
    """Se a máquina já chegou aos 30 preparos sem limpeza (RN07)."""
    return maquina.preparos_desde_limpeza >= PREPAROS_ATE_A_LIMPEZA


def estado_fora_da_manutencao(maquina: Maquina) -> EstadoMaquina:
    """Para onde a máquina vai quando não há preparo nem manutenção (RN07, RN08)."""
    return EstadoMaquina.AGUARDANDO_LIMPEZA if limpeza_pendente(maquina) else EstadoMaquina.PRONTA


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
    maquina.estado = estado_fora_da_manutencao(maquina)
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


def exigir_manutencao(maquina: Maquina, operacao: str) -> None:
    if maquina.estado != EstadoMaquina.MANUTENCAO:
        raise MaquinaForaDeManutencao(
            f"A máquina está em {maquina.estado}. Entre em manutenção antes de {operacao}."
        )


def verificar_em_manutencao(sessao: Session, relogio: Relogio) -> None:
    """Confere se a máquina está em MANUTENCAO, como pede o reabastecimento (RN09)."""
    exigir_manutencao(buscar_maquina_atualizada(sessao, relogio), "reabastecer")


@uma_operacao_por_vez
def entrar_em_manutencao(sessao: Session, relogio: Relogio) -> Maquina:
    """Põe a máquina em MANUTENCAO, a partir de PRONTA ou AGUARDANDO_LIMPEZA (RN08)."""
    maquina = buscar_maquina_atualizada(sessao, relogio)  # um preparo que acabou libera
    if maquina.estado == EstadoMaquina.MANUTENCAO:
        raise MaquinaJaEmManutencao("A máquina já está em MANUTENCAO.")
    if maquina.estado not in ESTADOS_QUE_ENTRAM_EM_MANUTENCAO:
        raise MaquinaOcupada(
            "A máquina está preparando uma bebida. Espere terminar para entrar em manutenção."
        )

    maquina.estado = EstadoMaquina.MANUTENCAO
    repository.salvar_maquina(sessao, maquina)
    sessao.commit()
    return maquina


@uma_operacao_por_vez
def sair_da_manutencao(sessao: Session, relogio: Relogio) -> Maquina:
    """Volta a PRONTA, ou a AGUARDANDO_LIMPEZA se a limpeza ainda estiver pendente (RN08)."""
    maquina = buscar_maquina_atualizada(sessao, relogio)
    if maquina.estado != EstadoMaquina.MANUTENCAO:
        raise MaquinaForaDeManutencao(
            f"A máquina está em {maquina.estado}, e não em MANUTENCAO."
        )

    maquina.estado = estado_fora_da_manutencao(maquina)
    repository.salvar_maquina(sessao, maquina)
    sessao.commit()
    return maquina


@uma_operacao_por_vez
def registrar_limpeza(sessao: Session, relogio: Relogio) -> Maquina:
    """Zera o contador de preparos (RN07). A máquina continua em MANUTENCAO até o operador sair."""
    maquina = buscar_maquina_atualizada(sessao, relogio)
    exigir_manutencao(maquina, "registrar a limpeza")

    maquina.preparos_desde_limpeza = 0
    repository.salvar_maquina(sessao, maquina)
    sessao.commit()
    return maquina
