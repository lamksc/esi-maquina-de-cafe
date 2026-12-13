from sqlmodel import Session, select

from app.produtos.models import ItemReceita, Produto


def buscar_produtos(sessao: Session) -> list[Produto]:
    return list(sessao.exec(select(Produto).order_by(Produto.id)).all())


def buscar_receitas(sessao: Session) -> list[ItemReceita]:
    return list(sessao.exec(select(ItemReceita)).all())
