from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, BeforeValidator, Field

from app.core.database import MAIOR_ID, SessaoDep
from app.core.dinheiro import centavos_para_reais, reais_para_centavos, recusar_texto
from app.core.erros import respostas_de_erro
from app.operador.autenticacao import exigir_operador
from app.produtos import service

router = APIRouter(tags=["Cardápio"])
router_operador = APIRouter(
    prefix="/operador/produtos",
    tags=["Operador"],
    dependencies=[Depends(exigir_operador)],
    responses=respostas_de_erro({401: "Token ausente, inválido ou expirado"}),
)

ProdutoId = Annotated[int, Path(ge=1, le=MAIOR_ID, description="Id da bebida, de GET /produtos")]

# O preço vai para o banco em centavos, e o SQLite guarda inteiros até MAIOR_ID.
# Acima disso a gravação daria erro 500; com o limite, o preço responde 400.
MAIOR_PRECO = Decimal(MAIOR_ID) / 100


class BebidaResposta(BaseModel):
    id: int
    nome: str
    preco: float = Field(description="Preço em reais, por exemplo 6.5 para R$ 6,50")
    preparo_seg: int = Field(description="Tempo de preparo, em segundos")
    disponivel: bool = Field(description="Se há estoque para prepará-la agora (com 0 de açúcar)")


class NovoPreco(BaseModel):
    # Maior que zero (RN10) é conferido no service, que responde PRECO_INVALIDO.
    preco: Annotated[Decimal, BeforeValidator(recusar_texto)] = Field(
        decimal_places=2,
        le=MAIOR_PRECO,
        description="Novo preço em reais, maior que zero e com até 2 casas decimais",
        examples=[7.00],
    )


class PrecoAlteradoResposta(BaseModel):
    id: int
    nome: str
    preco_anterior: float = Field(description="Preço antes da alteração, em reais")
    preco: float = Field(description="Preço novo, em reais")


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


@router_operador.put(
    "/{produto_id}/preco",
    response_model=PrecoAlteradoResposta,
    responses=respostas_de_erro(
        {
            400: "Preço que não é maior que zero (RN10), com mais de 2 casas decimais, "
            "em texto ou id inválido",
            404: "Não existe bebida com esse id",
        }
    ),
)
def alterar_preco(
    produto_id: ProdutoId, novo: NovoPreco, sessao: SessaoDep
) -> PrecoAlteradoResposta:
    alterado = service.alterar_preco(sessao, produto_id, reais_para_centavos(novo.preco))
    return PrecoAlteradoResposta(
        id=alterado.id,
        nome=alterado.nome,
        preco_anterior=centavos_para_reais(alterado.preco_anterior_centavos),
        preco=centavos_para_reais(alterado.preco_centavos),
    )
