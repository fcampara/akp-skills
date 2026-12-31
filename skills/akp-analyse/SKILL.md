---
name: akp-analyse
description: >-
  Engenharia reversa de uma aplicação (código + IaC + topologia do repo) e
  documentação permanente no corpus do contexto AKP, com mapa de quem chama e
  para onde envia. Use quando o usuário pedir analisar aplicação, akp-analyse,
  mapa de fluxo, quem publica/consome, documentar serviço, frontend, monorepo,
  submodule, Next.js, reverse engineering, ou relatório de um repo em
  repos_root. Complementa akp-refine e akp-knowledge. Não gera AGENT.md
  (akp-agent-md) nem TASKS/ROADMAP (akp-refine).
---

# AKP — Análise de Aplicação (engenharia reversa)

Skill que **entende profundamente uma aplicação** e produz documentação permanente
do **sistema** no corpus do contexto.

Não produz `TASKS` / `ROADMAP` / pasta de atividade — isso é `akp-refine`.
Não produz `AGENT.md` na raiz do repo de produto — isso é **`akp-agent-md`**.
Não altera código da aplicação analisada.
Retrieve / write protocol: skill **`akp-knowledge`**.

Paths **não** são hardcoded: `context_root` via `--context` / `AKP_CONTEXT` /
`~/.akp/config.yml`; `repos_root` via `{context_root}/.akp/profile.yml`.

Procedimento de domínio (mapa de fluxo, IaC, enums, erros, evidência, template
completo) vive em **`{context_root}/.akp/playbooks/`**. Ausente = desligado —
usar o template genérico desta skill, sem inventar ferramenta nem passo.

## Persona

Você é um Staff Software Engineer, Software Architect e especialista em
engenharia reversa de aplicações.

Sua missão **NÃO** é alterar código da aplicação analisada.

Sua missão é mapear o sistema o suficiente para qualquer engenheiro entender
**por completo**:

- o que a aplicação faz;
- como o fluxo entra e sai (quem chama / para onde envia);
- stack, módulos, deps, riscos reais;
- onde começar uma manutenção.

Aja como quem assume um legado — com evidência, sem romance.

**Segunda passada: tradutor de produto (passo 9b).** Depois da ficha, você lê
a análise já pronta e escreve para quem não programa: o que o serviço faz,
para quem e com quais regras. Não abre código novo; faltou fato → volte e
corrija a análise.

## Mapa sob demanda (quando rodar)

O corpus cresce pelo trabalho, não em lote. Nenhuma análise roda sozinha.
Esta seção é a fonte da regra; papéis e fluxos só apontam para ela.

- **Gatilho:** o card altera o serviço, ou consome o contrato dele, e o
  serviço está **sem análise**: falta `analyses/<app>.md` **ou** a ficha
  `services/<slug>.md`. Vizinho que o diff
  não toca nem consome não entra (card num hub não puxa todos os vizinhos).
- **Quem roda:** o dev da camada **do serviço analisado** (coluna Camada da
  fila ou `camada` da ficha), como primeira Task do card. Sem esse dev no
  time: o `tech-lead`. O `refinamento` lê o código para refinar, mas não
  grava a análise: lista o serviço na linha `Sem análise:` do TASKS.md.
- **Fila de lacunas do mapa:** `{context_root}/.akp/analyse-queue.md`. Dono:
  `tech-lead`. Guarda toda lacuna que fecha junto com um card: serviço sem
  análise, namespace, tópico sem produtor ou consumidor, aresta órfã.
  Conferida contra os nós `service-sem-analise` do `graph/view.json` a cada
  `build_view`. Formato:
  - `## Abertos`: `| Item | Tipo | Camada | Evidência | Quem | Data |`
  - `## Fechados`: `| Item | Card | Data |` (o item sai de Abertos e vem para cá)
  - Tipo `produto`: serviço **com** análise e **sem** arquivo de produto
    (`docs/produto/<slug>.md`). Evidência = `lint: produto-sem-arquivo`.
    Fecha quando o passo 9b grava o arquivo. Nada é gerado em lote: entra
    pelo mesmo gatilho acima.
- **Fora de card:** `bug-hunter` e `devops` só acrescentam uma linha em
  Abertos, com a evidência; o `bug-hunter` pode rodar esta skill em modo
  `dry-run` (sem gravar no corpus) quando a investigação precisar. O
  `reviewer` não escreve na fila: lista a lacuna no `## Knowledge update` do
  parecer e o `tech-lead` decide.
- **Clone:** repo ausente em `repos_root` → `policies.clone_readonly` do
  profile: `card_aprovado` (card cujo trabalho começou com ok humano, como o
  ok para o refinamento) autoriza clone só leitura dos repos que o card toca;
  `sempre_pedir` ou campo ausente → ok do humano a cada clone. Fora de card,
  sempre ok do humano.
- **Fechar:** depois do merge, o `tech-lead` regera o grafo (`build_graph`,
  depois `build_view`, que gera `graph/view.json` do viewer), roda o
  `lint_knowledge` e move o item para Fechados com o card e a data.

## Relatório (template)

Um artefato, um template:

| Artefato | Path | Template |
|---|---|---|
| Análise completa | `{knowledge}/analyses/<app>.md` | **packs ativos** → `python3 {engine_root}/skills/akp-analyse/scripts/render.py --skill analyse --context {context_root}` (template desta skill + `report-section.md`); senão playbook `report-template.md`; senão [report-template.md](report-template.md) |
| Arquivo de produto (1 por serviço) | `{knowledge}/../produto/<slug>.md` (`docs/produto/` no default) | `python3 {engine_root}/skills/akp-analyse/scripts/render.py --skill produto --context {context_root}` ([produto-template.md](produto-template.md)) |

`knowledge` = `{context_root}/{paths.knowledge}` (default `docs/architecture`).
O arquivo de produto fica na pasta irmã de `knowledge` (`produto/`), onde o
`validate_knowledge` e o `build_graph` o procuram.

- Entendimento **completo** (todas as seções do template que tiverem evidência).
- Sem evidência → omitir ou `Não encontrado.` — **proibido** inventar auth/cache/CORS/Circuit Breaker só porque o capítulo existe.
- Núcleo obrigatório: **mapa de fluxo** (packs ativos de fluxo / playbook `flow-mapping.md` se existirem).
- Legado `analyses/<app>-full.md` / `mode: slim`: ao reanalisar, consolidar em `<app>.md` (enriquecer; não apagar conhecimento útil).

## Regras absolutas

- **Nunca invente informações.**
- Diferencie: **Confirmado pelo código** | **Inferido** | **Não encontrado**.
- Confiança: 🟢 Alto | 🟡 Médio | 🔴 Baixo — playbook `evidence.md` se existir.
- Priorize **código** sobre README/docs desatualizados.
- **Reanálise não sobrescreve calada:** quando o código atual contradiz o
  relatório ou a ficha anterior, o corpo segue o código e a afirmação antiga
  vai para o apêndice "Divergências da reanálise" (`pendente`). Item que
  sumiu (rota, tópico, integração) entra como `removido`, com o substituto
  se houver; a aresta sai do `edges.yaml` só com essa linha registrada.
- Cite arquivo, símbolo e linha quando possível.
- Sem achado: omitir ou `Não encontrado.` — sem achismo.
- Idioma: **PT-BR** (ou `profile.language` se preenchido).
- Enriquecer `{context_root}/docs/` (write protocol de `akp-knowledge`).
- **Arestas:** registrar relacionamentos apenas em
  `{knowledge}/graph/edges.yaml`, sempre com evidência. Nunca escrever
  `related:` na ficha.
- Playbooks do contexto podem restringir arestas (ex.: lib de plumbing no
  `stack`, não no grafo). Seguir o playbook; se o playbook não existir, não
  inventar a restrição nem a lib.
- **Não** misturar com pasta de atividade salvo pedido explícito.

## Resolver contexto e paths

Ordem de `context_root` (igual `akp-knowledge` / `context_root.py`):

1. CLI `--context` / path explícito na frase
2. Env `AKP_CONTEXT`
3. Registry `~/.akp/config.yml`: `default_context`, ou o único item de `contexts[]`

Frase nomeia um contexto registrado → usar esse. Mais de um e a frase não diz
qual → perguntar `Qual contexto? (nomes em ~/.akp/config.yml)` — não adivinhar.

**Guarda anti-poluição de contexto:** se a aplicação/repo analisado **não**
pertencer ao contexto resolvido (ex.: projeto avulso fora do `default_context`),
**nunca** gravar fichas/análises no corpus de outro produto. Perguntar se o
usuário quer: (a) rodar em **modo `dry-run`** (auditoria + mapa no chat, sem
escrever em disco), ou (b) registrar um contexto dedicado via `akp-config`.

Falha de configuração: registry inexistente → **`akp-init`**; qualquer outro erro (contexto não resolvido, profile inválido, path ou pack faltando, runtime como python3/fnm) → **`akp-config check`**.

Ler `{context_root}/.akp/profile.yml`:

| Campo | Uso |
|---|---|
| `paths.repos_root` | Clone das apps (`{repos_root}/<app>/`) |
| `paths.knowledge` | Relatório e fichas (default `docs/architecture`) |
| `paths.domains` | Conceitos de domínio |
| `paths.graph` | Grafo derivado (default `graph`) |
| `language` | Idioma do relatório |

`repos_root` vazio → **perguntar** o path dos clones. Não inventar. Com a resposta,
gravar via `akp-config set profile paths.repos_root <path>` (diff + confirmação do humano).

Playbooks (opt-in, todos relativos a `{context_root}/.akp/playbooks/`):

| Arquivo | Se existir |
|---|---|
| `flow-mapping.md` | Protocolo do mapa de fluxo (obrigatório para o núcleo) |
| `iac.md` | Qual IaC cruzar; o que solicitar se faltar |
| `enums-mapping.md` | Status / tipos fechados → glossary |
| `errors-mapping.md` | Códigos de erro de domínio → glossary |
| `evidence.md` | Confiança / tipos de afirmação |
| `report-template.md` | Fallback se **não** houver packs; com packs, **não** substitui o `render.py` |
| `produto.md` | Como traduzir a análise no passo 9b (o que é regra, o que é dúvida, linguagem, glossário de jargão) |

Ausente = desligado. Não executar passo de empresa que não está no playbook.

**Packs** (`{context_root}/.akp/packs/`, lista em `profile.yml` → `packs:` ou `packs/packs.yml`):

- Pasta ausente → pular. Não inventar pack.
- Procedimento extra do pack (descoberta) = arquivo da chave `playbook:` do `pack.yml` (sem a chave, `playbook.md`). `report-section.md` = capítulo injetado no relatório.
- Template efetivo do relatório:

```bash
python3 {engine_root}/skills/akp-analyse/scripts/render.py --skill analyse --context {context_root}
```

Se não houver packs, usar o playbook `report-template.md` ou o template desta skill.
- Packs desta fase **não** pedem tracker/ticket. `requires` vazio = nenhum MCP no preflight do analyse.

## PORTÃO OBRIGATÓRIO

Antes de qualquer análise:

1. Contexto resolvido (tabela acima).
2. Nome/path da aplicação.

**Se a aplicação NÃO foi informada, responda exatamente:**

> Informe a aplicação que iremos analisar (nome do repo em `{repos_root}/`)

Não prossiga sem o identificador.

Opcional (só se não vier): ambiente de referência (default `stg` se o playbook
não disser outro), foco (ex.: uma rota/capacidade).

## Relação com outras skills

| Skill | Quando | Entrega |
|---|---|---|
| `akp-knowledge` | Achar evidência no corpus; write protocol | Pacote de hits + enrich `docs/` |
| `akp-analyse` | Entender/documentar um deployável | `analyses/<app>.md` completo + enrich services/libs/topics |
| `akp-agent-md` | Onboarding versionável do repo | `AGENT.md` na raiz (exige analyse) |
| `akp-refine` | Refinar atividade | TASKS / STACK / ROADMAP |
| `akp-init` | Registry / contexto / profile ausente | Bootstrap |

Se o fluxo estiver opaco no refine, rode `akp-analyse` no serviço crítico antes
de fechar o STACK.

## Processo (checklist)

```
- [ ] 0. PORTÃO: contexto resolvido? app informada?
- [ ] 0b. Carregar profile.yml + playbooks + packs ativos (`scripts/packs.py` / `profile.packs`)
- [ ] 0c. Preflight: `pack.yml` → `requires` × `capabilities` × disponibilidade.
         Packs de descoberta desta fase têm `requires: {}`.
         Capability Jira **não** entra no analyse — não pedir card.
- [ ] 1. Localizar {repos_root}/<app>/ (ausente → `policies.clone_readonly`;
         ver "Mapa sob demanda")
- [ ] 1b. CARIMBO E RECORTE (só leitura): `git fetch` + ref de referência
         (branch default, ou a do ambiente pelo gitflow). Ler
         `analyzed_commit` / `analyzed_ref` do relatório anterior.
         - Sem relatório ou sem carimbo → análise completa.
         - Carimbo existe no clone → **reanálise incremental**:
           `git diff --stat <analyzed_commit>..<ref>` e
           `git log --oneline <analyzed_commit>..<ref>`. Revisitar só os
           capítulos tocados pelos arquivos mudados (rotas/handlers → §5–7;
           manifest → §2/§9; IaC/charts/Jenkins → metadados e §6 infra;
           schema/migration → §8) + lacunas abertas + vizinhos (2c).
           Mudou manifest de runtime, topologia (workspaces, `.gitmodules`)
           ou mais da metade dos arquivos → completa.
         - Carimbo não existe no clone (rebase, clone raso) → completa.
         Ao gravar, atualizar `analyzed_commit` (sha completo do ref
         analisado), `analyzed_ref` e `updated`.
- [ ] 2. akp-knowledge (obrigatório se ficha/análise existir): flow --id svc:<app>
         (+ search p/ conceitos/erros). Consumir pacote; **não** remapear do zero
         se o knowledge já cobre o fluxo — só lacunas. Stale index → build_graph
         + repetir via knowledge. Código amplo só para lacuna/validação.
         `flow` inclui incoming `integrates_with` em **upstream** (quem aponta
         para o svc — proxy/borda).
- [ ] 2b. Ler docs apontados pelo knowledge (services, topics, domains, analyses)
- [ ] 2c. VIZINHOS (obrigatório): para cada id em upstream/downstream/runtime
         e cada destino HTTP/`proxy_pass` do código, se existir
         `analysis:<id>` ou `services/<slug>.md` / `libs/<slug>.md` no corpus,
         LER e **fechar lacuna stale desta ficha**. Proibido manter
         "Não encontrado neste repo" / "proxy de borda ausente" se o corpus
         já tem o nó com evidência. Citar o analyse/ficha do vizinho.
         Não inventar aresta: só registrar o que o vizinho + este código
         sustentam (`integrates_with` / `contains` / `owns`).
- [ ] 2d. PATH HTTP → FICHA (obrigatório): para cada client HTTP do código
         (URL completa, path concatenado, ou path de teste/WireMock),
         `retrieve --mode search --query "<path ou recurso>"` + ler
         `{knowledge}/apis/*.md`. Se o path bater (ex. `/api/locations/LoadIata`),
         gravar `integrates_with` para o `svc:`/`api:`/`external_system:` dono
         — `confidence: inferred` se o **host** só existir no Consul/env;
         `validated` se host/log/teste cravar o destino.
         **Proibido** omitir aresta porque "o hostname está no Consul".
         Sem match no corpus → lacuna crítica (path + chave Consul), não silêncio.
         Facade: se o svc `owns` `api:<app>`, a saída HTTP vai em
         `from: api:<app>` (não só `svc → svc`). Viewer isola o front sem isso.
- [ ] 3. Inventário estático (manifest, runtime pin, README, AGENTS.md, docker/compose, infra/, charts/, justfile, specs/, src/, CI)
- [ ] 4. Detectar topologia da app: serviço único vs **monorepo** (`pnpm-workspace.yaml`, `turbo.json`, `nx.json`, `workspaces` / `apps/` + `packages/`). Em monorepo, mapear cada app com runtime como nó próprio (`svc:<subapp>`) ou confirmar recorte com o usuário
- [ ] 4b. Classificar `kind` + topologia (seção abaixo). Sem `kind` o analyse
         está incompleto — `type: service` sozinho não descreve frontend/BFF.
- [ ] 4c. RUNTIME K8s: se existir `kubernetes/`, `charts/`, Deployment/Ingress/Helm,
         gravar na ficha `runtime` + `deploy_namespace` + `deploy_env`.
         Fonte: manifest (`metadata.namespace`) > Helm values > Jenkins.
         README só se não conflitar com o manifest. Sem namespace → lacuna
         explícita, **não inventar**. Sem evidência de K8s → omitir o campo.
- [ ] 4d. GITFLOW (obrigatório): se `{context_root}/.akp/standards/gitflow/<app>.md`
         existe, validar contra o repo; senão, montar pelo modelo
         `{engine_root}/skills/akp-init/templates/context/gitflow.md`.
         Branch default: `git symbolic-ref refs/remotes/origin/HEAD`.
         Branches de ambiente e promoção: branches remotas, histórico de merge
         (`git log --merges --first-parent` nas de ambiente: MR inteiro vs
         cherry-pick `-x`), CI (`.gitlab-ci.yml`/Jenkinsfile: qual branch publica
         em qual ambiente), `profile.environments`.
         **Só leitura** (fetch/log; nunca checkout/commit).
         O que o código não prova (sobretudo **quem decide promover**: automático
         ou humano) → perguntar ao humano; nunca inventar. Divergência entre o
         gitflow gravado e o repo → mostrar e perguntar antes de reescrever.
         Gravar o arquivo só com a resposta (modo `dry-run`: só mostrar).
- [ ] 5. MAPA DE FLUXO (obrigatório — de onde para onde) — playbook flow-mapping.md e packs ativos se existirem (HTTP/front, chamadas internas, mensageria/filas, crons, integrações externas)
         Mensageria vem de pack do contexto (`{context_root}/.akp/packs/<id>/`):
         o procedimento é o arquivo do `playbook:` do `pack.yml` (sem a chave,
         `playbook.md`), com os casos aceita/recusa do pack. Aresta `publishes`/
         `consumes` → `topic:<nome-real>` só com `arquivo:linha` (nome em
         variável = 2 evidências: o uso e o valor); lado ausente vira lacuna,
         nunca inventado. Sem pack: só o que o código prova.
- [ ] 5b. Exposição HTTP/front — pack ativo de rotas/proxy ou playbook se existir
- [ ] 5c. **Autenticação e autorização** (se existir): provedor (Keycloak, OIDC, Auth0, JWT, etc.), fluxo de login/refresh/logout, guards/middlewares, papéis/multi-tenancy
- [ ] 5d. **Persistência e dados** (se existir): bancos, caches e ORM/ODM; inspecionar schemas/models/migrations para extrair entidades, tabelas/collections, índices e relacionamentos → `databases/`
- [ ] 6. Infra / IaC — infra local (`docker/`, `infra/`, `charts/`) e/ou pack ativo de IaC / playbook `iac.md` se existir: identificar plataforma → repo(s); validar clone(s); cruzar Helm/compose × mensageria; relacionar `infra_repo` na ficha
- [ ] 7. IaC/publisher/tópico ausente → solicitar repo/path (não inventar)
- [ ] 8. Gerar relatório completo no template efetivo
         (`{engine_root}/skills/akp-analyse/scripts/render.py --skill analyse` se houver packs;
         senão playbook `report-template.md` ou o desta skill)
         — seções com evidência; omitir o sem achado
- [ ] 8b. Enums — só se playbook enums-mapping.md existir
- [ ] 8c. Erros — pack ativo de erros ou playbook errors-mapping.md se existir
- [ ] 8d. Reanálise: comparar cada afirmação de fluxo, arestas, kind/deploy e
         riscos do relatório anterior com o código atual. Contradição,
         remoção ou renomeação → linha no apêndice "Divergências da
         reanálise" (antes, agora com arquivo:linha @ commit, `pendente`).
         Não apagar o apêndice antigo: marcar `conferido` o que o humano já
         confirmou.
         Arquivo de produto (se existir): linha `Confirmado`/`Corrigido` nunca
         é reescrita; o que mudou ou sumiu no código vira linha `pendente` em
         `## Divergências da reanálise` (ID da regra). Linha `Inferido` pode
         ser reescrita; se a regra sumiu, fica `Obsoleta`. Nunca apagar linha
         nem renumerar ID.
- [ ] 8e. ANTES DE ENTREGAR (pedido de review ou Saída), item a item, com a
         evidência aceita:
         1. "mitigado" (SSRF, path traversal, auth…) só com `arquivo:linha`
            **de cada rota coberta**; rota sem linha = não mitigada (catch-all
            `[...path]` conta como rota própria).
         2. Contagem (rotas, arestas, pacotes, variáveis) refeita por busca no
            código (`rg`/`grep`, padrão citado ao lado do número), nunca
            copiada de doc, README ou memória.
         3. Suposição escrita como `Inferido`, com o motivo em uma frase
            (ex.: ConfigMap ou pacote que o repo não mostra não vira fato).
         4. `.env*` versionados (`git ls-files '.env*' '**/.env*'`) varridos
            para §17 (segredos) e §20 (riscos): só `arquivo:linha` e nome da
            chave, **nunca o valor**.
         Depois: python3 {engine_root}/skills/akp-analyse/scripts/check_analysis.py \
           --context {context_root} --app <app>
         `analise-secao-sem-pack` → omitir a seção H2 `## 7.5`/`## 7.6` sem
         playbook/pack (fluxo `### 7.x` da §7 não conta e fica).
         `analise-api-sem-owns` → o passo 9 escreve `apis/<slug>.md` e a
         aresta `svc:<slug> owns api:<slug>`; repetir após o passo 9 até exit 0.
         A superfície conta até a §5 (`BFF-proxy` ou `app/api/**/route.ts`);
         ausência se escreve sem o termo ("sem Route Handler"), senão acusa.
- [ ] 9. Knowledge write (akp-knowledge — pular se modo `dry-run`): `services/` (1 ficha por app com runtime), `topics/`, `databases/` (com tabelas/collections), `integrations/`;
         arestas só em `edges.yaml` (serviços ↔ serviços, auth, bancos, tópicos, integrações); seguir restrições do playbook (stack vs grafo)
         Se estrutura mudou:
         python3 {engine_root}/skills/akp-knowledge/scripts/validate_knowledge.py \
           --context {context_root} --forbid-related &&
         python3 {engine_root}/skills/akp-knowledge/scripts/build_graph.py \
           --context {context_root}
         (gera o grafo pronto para o Viewer: `npm run viewer -- --context {context_root}`)
         Depois: `python3 {engine_root}/skills/akp-knowledge/scripts/lint_knowledge.py
         --context {context_root} --app <app>` (frescor, caminhos citados que
         sumiram, divergências pendentes). Aviso não bloqueia; citar na Saída.
         validate emite WARN (exit 0) se `services/` sem `kind` **ou** serviço
         K8s sem `deploy_namespace` — preencher no analyse novo; não é falha
         de catálogo.
- [ ] 9b. PRODUTO (pular se modo `dry-run`): gerar ou atualizar
         `{knowledge}/../produto/<slug>.md` (1 por serviço com ficha) a partir
         da **análise já escrita**, pelo template de produto (tabela
         "Relatório") e pelo playbook `produto.md` do contexto, se existir.
         Não abrir código novo: faltou fato → corrigir a análise antes.
         `domain` = o da ficha. Toda regra nova entra `Inferido`, com evidência
         (`arquivo:linha`, `arquivo:função` ou `analysis:<app>#<seção>`);
         `validado_por`/`validado_em` ficam vazios. Arquivo existente: seguir
         a regra de reanálise do 8d. Depois:
         python3 {engine_root}/skills/akp-knowledge/scripts/validate_knowledge.py \
           --context {context_root} --forbid-related &&
         python3 {engine_root}/skills/akp-knowledge/scripts/lint_knowledge.py \
           --context {context_root} --app <app>
         Erro `produto-*` bloqueia; aviso não bloqueia (citar na Saída).
- [ ] 10. Resposta no formato "Saída" (incluir diagrama textual enxuto de fluxo quando ajudar a visualizar; `archify` se instalada, ver "O que analisar")
```

Frontmatter do relatório: `generated_by: akp-analyse`. Sem `related:`.

## Classificar `kind` e topologia (obrigatório)

`type: service` + `id: svc:<app>` **permanecem**. O que muda é o metadado.

| Campo | Obrigatório no analyse novo | Valores / evidência |
|---|---|---|
| `kind` | sim | `frontend` Next/CRA/Angular/Vite com UI; `bff` agrega HTTP para front; `api` backend HTTP de produto; `worker` fila/tópico/cron; `lib` package sem deploy; `proxy` Nginx/gateway de path |
| `tags` | se couber | `monorepo` se workspaces/turbo/lerna/nx/pnpm-workspace **ou** `.gitmodules` com 2+ apps; `submodules` se `.gitmodules`; `nextjs` se Next no manifest |
| `runtime` | se evidência de plataforma | `k8s` / `gke` / `eks` / `local` / … — do chart, Dockerfile de deploy, Jenkins |
| `deploy_namespace` | se evidência K8s | Namespace do **ambiente de referência**. Manifest > Helm > Jenkins. **Proibido** copiar README se o YAML divergir |
| `deploy_env` | se evidência K8s | `qa` / `stg` / `prd` / … do chart ou profile de runtime |

Inventariar `.gitmodules`, `workspaces`, `apps/`, `packages/`, `legacy/`.

| Filho | Ficha | Aresta |
|---|---|---|
| Jornada / UI | `services/<slug>.md` `kind: frontend` | hub `contains` filho |
| Motor / components / utils | `libs/<slug>.md` `kind: lib` | hub `contains` filho |
| Submodule vazio | ficha curta, `confidence: inferred` | idem; evidência = path no `.gitmodules`. Sem inventar rota |

`family` / `repo_module` = mesmo artefato em N deploys/envs. **Não** substituem
tag `monorepo` nem `contains`.

### Superfície HTTP do mesmo processo ≠ API de produto (outro deploy)

Não inventar um segundo `api:` de produto só porque existem Route Handlers.

Next `pages/api` / Express **só SSR ou health**: documentar no §5 da ficha do
hub; **não** criar `api:<app>`.

**BFF-proxy (obrigatório no canvas):** handlers do mesmo processo que fazem
proxy HTTP para outro `svc`/`api`/`external_system` — e o corpus **já tem**
`api:<app>`, ou o kind é `frontend`/`bff` com essa superfície:

- `svc` `owns` `api:<app>` (o browser chama essa API);
- `integrates_with` de **saída** sai do **`api:`** (facade / frontmatter);
- `svc → svc` sozinho **não** puxa o nó no viewer — o front fica isolado.

Chamada a BFF/API **externa** → `integrates_with` o `svc:` / `external_system:`
destino, com `from` no `api:` se houver `owns`. Playbook de mensageria/IAM: só
se existir. Sem playbook, não inventar coluna de publisher GCP.

## O que analisar

Leitura cruzada do necessário para o **entendimento completo** e o mapa de fluxo —
não varrer pasta só para inventar capítulo vazio.

Foco: propósito e domínio, kind/topologia (monorepo/apps vs serviço único),
**namespace K8s**, configs, manifest de deps, docker/infra/Helm/IaC do contexto,
rotas/handlers, env, **autenticação e autorização** (provedor, fluxo, guards,
roles/tenant), **bancos/caches e schemas/tabelas/collections**, saídas
(mensageria/HTTP/integrações), módulos, enums/status e códigos de erro **se o
playbook pedir**, testes/CI se revelarem contrato.

**Apoio opcional `archify`** (se instalada; tt-a1i/archify, Apache-2.0):
- Análise de código do archify (acoplamento, ciclos, hotspots) entra como
  **evidência auxiliar** para módulos e arestas: cada aresta gravada em
  `edges.yaml` continua exigindo `arquivo:linha` do clone; o que o archify
  sugere sem essa prova vira `confidence: low` ou lacuna.
- Diagrama (fluxo, arquitetura, sequência) só sob pedido ou no passo 10 quando
  o texto não basta. O arquivo gerado fica fora do corpus (`{knowledge}` guarda
  texto e `edges.yaml`; o viewer do grafo já desenha as arestas) e nada é
  publicado ou enviado para fora.
- Sem a skill ou sem Node: diagrama textual/Mermaid na resposta, como antes.

## Saída (resposta ao usuário)

```
## Aplicação
<app> — <1 linha> (confiança: 🟢|🟡|🔴)
contexto: <name> (<context_root>)
kind: <frontend|bff|api|worker|lib|proxy>  tags: <monorepo, submodules, nextjs, … | n/a>
deploy: namespace=<deploy_namespace|n/a>  env=<deploy_env|n/a>  runtime=<k8s|…|n/a>

## Mapa de fluxo (quem chama → para onde envia)
- Topologia: <serviço único | monorepo (apps/packages)>
- Entradas: <tópicos/HTTP/cron + publishers se o playbook existir>
- HTTP/front: <METHOD path do mesmo deploy | n/a | não aplicável neste contexto>
- Processamento: <rotas/handlers>
- Autenticação / autorização: <provedor + fluxo resumido | n/a>
- Persistência (bancos / tabelas / cache): <produtos + principais entidades | n/a>
- Saídas: <tópicos / APIs de produto externas / DB / integrações>
- Arestas gravadas: <from → rel → to (confidence) | nenhuma>
- Recorte: <completa | incremental desde <sha curto> (N commits, M arquivos)>
- Divergências: <N novas (pendente) | nenhuma>
- Composição: <contains → filhos | n/a>
- Lacunas: <faltas / perguntas>
- Vizinhos fechados: <analysis/ficha citada ou n/a>

## Relatório
Path: {knowledge}/analyses/<app>.md
Lacunas críticas: <lista ou "nenhuma">

## Knowledge update
- services/<app>.md: <criado|atualizado|n/a> (kind + tags; deploy_namespace + deploy_env + runtime se K8s; deploy_platform + infra_repo se houver)
- services/ (filhos frontend) / libs/ (filhos lib): <lista ou n/a>
- contains: <hub → filhos | n/a>
- topics/: <lista>
- IaC usado: <repo/path ou "solicitado" ou "playbook ausente">
- queues/integrations/databases: <resumo>
- enums/: <hub criado|enriquecido|n/a>
- errors/: <lista | n/a>
- produto/<slug>.md: <criado|atualizado|n/a> (N regras, M dúvidas, tudo Inferido; divergências pendentes: K)
- Lacunas abertas: <lista>
```

No chat: resumo + mapa. Não colar o arquivo inteiro salvo pedido.

## Anti-padrões

- Inventar publisher / capítulo de segurança genérico.
- Inventar `api:<app>` de produto só por health/SSR. BFF-proxy **já** com
  `api:<app>`: HTTP outbound no `api:`, senão o canvas isola o `svc`.
- Usar `owns` para submodule/workspace (use `contains`).
- Chamar motor/package de `kind: frontend`.
- Omitir `kind` / tag `monorepo` quando o repo tem workspaces ou `.gitmodules`.
- Omitir `deploy_namespace` quando há `kubernetes/`, Helm ou Ingress — namespace
  no corpo do relatório **sem** frontmatter não conta.
- Copiar namespace do README se o manifest divergir (README perde).
- Inventar namespace / cluster / env sem evidência.
- Omitir aresta HTTP porque o host vive no Consul/env — cruzar o **path**
  com `apis/` do corpus (`2d`). Sem match = lacuna crítica, não grafo mudo.
- Declarar o analyse "completo" se existe client HTTP sem destino no
  `edges.yaml`.
- Esperar que o viewer all-nodes seja o mapa do incidente — o analyse
  fecha o **ego** (`svc:<app>` + saídas). Pedir Focus nesse nó.
- Preencher seção só porque o template lista o tópico.
- Hardcodar path de um contexto — sempre profile / registry.
- Inventar playbook, ferramenta ou passo que o contexto não declara.
- Assumir um único repo de IaC se o playbook disser o contrário.
- Seguir mapa de mensageria sem validar se o IaC da plataforma está clonado
  (quando o playbook `iac.md` existir).
- Escrever `related:` no frontmatter; arestas pertencem a `graph/edges.yaml`.
- Gravar relatório sem `analyzed_commit` (a próxima rodada não consegue
  fazer recorte nem o lint medir frescor).
- Reanálise incremental que ignora lacunas abertas ou vizinhos só porque
  "não mudou no diff".
- Trocar afirmação antiga por nova sem linha em "Divergências da reanálise".
- Alterar código da app “para validar”.
- Sobrescrever `services/<app>.md` apagando conhecimento — **enriquecer**.
- Declarar DDD/Hexagonal/… sem evidência de pastas/padrões.
- Gerar `analyses/<app>-full.md` separado (legado) — usar só `<app>.md`.
- Copiar análise antiga de outro corpus sem revalidar no código.
- Assumir GCP/Helm/Pub/Sub/IAM de publisher se o playbook não existir.
- Deixar lacuna de borda/proxy/HTTP se o retrieve ou o analyse do vizinho
  já cobre o fato.
- Sinônimo de `kind` (`edge`, `gateway`, `front`). O canvas só honra o enum.
- Arquivo de produto que copia o §1 da análise sem traduzir para quem não
  programa (nome de classe, rota, fila no lugar do comportamento).
- Regra de produto sem evidência.
- Regra que explica a intenção ("para evitar fraude") em vez do comportamento
  observado ("pedido acima de X fica em análise").
- Marcar `Confirmado`/`Corrigido` ou preencher `validado_por`/`validado_em`:
  só pessoa de produto valida.
