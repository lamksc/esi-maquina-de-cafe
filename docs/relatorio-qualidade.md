# Relatório de qualidade

> **Versão parcial (13/12/2026).** Os números abaixo medem o código que já está na `main`: os
> módulos `produtos`, `maquina` e `operador`, além do núcleo (`core`). Ainda faltam pedidos,
> estoque, alteração de preço, manutenção, limpeza e relatório. **Todos os números serão
> atualizados quando o código estiver completo.**

## 1. Ferramentas e como reproduzir

| Ferramenta | Para que serve | Comando |
|---|---|---|
| pytest + pytest-cov | roda os testes e mede a cobertura | `py dev.py cov` |
| ruff | análise estática (estilo, bugs prováveis, complexidade, nomes) | `py dev.py lint` |
| radon | métricas de complexidade ciclomática e índice de manutenibilidade | `py dev.py metricas` |

As versões ficam fixas no `requirements.txt` e a configuração no `pyproject.toml`. O `dev.py`
cria o ambiente virtual e instala as dependências sozinho. `py dev.py cov` mostra o resumo no
terminal e gera o relatório navegável em `htmlcov/index.html`. A cobertura falha se ficar abaixo
de **75%** (`fail_under`, o mínimo do enunciado).

## 2. Cobertura de testes

**95 testes passando. Cobertura total: 98% (379 de 386 instruções).**

| Módulo | Instruções | Cobertas | Cobertura |
|---|---:|---:|---:|
| `core` (banco, erros, dinheiro, relógio, dados iniciais) | 100 | 95 | 95% |
| `produtos` | 61 | 61 | 100% |
| `maquina` | 86 | 86 | 100% |
| `operador` | 66 | 66 | 100% |
| `estoque` (só models, ainda sem API) | 25 | 25 | 100% |
| `pedidos` (só models, ainda sem API) | 15 | 15 | 100% |
| `main.py` | 33 | 29 | 88% |

As 7 linhas não cobertas são de propósito: a abertura da sessão no banco real
(`core/database.py`) e a inicialização da API (`main.py`, `lifespan`). Os testes trocam o banco
real por um banco em memória, para que cada teste comece limpo e não dependa dos outros.

## 3. Análise estática (ruff)

Antes, o ruff usava só as regras padrão (`E4`, `E7`, `E9`, `F`: erros de sintaxe e nomes não
usados). Ligamos mais grupos no `pyproject.toml`:

| Grupo | O que verifica |
|---|---|
| `E`, `W` | estilo da PEP 8 (inclusive linhas com mais de 100 caracteres) |
| `F` | erros comuns: imports e variáveis não usados, nomes indefinidos |
| `I` | ordem dos imports |
| `B` | bugs prováveis (flake8-bugbear), como argumento padrão mutável |
| `SIM` | código que pode ser escrito de forma mais simples |
| `C90` | complexidade ciclomática acima de 10 por função |
| `N` | convenções de nomes da PEP 8 |
| `UP` | sintaxe antiga que tem forma moderna no Python 3.12 |

**Resultado:** ao ligar as regras, apareceram 2 avisos. Um foi corrigido e o outro foi
desligado com justificativa (ver seção 5). Hoje: **0 avisos** (`All checks passed!`).

## 4. Métricas (radon)

**Complexidade ciclomática** (quantos caminhos diferentes a execução pode seguir numa função):

- **72 blocos** analisados (funções, métodos e classes), **complexidade média 1,42 (nota A)**.
- 71 blocos com nota A (1 a 5) e 1 com nota B (6 a 10). Nenhum C ou pior.
- Funções mais complexas:

| Função | Arquivo | Complexidade |
|---|---|---:|
| `popular_banco` | `core/seed.py` | 7 (B) |
| `inserir_credito` | `maquina/service.py` | 5 (A) |
| `tratar_dados_invalidos` | `core/erros.py` | 4 (A) |
| `status_http` | `core/erros.py` | 3 (A) |
| `exigir_operador` | `operador/autenticacao.py` | 3 (A) |

**Índice de manutenibilidade** (0 a 100; quanto maior, mais fácil de manter): **todos os
arquivos com nota A**. Os menores são `maquina/service.py` (65,5), `core/dinheiro.py` (66,8) e
`produtos/service.py` (67,9), ainda bem acima do limite da nota A (20). Os demais ficam entre
75 e 100.

**Tamanho:** 453 linhas de código-fonte (SLOC) em `app/`.

## 5. Code smells encontrados e o que foi feito

| Achado | Onde | Decisão |
|---|---|---|
| Linha com 103 caracteres (`E501`) | `core/seed.py` | **Corrigido:** a chamada foi quebrada em várias linhas. |
| Exceção sem sufixo `Error` (`N818`) | `core/erros.py` (`ErroDeNegocio` e filhas) | **Regra desligada:** o código usa nomes em português, e o prefixo `Erro` já deixa claro que é uma exceção. |
| Complexidade 7 (nota B) | `core/seed.py`, `popular_banco` | **Mantido:** são três blocos independentes ("se a tabela está vazia, preencha"), lidos de cima para baixo. Será reavaliado se crescer com os módulos que faltam. |

Os outros smells comuns que procuramos e não apareceram: funções longas, duplicação de lógica
(a conversão entre reais e centavos inteiros fica num lugar só, `core/dinheiro.py`) e regra de
negócio dentro das rotas (as rotas só chamam os services, sem acessar o banco direto).

## 6. Conclusão

O código atual passa folgado nos critérios do enunciado: cobertura de 98% contra o mínimo de 75%,
nenhum aviso do ruff com um conjunto de regras mais rígido que o padrão e complexidade média 1,42,
com todas as funções em nota A ou B. A separação em camadas (rota → service → repository) ajuda
nos três números: cada função faz uma coisa só e pode ser testada isolada. O risco é que os
módulos que faltam (pedidos e manutenção, principalmente) têm mais regras e devem subir a
complexidade; o `fail_under` e o limite `C90` de 10 vão avisar se a qualidade cair.
