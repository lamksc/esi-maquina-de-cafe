"""Atalho para rodar, testar e revisar o projeto com um comando só.

Uso:
    py dev.py           sobe a API em http://localhost:8000 (Swagger em /docs)
    py dev.py test      roda os testes
    py dev.py cov       roda os testes com relatório de cobertura (terminal e htmlcov/)
    py dev.py lint      roda a análise estática (ruff)
    py dev.py metricas  mostra complexidade e manutenibilidade do código (radon)
    py dev.py db        mostra as tabelas do banco (ou só as pedidas: py dev.py db produto)

No Linux ou macOS, troque `py` por `python3`.

Na primeira vez, o script cria o ambiente virtual (.venv) e instala as
dependências do requirements.txt. Depois, só reinstala quando o
requirements.txt mudar. Não é preciso ativar o ambiente virtual.
"""

import hashlib
import subprocess
import sys
import venv
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VENV = RAIZ / ".venv"
REQUIREMENTS = RAIZ / "requirements.txt"
MARCA_REQUIREMENTS = VENV / ".requirements.sha256"
VERSAO_MINIMA = (3, 12)

# Cada comando é uma lista de etapas; "metricas" precisa de duas chamadas ao radon.
COMANDOS = {
    "run": [["-m", "uvicorn", "app.main:app", "--reload"]],
    "test": [["-m", "pytest"]],
    "cov": [["-m", "pytest", "--cov=app", "--cov-report=term-missing", "--cov-report=html"]],
    "lint": [["-m", "ruff", "check", "."]],
    "metricas": [
        ["-m", "radon", "cc", "app", "-a", "-s"],
        ["-m", "radon", "mi", "app", "-s"],
    ],
    "db": [["-m", "ferramentas.ver_banco"]],
}


def python_do_venv() -> Path:
    if sys.platform == "win32":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def garantir_venv() -> None:
    if not python_do_venv().exists():
        print("Criando o ambiente virtual em .venv ...", flush=True)
        venv.EnvBuilder(with_pip=True).create(VENV)


def garantir_dependencias() -> None:
    hash_atual = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    if MARCA_REQUIREMENTS.exists() and MARCA_REQUIREMENTS.read_text() == hash_atual:
        return
    print("Instalando as dependências do requirements.txt ...", flush=True)
    subprocess.run(
        [
            str(python_do_venv()), "-m", "pip", "install",
            "--quiet", "--disable-pip-version-check", "-r", str(REQUIREMENTS),
        ],
        check=True,
    )
    MARCA_REQUIREMENTS.write_text(hash_atual)


def main() -> int:
    if sys.version_info < VERSAO_MINIMA:
        print(f"É preciso Python {VERSAO_MINIMA[0]}.{VERSAO_MINIMA[1]} ou mais novo.")
        return 1

    comando = sys.argv[1] if len(sys.argv) > 1 else "run"
    if comando not in COMANDOS:
        print(__doc__)
        return 1

    garantir_venv()
    garantir_dependencias()

    try:
        for etapa in COMANDOS[comando]:
            codigo = subprocess.run(
                [str(python_do_venv()), *etapa, *sys.argv[2:]], check=False, cwd=RAIZ
            ).returncode
            if codigo != 0:
                return codigo
        return 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
