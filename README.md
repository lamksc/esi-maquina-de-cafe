# esi-maquina-de-cafe
Trabalho Prático em Grupo: API REST de uma máquina de café

O enunciado completo está em [enunciado.md](enunciado.md).

## Integrantes

| Nome | NUSP |
|------|------|
| Henrique Lam Ka Shing Chen | 15459121 |
| Arthur | _a preencher_ |
| Luis | _a preencher_ |
| Marcos | _a preencher_ |

## Como rodar

Requer Python 3.12. Comandos para o PowerShell (Windows), a partir da pasta do repositório:

```powershell
py -3.12 -m venv .venv                 # cria o ambiente virtual (só na primeira vez)
.\.venv\Scripts\Activate.ps1           # ativa o ambiente
pip install -r requirements.txt        # instala as dependências
uvicorn app.main:app --reload          # sobe a API em http://localhost:8000
```

A documentação Swagger fica em http://localhost:8000/docs.

No Linux ou macOS, use `python3 -m venv .venv` e `source .venv/bin/activate`.

## Como testar

Com o ambiente ativado:

```powershell
pytest                                  # roda os testes
pytest --cov=app --cov-report=term      # testes com relatório de cobertura
ruff check .                            # análise estática (lint)
```

## Padrão de commit

Commits pequenos, um por parte lógica da mudança, em vez de um commit grande com tudo junto.

A mensagem é um nome curto do que foi feito, terminando com um rótulo entre colchetes:

```
<descrição curta> [rótulo]
```

| Rótulo | Quando usar |
|--------|-------------|
| `[feature]` | Funcionalidade nova |
| `[enhancement]` | Melhoria em algo que já existe |
| `[bugfix]` | Correção de bug |
| `[refactor]` | Mudança no código sem alterar o comportamento |
| `[docs]` | Documentação (README, enunciado, relatórios) |
| `[chore]` | Configuração, dependências, build |
| `[test]` | Testes novos ou alterados |

Exemplos:

```
Add credit insertion endpoint [feature]
Validate sugar portions between 0 and 3 [enhancement]
Fix stock not decreasing on cancelled order [bugfix]
Add unit tests for refill rules [test]
```
