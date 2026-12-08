# esi-maquina-de-cafe
Trabalho Prático em Grupo: API REST de uma máquina de café

O enunciado completo está em [enunciado.md](enunciado.md).

## Integrantes

| Nome | NUSP |
|------|------|
| Henrique Lam Ka Shing Chen | 15459121 |
| Arthur Matsuoka Medeiros | 15635076 |
| Luís Guilherme Hitoshi Kanazawa | 14747868 |
| Marcos Ryoiti Kurosawa | 14758871 |

## Como rodar

Requer Python 3.12 ou mais novo. Na pasta do repositório:

```powershell
py dev.py
```

A API sobe em http://localhost:8000, que redireciona para a documentação Swagger em http://localhost:8000/docs. Pelo Swagger dá para testar todos os endpoints no navegador. Para parar, `Ctrl+C`.

Na primeira vez, o script cria o ambiente virtual (`.venv`) e instala as dependências do `requirements.txt`. Depois, só reinstala quando o `requirements.txt` mudar. Não é preciso ativar o ambiente virtual.

No Linux ou macOS, troque `py` por `python3` em todos os comandos.

### Banco de dados

Ao subir pela primeira vez, a API cria o arquivo `maquina.db` (SQLite, fora do Git) com os dados iniciais: o cardápio, os reservatórios cheios e a máquina PRONTA. Religar a API não apaga nada: os dados iniciais só entram nas tabelas vazias. Para começar do zero, pare a API e apague o `maquina.db`.

Para ver o conteúdo das tabelas no terminal:

```powershell
py dev.py db                # todas as tabelas
py dev.py db produto pedido # só as tabelas pedidas
```

### Variáveis de ambiente

| Variável | Para quê | Padrão |
|----------|----------|--------|
| `OPERADOR_USUARIO` | usuário do operador (RN11) | `admin` |
| `OPERADOR_SENHA` | senha do operador (RN11) | `admin` |
| `DATABASE_URL` | endereço do banco | `sqlite:///maquina.db` |

Os padrões existem só para facilitar rodar o projeto localmente. Em produção, defina `OPERADOR_USUARIO` e `OPERADOR_SENHA` no servidor, nunca no código. No PowerShell, para a sessão atual do terminal:

```powershell
$env:OPERADOR_SENHA = "uma-senha-forte"
py dev.py
```

## Como testar

```powershell
py dev.py test      # roda os testes
py dev.py cov       # testes com relatório de cobertura
py dev.py lint      # análise estática (ruff)
```

Os testes nunca usam o `maquina.db`: cada teste recebe um banco novo em memória e um relógio falso (veja `tests/conftest.py`).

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
