"""O relógio que os services usam para saber a hora (injeção de dependência).

Os services nunca chamam datetime.now() direto: recebem um relógio e chamam
relogio.agora(). Na API entra o RelogioReal; nos testes, um relógio falso que
o teste adianta quando quiser, sem esperar o tempo de preparo de verdade.
"""

from datetime import datetime
from typing import Annotated, Protocol

from fastapi import Depends


class Relogio(Protocol):
    """Contrato: qualquer objeto com um método agora() serve como relógio."""

    def agora(self) -> datetime: ...


class RelogioReal:
    """Relógio de verdade: a hora do computador."""

    def agora(self) -> datetime:
        return datetime.now()


def obter_relogio() -> Relogio:
    """Entrega o relógio aos endpoints (os testes trocam esta função pelo falso)."""
    return RelogioReal()


RelogioDep = Annotated[Relogio, Depends(obter_relogio)]
