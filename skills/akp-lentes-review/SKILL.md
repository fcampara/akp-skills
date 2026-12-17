---
name: akp-lentes-review
description: >-
  Lentes de revisão sob demanda: portão de confiança antes do relatório (corta
  achado sem evidência e severidade inflada), falhas silenciosas, lacunas de
  teste e checklists por stack (Java/Spring, Go, TypeScript/Node, React/Next).
  Use ao revisar diff (reviewer, revisor-mudancas, revisor-seguranca) ou ao
  avaliar se os testes cobrem a mudança (qa). Abra só a referência que o diff
  pede; não substitui akp-review.
forked_from: affaan-m/ECC@9e53ece
---

# AKP: lentes de revisão

Adaptado de affaan-m/ECC@9e53ece (agentes code-reviewer, silent-failure-hunter,
pr-test-analyzer, type-design-analyzer e revisores por linguagem), licença MIT.
Cortado o que conflita com o AKP: metas de cobertura, vereditos
Approve/Warning/Block, comandos git ou gh rodados pelo revisor, rotação de
segredo pelo revisor.

## Sempre, antes de escrever o relatório
Abra `references/confianca.md` e passe cada achado pelo portão. Um relatório
sem achado é resultado válido.

## Sob demanda (abra só o que o diff pede)
| Gatilho no diff | Referência |
|---|---|
| `catch`, fallback, retry, I/O de rede ou banco, transação, fila | `references/falha-silenciosa.md` |
| comportamento novo ou mudado; pedir ou avaliar teste | `references/lacunas-de-teste.md` |
| `.java`, `pom.xml`, `build.gradle` | `references/java-spring.md` |
| `.go`, `go.mod` | `references/go.md` |
| `.ts`/`.js` de servidor (BFF, Payload, API) | `references/typescript-node.md` |
| `.tsx`/`.jsx`, `app/`, `pages/`, componentes | `references/react-next.md` |

Severidades e veredito continuam os do papel (Critical, obrigatório,
Consider, Nit; Approve ou Request changes).
