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

O projeto não tem migrações: a API só cria tabelas que ainda não existem e não acrescenta colunas novas às que já existem. Se, depois de atualizar o código, a API der erro de coluna inexistente (`no such column`), apague o `maquina.db` para ele ser criado de novo.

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
py dev.py cov       # testes com relatório de cobertura (também gera htmlcov/index.html)
py dev.py lint      # análise estática (ruff)
py dev.py metricas  # complexidade ciclomática e índice de manutenibilidade (radon)
```

Os números e a análise estão em [docs/relatorio-qualidade.md](docs/relatorio-qualidade.md), e as decisões de arquitetura e o diagrama, em [docs/documento-projeto.md](docs/documento-projeto.md).

Os testes nunca usam o `maquina.db`: cada teste recebe um banco novo em memória e um relógio falso (veja `tests/conftest.py`).

Argumentos extras vão direto para a ferramenta. Por exemplo, `py dev.py test -k credito` roda só os testes com "credito" no nome.

## Decisões técnicas

- **Python 3.12 + FastAPI:** o FastAPI gera o Swagger sozinho a partir do código e valida as entradas com Pydantic. Com isso, a documentação e a validação pedidas no enunciado saem do próprio código, sem trabalho repetido.
- **SQLite com SQLModel:** o banco é um arquivo, então não precisa de servidor nem de Docker para rodar ou corrigir o projeto. O SQLModel junta numa classe só a tabela do banco e a validação do Pydantic. Os testes usam um SQLite em memória, novo a cada teste.
- **Organização por módulo de domínio:** `app/produtos`, `app/maquina`, `app/operador`, `app/estoque`, `app/pedidos` e `app/relatorio`, cada um com as mesmas camadas:
  - `api.py`: recebe a requisição HTTP e devolve a resposta;
  - `service.py`: aplica as regras de negócio;
  - `repository.py`: lê e grava no banco.

  Cada módulo é dono das suas tabelas. Um módulo que precisa dos dados de outro chama o service desse outro módulo, nunca a tabela direto. O `app/core` guarda o que é de todos: configuração, banco, seed, relógio e erros.
- **Dinheiro em centavos inteiros:** `float` tem erro de arredondamento (`0.1 + 0.2` dá `0.30000000000000004`). Por isso, banco e regras trabalham sempre com centavos, e a conversão para reais só acontece na entrada e na saída da API. Na entrada, o valor é lido como `Decimal` com até 2 casas.
- **Erros padronizados:**
  - Os services levantam erros de negócio sem saber nada de HTTP.
  - Cada erro herda de uma categoria da tabela do enunciado (400, 401, 402, 404, 409, 422, 503).
  - Um handler único, em `app/core/erros.py`, transforma o erro na resposta `{"erro": "CODIGO", "mensagem": "..."}`.
  - A validação automática do FastAPI responde 400, e não o 422 padrão, porque no enunciado o 422 significa reabastecimento acima da capacidade.
  - Os inteiros do corpo (`produto_id`, `acucar`, `quantidade`) são estritos (`strict=True`): `true`, `"2"` e `2.0` respondem 400, em vez de virarem número sem aviso.
  - Para o Swagger mostrar os erros de uma rota no formato certo, declare-os com `responses=respostas_de_erro({...})`, de `app/core/erros.py`. O "Validation Error" (422) que o FastAPI põe sozinho em toda rota com dados é tirado do Swagger por `registrar_tratadores`, porque aqui a validação responde 400.
- **Relógio injetável:** os services pedem a hora a um objeto relógio, em vez de chamar `datetime.now()`. Nos testes entra um relógio falso, que o teste adianta. Assim, a validade do token e o tempo de preparo são testados sem esperar.
- **Status do pedido calculado na consulta (RN04):** o pedido guarda o horário previsto de término. O status é calculado comparando esse horário com a hora atual, sem timer rodando em segundo plano. No banco, o pedido fica `EM_PREPARO` ou `CANCELADO`; o `CONCLUIDO` só existe na resposta. A máquina guarda o mesmo horário (`preparo_termina_em`): toda vez que alguém a consulta, ela confere a hora, volta a PRONTA, conta o preparo para a limpeza (RN07) e grava isso.
- **Uma operação na máquina por vez:** o FastAPI atende requisições em paralelo. Sem cuidado, dois pedidos simultâneos leem a máquina PRONTA antes de qualquer um gravar, e os dois são aceitos com um crédito só. As operações que leem e depois gravam a máquina (`/status`, `/credito`, `/troco`, criar e cancelar pedido, reabastecer, alterar preço, entrar e sair da manutenção, limpeza) usam o decorador `@uma_operacao_por_vez` (`app/core/trava.py`), que segura uma trava da leitura até o commit. A trava fica na memória, o que basta porque a API roda em um processo só.
- **Login do operador com token aleatório guardado no banco (RN11):** é mais simples de explicar e de testar do que JWT, não exige biblioteca nova e permite invalidar um token. O token vale 1 hora. Usuário e senha vêm de variáveis de ambiente.
- **Seed idempotente:** os dados iniciais só entram nas tabelas vazias. Assim, religar a API não zera crédito, estoque nem contador de limpeza.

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
