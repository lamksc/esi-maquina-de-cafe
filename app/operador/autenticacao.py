"""A dependência que protege as rotas do operador (RN11).

Os módulos usam assim:

    router = APIRouter(prefix="/operador", dependencies=[Depends(exigir_operador)])
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import SessaoDep
from app.core.erros import NaoAutorizado
from app.core.relogio import RelogioDep
from app.operador import service

# auto_error=False: sem token, o HTTPBearer devolve None em vez de responder 403
# sozinho, e nós respondemos 401 no formato padrão. O Swagger mostra o botão Authorize.
esquema_bearer = HTTPBearer(auto_error=False)


def exigir_operador(
    sessao: SessaoDep,
    relogio: RelogioDep,
    credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(esquema_bearer)],
) -> None:
    if credenciais is None or not service.token_valido(sessao, relogio, credenciais.credentials):
        raise NaoAutorizado("Token ausente ou inválido.")
