from sqlmodel import Session, select

from app.estoque.models import Item, Reservatorio


def buscar_reservatorios(sessao: Session) -> list[Reservatorio]:
    return list(sessao.exec(select(Reservatorio).order_by(Reservatorio.id)).all())


def buscar_reservatorio(sessao: Session, item: Item) -> Reservatorio:
    # O seed cria um reservatório para cada item, então ele sempre existe.
    return sessao.exec(select(Reservatorio).where(Reservatorio.item == item)).one()


def salvar_reservatorio(sessao: Session, reservatorio: Reservatorio) -> None:
    sessao.add(reservatorio)
