from dataclasses import dataclass

from sqlmodel import Session

from app.core.relogio import Relogio
from app.core.trava import uma_operacao_por_vez
from app.estoque import repository
from app.estoque.erros import EstoqueInsuficiente, ReabastecimentoAcimaDaCapacidade
from app.estoque.models import Item, Reservatorio
from app.maquina import service as maquina_service

# Como cada item aparece nas mensagens: nome e unidade.
NOMES_DOS_ITENS = {
    Item.AGUA: ("água", "ml"),
    Item.CAFE: ("café", "g"),
    Item.LEITE: ("leite", "ml"),
    Item.CHOCOLATE: ("chocolate", "g"),
    Item.ACUCAR: ("açúcar", "g"),
    Item.COPO: ("copo", "un."),
}


@dataclass(frozen=True)
class NivelDoReservatorio:
    item: Item
    atual: int
    capacidade: int
    alerta: int
    nivel_baixo: bool


def descrever_nivel(reservatorio: Reservatorio) -> NivelDoReservatorio:
    return NivelDoReservatorio(
        item=reservatorio.item,
        atual=reservatorio.atual,
        capacidade=reservatorio.capacidade,
        alerta=reservatorio.alerta,
        # "Abaixo de 400 ml": com exatamente 400 ml o nível ainda não é baixo.
        nivel_baixo=reservatorio.atual < reservatorio.alerta,
    )


def listar_estoque(sessao: Session) -> dict[Item, int]:
    reservatorios = repository.buscar_reservatorios(sessao)
    return {reservatorio.item: reservatorio.atual for reservatorio in reservatorios}


def descrever_falta(item: Item, precisa: int, tem: int) -> str:
    nome, unidade = NOMES_DOS_ITENS[item]
    return f"{nome} (precisa de {precisa} {unidade}, tem {tem} {unidade})"


def verificar_estoque(sessao: Session, necessario: dict[Item, int]) -> None:
    """Confere se há estoque de tudo (RN02). Avisa todos os itens que faltam de uma vez."""
    estoque = listar_estoque(sessao)
    faltas = [
        descrever_falta(item, quantidade, estoque.get(item, 0))
        for item, quantidade in necessario.items()
        if estoque.get(item, 0) < quantidade
    ]
    if faltas:
        raise EstoqueInsuficiente("Estoque insuficiente: " + "; ".join(faltas) + ".")


def consumir(sessao: Session, necessario: dict[Item, int]) -> None:
    """Desconta os itens do estoque (RN03). Ou desconta tudo, ou nada.

    Não confirma no banco: isso fica com quem está fazendo o pedido.
    """
    verificar_estoque(sessao, necessario)
    for reservatorio in repository.buscar_reservatorios(sessao):
        if reservatorio.item in necessario:
            reservatorio.atual -= necessario[reservatorio.item]
            repository.salvar_reservatorio(sessao, reservatorio)


def consultar_niveis(sessao: Session) -> list[NivelDoReservatorio]:
    """Nível de cada reservatório, com o alerta de nível baixo (para o operador)."""
    return [descrever_nivel(r) for r in repository.buscar_reservatorios(sessao)]


@uma_operacao_por_vez
def reabastecer(
    sessao: Session, relogio: Relogio, item: Item, quantidade: int
) -> NivelDoReservatorio:
    """Soma a quantidade ao reservatório (RN09): só em MANUTENCAO e sem passar da capacidade."""
    maquina_service.verificar_em_manutencao(sessao, relogio)

    reservatorio = repository.buscar_reservatorio(sessao, item)
    espaco_livre = reservatorio.capacidade - reservatorio.atual
    if quantidade > espaco_livre:
        nome, unidade = NOMES_DOS_ITENS[item]
        raise ReabastecimentoAcimaDaCapacidade(
            f"Não cabe {quantidade} {unidade} de {nome}. O reservatório tem "
            f"{reservatorio.atual} de {reservatorio.capacidade} {unidade}, "
            f"então cabem no máximo mais {espaco_livre}."
        )

    reservatorio.atual += quantidade
    repository.salvar_reservatorio(sessao, reservatorio)
    sessao.commit()
    return descrever_nivel(reservatorio)
