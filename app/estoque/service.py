from sqlmodel import Session

from app.estoque import repository
from app.estoque.models import Item


def listar_estoque(sessao: Session) -> dict[Item, int]:
    reservatorios = repository.buscar_reservatorios(sessao)
    return {reservatorio.item: reservatorio.atual for reservatorio in reservatorios}
