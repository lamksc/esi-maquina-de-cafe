from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.trava import TRAVA_DA_MAQUINA, uma_operacao_por_vez


@uma_operacao_por_vez
def operacao_de_dentro() -> str:
    return "dentro"


@uma_operacao_por_vez
def operacao_de_fora() -> str:
    """Docstring de teste."""
    return operacao_de_dentro()


def test_operacao_travada_pode_chamar_outra_sem_travar_a_si_mesma():
    assert operacao_de_fora() == "dentro"


def test_a_trava_e_liberada_mesmo_quando_a_operacao_da_erro():
    @uma_operacao_por_vez
    def falha() -> None:
        raise ValueError("erro de teste")

    with pytest.raises(ValueError):
        falha()

    # De outra thread: a mesma thread sempre consegue entrar de novo num RLock.
    def outra_thread_consegue_travar() -> bool:
        if not TRAVA_DA_MAQUINA.acquire(blocking=False):
            return False
        TRAVA_DA_MAQUINA.release()
        return True

    with ThreadPoolExecutor(max_workers=1) as executor:
        assert executor.submit(outra_thread_consegue_travar).result() is True


def test_o_decorador_mantem_nome_e_docstring():
    assert operacao_de_fora.__name__ == "operacao_de_fora"
    assert operacao_de_fora.__doc__ == "Docstring de teste."
