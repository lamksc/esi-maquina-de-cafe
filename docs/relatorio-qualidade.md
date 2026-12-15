# Relatório de qualidade

> **Números de 14/12/2026, com todo o enunciado implementado, inclusive o relatório de vendas.**

## 1. Ferramentas e como reproduzir

| Ferramenta | Para que serve | Comando |
|---|---|---|
| pytest + pytest-cov | roda os testes e mede a cobertura | `py dev.py cov` |
| ruff | análise estática (estilo, bugs prováveis, complexidade, nomes) | `py dev.py lint` |
| radon | complexidade ciclomática, índice de manutenibilidade e tamanho | `py dev.py metricas` |

As versões ficam fixas no `requirements.txt` e a configuração, no `pyproject.toml`. A cobertura
falha se ficar abaixo de **75%** (`fail_under`, o mínimo do enunciado).

## 2. Cobertura de testes

**327 testes passando (164 de unidade e 163 de integração). Cobertura: 99% (861 de 868 instruções).**

| Módulo | Instruções | Cobertura | | Módulo | Instruções | Cobertura |
|---|---:|---:|---|---|---:|---:|
| `core` | 134 | 98% | | `estoque` | 106 | 100% |
| `maquina` | 204 | 100% | | `operador` | 66 | 100% |
| `pedidos` | 128 | 100% | | `relatorio` | 62 | 100% |
| `produtos` | 125 | 100% | | `main.py` | 43 | 91% |

As 7 linhas não cobertas são a abertura do banco real (`core/database.py`) e a inicialização da
API (`main.py`). Elas ficam de fora de propósito: os testes trocam o banco real por um SQLite em
memória, novo a cada teste, e o relógio real por um relógio falso que o teste adianta.

- **Testes de unidade** (`tests/unit`) chamam os services direto e conferem as regras.
- **Testes de integração** (`tests/integration`) fazem requisições HTTP de verdade à API, e
  conferem o status, o corpo da resposta e o que ficou gravado no banco.

## 3. Critérios de teste (caixa-preta)

Os casos de teste saem do enunciado, e não do código. Usamos dois critérios funcionais:

- **Partição de equivalência:** cada entrada é dividida em classes que a API deve tratar igual. Há
  pelo menos um teste por classe válida e por classe inválida.
- **Análise de valor-limite:** em toda regra com um limite, testamos o valor exato e o vizinho
  do outro lado.

| Regra | Classes e limites testados |
|---|---|
| RN01 crédito | os 6 valores aceitos; valores fora da lista (0; 0,25; 3; 50; -0,50); acumulado de **exatamente R$ 50,00** aceito e **R$ 50,50** recusado |
| RN02 açúcar | **0 e 3** aceitos; **-1 e 4** recusados; tipos errados (`"2"`, `2.0`, `true`) recusados |
| RN02 crédito × preço | crédito **igual ao preço** aceito; **um centavo abaixo** responde 402 |
| RN02 estoque | estoque **exatamente igual** à receita aceito; **uma unidade a menos**, sem copo ou sem açúcar, recusado |
| RN04 preparo | **1 s antes** do fim ainda está em preparo; **no instante do fim** está concluído |
| RN07 limpeza | o **29º** preparo volta a PRONTA; o **30º** vai para AGUARDANDO_LIMPEZA |
| RN08 manutenção | um caso para cada um dos 4 estados, ao entrar, sair e limpar |
| RN09 reabastecer | até **exatamente a capacidade** aceito; uma unidade acima responde 422; 0 e negativo respondem 400 |
| Alerta de estoque | **exatamente no alerta** ainda não é nível baixo; **uma unidade abaixo** é |
| RN10 preço | **R$ 0,01** aceito; **0** e negativo recusados; 3 casas decimais recusadas |
| RN11 token | **1 s antes** de completar 1 hora vale; **ao completar 1 hora** expira |
| RN12 relatório | pedido no **primeiro instante do início** e no **último minuto do fim** entram; **1 minuto antes** e **o dia seguinte** ficam fora; cancelados ficam fora; início **igual** ao fim aceito e **depois** do fim responde 400; período sem vendas devolve relatório zerado |
| Ids | **1 e 2⁶³ − 1** chegam à regra (404 se não existe); **0, -1 e 2⁶³** respondem 400 |

Além disso, há três tipos de teste de cenário:

- **Fluxo do enunciado:** `test_fluxo_completo_do_enunciado` refaz em sequência os exemplos 2 a
  7 da seção 5. `test_estoque_depois_do_cappuccino_do_enunciado` confere os números do exemplo 9.
- **Ciclo da limpeza obrigatória:** `test_ciclo_completo_da_limpeza_obrigatoria` percorre a RN07
  inteira pelos endpoints.
- **Concorrência:** os 9 testes de `tests/integration/test_concorrencia.py` disparam 8 requisições
  ao mesmo tempo contra um SQLite em arquivo.

## 4. Análise estática (ruff)

Além das regras padrão, ligamos no `pyproject.toml` estes grupos:

- `E` e `W`: estilo da PEP 8, com linhas de até 100 caracteres;
- `I`: ordem dos imports;
- `B`: bugs prováveis (flake8-bugbear);
- `SIM`: código que dá para simplificar;
- `C90`: complexidade acima de 10 por função;
- `N`: nomes fora da PEP 8;
- `UP`: sintaxe antiga do Python.

**Resultado: 0 avisos** (`All checks passed!`). Os avisos que apareceram no caminho estão na
seção 6.

## 5. Métricas (radon)

- **Complexidade ciclomática:** 155 blocos (funções, métodos e classes), **média 1,43 (nota A)**.
  154 têm nota A (1 a 5) e 1 tem nota B: `popular_banco`, com 7. As mais complexas depois dela
  são `inserir_credito` (5), `verificar_pedido`, `verificar_estoque`,
  `concluir_preparo_se_terminou`, `tratar_dados_invalidos` e o `gerar_relatorio` do service (4 cada).
- **Índice de manutenibilidade** (0 a 100; quanto maior, mais fácil de manter): **todos os
  arquivos com nota A**. Os menores são `maquina/service.py` (54,2), `maquina/api.py` (54,9) e
  `produtos/service.py` (57,1), bem acima do limite da nota A (20). O `maquina/service.py` é o
  menor porque reúne todas as regras de estado da máquina; se crescer, a manutenção pode ir para um
  arquivo próprio.
- **Tamanho:** 1.164 linhas de código (SLOC) em `app/`.

## 6. Code smells e defeitos encontrados

| Achado | Como apareceu | O que foi feito |
|---|---|---|
| Linha com 103 caracteres (`E501`) em `core/seed.py` | ruff | **Corrigido:** a chamada foi quebrada em linhas. |
| Exceção sem sufixo `Error` (`N818`) em `core/erros.py` | ruff | **Regra desligada:** os nomes são em português, e o prefixo `Erro` já diz que é exceção. |
| Complexidade 7 (nota B) em `popular_banco` | radon | **Mantido:** são três blocos independentes, do tipo "se a tabela está vazia, preencha". |
| A regra "30 preparos → AGUARDANDO_LIMPEZA" seria escrita duas vezes | revisão do código da manutenção | **Refatorado:** a conclusão do preparo e a saída da manutenção usam `estado_fora_da_manutencao`. |
| Requisições simultâneas passavam umas por cima das outras: 8 créditos de R$ 5 viravam R$ 10, e vários pedidos eram aceitos com um crédito só | revisão do PR #15 | **Corrigido** com uma trava da leitura até o commit (`@uma_operacao_por_vez`). Os testes de concorrência falhavam antes da correção. |
| Id a partir de 2⁶³ respondia 500 | revisão do PR #15 | **Corrigido:** o id é limitado na entrada, e o caso responde 400. |
| `true`, `"10"` e `10.0` eram aceitos como inteiros | revisão do PR #16 | **Corrigido:** os inteiros do corpo passaram a ser estritos (`strict=True`). |
| O Swagger anunciava 422 "Validation Error", mas a validação responde 400 | revisão do PR #16 | **Corrigido:** os erros são declarados por rota, e o 422 automático saiu do Swagger. |
| O relatório de vendas respondia 404 para um período sem vendas, e os testes usavam um campo que o modelo não tem | revisão do PR #20 | **Corrigido:** o período sem vendas devolve o relatório zerado, e os testes usam os modelos reais. |

Todo defeito corrigido ganhou um teste que falhava antes da correção. Outros smells comuns não
apareceram: não há funções longas, a conversão entre reais e centavos fica num lugar só
(`core/dinheiro.py`), e as rotas não têm regra de negócio, só chamam os services.

## 7. Conclusão

O código passa folgado nos critérios do enunciado: cobertura de 99% contra o mínimo de 75%,
nenhum aviso do ruff com regras mais rígidas que as padrão, e complexidade média de 1,43. A divisão
em camadas (rota → service → repository) ajuda nos três números, porque cada função faz uma coisa
e pode ser testada sozinha. As revisões de PR acharam defeitos que a cobertura não mostra:
concorrência, limites do banco e conversão de tipos. Por isso, os testes de valor-limite e de
concorrência ficaram como parte da suíte.
