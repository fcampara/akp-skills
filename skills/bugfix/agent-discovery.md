# Descoberta de contexto (AGENT, specs, changelog)

Sem overlay, procurar no workspace — não assumir paths de um produto.

## Ordem

1. Overlay `overlay.md` (mapa de AGENT / specs)
2. `AGENT.md` na raiz
3. `AGENT.md` no módulo/rota do bug (`**/AGENT.md` junto ao path tocado)
4. `specs/`, `.specify/`, ADR, CONTRIBUTING
5. Reviewers em `.cursor/agents/reviewers/` se existirem

## Extrair de cada AGENT

| Pergunta | Onde |
|----------|------|
| Comportamento esperado? | Invariantes, armadilhas |
| Obrigatório vs opcional? | Campos, estados |
| Contrato HTTP? | DTOs, enums, OpenAPI |
| Testes existentes? | Secção Testes / `__tests__` |
| Cross-módulo? | Links no próprio AGENT |

## Specs

Se existir spec da feature, cruzar FR com o sintoma. Divergência spec ↔ código: explicitar (bug de produto vs implementação).

## Changelog

Seguir o overlay. Sem overlay: CHANGELOG do package/módulo tocado se o repo já usar Keep a Changelog; senão, não inventar um processo de changelog.

Modelo genérico: [changelog-module-template.md](changelog-module-template.md)
