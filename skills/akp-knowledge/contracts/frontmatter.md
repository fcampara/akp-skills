# Schema — frontmatter (SSOT estrutural)

Contrato da Abordagem A ([design](../decisions/2026-07-28-architecture-knowledge-platform-design.md)).  
O **corpo Markdown** é a definição humana; o **frontmatter** alimenta índices/grafo (P1+).

## Campos obrigatórios

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | string | Estável: `{type}:{slug}` — ex. `concept:PU` |
| `type` | enum | Ver tipos abaixo |
| `domain` | string | Slug do domínio (`pu`, `tio`, `settlement`, …) ou `platform` |
| `label` | string | Nome de exibição |
| `status` | enum | `active` \| `deprecated` \| `draft` |
| `confidence` | enum | `validated` \| `inferred` |

## Campos opcionais

| Campo | Tipo | Descrição |
|---|---|---|
| `aliases` | string[] | Sinônimos de busca |
| `sources` | string[] | Tickets, prompts, Confluence |
| `tags` | string[] | Tags livres |
| `supersedes` | string | ID antigo se renomeado |
| `capability` | string | ID CAP Confluence — ex. `CAP-D2-005` ([capability-map](../capability-map.md), [ADR-005](../decisions/ADR-005-domain-concepts-capability-map.md)) |

## Relacionamentos

**Não** declare `related:` no frontmatter.
SSOT de arestas: [`../graph/edges.yaml`](../graph/edges.yaml).
Ver schema [`sdg.schema.json`](sdg.schema.json) e regras de `rel` abaixo (inalteradas semanticamente).

## Tipos (`type`)

`concept` · `service` · `library` · `api` · `event` · `topic` · `subscription` · `database` · `domain` · `participant` · `external_system` · `adr` · `document` · `activity` · `layout`

### APIs HTTP (`type: api`)

Pasta: [`../apis/`](../apis/_index.md). `id: api:<slug>` — contrato (METHOD/path/auth/payload) da superfície HTTP. Serviço runtime em `services/`; relação típica `svc owns api` em `edges.yaml`.

**Facade / BFF (portal):** quando o front consome a API do mesmo deploy e o **handler HTTP** publica Pub/Sub ou chama outro svc, as arestas `publishes` / `integrates_with` saem do **`api:`** (fluxo pela superfície), não do `svc` — o `svc` só `owns` a API. IAM/SA continua do serviço owner (evidência na aresta).

## Atributos operacionais (services / topics / libs)

Além dos campos obrigatórios, preferir:

| Campo | Uso |
|---|---|
| `repo` / `repo_url` | Git Azure DevOps (HTTPS) |
| `infra_repo` / `infra_path` / `infra_git` | Onde o recurso é cadastrado (ex. `environments/{env}/tio/pubsub.yaml`) |
| `gcp_project_pattern` | ex. `cerc2-tio-{env}-01` ou `cerc2-book-{env}-01` |
| `publishers` / `subscriptions` | IAM / subs do Pub/Sub |
| `runtime` | gke / cloud-run / … |
| `stack` | Lista exibível no grafo — ex. `[Node 24, TypeScript 4.9, Fastify 3]` |
| `stack_language` | `typescript` \| `java` \| `javascript` \| … |
| `stack_runtime` | `node` \| `jvm` \| `browser` \| … |
| `stack_runtime_version` | Versão canônica do runtime (`.nvmrc`, `java.version`, Dockerfile) |
| `deploy_platform` | Label Helm `namespaceLabels.platform` — `tio` \| `bk` (Book) |
| `deploy_product` | `namespaceLabels.product` — ex. `depositaria` |
| `deploy_project` | GCP project STG de referência — ex. `cerc2-tio-stg-01` |
| `deploy_namespace` | K8s namespace — ex. `depositaria` |
| `deploy_env` | Ambiente de referência do chart — `stg` (padrão de documentação) |
| `charts_path` | Path canônico — `charts/environments/stg/values.yaml` |
| `family` | Slug da família de código (ex. `tio-response-receiver`) — ver [ADR-003](../decisions/ADR-003-service-family-deploy-variant.md) |
| `deploy_variant` | Identificador do deploy Helm (ex. `tb001`, `ap001`). Hub canônico **omite** este campo |
| `repo_module` | Pasta/módulo no monorepo (ex. `tio-response-receiver`) |
| `sdg_include` | `false` = ficha existe no knowledge mas **não** entra no grafo default. Variantes: `false`. Override raro: `true` mesmo com `deploy_variant` |

### Família / variante (monorepo multi-deploy)

Quando **mesmo JAR/código** sobe N charts (TIO response-receiver, batch-processor api/file, …):

| Papel | `id` | Campos | SDG |
|---|---|---|---|
| Hub (família) | `svc:<módulo>` | `family: <módulo>` (opcional, espelha o slug) | **sim** — arestas `consumes`/`publishes` |
| Variante | `svc:<chart-name>` | `family` + `deploy_variant` + `sdg_include: false` | **não** (matriz no hub + ficha curta) |

**Proibido** criar um `svc` por TB/AP só porque o Helm existe — polui o Focus. Analysis canônica: `analyses/<módulo>.md` com matriz layout × sub × filter.

### Databases (`type: database`)

Pasta: [`architecture/databases/`](../databases/_index.md). Campos úteis além dos obrigatórios:

| Campo | Uso |
|---|---|
| `engine` | `Spanner` \| `PostgreSQL` \| `BigQuery` \| … |
| `db_instance` | Spanner instance — ex. `depositaria` (BQ: região, ex. `southamerica-east1`) |
| `db_name` | Nome do database — ex. `bk-depositaria-database` |
| `gcp_project_pattern` | `cerc2-book-{env}-01` / `cerc2-tio-{env}-01` |
| `deploy_platform` | `tio` \| `bk` |

Serviços linkam com bancos por aresta `uses` em [`../graph/edges.yaml`](../graph/edges.yaml). Matriz INT/STG/PRD no corpo (Helm `SPANNER_*`).

### Deploy (Helm charts)

Fonte: `{repo}/charts/environments/{env}/values.yaml` → `namespaceLabels` + `globalValues.namespace`.

Exemplo (`backing-portfolio`, `update-unit-price`):

```yaml
namespaceLabels:
  platform: tio          # ou bk
  product: depositaria
  project: cerc2-tio-stg-01
  env: stg
```

No viewer isso vira **Sub Flow** ([React Flow Sub Flows](https://reactflow.dev/examples/grouping/sub-flows)): grupo `platform:tio` vs `platform:bk`.

### Como preencher `stack` (ordem sugerida)

1. Runtime + versão (`Node 24`, `Java 21`, `Angular` no browser…)
2. Linguagem/compilador se relevante (`TypeScript 4.9`, `Java 17`)
3. Framework principal (`NestJS`, `Spring Boot`, `Angular 14`, `Fastify`)
4. Persistência crítica opcional (`Spanner`, `PostgreSQL`)
5. Libs CERC de runtime compartilhadas que **não** entram no SDG como aresta — em especial `"@depositaria/lib-app-setup"` (**aspas obrigatórias**; `@` quebra YAML sem aspas)

**Fonte da verdade da versão:** `.nvmrc` / `engines` / `pom.xml` (`java.version`) / `Dockerfile` / `package.json` (`@angular/core`). Não inventar — se divergir nvmrc vs Dockerfile, registrar a de **produção (Dockerfile)** e anotar no corpo.

**`lib-app-setup`:** dep no `stack`, **não** em `edges.yaml` (`uses`/`publishes`/`integrates_with`). Saídas Pub/Sub (async-output, registries-book, …) são arestas do **serviço**. Ver [`../libs/lib-app-setup.md`](../libs/lib-app-setup.md).

## Relacionamentos (`rel`)

Vocabulário fechado (`sdg.schema.json`). SSOT desta tabela — não inventar sinônimos (`calls`, `invokes`, …).

| `rel` | Significado | Tipicamente | Faixa no Focus |
|---|---|---|---|
| `publishes` | Publica mensagem/evento no destino | `svc`/`api` → `topic` (facade BFF: publish no **`api:`**). **Nunca** `layout → topic` | fluxo (downstream) |
| `consumes` | Consome mensagem do tópico (sujeito = consumidor) | `svc` → `topic` | fluxo (upstream / expansão) |
| `depends_on` | Acoplamento forte par **async ↔ sync** do mesmo módulo | `svc:*-async` → `svc:<módulo>` | runtime |
| `integrates_with` | Colaboração **runtime** com outro serviço **fora de Pub/Sub** (HTTP/RPC/feeder). **Não** significa “opcional” — pode ser obrigatório no happy path | `svc`/`api` → `svc` | runtime |
| `uses` | Depende de recurso de infra / dado | `svc` → `db:*` (não usar para `lib-app-setup`) | runtime |
| `owns` | Serviço **expõe** a superfície HTTP; o front/cliente consome essa API | `svc` → `api:*` | focus (com o svc) |
| `belongs_to` | Nó pertence a um domínio | `*` → `domain:*` | (filtrado no canvas) |
| `documents` | Análise/doc referencia o nó | `analysis:*` → `svc`/`api`/… | references |
| `references` | Citação fraca / doc | genérico | references |
| `updates` / `reads` / `produces` / `processes` | Semântica de conceito↔sistema (glossário) | `concept` ↔ `svc`/`topic` | conforme uso |
| `supersedes` | Substitui nó legado | nó → nó | — |

**Anti-padrões**

- `integrates_with` ≠ fluxo de mensagem (use `publishes`/`consumes`).
- `depends_on` ≠ qualquer HTTP (reserve ao par async/sync; HTTP cross-serviço = `integrates_with`).
- `uses` ≠ outro `svc` (prefira `integrates_with` / `depends_on`).
- Não materializar `lib:lib-app-setup` / `lib-errors` com arestas SDG — vão no `stack`.
- **`layout` não publica:** spec do arquivo/documento. Vínculo canônico = `topic → layout` (`references`) e/ou `concept → layout` + `concept → topic|svc` (`processes`). `queues.md` (código→tópico) **não** gera `layout publishes topic`.

Lista canônica: `publishes` · `consumes` · `depends_on` · `belongs_to` · `integrates_with` · `uses` · `references` · `updates` · `reads` · `produces` · `processes` · `owns` · `supersedes` · `documents`

## Exemplo (conceito)

```yaml
---
id: concept:PU
type: concept
domain: pu
label: PU (Preço Unitário)
aliases: [Preço Unitário, unit price]
status: active
confidence: validated
sources: [DEP-2954]
---
```

### Enums / status (`glossary/enums/`)

Valores de um mesmo campo (ex. `AssetSettlementEvent.status`) **não** ficam soltos na raiz do glossário.

```
glossary/enums/<EnumName>/
  <hub>.md       # id: concept:<EnumSlug> — máquina + quem mexe + índice
  <Valor>.md     # id: concept:<…>-<Valor> — definição + writers/readers
```

IDs `concept:` são estáveis ao mover arquivos. Tools fazem `rglob` em `glossary/` **e** em `domains/**/concepts/` ([ADR-005](../decisions/ADR-005-domain-concepts-capability-map.md)).

### Conceitos de negócio (`domains/<slug>/concepts/`)

Definições de produto (PU, eventsPlan, tipos de ativo, …) vivem no **domínio técnico** dono do fluxo — não na raiz do glossário.

```
domains/pu/concepts/PU.md         # id: concept:PU  capability: CAP-D2-005
domains/platform/concepts/Siglas.md  # cross-cutting (sem dono único)
```

Cross-cutting (`Siglas`, `CSD` institucional, …) → `domains/platform/concepts/`.  
Mapa D1–D9 ↔ AKP: [`../capability-map.md`](../capability-map.md).

### Erros (`glossary/errors/`)


Códigos de domínio (`DEP-ERR-*`, aliases `CSD010_*` / APU*):

```
glossary/errors/
  DEP-ERR-APU02.md   # id: concept:DEP-ERR-APU02 — quando / quem emite / canal
```

Protocolo: skill `cerc-analyse` / `errors-mapping.md`. Não deixar `DEP-ERR-*.md` na raiz do glossário.
Apps Node: certificar mensagens em `@depositaria/lib-errors` sem aresta SDG para a lib. Colisão semântica → alertar.

## Regras

1. **Não** editar `graph/*.json` à mão — regenerar a partir dos nós em frontmatter e das arestas em `architecture/graph/edges.yaml`.
2. Atividade cita `id`; não redefine o conceito.
3. Renomear = novo `id` + `supersedes` no antigo (`status: deprecated`).
4. Em P0 o glossário já usa este schema; validate automatizado chega em P1.
5. **Layouts (`type: layout`):** dual source — `runtime_source` (conf TIO/sistema) ≠ `spec_source` (manual externo em `architecture/layouts/` + `assets/`). Conflito → documentar no `.md`, não sobrescrever uma fonte com a outra. **Não** usar `publishes` no layout. Ver [../layouts/_index.md](../layouts/_index.md).
