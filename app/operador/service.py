import secrets
from datetime import timedelta

from sqlmodel import Session

from app.core import config
from app.core.erros import NaoAutorizado
from app.core.relogio import Relogio
from app.operador import repository
from app.operador.models import TokenOperador

VALIDADE_DO_TOKEN = timedelta(hours=1)


def credenciais_corretas(usuario: str, senha: str) -> bool:
    # compare_digest leva o mesmo tempo acertando ou errando, então o tempo de
    # resposta não revela quantas letras da senha estavam certas. As duas
    # comparações rodam sempre, pelo mesmo motivo. O encode deixa comparar
    # textos com acento, que o compare_digest recusa em str.
    usuario_certo = secrets.compare_digest(usuario.encode(), config.OPERADOR_USUARIO.encode())
    senha_certa = secrets.compare_digest(senha.encode(), config.OPERADOR_SENHA.encode())
    return usuario_certo and senha_certa


def fazer_login(sessao: Session, relogio: Relogio, usuario: str, senha: str) -> TokenOperador:
    if not credenciais_corretas(usuario, senha):
        raise NaoAutorizado("Usuário ou senha incorretos.")

    token = TokenOperador(
        token=secrets.token_urlsafe(32),
        expira_em=relogio.agora() + VALIDADE_DO_TOKEN,
    )
    repository.salvar_token(sessao, token)
    sessao.commit()
    sessao.refresh(token)
    return token


def token_valido(sessao: Session, relogio: Relogio, valor: str) -> bool:
    token = repository.buscar_token(sessao, valor)
    return token is not None and relogio.agora() < token.expira_em
