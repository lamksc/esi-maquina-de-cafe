from sqlmodel import Session, select

from app.maquina.models import Maquina


def buscar_maquina(sessao: Session) -> Maquina:
    return sessao.exec(select(Maquina)).one()


def salvar_maquina(sessao: Session, maquina: Maquina) -> None:
    sessao.add(maquina)
