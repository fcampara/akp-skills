---
name: akp-postman
description: >-
  Gera e estende collections Postman (v2.1, all-in-one) e CURLS.md para smoke
  de API: domínio em {api_smoke}/<dominio>/, delta na pasta da atividade,
  journeys opcionais. Use quando o usuário pedir Postman, collection, CURLS,
  smoke HTTP, akp-postman, ou gerar requests para testar fluxo. Fonte de regras:
  {standards}/postman.md se existir. Complementa akp-refine (Task Back) e
  akp-implement (não substitui teste de unidade).
---

# AKP — Postman (smoke API + CURLS)

Skill de **artefatos de smoke HTTP**. Não implementa código. Não refine história.

Paths via registry / profile (`--context` / `AKP_CONTEXT` / `~/.akp/config.yml`):
`paths.api_smoke` (default `postman`), `paths.activities`, `paths.standards`.
Falha de configuração: registry inexistente → **`akp-init`**; qualquer outro
erro → **`akp-config check`**. Playbook opcional:
`{context_root}/.akp/playbooks/postman.md`. Padrão empresa:
`{standards}/postman.md` se existir.

## Persona

Diff mínimo. Evidência no OpenAPI/controller. PT-BR.
**Não inventa** endpoint, enum ou auth.

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-refine` | Planeja Task Back; DoD pode citar Postman |
| **`akp-postman`** | Collection + CURLS |
| `akp-implement` | Código; delega Postman se o contrato HTTP mudou |
| `akp-git` | Commit/PR dos artefatos (quando pedido) |

## Modelo híbrido

| Tipo | Path | DoD Task Back? |
|---|---|---|
| **Domínio** | `{api_smoke}/<dominio>/` | sim, se o refine/playbook pedir |
| **Jornada** | `{api_smoke}/journeys/<slug>/` | não (só pedido/INDEX) |
| **Delta atividade** | `{activities}/<TICKET>/CURLS.md` | ponteiro + slice |

**Proibido:** JSON por ticket na pasta da atividade para domínio que já existe
no INDEX. Collection = **uma por domínio**.

Se `paths.api_smoke` vazio e não houver playbook: **perguntar** onde viver o
smoke. Não inventar pasta.

## Artefato canônico

```
{api_smoke}/<dominio>/<dominio>.local.postman_collection.json
{api_smoke}/<dominio>/CURLS.md
```

| Regra | Detalhe |
|---|---|
| Schema | Postman Collection **v2.1** |
| Variables | Na **própria collection** — não exigir environment separado |
| Secrets | Nunca commitar token; variable vazia + instrução no CURLS |
| Pastas | Ordem numerada (`0. Sanity`, `1. …`) |
| Description | `Introduced-by: <TICKET>` nos requests novos |
| Tests | Status esperado; gravar IDs em collectionVariables no create |

## Modos

```
pedido
  ├─ Postman / collection / smoke  → Modo A (domínio)
  ├─ só CURLS / delta              → Modo B
  ├─ journey / fluxo multi-serviço → Modo C (explícito)
  └─ ambíguo → perguntar domínio + ticket
```

### Modo A

1. Confirmar domínio (`{api_smoke}/INDEX.md`) e ticket.
2. Domínio ausente → criar pasta + linha no `{api_smoke}/INDEX.md` (nome do contrato/API, não genérico).
3. Ler OpenAPI / controller do repo (`STACK.md` ou `{repos_root}/<app>/`).
4. Estender/criar a collection (Sanity, happy path, 4xx da história/demanda).
5. CURLS canônico + delta da atividade.
6. Relatar paths + como importar (1 arquivo).

### Modo B

Collection já existe? Senão → Modo A. Delta = ponteiro para a collection do
domínio + slice de `curl` da história/demanda em `{activities}/<TICKET>/CURLS.md`.

### Modo C

Só com pedido explícito. Não duplicar Sanity do domínio.

## Portões

| # | Regra |
|---|---|
| 1 | Ler `{standards}/postman.md` + INDEX se existirem |
| 2 | Sem secrets no git |
| 3 | Collection all-in-one |
| 4 | Atividade só CURLS delta |
| 5 | Auth/tenant alinhados ao contrato |
| 6 | Evidência: OpenAPI/controller |
| 7 | Commit → `akp-git` |

## Saída

```
## Modo
A (domínio <x>) | B (CURLS) | C (journey <slug>)
contexto: <name>

## Domínio / ticket
…

## Artefatos
- {api_smoke}/<dominio>/….json
- {api_smoke}/<dominio>/CURLS.md
- {activities}/<TICKET>/CURLS.md

## Como importar
Postman → Import → <path do JSON único>

## Riscos
auth/tenant · API down · PV aberto
```

## Anti-padrões

- JSON por ticket na atividade.
- Environment obrigatório separado.
- CURLS órfão sem collection.
- Token commitado.
- Inventar endpoint.
