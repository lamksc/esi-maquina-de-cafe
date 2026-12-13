from collections import defaultdict
from dataclasses import dataclass

from sqlmodel import Session

from app.estoque import service as estoque_service
from app.estoque.models import Item
from app.produtos import repository

COPOS_POR_BEBIDA = 1


@dataclass(frozen=True)
class BebidaDoCardapio:
    id: int
    nome: str
    preco_centavos: int
    preparo_seg: int
    disponivel: bool


def esta_disponivel(receita: dict[Item, int], estoque: dict[Item, int]) -> bool:
    # O açúcar não entra: o cliente pode pedir 0 porções.
    necessario = dict(receita)
    necessario[Item.COPO] = necessario.get(Item.COPO, 0) + COPOS_POR_BEBIDA
    return all(estoque.get(item, 0) >= quantidade for item, quantidade in necessario.items())


def agrupar_receitas_por_produto(sessao: Session) -> dict[int, dict[Item, int]]:
    receitas: dict[int, dict[Item, int]] = defaultdict(dict)
    for linha in repository.buscar_receitas(sessao):
        receitas[linha.produto_id][linha.item] = linha.quantidade
    return receitas


def listar_cardapio(sessao: Session) -> list[BebidaDoCardapio]:
    estoque = estoque_service.listar_estoque(sessao)
    receitas = agrupar_receitas_por_produto(sessao)
    return [
        BebidaDoCardapio(
            id=produto.id,
            nome=produto.nome,
            preco_centavos=produto.preco_centavos,
            preparo_seg=produto.preparo_seg,
            disponivel=esta_disponivel(receitas[produto.id], estoque),
        )
        for produto in repository.buscar_produtos(sessao)
    ]
