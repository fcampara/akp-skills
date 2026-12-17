# Overlay mínimo (repo de produto)

Colocar em `.cursor/skills/bugfix/overlay.md` do **workspace alvo**.
Não duplicar o workflow. O núcleo lê só o que o produto tem de diferente.

```markdown
# Overlay bugfix — <nome do projeto>

project: <slug>          # obrigatório: nome canónico do produto (ex.: acme)
lingua: pt-BR

## Apps / packages
- path: …
  test: …

## tsc / lint
operador | agente-se-pedido | n/a

## Hosting / logs
(nenhum | procedimento)

## Skip TDD IaC
não | sim (justificativa)

## Reviewers
(nenhum | paths)
```
