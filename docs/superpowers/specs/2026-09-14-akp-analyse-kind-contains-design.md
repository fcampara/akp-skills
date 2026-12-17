# AKP analyse — kind, topologia e `contains`

Data: 2026-09-14
Status: aprovado
Repo: engine `akp-skills`
Contexto de validação: CVC (`C:/context/cvc`), app `fe-shopping-monorepo`

## Problema

A skill `akp-analyse` e o contrato SDG vieram de um mundo GCP (Pub/Sub, Helm, `svc owns api`). No corpus AWS/CVC isso mente:

1. Tudo que sobe é `type: service` — Next.js, BFF e worker são a mesma coisa no grafo.
2. `fe-shopping-monorepo` não tem tag `monorepo`; `family`/`repo_module` descrevem deploy, não composição.
3. 29 submodules existem no `.gitmodules` e só aparecem em prosa na analysis.
4. Route Handlers Next (`pages/api`) viram `api:<app>` + `owns`, como se fossem API de produto.
5. O template genérico ainda fala em publisher IAM / Helm mesmo sem playbook.

`owns` hoje = serviço expõe superfície HTTP de produto. Reusar `owns` para “monorepo contém submodule” colide. Decisão: rel nova `contains`.

## Decisões fechadas

| Decisão | Valor |
|---|---|
| Identidade no grafo | `id: svc:<app>` + `type: service` (retrieve/viewer/corpus não quebram) |
| Classificação | `kind` fechado: `frontend` \| `bff` \| `api` \| `worker` \| `lib` |
| Monorepo | tag `monorepo` (+ `submodules` se `.gitmodules`) |
| Composição | `rel: contains` (hub → filho). **Não** `owns` |
| `owns` | só API de produto (BFF/OpenAPI, outro processo/repo) |
| Next `pages/api` / `app/api` / Express no mesmo processo | corpo da ficha + §5. **Proibido** `api:<app>` só por route handler |
| Filhos | jornada/UI → `svc:` + `kind: frontend`; motor/componentes → `lib:` + `kind: lib` |
| Submodule vazio | ficha curta, `confidence: inferred`, evidência = `.gitmodules`. Sem inventar rota |
| `kind` no validate | **opcional** — corpus legado sem `kind` continua válido |
| Escopo desta entrega | engine (skill + contrato + retrieve + viewer). **Não** reanalisar CVC |

## Detecção (agente, sem script novo)

`kind: frontend` se o manifest/código for Next/CRA/Angular/Vite **e** servir UI.
`kind: lib` se workspace/package sem processo deployável próprio.
`kind: bff` se o processo só agrega HTTP para um front.
`kind: worker` se a entrada for fila/tópico/cron sem UI.
`kind: api` se o deployável for backend HTTP de produto.

`tags: [monorepo]` se workspaces/turbo/lerna/nx/pnpm-workspace **ou** `.gitmodules` com 2+ paths de app.

## Grafo / retrieve / viewer

- `contains` entra em `$defs.rel.enum`.
- Retrieve: `contains` → banda `runtime` (não fluxo de mensagem).
- Viewer Focus: filho `contains` na banda runtime; **não** no focus (focus de `owns` continua só `api:`).
- `contains` **não** entra em `FLOW_EDGE_TYPES`.

## Fora de escopo

- `type: frontend` / `id: fe:`
- Reanálise de `fe-shopping-monorepo` no corpus CVC
- Playbooks/packs CVC
- Remover `gcp_project_pattern` (continua opcional; outro contexto pode usar)
- Exigir `kind` no `validate_knowledge.py`
