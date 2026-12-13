from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.database import SessaoDep
from app.core.relogio import RelogioDep
from app.operador import service

router = APIRouter(prefix="/operador", tags=["Operador"])


class Credenciais(BaseModel):
    usuario: str
    senha: str


class LoginResposta(BaseModel):
    token: str
    tipo: str = Field(default="bearer", description="Envie como 'Authorization: Bearer <token>'")
    expira_em: datetime


@router.post("/login", response_model=LoginResposta)
def login(credenciais: Credenciais, sessao: SessaoDep, relogio: RelogioDep) -> LoginResposta:
    token = service.fazer_login(sessao, relogio, credenciais.usuario, credenciais.senha)
    return LoginResposta(token=token.token, expira_em=token.expira_em)
