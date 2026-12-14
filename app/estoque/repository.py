from sqlmodel import Session, select

from app.estoque.models import Reservatorio


def buscar_reservatorios(sessao: Session) -> list[Reservatorio]:
    return list(sessao.exec(select(Reservatorio)).all())


def salvar_reservatorio(sessao: Session, reservatorio: Reservatorio) -> None:
    sessao.add(reservatorio)
