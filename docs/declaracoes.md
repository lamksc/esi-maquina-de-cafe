# Declaração de contribuição individual

Cada integrante descreve em poucas linhas o que fez: módulos, testes, revisões e documentos. O texto deve bater com o histórico do Git (entregáveis 5 e 6).

Modelo:

```markdown
## Nome completo (NUSP)

- **Código:** módulos e endpoints implementados.
- **Testes:** testes escritos.
- **Revisões:** PRs revisados.
- **Documentação:** relatórios, diagramas, README, vídeo.
```

## Henrique Lam Ka Shing Chen (15459121)

- **Código:**
  - estrutura inicial do projeto (FastAPI, `dev.py`, dependências);
  - arquitetura por módulos (`core`, erros padronizados, banco, seed, relógio);
  - cardápio (`GET /produtos`);
  - máquina (`GET /status`, `POST /credito`, `POST /troco`);
  - login do operador e proteção por token.
- **Testes:** testes de unidade e de integração dos módulos acima, e as fixtures de `tests/conftest.py`.
- **Revisões:** _a preencher_
- **Documentação:**
  - transcrição do enunciado;
  - README (como rodar, como testar, decisões técnicas e padrão de commit);
  - relatório de qualidade;
  - documento de projeto.

## Arthur Matsuoka Medeiros (15635076)

- **Código:**
  - pedidos: `POST /pedidos`, `GET /pedidos/{id}` e `POST /pedidos/{id}/cancelar` (#7, PR #15), com a conclusão do preparo pelo relógio e a contagem de preparos para a limpeza;
  - estoque do operador: `GET /operador/estoque` e `POST /operador/estoque/reabastecer` (#8, PR #16);
  - alteração de preço: `PUT /operador/produtos/{id}/preco` (#9, PR #17);
  - manutenção e limpeza: `POST /operador/manutencao` e `POST /operador/limpeza` (#10, PR #18);
  - a trava que impede que requisições simultâneas passem umas por cima das outras (`app/core/trava.py`).
- **Testes:**
  - de unidade e de integração das rotas acima;
  - os testes de concorrência (`tests/integration/test_concorrencia.py`);
  - o teste que refaz o fluxo do enunciado (`test_fluxo_completo_do_enunciado`).
- **Revisões:** as correções pedidas nas revisões dos PRs #15 e #16:
  - concorrência entre pedidos, crédito, troco, cancelamento e status;
  - ids grandes que respondiam 500;
  - inteiros estritos no corpo das requisições;
  - erros documentados no Swagger.
- **Documentação:**
  - relatório de qualidade final, com os critérios de teste;
  - README: endpoints, roteiro do fluxo completo e diferenças em relação ao enunciado;
  - documento de projeto: diagrama atualizado a cada módulo e revisão da decisão sobre o padrão State.

## Luís Guilherme Hitoshi Kanazawa (14747868)

_a preencher_

## Marcos Ryoiti Kurosawa (14758871)

_a preencher_
