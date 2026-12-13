from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.produtos import service

router = APIRouter(tags=["Cardápio"])


class BebidaResposta(BaseModel):
    id: int
    nome: str
    preco: float = Field(description="Preço em reais, por exemplo 6.5 para R$ 6,50")
    preparo_seg: int = Field(description="Tempo de preparo, em segundos")
    disponivel: bool = Field(description="Se há estoque para prepará-la agora (com 0 de açúcar)")


def centavos_para_reais(centavos: int) -> float:
    return centavos / 100


@router.get("/produtos", response_model=list[BebidaResposta])
def listar_produtos(sessao: SessaoDep) -> list[BebidaResposta]:
    return [
        BebidaResposta(
            id=bebida.id,
            nome=bebida.nome,
            preco=centavos_para_reais(bebida.preco_centavos),
            preparo_seg=bebida.preparo_seg,
            disponivel=bebida.disponivel,
        )
        for bebida in service.listar_cardapio(sessao)
    ]
