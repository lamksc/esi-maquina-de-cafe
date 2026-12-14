from sqlmodel import Session, select

from app.produtos.models import ItemReceita, Produto


def buscar_produtos(sessao: Session) -> list[Produto]:
    return list(sessao.exec(select(Produto).order_by(Produto.id)).all())


def buscar_produto(sessao: Session, produto_id: int) -> Produto | None:
    return sessao.get(Produto, produto_id)


def buscar_receitas(sessao: Session) -> list[ItemReceita]:
    return list(sessao.exec(select(ItemReceita)).all())


def buscar_receita(sessao: Session, produto_id: int) -> list[ItemReceita]:
    return list(sessao.exec(select(ItemReceita).where(ItemReceita.produto_id == produto_id)).all())


def salvar_produto(sessao: Session, produto: Produto) -> None:
    sessao.add(produto)
