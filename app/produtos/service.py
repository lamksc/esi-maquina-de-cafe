from collections import defaultdict
from dataclasses import dataclass

from sqlmodel import Session

from app.estoque import service as estoque_service
from app.estoque.models import Item
from app.produtos import repository
from app.produtos.erros import BebidaNaoEncontrada
from app.produtos.models import Produto

COPOS_POR_BEBIDA = 1
GRAMAS_POR_PORCAO_DE_ACUCAR = 5


@dataclass(frozen=True)
class BebidaDoCardapio:
    id: int
    nome: str
    preco_centavos: int
    preparo_seg: int
    disponivel: bool


def ingredientes_necessarios(receita: dict[Item, int], acucar_porcoes: int) -> dict[Item, int]:
    """Tudo o que uma bebida gasta do estoque: a receita, o açúcar escolhido e o copo."""
    necessario = dict(receita)
    if acucar_porcoes > 0:
        necessario[Item.ACUCAR] = acucar_porcoes * GRAMAS_POR_PORCAO_DE_ACUCAR
    necessario[Item.COPO] = COPOS_POR_BEBIDA
    return necessario


def esta_disponivel(receita: dict[Item, int], estoque: dict[Item, int]) -> bool:
    # O açúcar não entra: o cliente pode pedir 0 porções.
    necessario = ingredientes_necessarios(receita, acucar_porcoes=0)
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


def buscar_bebida(sessao: Session, produto_id: int) -> Produto:
    produto = repository.buscar_produto(sessao, produto_id)
    if produto is None:
        raise BebidaNaoEncontrada(f"Não existe bebida com id {produto_id}.")
    return produto


def ingredientes_do_pedido(
    sessao: Session, produto_id: int, acucar_porcoes: int
) -> dict[Item, int]:
    linhas = repository.buscar_receita(sessao, produto_id)
    receita = {linha.item: linha.quantidade for linha in linhas}
    return ingredientes_necessarios(receita, acucar_porcoes)
