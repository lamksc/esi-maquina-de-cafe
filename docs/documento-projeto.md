# Documento de projeto

Este é o entregável 4: as decisões sobre padrões de projeto e o diagrama de componentes da API da máquina de café.

**Resumo das decisões:**

- **Repository:** aplicado, para separar o acesso ao banco das regras de negócio.
- **State:** avaliado e não aplicado. Um enum e uma tabela de permissões resolvem com menos código.
- **Strategy e Factory:** não se aplicam. Não há algoritmos que se troquem, e as bebidas são dados guardados no banco, não tipos de objeto diferentes.

## 1. Organização do código

O código é dividido por módulo de domínio, ou seja, pela "coisa" de que cada parte cuida: `produtos`, `maquina`, `operador`, `estoque`, `pedidos` e `relatorio`. Cada módulo tem as mesmas camadas:

| Arquivo | Responsabilidade |
|---|---|
| `api.py` | Recebe a requisição HTTP, valida a entrada e monta a resposta. Não tem regra de negócio. |
| `service.py` | Aplica as regras de negócio (RN01 a RN12). Não sabe nada de HTTP nem de SQL. |
| `repository.py` | É o único lugar com consultas ao banco. |
| `models.py` | Define as tabelas (SQLModel). |

O `app/core` guarda o que todos os módulos usam: configurações, a conexão com o banco, o seed, o relógio e os erros padronizados.

**Regra entre módulos:** cada módulo é dono das suas tabelas. Quando um módulo precisa dos dados de outro, ele chama o **service** desse outro módulo, nunca o repository nem a tabela. Por exemplo, `produtos` precisa do estoque para saber se uma bebida está disponível e, para isso, chama `estoque_service.listar_estoque()`, sem ler a tabela `reservatorio` diretamente.

## 2. Padrão aplicado: Repository

### O problema

Sem um lugar próprio para as consultas, o service misturaria duas coisas diferentes: a regra de negócio ("o crédito não pode passar de R$ 50") e o detalhe do banco (`select(Maquina)`, `sessao.add(...)`). Isso traz três problemas:

- fica difícil ler a regra no meio do SQL;
- a mesma consulta acaba repetida em vários services;
- trocar o banco, ou o modo de consultar, obriga a mexer nos arquivos de regra de negócio.

### Como o padrão resolve

O Repository coloca todo o acesso a dados atrás de funções com nomes do domínio. O service pede "a máquina" ou "os produtos" sem saber como esses dados são buscados.

Cada módulo tem um `repository.py`:

| Módulo | Funções do repository |
|---|---|
| `maquina` | `buscar_maquina`, `salvar_maquina` |
| `produtos` | `buscar_produtos`, `buscar_produto`, `buscar_receitas`, `buscar_receita`, `salvar_produto` |
| `estoque` | `buscar_reservatorios`, `buscar_reservatorio`, `salvar_reservatorio` |
| `operador` | `salvar_token`, `buscar_token` |
| `pedidos` | `salvar_pedido`, `buscar_pedido` |
| `relatorio` | `buscar_bebidas_pedidas` |

Um exemplo real, em `app/maquina/service.py`, na função `inserir_credito`:

```python
maquina = buscar_maquina_atualizada(sessao, relogio)
if maquina.estado not in ESTADOS_QUE_ACEITAM_CREDITO:
    raise MaquinaIndisponivel(...)
...
maquina.credito_centavos = novo_credito
repository.salvar_maquina(sessao, maquina)
sessao.commit()
```

`buscar_maquina_atualizada` lê a máquina com `repository.buscar_maquina` e, se o tempo de preparo já passou, conclui o preparo antes de devolvê-la (a máquina volta a PRONTA, ou vai para AGUARDANDO_LIMPEZA no 30º preparo). O service só contém regras: os valores aceitos, o estado da máquina e o limite de crédito. A consulta fica em `app/maquina/repository.py`:

```python
def buscar_maquina(sessao: Session) -> Maquina:
    return sessao.exec(select(Maquina)).one()
```

Quem confirma a gravação (`sessao.commit()`) é o service, ao terminar a operação inteira. Se uma regra falhar no meio, nada é gravado.

### Funções em vez de classes com interface

Na forma "clássica" do padrão, cada repository é uma classe que implementa uma interface (por exemplo, `MaquinaRepository`, com uma versão para SQL e outra em memória). Nós usamos **funções soltas dentro de um módulo** (`repository.py`).

Essa forma basta para o nosso escopo, por três motivos:

- **Só existe um banco,** o SQLite. Uma interface serve para trocar entre várias implementações, e aqui só há uma.
- **Os testes não precisam de um repository falso.** Eles usam um SQLite em memória (`tests/conftest.py`), que é rápido e testa as consultas de verdade.
- **O enunciado não exige interfaces:** diz que a separação em camadas não exige a criação de interfaces para todas as classes.

Se um dia for preciso trocar o banco, as funções continuam com os mesmos nomes e só o conteúdo do `repository.py` muda.

### Benefícios

- **Leitura:** o service se lê como as regras do enunciado.
- **Testes:** as regras são testadas chamando o service com um banco de teste. As consultas ficam concentradas em poucas funções pequenas.
- **Troca do banco:** mudar o banco, ou otimizar uma consulta, afeta só o `repository.py`. Os services não mudam.

### Custos

- **Um arquivo a mais por módulo,** e um passo a mais para seguir quando se lê o código (api → service → repository).
- **Funções que só repassam,** como `salvar_maquina`, que apenas chama `sessao.add`. Aceitamos esse custo para manter a regra simples: SQL e acesso ao banco ficam só no repository, sem exceções.

## 3. Padrão avaliado e não aplicado: State

### O problema

A máquina tem quatro estados, definidos no enum `EstadoMaquina` (`app/maquina/models.py`): `PRONTA`, `PREPARANDO`, `AGUARDANDO_LIMPEZA` e `MANUTENCAO`. Cada operação só é permitida em alguns estados, e algumas operações mudam o estado:

| Regra | O que diz |
|---|---|
| RN02 | Um pedido só é aceito com a máquina `PRONTA`. |
| RN04 | O pedido leva a máquina para `PREPARANDO`. Ao fim do tempo de preparo, ela volta a `PRONTA`. |
| RN07 | Após 30 preparos desde a última limpeza, a máquina vai para `AGUARDANDO_LIMPEZA`. |
| RN08 | O operador só entra em manutenção com a máquina `PRONTA` ou `AGUARDANDO_LIMPEZA`. Ao sair, ela volta a `PRONTA`, ou a `AGUARDANDO_LIMPEZA` se a limpeza ainda estiver pendente. |

### Como seria com o padrão State

No State, cada estado vira uma classe (`EstadoPronta`, `EstadoPreparando`, `EstadoAguardandoLimpeza`, `EstadoManutencao`), e todas seguem uma interface comum com um método para cada operação: `inserir_credito()`, `fazer_pedido()`, `entrar_manutencao()` e assim por diante. Cada classe decide o que a operação faz naquele estado e qual é o próximo estado. A máquina só guarda "o estado atual" e repassa a chamada para ele.

O padrão é útil quando **cada estado se comporta de um jeito muito diferente**, com lógica própria e longa em cada caso, porque evita muitos `if estado == ...` espalhados pelo código.

### A alternativa simples que escolhemos

Nos nossos estados, a diferença entre eles é quase sempre só **permitir ou recusar** uma operação. Para isso basta o enum mais uma tabela que diz quais estados permitem cada operação. Essa tabela já existe para o crédito, em `app/maquina/service.py`:

```python
# Durante o preparo o cliente pode ir inserindo crédito para a próxima bebida.
ESTADOS_QUE_ACEITAM_CREDITO = (EstadoMaquina.PRONTA, EstadoMaquina.PREPARANDO)
```

e o service confere com uma linha:

```python
if maquina.estado not in ESTADOS_QUE_ACEITAM_CREDITO:
    raise MaquinaIndisponivel(...)
```

A manutenção e a limpeza (RN07 e RN08) seguiram o mesmo molde, todas em `app/maquina/service.py`:

```python
# RN08: não dá para entrar em manutenção no meio de um preparo.
ESTADOS_QUE_ENTRAM_EM_MANUTENCAO = (EstadoMaquina.PRONTA, EstadoMaquina.AGUARDANDO_LIMPEZA)


def estado_fora_da_manutencao(maquina: Maquina) -> EstadoMaquina:
    return EstadoMaquina.AGUARDANDO_LIMPEZA if limpeza_pendente(maquina) else EstadoMaquina.PRONTA
```

`estado_fora_da_manutencao` é usada em dois lugares: quando um preparo termina e quando o operador sai da manutenção. Assim, a regra "30 preparos sem limpeza → AGUARDANDO_LIMPEZA" fica escrita uma vez só. As operações que exigem MANUTENCAO (reabastecer e registrar a limpeza) chamam `exigir_manutencao`, que recusa com 409 e diz o que faltou fazer.

Com tudo implementado, cada operação ficou com 1 a 3 linhas de conferência de estado, e nenhuma transição precisou de lógica própria além de trocar o valor do enum. Por isso mantivemos a decisão de não usar o State.

### Por que a alternativa basta

- **São só 4 estados, com regras curtas.** O State criaria 4 classes e uma interface, com vários métodos que só respondem "não pode neste estado". Isso é muito código para pouca lógica.
- **As regras ficam num lugar só.** Uma tabela mostra numa olhada quais estados permitem cada operação, o que é mais fácil de conferir contra o enunciado do que procurar a regra em 4 classes.
- **Combina com o banco.** O estado é uma coluna de texto na tabela `maquina`. Com o enum, o valor lido do banco já é o estado; com o State, seria preciso converter o texto numa classe a cada leitura.
- **Fácil de testar.** Cada permissão é testada com um caso por estado (por exemplo, crédito em `MANUTENCAO` deve responder 503).

**Quando reconsiderar:** se cada estado passasse a ter um comportamento próprio e longo (por exemplo, preços diferentes por estado, ou passos de manutenção com várias etapas), o State passaria a compensar.

## 4. Outras decisões de projeto

- **Injeção de dependência:** os endpoints recebem o que precisam pelo `Depends` do FastAPI, sem criar as dependências eles mesmos. São três: `SessaoDep` (a sessão do banco, em `app/core/database.py`), `RelogioDep` (o relógio, em `app/core/relogio.py`) e `exigir_operador` (a conferência do token, em `app/operador/autenticacao.py`). Nos testes, `tests/conftest.py` troca a sessão por um SQLite em memória e o relógio por um `RelogioFalso`, que o teste adianta com `relogio.avancar(segundos)`. Assim, testar um token que expira em 1 hora não exige esperar 1 hora.
- **Erros por categoria com um handler único:** `app/core/erros.py` define 7 categorias, uma por linha da tabela de erros do enunciado (`DadosInvalidos` → 400, `NaoAutorizado` → 401, `CreditoInsuficiente` → 402, `NaoEncontrado` → 404, `Conflito` → 409, `AcimaDaCapacidade` → 422, `Indisponivel` → 503). Cada módulo cria os seus erros herdando de uma categoria (por exemplo, `MaquinaIndisponivel(Indisponivel)`), e um único handler traduz a categoria para o status HTTP, sempre no formato `{"erro": "CODIGO", "mensagem": "..."}`. Os services não conhecem HTTP, e o `core` não depende de nenhum módulo.
- **Uma operação na máquina por vez:** requisições simultâneas liam a máquina PRONTA antes de qualquer uma gravar, e assim vários pedidos eram aceitos com um único crédito (o mesmo acontecia com crédito, troco e cancelamento, várias entradas em manutenção simultâneas eram todas aceitas, e duas alterações de preço simultâneas informavam o mesmo preço anterior). As operações que leem e gravam a máquina usam o decorador `@uma_operacao_por_vez` (`app/core/trava.py`), que segura um `threading.RLock` da leitura até o commit. Consideramos travar no banco (por exemplo, uma coluna de versão conferida no `UPDATE`), que também valeria com vários processos, mas a API roda em um processo só e a trava em memória resolve com uma linha por operação. Os testes de `tests/integration/test_concorrencia.py` disparam requisições em paralelo contra um SQLite em arquivo.
- **Dinheiro em centavos inteiros:** o banco guarda centavos (`int`) para evitar erros de arredondamento de `float`. A conversão para reais acontece só na API (`app/core/dinheiro.py`).

## 5. Diagrama de componentes

Linhas cheias mostram dependências que já existem no código. Linhas tracejadas, e caixas tracejadas, mostram o que ainda vai ser implementado.

```mermaid
flowchart TB
    subgraph produtos [produtos]
        produtos_api[api] --> produtos_service[service] --> produtos_repo[repository]
    end

    subgraph maquina [maquina]
        maquina_api[api] --> maquina_service[service] --> maquina_repo[repository]
    end

    subgraph operador [operador]
        operador_api[api] --> operador_service[service] --> operador_repo[repository]
        autenticacao[autenticacao: exigir_operador] --> operador_service
    end

    subgraph estoque [estoque]
        estoque_api[api] --> estoque_service[service] --> estoque_repo[repository]
    end

    subgraph pedidos [pedidos]
        pedidos_api[api] --> pedidos_service[service] --> pedidos_repo[repository]
    end

    subgraph relatorio [relatorio]
        relatorio_api[api] --> relatorio_service[service] --> relatorio_repo[repository]
    end

    subgraph core [core: usado por todos os módulos]
        core_itens[database · relogio · erros · config · dinheiro · seed]
    end

    banco[(SQLite)]

    produtos_service --> estoque_service
    estoque_service --> maquina_service

    pedidos_service --> maquina_service & produtos_service & estoque_service
    estoque_api & produtos_api & maquina_api --> autenticacao
    relatorio_api --> autenticacao

    produtos_repo & maquina_repo & operador_repo & estoque_repo & pedidos_repo & relatorio_repo --> banco
```

Como ler o diagrama:

- **Camadas:** dentro de cada módulo, a chamada sempre desce: api → service → repository → SQLite.
- **Entre módulos:**
  - `produtos.service` → `estoque.service`, para saber se cada bebida está disponível;
  - `estoque.service` → `maquina.service`, para conferir se a máquina está em manutenção antes de reabastecer (RN09);
  - `pedidos.service` → `produtos.service` (preço e receita), `maquina.service` (estado e crédito) e `estoque.service` (conferir e baixar os ingredientes). O pedido primeiro confere tudo e só depois muda algo, num único commit.
  - `maquina` não depende de `pedidos`: a máquina guarda o horário em que o preparo termina e volta sozinha a PRONTA quando é consultada. Assim as setas não formam ciclo.
- **`core`:** é usado por todos os módulos (a sessão, o relógio, os erros) e não depende de nenhum deles. Para o diagrama não ficar poluído, ele aparece sem setas, assim como o cliente HTTP, que chama todas as `api`.
- **Exceção no relatório de vendas:** o `relatorio.repository` lê as tabelas `pedido` e `produto` direto, numa única consulta só de leitura, que agrupa por bebida e soma o faturamento do período (sem os cancelados). Passar pelos services de `pedidos` e `produtos` obrigaria a carregar todos os pedidos para somar em Python. Como a consulta não grava nada, a regra "cada módulo é dono das suas tabelas" continua valendo para tudo que altera dados. A rota é protegida por `exigir_operador`, como as outras do operador.
