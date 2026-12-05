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

Requer Python 3.12 ou mais novo. Na pasta do repositório:

```powershell
py dev.py
```

A API sobe em http://localhost:8000, que redireciona para a documentação Swagger em http://localhost:8000/docs. Pelo Swagger dá para testar todos os endpoints no navegador. Para parar, `Ctrl+C`.

Na primeira vez, o script cria o ambiente virtual (`.venv`) e instala as dependências do `requirements.txt`. Depois, só reinstala quando o `requirements.txt` mudar. Não é preciso ativar o ambiente virtual.

No Linux ou macOS, troque `py` por `python3` em todos os comandos.

## Como testar

```powershell
py dev.py test      # roda os testes
py dev.py cov       # testes com relatório de cobertura
py dev.py lint      # análise estática (ruff)
```

Argumentos extras vão direto para a ferramenta. Por exemplo, `py dev.py test -k credito` roda só os testes com "credito" no nome.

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
