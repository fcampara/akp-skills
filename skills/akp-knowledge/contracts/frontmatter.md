# Schema — frontmatter (SSOT estrutural)

Contrato da Abordagem A. O **corpo Markdown** é a definição humana; o
**frontmatter** alimenta índices/grafo.

## Campos obrigatórios

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | string | Estável: `{type}:{slug}` — ex. `concept:OrderStatus` |
| `type` | enum | Ver tipos abaixo |
| `domain` | string | Slug do domínio (ex. `orders`, `payments`) ou `platform` |
| `label` | string | Nome de exibição |
| `status` | enum | `active` \| `deprecated` \| `draft` |
| `confidence` | enum | `validated` \| `inferred` |

## Campos opcionais

| Campo | Tipo | Descrição |
|---|---|---|
| `aliases` | string[] | Sinônimos de busca |
| `sources` | string[] | Tickets, prompts, wiki |
| `tags` | string[] | Tags livres |
| `supersedes` | string | ID antigo se renomeado |
| `capability` | string | ID de capability no mapa do contexto, se existir |
| `analyzed_commit` | string | Só `type: analysis`: sha completo do ref analisado. Base da reanálise incremental e do `lint_knowledge.py` |
| `analyzed_ref` | string | Só `type: analysis`: ref do carimbo (ex. `main`, `origin/DEPLOY_PROD`) |

## Relacionamentos

**Não** declare `related:` no frontmatter.
SSOT de arestas: `architecture/graph/edges.yaml`.
Ver schema [`sdg.schema.json`](sdg.schema.json) e regras de `rel` abaixo.

## Limites do YAML

- **Teto de 100 níveis de coleção** (mapa ou lista, bloco ou fluxo; o mapa raiz
  conta como nível 1) em **todo** frontmatter lido pelo engine. Acima disso o
  arquivo é recusado antes de construir os valores, com a mensagem
  `aninhamento de YAML acima do teto (100 níveis), linha N` (linha do 101º
  início): um erro por arquivo, os demais seguem. Frontmatter real usa 3 níveis.
- Valor que o PyYAML não constrói (data impossível, tipo inválido) não derruba
  a ferramenta: o arquivo é recusado com arquivo:linha e os demais seguem.

## Tipos (`type`)

`concept` · `service` · `library` · `api` · `event` · `topic` · `subscription` · `database` · `domain` · `participant` · `external_system` · `adr` · `document` · `activity` · `layout` · `product`

### Produto (`type: product`)

Pasta: `docs/produto/<slug>.md` (irmã de `architecture/`), **um por serviço**
(lib, banco e tópico não têm). `<slug>` = slug da ficha `services/<slug>.md`.
Texto para quem não programa: o que o serviço entrega, quem usa, regras de
negócio observadas no código e dúvidas para produto. Gerado pelo `akp-analyse`
a partir da análise (tudo `Inferido`); só pessoa de produto confirma.
**Não vira nó** do grafo (`build_graph.py` ignora `type: product`, mesmo com
`sdg_include: true`); relação nenhuma no frontmatter — a ficha é achada por `service:`.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id` | string | `product:<slug>` (mesmo slug do arquivo e da ficha) |
| `type` | string | `product` |
| `service` | string | `svc:<slug>` da ficha (ponteiro de leitura, não aresta) |
| `domain` | string | Domínio do serviço (agrupa a visão por domínio) |
| `label` | string | `"<slug>: produto"` |
| `status` | string | `active` · `deprecated` · `draft` |
| `confidence` | string | `inferred` · `validated` (`validated` só com Estado `validado` e `validado_por`) |
| `generated_by` | string | `akp-analyse` |
| `fonte_analise` | string | `analysis:<app>` — análise de origem |
| `analyzed_commit` | string | Commit da análise de origem (lint `produto-defasado` compara) |
| `analyzed_ref` | string | Branch da análise de origem |
| `updated` | date | AAAA-MM-DD |
| `validado_por` | string | Time ou papel de produto da última rodada; `""` até alguém de produto validar |
| `validado_em` | date \| string | AAAA-MM-DD da última rodada; `""` até validar |
| `sdg_include` | boolean | `false` |

Corpo: títulos H2 fixos, nesta ordem (achados pelo título, não pela posição):
`## O que é`, `## Quem usa`, `## O que atende`, `## Regras de negócio`,
`## O que não faz`, `## Dúvidas para produto`, `## Validação`. Opcional
`## Divergências da reanálise` entre Dúvidas e Validação (tabela com última
coluna `pendente` ou `resolvida`).

- Regras: `| ID | Regra | Evidência | Confiança | Validação |`; ID `R<slug-curto>-NN`
  (ex.: `RSHOP-01`, estável, não renumera); Evidência `arquivo:linha`,
  `arquivo:função` ou `analysis:<app>#<seção>`; Confiança 🟢/🟡/🔴; Validação
  `Inferido` · `Confirmado` · `Corrigido` · `Obsoleta`.
- Dúvidas: `| ID | Pergunta | Por que importa | Origem |`; ID `D<slug-curto>-NN`.
- Bloco Validação: linhas `Estado: inferido|parcial|validado`, `Validado por:`,
  `Validado em:`, `Comentários:` (opcional). Estado derivado das linhas:
  `inferido` (0 Confirmado/Corrigido), `parcial` (≥1 e < total), `validado`
  (todas Confirmado/Corrigido/Obsoleta e `validado_por` preenchido).
- Checagem: `validate_knowledge.py` (erros `produto-*`) e `lint_knowledge.py`
  (avisos `produto-*`, info `produto-sem-arquivo`, métricas `produto_*`).
  - Erros: `produto-bloco-faltando` (frontmatter, bloco ausente, fora de ordem
    ou repetido, tabela fora do molde; também arquivo acima de 300 000
    caracteres, tabela acima de 500 linhas, mais de 2000 arquivos e arquivo que
    não é UTF-8), `produto-sem-ficha`, `produto-regra-sem-evidencia`,
    `produto-id-duplicado`, `produto-validacao-invalida`,
    `produto-frontmatter-invalido` (YAML recusado, inclusive data impossível como
    `2024-13-45`: um erro com arquivo:linha, os outros produtos seguem; tag
    YAML explícita `!`/`!!` em qualquer nó, inclusive com âncora ou em fluxo,
    é proibida no produto: "tag YAML explícita não permitida (linha N)", linha
    da primeira tag; `!` dentro de texto, aspas ou comentário não é tag;
    aninhamento acima de 100 níveis, ver Limites do YAML),
    `produto-validado-sem-quem`, `produto-confianca-incoerente` (Confirmado com
    🔴; `confidence: validated` sem estado validado ou sem `validado_por`;
    `Estado: validado` digitado com linhas que não fecham), `produto-segredo`
    (só arquivo:linha; nenhuma mensagem `produto-*` imprime o valor).
  - Avisos: `produto-jargao`, `produto-defasado`, `produto-divergencia-pendente`,
    `produto-regra-repetida`, `produto-confianca-sobe`.
  Template `skills/akp-analyse/produto-template.md`; regras de escrita no
  playbook `.akp/playbooks/produto.md`.

### APIs HTTP (`type: api`)

Pasta: `architecture/apis/`. `id: api:<slug>` — contrato (METHOD/path/auth/payload)
da superfície HTTP. Serviço runtime em `services/`; relação típica `svc owns api`
em `edges.yaml`.

**Facade / BFF:** quando o front consome a API do mesmo deploy e o **handler HTTP**
publica mensagem ou chama outro svc, as arestas `publishes` / `integrates_with`
saem do **`api:`** (fluxo pela superfície), não do `svc` — o `svc` só `owns` a
API. IAM/SA continua do serviço owner (evidência na aresta).

### Segurança / SAST (`type: document`)

Pasta: `architecture/security/`. Um arquivo por CWE, `id: document:cwe-<n>-<slug>`,
`domain: platform`, `aliases` com o nome da categoria como sai no relatório do
scanner. Corpo: o que é (curto), como o engine rastreia, o que fecha, o que
**não** fecha, mitigação. Histórico por repo fica no playbook do contexto, não
aqui. `README.md` da pasta é índice humano (não indexado).

## Atributos operacionais (services / topics / libs)

Além dos campos obrigatórios, preferir:

| Campo | Uso |
|---|---|
| `repo` / `repo_url` | Git HTTPS |
| `infra_repo` / `infra_path` / `infra_git` | Onde o recurso é cadastrado (ex. `environments/{env}/pubsub.yaml`) |
| `gcp_project_pattern` | Padrão do projeto de cloud, se aplicável — ex. `{product}-{platform}-{env}-01` |
| `publishers` / `subscriptions` | IAM / subs de mensageria |
| `runtime` | gke / k8s / eks / cloud-run / … |
| `stack` | Lista exibível no grafo — ex. `[Node 24, TypeScript 4.9, Fastify 3]` |
| `stack_language` | `typescript` \| `java` \| `javascript` \| … |
| `stack_runtime` | `node` \| `jvm` \| `browser` \| … |
| `stack_runtime_version` | Versão canônica do runtime (`.nvmrc`, `java.version`, Dockerfile) |
| `deploy_platform` | Label Helm `namespaceLabels.platform` |
| `deploy_product` | `namespaceLabels.product` |
| `deploy_project` | Projeto de cloud do ambiente de referência |
| `deploy_namespace` | **Namespace Kubernetes do env de referência.** Obrigatório no analyse novo se houver evidência de K8s (`kubernetes/`, Helm, Ingress). Manifest `metadata.namespace` > Helm `globalValues.namespace` > Jenkins. README só se não conflitar. `kind: lib` omite. |
| `deploy_env` | Ambiente de referência do chart (ex. `stg`, `qa`) |
| `charts_path` | Path canônico — `charts/environments/stg/values.yaml` |
| `family` | Slug da família de código (monorepo multi-deploy) |
| `deploy_variant` | Identificador do deploy Helm. Hub canônico **omite** este campo |
| `repo_module` | Pasta/módulo no monorepo |
| `sdg_include` | `false` = ficha existe no knowledge mas **não** entra no grafo default |
| `hub` | `true` = tópico/nó é sink no Focus (BFS não expande consumidores) |
| `role` | `egress` = mesmo efeito que `hub: true` no viewer |

### Visão por camadas (`graph/view.json`)

Campos opcionais lidos pelo `build_graph.py` (promovidos para `attrs`) e usados
pelo módulo `build_view.py` para montar a visão geral do viewer.

| Campo | Onde | Valores | Uso |
|---|---|---|---|
| `kind` | `services/` | `frontend` \| `bff` \| `api` \| `backend` \| `worker` \| `proxy` \| `tool` \| `lib` | Papel do deploy. Deriva a camada: `frontend`→frontend, `proxy`→borda, `bff`→bff, `api`/`backend`/`worker`→backend, `tool`→ferramenta. `lib` não vira nó da visão (conta como library) |
| `camada` | `services/` | `frontend` \| `borda` \| `bff` \| `backend` \| `ferramenta` | Correção manual; vence `kind` e a regra |
| `classe` | `external_system` | `terceiro` \| `interno` \| `plataforma` | Correção manual da classe do externo; vence a mescla por nome e as listas |
| `dono` | `services/` | papel (ex. `dev-backend`, `dev-frontend`) | Correção manual; senão vem de `team.repo_ownership` do `profile.yml` aplicado ao `repo` |
| `deploy_repo` | `services/` | nome do repo | Repo que guarda chart/pipeline de deploy, quando diferente de `repo`; mostrado na ficha como "Repo de deploy" |
| `sem_backend` | `services/`, só `kind: frontend` | boolean literal `true` (omitir quando falso, nunca `false`) | App que não chama BFF/backend/API (site estático, só CMS no build). O corpo traz uma linha `Sem backend: <motivo com evidência>`; o motivo (1ª linha que começa assim, até 300 caracteres) sai na ficha como "Sem backend". Conta como coberto em A11 |

Derivados pelo build (não escrever à mão): `camada_fonte` (`explicito` \| `kind`
\| `regra`), `classe_fonte` (`explicito` \| `regra`) e `dono` quando vem do
`repo_ownership`. Sem `kind` nem `camada`, a camada sai por regra de nome/stack
e o `lint_knowledge.py` avisa (`camada-por-regra`). Outros avisos do lint:
`dono-ausente`, `classe-por-regra`, `externo-duplicado-de-servico`. Listas do
contexto: `profile.yml` → `graph.classificacao.{plataforma,terceiro}` (somam à
lista de ferramentas universais do motor). O match é por substring, sem caixa,
no nome (label antes de " (" ou " — "), nos `aliases` e no slug do id; nunca na
descrição do label.

Sem duplicata: uma API que fica nó e tem dono (`owns`) perde a aresta API→Y
quando o dono já tem dono→Y com o mesmo `rel` (a cópia vem do lift da fachada).
Medida A11 em `view.json` → `stats.a11`: `{denominador, cobertos, ligados,
sem_backend, fora, fora_total}`. Denominador = fichas `kind: frontend` menos os
filhos de `contains` (o pacote do monorepo conta pelo hub). Ligado = aresta de
fluxo do frontend, de um filho dele ou de uma API dele (`owns`) para `svc`/`api`
ou externo `interno`, inclusive "sem análise"; plataforma, terceiro, lib, banco,
tópico e outro `kind: frontend` não ligam. Coberto = ligado ou `sem_backend: true`
na raiz do frontmatter. `fora` lista até 100
ids (o total vai em `fora_total`). O `validate_knowledge.py` dá erro para
`sem_backend` fora de `kind: frontend`, para `sem_backend` com recuo (dentro de
mapa ou bloco `|`: só vale na raiz, e a A11 não conta), para `sem_backend`
repetido (a A11 também não conta), para valor que não é o literal
`true`/`false` (aspas, `1`, `yes`, `True`, comentário na linha) e para
`contains` que não seja `svc` → `svc`/`lib`; avisa `sem_backend: false`
("omitir") e `true` sem a linha `Sem backend:` no corpo.

Nó central confirmado por evidência entra em `profile.yml` →
`graph.excecoes_grau: [{id, motivo}]` e sai em `view.json` →
`stats.excecoes_a6` com o grau medido.

Produto no `view.json` (lido de `docs/produto/`, sem mudar `schema_version`):
- `nodes[].produto` (só nós `svc:<slug>`): `{source, validacao, regras,
  confirmadas, duvidas, divergencias}` ou `null` sem arquivo. Arquivo acima do
  teto ou não UTF-8 fica `null` (o validate dá o erro).
- `dominios`: `[{id, readme, conceitos, servicos}]`, ao lado de `domains` (que
  segue a lista simples). `readme` só com `docs/domains/<id>/README.md` de nó
  não stub; `servicos` = `{slug, produto, validacao, regras, confirmadas,
  duvidas}`. Vale o `domain` da ficha (o do arquivo de produto não muda o grupo).
- `stats.produto`: `{servicos, com_produto, validados, regras, confirmadas,
  duvidas}`.
- Índice de busca: produto entra como `type: product`, menos arquivo acima do
  teto, não UTF-8 ou com `produto-segredo`.

### Família / variante (monorepo multi-deploy)

Quando **o mesmo artefato de código** sobe N charts:

| Papel | `id` | Campos | SDG |
|---|---|---|---|
| Hub (família) | `svc:<módulo>` | `family: <módulo>` (opcional, espelha o slug) | **sim** — arestas `consumes`/`publishes` |
| Variante | `svc:<chart-name>` | `family` + `deploy_variant` + `sdg_include: false` | **não** (matriz no hub + ficha curta) |

**Proibido** criar um `svc` por variante de chart só porque o Helm existe —
polui o grafo. Analysis canônica: `analyses/<módulo>.md` com matriz layout ×
subscription × filter.

### Databases (`type: database`)

Pasta: `architecture/databases/`. Campos úteis além dos obrigatórios:

| Campo | Uso |
|---|---|
| `engine` | `Spanner` \| `PostgreSQL` \| `BigQuery` \| … |
| `db_instance` | Instance / cluster (BQ: região) |
| `db_name` | Nome do database |
| `gcp_project_pattern` | Padrão do projeto de cloud, se aplicável |
| `deploy_platform` | Label de plataforma do chart |

Serviços linkam com bancos por aresta `uses` em `architecture/graph/edges.yaml`.
Matriz de ambientes no corpo (Helm / secrets de conexão).

### Deploy (Helm charts / manifests K8s)

Fonte **nesta ordem** (não inventar; conflito → YAML ganha, README vai para riscos):

1. `{repo}/kubernetes/*.yaml` → `metadata.namespace` / `namespace:`
2. `{repo}/charts/environments/{env}/values.yaml` → `globalValues.namespace`
   + `namespaceLabels`
3. Jenkinsfile / kubeconfig de deploy
4. README — só se 1–3 não existirem

```yaml
namespaceLabels:
  platform: <platform>
  product: <product>
  project: <cloud-project>
  env: stg
```

No viewer isso vira agrupamento por `platform` / `product`. `deploy_namespace`
entra em `graph/nodes.json` (`attrs`) e no retrieve `flow` (`deploy.deploy_namespace`).

### Como preencher `stack` (ordem sugerida)

1. Runtime + versão (`Node 24`, `Java 21`, `Angular` no browser…)
2. Linguagem/compilador se relevante (`TypeScript 4.9`, `Java 17`)
3. Framework principal (`NestJS`, `Spring Boot`, `Angular 14`, `Fastify`)
4. Persistência crítica opcional (`Spanner`, `PostgreSQL`)
5. Libs de plumbing compartilhadas que **não** entram no SDG como aresta —
   pacotes scoped com aspas obrigatórias (`"@org/lib-bootstrap"`; `@` quebra
   YAML sem aspas). Quais libs: playbook do contexto.

**Fonte da verdade da versão:** `.nvmrc` / `engines` / `pom.xml` (`java.version`)
/ `Dockerfile` / `package.json`. Não inventar — se divergir nvmrc vs Dockerfile,
registrar a de **produção (Dockerfile)** e anotar no corpo.

Libs de plumbing: dep no `stack`, **não** em `edges.yaml`. Saídas de mensageria
são arestas do **serviço**.

## Relacionamentos (`rel`)

Vocabulário fechado (`sdg.schema.json`). SSOT desta tabela — não inventar
sinônimos (`calls`, `invokes`, …).

| `rel` | Significado | Tipicamente | Faixa no Focus |
|---|---|---|---|
| `publishes` | Publica mensagem/evento no destino | `svc`/`api` → `topic` (facade BFF: publish no **`api:`**). **Nunca** `layout → topic` | fluxo (downstream) |
| `consumes` | Consome mensagem do tópico (sujeito = consumidor) | `svc` → `topic` | fluxo (upstream / expansão) |
| `depends_on` | Acoplamento forte par **async ↔ sync** do mesmo módulo | `svc:*-async` → `svc:<módulo>` | runtime |
| `integrates_with` | Colaboração **runtime** com outro serviço **fora de mensageria** (HTTP/RPC/feeder). **Não** significa “opcional” — pode ser obrigatório no happy path | `svc`/`api` → `svc` | runtime |
| `uses` | Depende de recurso de infra / dado | `svc` → `db:*` (não usar para lib de plumbing) | runtime |
| `owns` | Serviço **expõe** a superfície HTTP; o front/cliente consome essa API | `svc` → `api:*` | focus (com o svc) |
| `contains` | Composição de repo/artefato (hub → workspace/submodule). **Não** é deploy separado | `svc` hub → `svc`/`lib` filho | composition |
| `belongs_to` | Nó pertence a um domínio | `*` → `domain:*` | (filtrado no canvas) |
| `documents` | Análise/doc referencia o nó | `analysis:*` → `svc`/`api`/… | references |
| `references` | Citação fraca / doc | genérico | references |
| `updates` / `reads` / `produces` / `processes` | Semântica de conceito↔sistema (glossário) | `concept` ↔ `svc`/`topic` | conforme uso |
| `supersedes` | Substitui nó legado | nó → nó | — |

**Anti-padrões**

- `integrates_with` ≠ fluxo de mensagem (use `publishes`/`consumes`).
- `depends_on` ≠ qualquer HTTP (reserve ao par async/sync; HTTP cross-serviço = `integrates_with`).
- `uses` ≠ outro `svc` (prefira `integrates_with` / `depends_on`).
- Não materializar libs de plumbing (`lib:…`) com arestas SDG — vão no `stack`.
  Quais libs: playbook do contexto.
- **`layout` não publica:** spec do arquivo/documento. Vínculo canônico =
  `topic → layout` (`references`) e/ou `concept → layout` +
  `concept → topic|svc` (`processes`). `queues.md` (código→tópico) **não** gera
  `layout publishes topic`.

Lista canônica: `publishes` · `consumes` · `depends_on` · `belongs_to` · `integrates_with` · `uses` · `references` · `updates` · `reads` · `produces` · `processes` · `owns` · `contains` · `supersedes` · `documents`

## Exemplo (conceito)

```yaml
---
id: concept:OrderStatus
type: concept
domain: orders
label: Order status
aliases: [status do pedido]
status: active
confidence: validated
sources: [TICKET-123]
---
```

### Enums / status (`glossary/enums/`)

Valores de um mesmo campo **não** ficam soltos na raiz do glossário.

```
glossary/enums/<EnumName>/
  <hub>.md       # id: concept:<EnumSlug> — máquina + quem mexe + índice
  <Valor>.md     # id: concept:<…>-<Valor> — definição + writers/readers
```

IDs `concept:` são estáveis ao mover arquivos. Tools fazem `rglob` em
`glossary/` **e** em `domains/**/concepts/`.

### Conceitos de negócio (`domains/<slug>/concepts/`)

Definições de produto vivem no **domínio técnico** dono do fluxo — não na raiz
do glossário.

```
domains/orders/concepts/OrderStatus.md   # id: concept:OrderStatus
domains/platform/concepts/Acronyms.md    # cross-cutting (sem dono único)
```

Cross-cutting → `domains/platform/concepts/`.

### Erros (`glossary/errors/`)

Códigos de domínio:

```
glossary/errors/
  ERR-ORD-01.md   # id: concept:ERR-ORD-01 — quando / quem emite / canal
```

Protocolo: skill `akp-analyse` + playbook `errors-mapping.md` do contexto.
Não deixar códigos de erro na raiz do glossário. Libs de mensagem de erro vão
no `stack`, sem aresta SDG.

## Regras

1. **Não** editar `graph/*.json` à mão — regenerar a partir dos nós em
   frontmatter e das arestas em `architecture/graph/edges.yaml`.
2. Atividade cita `id`; não redefine o conceito.
3. Renomear = novo `id` + `supersedes` no antigo (`status: deprecated`).
4. **Layouts (`type: layout`):** dual source — `runtime_source` (conf do
   sistema) ≠ `spec_source` (manual externo em `architecture/layouts/` +
   `assets/`). Conflito → documentar no `.md`, não sobrescrever uma fonte com a
   outra. **Não** usar `publishes` no layout.
