import pytest

from app.core import config
from app.core.erros import NaoAutorizado
from app.operador.service import VALIDADE_DO_TOKEN, fazer_login, token_valido

UMA_HORA_EM_SEGUNDOS = VALIDADE_DO_TOKEN.total_seconds()


def login_certo(sessao, relogio):
    return fazer_login(sessao, relogio, config.OPERADOR_USUARIO, config.OPERADOR_SENHA)


def test_login_certo_devolve_token_que_expira_em_uma_hora(sessao, relogio):
    token = login_certo(sessao, relogio)

    assert len(token.token) >= 40
    assert token.expira_em == relogio.agora() + VALIDADE_DO_TOKEN


def test_cada_login_gera_um_token_diferente(sessao, relogio):
    assert login_certo(sessao, relogio).token != login_certo(sessao, relogio).token


def test_login_com_usuario_errado_e_recusado(sessao, relogio):
    with pytest.raises(NaoAutorizado):
        fazer_login(sessao, relogio, "outro", config.OPERADOR_SENHA)


def test_login_com_senha_errada_e_recusado(sessao, relogio):
    with pytest.raises(NaoAutorizado):
        fazer_login(sessao, relogio, config.OPERADOR_USUARIO, "errada")


def test_senha_com_acento_e_recusada_sem_quebrar(sessao, relogio):
    with pytest.raises(NaoAutorizado):
        fazer_login(sessao, relogio, config.OPERADOR_USUARIO, "café")


def test_credenciais_sao_lidas_na_hora_do_login(sessao, relogio, monkeypatch):
    monkeypatch.setattr(config, "OPERADOR_SENHA", "nova-senha")

    token = fazer_login(sessao, relogio, config.OPERADOR_USUARIO, "nova-senha")

    assert token_valido(sessao, relogio, token.token)


def test_token_recem_criado_e_valido(sessao, relogio):
    token = login_certo(sessao, relogio)

    assert token_valido(sessao, relogio, token.token) is True


def test_token_desconhecido_e_invalido(sessao, relogio):
    login_certo(sessao, relogio)

    assert token_valido(sessao, relogio, "token-que-nunca-foi-gerado") is False


def test_token_ainda_vale_um_segundo_antes_de_expirar(sessao, relogio):
    token = login_certo(sessao, relogio)

    relogio.avancar(UMA_HORA_EM_SEGUNDOS - 1)

    assert token_valido(sessao, relogio, token.token) is True


def test_token_expira_exatamente_ao_completar_uma_hora(sessao, relogio):
    token = login_certo(sessao, relogio)

    relogio.avancar(UMA_HORA_EM_SEGUNDOS)

    assert token_valido(sessao, relogio, token.token) is False


def test_token_continua_invalido_depois_de_expirar(sessao, relogio):
    token = login_certo(sessao, relogio)

    relogio.avancar(UMA_HORA_EM_SEGUNDOS + 1)

    assert token_valido(sessao, relogio, token.token) is False
