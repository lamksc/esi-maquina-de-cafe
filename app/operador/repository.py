from sqlmodel import Session, select

from app.operador.models import TokenOperador


def salvar_token(sessao: Session, token: TokenOperador) -> None:
    sessao.add(token)


def buscar_token(sessao: Session, valor: str) -> TokenOperador | None:
    return sessao.exec(select(TokenOperador).where(TokenOperador.token == valor)).first()
