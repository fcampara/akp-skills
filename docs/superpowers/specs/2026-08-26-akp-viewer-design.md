# AKP Viewer — extração do canvas CERC (design)

Data: 2026-08-26
Status: em revisão do spec escrito; pendente de plano de implementação
Repo: `~/projects/akp` (engine). Cutover de corpus em `~/projects/context/cerc`.
Relacionado: plataforma multi-contexto §11 / fase 4
(`~/projects/context/cerc/docs/superpowers/specs/2026-08-26-akp-plataforma-multi-contexto-design.md`).
O viewer CERC em `~/projects/context/cerc/viewer` some neste cutover.

Este spec **substitui** o §11 da plataforma no que diz respeito a “filtro de contexto em runtime” e “seletor multi-contexto”. Aquilo não entra.

## 1. Problema

O canvas React (XYFlow + Elk, inventário + Focus/SDG) mora no repo de contexto CERC (`context/cerc/viewer`). Isso viola a fronteira AKP: contexto não tem `.tsx`; engine não tem UI.

O app está acoplado à CERC: `hubs.ts` chumba `topic:depositaria.async-output.topic`; `graph.ts` chumba famílias `cerc2-*`; `sync-graph.mjs` assume `../graph`; `markdown.ts` faz `import.meta.glob('../../docs/**/*.md')`.

As skills `akp-*` já geram `graph/nodes.json` via `build_graph.py --context`. Falta um viewer genérico que leia esse grafo.

## 2. Objetivo

Um único app no engine, extraído do viewer CERC, que:

1. Abre o grafo de **um** contexto por processo (registry / `AKP_CONTEXT` / `--context`).
2. Não contém nome de empresa no código.
3. Preserva o comportamento do canvas CERC (inventário, Focus, painel, tópicos ocultos, filtro de famílias de cloud derivado dos nós).
4. Apaga `context/cerc/viewer`.

**Não-objetivos:**

- Skill `akp-viewer`.
- Repo git separado.
- Seletor de contexto na UI / troca sem restart.
- `vite build` publicado / `dist/` hospedado.
- CLI `akp viewer` (`packages/cli`).
- Lib `packages/graph-core`.
- Playwright / visual golden.
- Melhorar o Focus além do que o CERC já faz.

## 3. Decisões fechadas

| Tema | Escolha |
|---|---|
| Endereço | `akp/packages/viewer` (workspace npm). Nome do pacote: `akp-viewer` (não é skill). |
| Contexto | Um por processo. Restart para trocar. |
| Config visual | Derivada do JSON do grafo (`attrs.hub` / `role: egress`, `gcp_project_pattern`, `deploy_platform`). Sem `profile.yml` de UI. Sem allowlist no engine. |
| I/O | Middleware Vite. Sem `sync-graph`, sem `src/data/generated/`. |
| Uso | Só local: `npm run viewer` + `vite preview` com o mesmo middleware. |
| Abordagem | Extração mecânica do app CERC + adaptador nas costuras. Não reescrever. |
| Cutover | CERC viewer **remove**. Sem shim `cd viewer`. |

## 4. Arquitetura

Três endereços:

| Onde | Papel |
|---|---|
| `akp/packages/viewer` | App. Zero nome de empresa. |
| `{context_root}/graph` + `{context_root}/docs` | Dados. Markdown + `edges.yaml` = SSOT; `nodes.json` derivado. |
| `~/.akp/config.yml` | Qual contexto este processo serve. |

Resolução de `context_root`, **mesma ordem** que `skills/akp-knowledge/scripts/context_root.py`:

1. `--context <path>` (argv encaminhado ao Vite)
2. env `AKP_CONTEXT`
3. `~/.akp/config.yml`: `default_context`, ou o único item de `contexts[]`

Indefinido, path inexistente ou YAML ilegível → processo **não sobe** (stderr + exit 1), mensagem aponta para `akp-init`. Sem fallback `../graph`.

Implementação Node **não** spawna o Python. Replica a ordem num módulo do pacote (`resolveContextRoot`). Risco de deriva: teste Vitest com os mesmos casos de `test_context_root.py` (cli / env / default / único / ausente).

Node 24: `.nvmrc` no pacote. Antes de `npm`: `eval "$(fnm env)" && fnm use`. Porta **5177**.

Script na raiz do AKP:

```json
"viewer": "npm run dev -w akp-viewer"
```

`akp-knowledge` documenta o comando depois do rebuild. Não nasce skill.

## 5. Componentes

Unidades com uma responsabilidade:

| Unidade | Faz | Usa |
|---|---|---|
| `resolveContextRoot` | Path absoluto do corpus | argv, env, `~/.akp/config.yml` |
| Plugin Vite `knowledgeMiddleware` | GET `/knowledge/*` só daquele disco | `context_root` na subida |
| `graph.ts` | Fetch dos três JSON no boot; filtros; famílias de cloud derivadas | `/knowledge/graph/{nodes,edges,metadata}.json` |
| `markdown.ts` | Fetch do corpo da ficha | `/knowledge/doc?source=` + `node.source` |
| `resolveHubIds` | Set de hubs | só `attrs` dos nós |
| `deriveCloudFamilies` | Chips do select | `gcp_project_pattern` dos nós (sem lista chumbada) |
| React existente | Canvas, Focus, toolbar, painel | contratos atuais, fonte nova |
| `build_graph.py` `ATTR_PROMOTE` | Copia `hub` e `role` para `nodes[].attrs` | frontmatter |
| Ficha CERC async-output | `hub: true` | corpus, não engine |

`EDGE_TYPES`: o `vite.config` lê `skills/akp-knowledge/contracts/sdg.schema.json` (`$defs.rel.enum`) por path relativo no monorepo e injeta. Contrato do engine, não do contexto.

`NODE_TYPES`: constante TypeScript no pacote, alinhada à lista de `type` em `contracts/frontmatter.md`. Não vem do contexto. Não criar schema JSON novo só para isso.

## 6. Fluxo de dados

```
browser  GET /knowledge/graph/nodes.json      →  {context_root}/graph/nodes.json
         GET /knowledge/graph/edges.json      →  {context_root}/graph/edges.json
         GET /knowledge/graph/metadata.json   →  {context_root}/graph/metadata.json
         GET /knowledge/doc?source=<rel>      →  {context_root}/<rel>
```

`source` é o path relativo já gravado no nó (ex. `docs/architecture/services/foo.md`).

Regras do middleware:

- Path resolvido tem que permanecer **dentro** de `context_root` (depois de `realpath`). Qualquer fuga → 400.
- Leitura permitida: `graph/nodes.json`, `graph/edges.json`, `graph/metadata.json`, e arquivos `docs/**/*.md`. Resto → 404.
- JSON/md ausente → 404. A UI não inventa nó.
- `server.fs.allow` inclui `context_root`.
- O plugin registra o middleware em `configureServer` **e** `configurePreviewServer`. Sem o segundo, `vite preview` vira SPA estático sem `/knowledge` e o canvas nasce vazio.
- Não existe modo “JSON congelado no dist”. `vite build` existe para `tsc`; não é artefato de deploy.

Boot da UI: se o fetch dos três JSON falhar, tela única “grafo indisponível” + instrução para `build_graph.py --context …`. Canvas vazio. Markdown ausente: painel mostra “sem markdown local” (comportamento atual), sem crash.

## 7. Genericização

Código CERC viaja. Constantes de empresa não.

**Hub.** `DEFAULT_HUB_IDS` some. `resolveHubIds` só: `attrs.hub === true` ou `attrs.role === 'egress'`. Qualquer outro `role` é ignorado. Tag `hub` **não** é sinal (a ficha CERC já tem `tags: [hub]` e o viewer atual ignora). Sem `hub: true` no corpus, o Focus não corta fan-out. Sem fallback no engine.

Frontmatter: campo opcional `hub` (bool) e `role` (string). `ATTR_PROMOTE` inclui os dois. A ficha `docs/architecture/topics/depositaria.async-output.topic.md` no contexto CERC ganha `hub: true`. Rebuild do grafo no mesmo cutover.

**Famílias de cloud.** Select = conjunto derivado de `attrs.gcp_project_pattern` nos nós; `{env}` normaliza para `*`. Label do chip = o pattern que veio do dado. Tipo deployável sem pattern → `unscoped`. Tipo sem identidade de cloud (concept, analysis, …) não entra no select. Listas `GCP_SCOPE_ORDER` / `GCP_SCOPE_LABELS` / `PLATFORM_TO_GCP` e regex `cerc2-` saem do TypeScript. Mostrar `cerc2-tio-*` na UI da CERC é conteúdo do JSON, não código.

**Agrupamento / labels.** Sub Flows por `deploy_platform` presente nos nós. Sem o campo: canvas plano. `shortTopicLabel` não faz `replace` de `depositaria.` / `tio.`; só encurta (últimos segmentos, teto de caracteres). Hover CERC pode ficar um pouco mais longo — aceito.

**Copy.** Painel não menciona `related:` no markdown. Arestas vêm de `edges.yaml`.

**Portão:** `rg -i 'cerc|depositaria|cerc2-' packages/viewer` = zero hits em `src/`, `scripts/`, `index.html`, `vite.config.*`. Dado servido via `/knowledge` não conta.

## 8. Erros

| Situação | Comportamento |
|---|---|
| `context_root` indefinido / inexistente | Vite não sobe; exit 1 |
| Registry YAML ilegível | exit 1 |
| `graph/*.json` ausente | 404; UI “grafo indisponível” |
| Path com `..` ou fora do root | 400 |
| Pedido fora de `graph/` json canônico e `docs/**/*.md` | 404 |
| Markdown da ficha ausente | painel “sem markdown local” |
| Contexto sem nenhum `hub: true` | Focus funciona, sem corte de hub (correto) |

## 9. Testes

No **engine**, sem corpus CERC no git do AKP.

- Vitest puros que já existem (ego, focus filters, elk) viajam com fixtures mínimas.
- Caso âncora em fixture: `svc:a` publica tópico `hub: true` que tem consumidores. Prova: hub entra no ego-grafo; consumidores do hub **não**.
- `graph.gcp.test.ts` reescrito contra patterns genéricos (`p-{env}`). Zero `cerc2`.
- Middleware: `..` → 400; path fora → 404; json e md válidos → 200 e corpo.
- `resolveContextRoot`: cli / env / default / único / ausente.
- `build_graph`: frontmatter `hub: true` e `role: egress` aparecem em `nodes[].attrs`.
- `verify.sh --context …`: além dos goldens, corre `rg -i 'cerc|depositaria|cerc2-' packages/viewer` (não usa o corpus). Match → FAIL.

**Não** commitar `graph/` da CERC no AKP.

**Aceite humano (não CI):**

1. `npm run viewer` com contexto CERC. Focus em `svc:settlement-event-async` legível; async-output como HUB; sem fan-out TIO.
2. Contexto `akp-cerc` (grafo pequeno) sobe sem crash por hub ausente e sem lista GCP chumbada.

## 10. Cutover

Dois repositórios, dois commits. Não misturar engine e corpus no mesmo git.

**AKP (engine):** criar `packages/viewer` por extração; script `npm run viewer`; `ATTR_PROMOTE` + `frontmatter.md`; testes; grep no verify; README do AKP com o comando; uma linha em `akp-knowledge/SKILL.md`.

**Contexto CERC:** `hub: true` na ficha async-output; `python3 …/build_graph.py --context …`; apagar `viewer/`; README/`docs/README.md`/`graph/README.md`/playbooks deixam de dizer `cd viewer && npm run sync-graph`; §11 da plataforma aponta para este spec.

**Contexto `akp-cerc`:** nada a apagar (não tem viewer). Deve subir com o mesmo app.

Ordem: engine capaz de servir + `hub: true` no corpus + rebuild **antes** de apagar `context/cerc/viewer`. Apagar o app antigo com o novo ainda quebrado é regressão sem rollback.

## 11. Critérios de sucesso

1. `packages/viewer` existe; `context/cerc/viewer` não.
2. Zero match do `rg` de empresa em `packages/viewer`.
3. `npm run viewer` (fnm, Node 24) abre o grafo CERC na 5177.
4. Focus âncora (settlement-event-async) com o mesmo recorte de hub que hoje.
5. `akp-cerc` abre sem código específico dele.
6. Testes Vitest + promote de `hub` + grep do verify passam sem clonar o viewer antigo.

## 12. Riscos

- **Deriva Node vs Python** na resolução de contexto. Mitigação: mesmos casos de teste.
- **Esquecer `hub: true`** no corpus. Mitigação: cutover ordenado; aceite humano do Focus âncora.
- **Extração deixar string CERC** em CSS/comentário/teste. Mitigação: `rg` no verify, não olho humano.
- **`import.meta.glob` residual** apontando para `docs/` relativo. Mitigação: o glob some; fetch só via middleware.
