from datetime import datetime

from app.core.relogio import RelogioReal, obter_relogio


def test_relogio_real_devolve_a_hora_atual():
    antes = datetime.now()
    agora = RelogioReal().agora()
    depois = datetime.now()

    assert antes <= agora <= depois


def test_obter_relogio_entrega_o_relogio_real():
    assert isinstance(obter_relogio(), RelogioReal)
