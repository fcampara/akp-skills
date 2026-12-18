# AKP: grafo por camadas ("quem fala com quem")

**Status: aprovada** pelo Felipe em 2026-12-18, na conversa com o Chefinho, com as 5 recomendações da seção 7 ("Aprovar como recomendado"). Mudança de desenho depois disso volta para aprovação.
**Data:** 2026-12-18
**Escopo:** só especificação. Sem código, sem tarefa de implementação, sem edição de skill neste documento.
**Origem:** modelo visual aprovado pelo Felipe ("Está aprovado como está"):
`C:/Users/corpp132460/OpenBot/Agents/agent-c1810d9c-ae36-48e4-b62e-d321c0bd98d0/prototipos/viewer-modelo/` (`build.py` = regras, `index.html`/`template.html` = visual).
**Relacionada:** `2026-12-17-akp-viewer-v2-design.md` (viewer em `packages/viewer`) e `2026-09-14-akp-analyse-kind-contains-design.md` (campo `kind`, relação `contains`).

## 1. Problema e modelo aprovado

O grafo atual mistura quem fala com quem com tudo o que existe: 229 nós de arquitetura (62 serviços, 60 externos, 43 libs, 22 APIs, 16 conceitos, 15 bancos, 7 domínios, 4 tópicos), mais 65 de análise/documento. O resultado tem hubs falsos (a lib de pipeline `ci-cd-template-files` ligava 35 serviços) e esconde o que importa.

O modelo aprovado mostra só **quem fala com quem** e leva o resto para a ficha do nó.

| Medida (corpus CVC, 18/12) | Hoje | Modelo aprovado |
|---|---|---|
| Nós de arquitetura | 229 | 108 (92 visíveis; 16 de plataforma ficam ocultos) |
| Serviços | 62 | 46 com análise + 34 "sem análise" |
| Terceiros | 60 externos misturados | 9 |
| Bancos / APIs / tópicos | 15 / 22 / 4 | 2 / 1 / 0 |
| Libs, conceitos, domínios como nó | 43 / 16 / 7 | 0 / 0 / 0 (viram ficha, visão sob demanda ou agrupamento) |

### 1.1 Regras decididas (Felipe + Tech lead, Bug hunter, Devops, Chefinho)

**Vira nó:**
- serviço, com campo `camada`: `frontend | borda | bff | backend | ferramenta`;
- API, só se tiver 2 ou mais consumidores ou estiver atrás de proxy;
- banco, só se compartilhado (2 ou mais serviços);
- tópico, só com produtor e consumidor em serviços diferentes;
- terceiro externo, na borda do grafo.

**Vai para a ficha do serviço:** banco de um dono só, libs com versão, API 1 para 1 ("Expõe"), plataforma (config e deploy), regras e cenários (conceito), documentos e pacotes de monorepo (`@shopping/*` entram na ficha do `fe-shopping-monorepo`).

**Externo ganha `classe`:** `terceiro | interno | plataforma`.
- `interno` vira serviço com status "sem análise" (são serviços nossos ainda não analisados: 34 no corpus).
- `plataforma` (Consul, ArgoCD, Jenkins, Vault etc.) fica oculto por padrão; liga em "Mostrar plataforma".

**Domínio** vira agrupamento (caixa ou cor), não nó. **Lib** vira visão sob demanda "quem usa a lib X".

**Pedidos extras:** a ficha mostra namespace, onde roda e repo de deploy (Devops); campo `dono` = `dev-frontend | dev-backend` (Tech lead).

### 1.2 O que o modelo revelou (tratado nesta spec)
- O hub de 35 ligações era a lib de pipeline: é **plataforma**, não lib de aplicação.
- 34 "externos" são serviços nossos sem análise (viram serviço "sem análise" e entram na fila de análise).
- Quase não há API compartilhada: no modelo sobra 1.
- Kafka não está mapeado: os 4 tópicos existentes são todos do `corp-orders`, e a visão por tópico some (0 tópicos no modelo).
- Poucos frontends aparecem ligados a BFF ou backend (lacuna de coleta, seção 4).

## 2. O que o `akp-analyse` passa a registrar

### 2.1 Princípio: uma fonte de verdade por fato
Já existe o campo `kind` nas fichas de `services/` (spec 2026-09-14). No corpus CVC, 53 das 61 fichas de serviço têm `kind` (frontend 31, bff 10, api 9, backend 1, worker 1, proxy 1; 8 sem). **Mas o `build_graph.py` não promove `kind` para `nodes.json`** (`ATTR_PROMOTE` não o lista), então hoje nenhum nó do grafo tem `kind`.

Criar `camada` escrita à mão ao lado de `kind` seria duas fontes para o mesmo fato. Proposta:

- `kind` continua sendo o campo gravado pelo analyse. Enum formalizado: `frontend | bff | api | backend | worker | proxy | tool | lib` (`backend` e `proxy` já aparecem no corpus; `tool` é novo).
- `camada` é **derivada** pelo build, nunca obrigatória na ficha:

| `kind` | `camada` |
|---|---|
| frontend | frontend |
| proxy | borda |
| bff | bff |
| api, backend, worker | backend |
| tool | ferramenta |
| lib | não é nó (vira lib, seção 3) |

- Ficha pode trazer `camada:` explícito para corrigir a derivação (correção manual vence sempre).
- Sem `kind` nem `camada`: o build deduz por regra (2.2) e marca `camada_fonte: regra`.
- O build grava em `attrs`: `camada` e `camada_fonte` (`explicito | kind | regra`).

### 2.2 Dedução por regra (motor genérico, em ordem)
1. `camada` explícito na ficha.
2. `kind` (tabela acima).
3. Regra por nome/stack, a mesma do modelo: nome com prefixo `tools-`, `packer` ou `automation` → ferramenta; nginx/proxy no runtime → borda; nome começando ou terminando em `bff` → bff; prefixo `fe-`, pacote `@org/...`, "frontend" ou stack Next/React/Vite/Storybook (sem NestJS) → frontend; resto → backend.

O `lint_knowledge.py` lista as fichas com `camada_fonte: regra` como aviso (não erro), para o analyse completar `kind` nas próximas passadas. Reanálise não sobrescreve `kind` ou `camada` manual sem avisar (regra atual do akp-analyse).

### 2.3 `classe` do externo
Gravada na ficha de `external_system`: `terceiro | interno | plataforma`.

Dedução quando ausente (motor genérico, em ordem):
1. `classe` explícito na ficha.
2. O nome (ou alias) do externo bate com o de um serviço → **mesclar no serviço** (não é externo; o build avisa "externo duplicado de serviço", o analyse remove a ficha na próxima passada).
3. Nome bate na lista de **plataforma** → `plataforma`.
4. Nome bate na lista de **terceiro** → `terceiro`.
5. Senão → `interno` (vira serviço "sem análise") com `classe_fonte: regra`.

**Onde ficam as listas (genérico no motor, específico no contexto):**
- Motor: lista curta de ferramentas universais de plataforma (ex.: consul, argocd, gitlab, vault, jenkins, kibana, opensearch, nexus, sonar, slack, jira, cloudflare). Nada de nome de cliente.
- Contexto: `{context}/.akp/profile.yml`, bloco novo opcional `graph.classificacao` com `plataforma: [...]` e `terceiro: [...]` (somam à lista do motor). Para a CVC: cielo, skyscanner, fastqa, redwolf, openstreetmap, photon, sysprime, fastzap, oci object storage, gravitee, payment hub etc.
- `profile.schema.json` ganha o bloco opcional. Contexto sem o bloco funciona com a lista do motor.

### 2.4 `dono`
Derivado do bloco que já existe, `team.repo_ownership` do `profile.yml` (padrões de repo para `dev-backend` e `dev-frontend`), aplicado ao `repo` da ficha. Ficha pode trazer `dono:` explícito para corrigir. Pacote de monorepo herda do pai. Sem match: `dono` ausente e aviso no lint. Nada de lista nova de donos.

### 2.5 Namespace, onde roda, repo de deploy
- Já existem e já são promovidos: `deploy_namespace`, `runtime`, `deploy_env`, `charts_path`. Hoje só 33 das 121 fichas de `services/` têm `deploy_namespace` (inclui externos).
- Novo atributo opcional `deploy_repo`: repositório que guarda chart/pipeline de deploy quando diferente de `repo`. Entra em `ATTR_PROMOTE`.
- Regra do analyse não muda (namespace obrigatório se houver evidência de K8s). A mudança é de cobertura: o relatório de análise lista serviços com evidência de K8s e sem namespace.

### 2.6 Lib de plataforma
`ci-cd-template-files` e semelhantes (template de pipeline) deixam de ser `library` de aplicação: ficam como `type: library` com tag `plataforma` ou entram na lista de plataforma do contexto. Regra: lib cujo consumo é pipeline/deploy, não código da aplicação, é plataforma. Efeito: some o hub falso e ela só aparece na ficha ("Plataforma: config e deploy").

## 3. Mudança no build do grafo

### 3.1 Dois níveis de artefato
- `nodes.json` / `edges.json` continuam como **grafo completo** (retrieve, busca e gaveta dependem deles). Mudança mínima: `kind`, `camada`, `camada_fonte`, `classe`, `dono`, `deploy_repo` entram nos `attrs`.
- Novo artefato derivado **`graph/view.json`**, gerado pelo `build_graph.py` (módulo novo chamado por ele). Portar as regras do `build.py` do modelo como regra do motor, lendo as listas do contexto (2.3). Conteúdo: `nodes` visíveis (com `camada`/`classe`/`dono`/`domain`/`status`), `edges` (fluxo, sem duplicata, sem laço), `fichas` por nó, `domains`, `libs` (lib → serviços) e `stats` (antes/depois por tipo).
- `view.json` entra na lista fechada `GRAPH_FILES` do `handleKnowledgeRequest.ts`.

### 3.2 Regras do `view.json` (iguais ao modelo)
- **Remapeamentos:** filho de `contains` vai para o serviço pai; externo `interno` vira serviço "sem análise" (ou mescla no serviço de mesmo nome); API com menos de 2 consumidores e um `owns` vira "Expõe (API 1 para 1)" na ficha do dono.
- **Visíveis:** serviço, terceiro, plataforma (oculta por padrão), banco compartilhado, tópico com produtor e consumidor distintos, API com 2+ consumidores.
- **Arestas de fluxo:** `integrates_with`, `uses`, `consumes`, `depends_on`, `publishes`, `reads`, `updates`, `produces`, `processes`. Flag `infra` quando uma ponta é plataforma.
- **Ficha:** camada, dono, stack, repo, onde roda, namespace, ambiente, repo de deploy, status, confiança, libs com versão, banco do serviço, tópicos (com aviso "consumidor não mapeado" / "produtor não mapeado"), plataforma, regras e cenários, documentos, "Expõe", pacotes do monorepo.
- `analysis`, `document`, `concept`, `domain`, `library` e banco de um dono só nunca são nó.

### 3.3 Viewer v2 (`packages/viewer`)
Aproveita o visual do modelo dentro da stack já decidida (React + Cytoscape + fcose, spec 2026-12-17). Mudanças:
- A visão geral passa a ler `view.json` em vez de montar o grafo no navegador a partir de `nodes.json`.
- Modo **Por camada**: colunas na ordem frontend, borda, bff, backend, ferramenta, API, banco, tópico, terceiro, plataforma.
- Modo **Por domínio**: caixas por domínio (o domínio sai como nó, vira agrupamento).
- **Ficha** no clique, a partir de `fichas` do `view.json`, com link para o documento da wiki (gaveta de markdown da spec v2).
- Controles: "Mostrar plataforma", "Quem usa a lib X" (lista de `libs`), busca que destaca por nome.
- Cores e legenda por **camada** e classe (a legenda continua sendo filtro). A paleta por tipo da spec v2 (serviço azul, API laranja etc.) vale só para a visão completa/busca, não para a visão por camada.
- Nó "sem análise" desenhado diferente (tracejado) e com ficha que diz "ainda não analisado".
- Isso altera as tarefas G3 e G5 da spec v2 (visual do grafo); P1 a P4 e G1 (estado na URL) não mudam. Se esta spec for aprovada, a spec v2 recebe uma nota apontando para cá.

## 4. Coleta que falta

### 4.1 Tópicos Kafka com produtor e consumidor
Estado: 4 tópicos, todos do `corp-orders`; 1 aresta `publishes` e 3 `consumes`. Nenhum tópico atende a regra "produtor e consumidor em serviços diferentes".

Proposta:
- Regra genérica no analyse: toda mensageria sai do **serviço** (ou da API facade) como `publishes`/`consumes`, com evidência `arquivo:linha`. O nó `topic:` leva nome real, cluster/ambiente quando houver.
- Como detectar (por stack, em pack do contexto, não no motor): config de producer/consumer, `@KafkaListener`/`@EventPattern`, nome do tópico em `values.yaml` ou ConfigMap, e o nome vindo de variável de ambiente (nesse caso registrar a variável e o valor por ambiente).
- Tópico sem um dos lados continua na ficha com o aviso de "não mapeado" e entra no relatório de lacunas da análise. Não inventar o outro lado.
- Ordem: começar pelos serviços do domínio de pedidos (já têm 4 tópicos) e depois os que têm `kind: worker`.

### 4.2 Frontends sem ligação com BFF/backend
Medida de hoje (por `kind`): 31 frontends; 16 têm alguma aresta de fluxo; 10 chegam a um BFF/backend/API (direto ou pela API que o serviço `owns`).
- Regra para o analyse: todo frontend registra, com evidência, para qual BFF/backend/API ele chama (URL base em `.env`, client HTTP, rewrites do Next). Se não chama (site estático), grava `sem_backend: true` com motivo no corpo.
- Reanálise só dos frontends sem ligação, não do corpus inteiro.

### 4.3 Externos internos viram fila de análise
Os 34 serviços "sem análise" entram na fila do analyse (ordenados por número de ligações). Cada análise concluída troca o status `sem análise` por serviço normal, sem mudar `id` (usar `supersedes` só se o id mudar).

### 4.4 Duplicidade e classificação já conhecidas
- Revisar as 16 fichas de plataforma (classe `plataforma`) e as 9 de terceiro.
- Mesclar externos com nome igual ao de serviço (aviso do build, 2.3 passo 2).

## 5. Critérios de aceite (corpus CVC, depois da implementação)

| # | Critério | Como medir |
|---|---|---|
| A1 | Visão padrão sem nó de **lib**: 0 | `view.json`: nós visíveis por padrão com `library` = 0 |
| A2 | Visão padrão sem nó de **plataforma**: 0 | nós com `classe: plataforma` não aparecem sem o toggle |
| A3 | Nós visíveis por padrão entre 85 e 100 (modelo: 92) com os mesmos dados de hoje | `view.json.stats` |
| A4 | Nenhum nó de tipo conceito, domínio, análise, documento ou banco de um dono só | idem |
| A5 | 0 externos com `classe: interno` aparecendo como externo (todos viram serviço "sem análise") | idem |
| A6 | Nenhum nó com mais de 15 ligações, a não ser serviço central confirmado por evidência (o hub de 35 some) | grau máximo em `view.json` |
| A7 | 100% dos serviços com `camada` e `camada_fonte` | `nodes.json` |
| A8 | 100% dos serviços com `dono` ou aviso no lint | `nodes.json`, `lint.json` |
| A9 | `kind` presente nas fichas: de 53/61 para 61/61, ou `camada_fonte: regra` listado no lint | `lint.json` |
| A10 | Pelo menos 1 tópico com produtor e consumidor em serviços distintos entre os do `corp-orders` | `view.json` tópicos |
| A11 | Frontends com ligação a BFF/backend/borda ou `sem_backend`: de 10/31 para 31/31 | consulta em `edges.json` |
| A12 | Ficha de serviço mostra namespace, onde roda e repo de deploy quando existe evidência; 100% dos serviços com K8s têm `deploy_namespace` | `nodes.json` |
| A13 | Sem lista de nome de cliente no motor: grep dos nomes da lista da CVC em `skills/` = 0 | busca no repo do motor |
| A14 | O viewer abre os 2 modos, a ficha, "Mostrar plataforma" e "Quem usa a lib" iguais ao modelo; 1 teste de tela por modo | testes do `packages/viewer` |
| A15 | Contexto sem o bloco `graph.classificacao` continua gerando grafo válido | `validate_knowledge.py` num contexto de teste |

## 6. Riscos
- **Classe `interno` por omissão** pode esconder um terceiro novo como "serviço sem análise". Mitigação: `classe_fonte: regra` + aviso no lint + lista do contexto.
- **Regra por nome** erra em repo fora do padrão. Mitigação: correção manual vence e fica registrada; aviso de lint.
- **Kafka por variável de ambiente** só aparece com valor por ambiente; sem isso o tópico fica "não mapeado".
- **Dois grafos** (completo e `view.json`) podem divergir. Mitigação: `view.json` é sempre gerado do completo no mesmo build, nunca editado.
- **Monorepo legado** (`fe-shopping-monorepo`): os pacotes entram na ficha dele, mas o projeto é legado e fica fora de novas atividades.

## 7. Pontos para decisão
1. **`camada` derivada de `kind` (recomendado)** ou campo novo escrito à mão? A derivação evita duas fontes; o custo é formalizar o enum de `kind` (incluindo `tool`) e promover `kind` no build.
2. **Padrão para externo sem classe:** `interno` como no modelo (recomendado, é o que gerou os 34 serviços) ou `terceiro`. `interno` mostra a lacuna de análise, `terceiro` esconde.
3. **Lista de plataforma no motor:** manter uma lista curta de ferramentas universais no motor (recomendado) ou deixar 100% no contexto.
4. **Onde ficam as listas do contexto:** bloco `graph.classificacao` no `profile.yml` (recomendado, validado pelo schema) ou arquivo em `.akp/standards/`.
5. **Ordem de entrega:** (1) campos e `view.json` com os dados de hoje, (2) viewer, (3) coleta de Kafka e de frontends. Os critérios A10 e A11 só fecham no passo 3.

## 8. Fora de escopo
Código, tarefas de implementação, edição de skills, mudança nos dados do contexto CVC, e qualquer ação sobre o `fe-shopping-monorepo` (legado).

## 9. Adendos da etapa 1 (18/12, aprovados pelo Felipe via orquestrador)
1. **Exceções de grau (A6).** Um nó só pode passar de 15 ligações quando listado em `profile.yml` → `graph.excecoes_grau: [{id, motivo}]`, com `id` e `motivo` obrigatórios no `profile.schema.json`; o `motivo` cita a evidência (ficha e seção). O `view.json` publica as exceções em uso em `stats.excecoes_a6: [{id, grau, motivo}]` (lista vazia quando não há). Id fora da visão é ignorado. Exceção aprovada para a CVC ("Sim, exceção com motivo", Felipe, 18/12): `svc:nginx-brands-proxy`, grau 29, origem Nginx das marcas (CloudFront → ALB → proxy → Services) que roteia 28 destinos (15 frontends, 9 BFFs, 4 backends); evidência `docs/architecture/services/nginx-brands-proxy.md`, seção de rotas. Próximo grau da visão: 11.
2. **Dedupe das arestas da API com dono.** API mantida como nó (2+ consumidores) e com `owns` perde toda aresta de saída API→Y quando dono→Y existe com o mesmo `rel` (cópia feita por `lift_facade_http_edges`); a API fica com as arestas só dela. `stats.arestas` e `stats.grau_max` contam as arestas já deduplicadas. Na CVC: `api:pesqinc-facade` 30 → 2.
3. **Classe só por nome.** O match de §2.3 usa o nome da ficha (label cortado antes de " (" ou " — ", sem limite de tamanho), os `aliases` e o slug do `id`; a descrição da ficha não conta. Números oficiais da CVC na etapa 1: plataforma 15, terceiro 8, visíveis por padrão 91 (o modelo mostrava 16/9/92 por casar pela descrição; `booking-api` e `api-shopping-static-store` são internos).
4. **A12 na etapa 1.** 30 de 39 serviços K8s com `deploy_namespace`. Os 9 sem (api-voa-imagens-destinos, corp-loyalty-best-price, corp-loyalty-metabuscardores, fe-digital-busing, fe-digital-charter, fe-digital-tours, fe-react-travel-insurance, fe-typescript-next-web-travel-insurance, golang-chi-metrics) entram na fila do `akp-analyse` da etapa 3; A12 fecha lá.
5. **Lint.** Além dos avisos de §3.1, o lint emite `view-invalido` (warn) quando `graph/view.json` existe e não é JSON legível. O bloco `graph` do profile mantém `additionalProperties: true` (o schema já prevê `queues`, padrões dos nós de `architecture/queues.md`, mesmo que o contexto não o use); `classificacao` é fechado.
