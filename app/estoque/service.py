from sqlmodel import Session

from app.estoque import repository
from app.estoque.erros import EstoqueInsuficiente
from app.estoque.models import Item

# Como cada item aparece nas mensagens: nome e unidade.
NOMES_DOS_ITENS = {
    Item.AGUA: ("água", "ml"),
    Item.CAFE: ("café", "g"),
    Item.LEITE: ("leite", "ml"),
    Item.CHOCOLATE: ("chocolate", "g"),
    Item.ACUCAR: ("açúcar", "g"),
    Item.COPO: ("copo", "un."),
}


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
