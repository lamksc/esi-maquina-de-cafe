"""Uma operação na máquina por vez.

O FastAPI atende requisições em paralelo, em threads. Sem a trava, dois pedidos
simultâneos leem a máquina PRONTA antes de qualquer um gravar, e os dois são
aceitos com um crédito só. O mesmo vale para crédito, troco, cancelamento e
para o /status, que grava a conclusão do preparo.

Cada operação que lê a máquina e depois grava usa o decorador, que segura a
trava da primeira leitura até o commit:

    @uma_operacao_por_vez
    def inserir_credito(...):

A trava fica na memória, então vale para um processo só, que é como a API roda
(`py dev.py`). Com vários processos (ex.: uvicorn --workers 4) seria preciso
travar no banco.
"""

from collections.abc import Callable
from functools import wraps
from threading import RLock

# RLock, e não Lock: se uma operação travada chamar outra também travada,
# a mesma thread pode entrar de novo, em vez de ficar esperando por ela mesma.
TRAVA_DA_MAQUINA = RLock()


def uma_operacao_por_vez[**P, R](operacao: Callable[P, R]) -> Callable[P, R]:
    @wraps(operacao)
    def travada(*args: P.args, **kwargs: P.kwargs) -> R:
        with TRAVA_DA_MAQUINA:
            return operacao(*args, **kwargs)

    return travada
