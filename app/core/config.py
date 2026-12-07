"""Configurações que vêm de fora do código (variáveis de ambiente).

Cada valor tem um padrão só para facilitar rodar o projeto localmente.
Em produção, defina as variáveis no servidor ou num arquivo .env (fora do Git).
"""

import os

# Login fixo do operador (RN11).
OPERADOR_USUARIO = os.getenv("OPERADOR_USUARIO", "admin")
OPERADOR_SENHA = os.getenv("OPERADOR_SENHA", "admin")

# Onde fica o banco de dados. O padrão é um arquivo SQLite na pasta do projeto.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///maquina.db")
