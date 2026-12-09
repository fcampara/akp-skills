---
name: akp-refine
description: >-
  Conduz o refinamento técnico de uma atividade: TASKS/STACK/ROADMAP/AGENT,
  DoR/DoD, PV/DECISIONS. Consulta corpus via akp-knowledge. Tracker (Jira etc.)
  só se o profile declarar capability e ela estiver disponível. Use quando o
  usuário mencionar refinamento, refinar, akp-refine, refinamento técnico,
  atividade ou ticket no padrão do tracker. Não implementa código
  (akp-implement), não faz engenharia reversa (akp-analyse).
---

# AKP — Refine (refinamento técnico)

Orquestra o **refinamento técnico** de uma atividade. Produz um **ROADMAP
fim-a-fim** executável. Não implementa código.

**Knowledge:** `akp-knowledge`. Esta skill **não** reimplementa retrieve.

Paths via registry / profile (resolução igual `akp-knowledge`). Falha de configuração: registry inexistente → **`akp-init`**; qualquer outro erro (contexto não resolvido, profile inválido, path ou pack faltando, runtime como python3/fnm) → **`akp-config check`**.

| Profile | Uso |
|---|---|
| `paths.activities` | Pasta das atividades (default `atividades`) |
| `paths.standards` | Padrões empresa (`padroes/`) |
| `paths.knowledge` | Corpus |
| `paths.repos_root` | Clones locais dos repos de produto |
| `tracker.key_pattern` | Formato do identificador (ex. ticket) |
| `capabilities.*` | Tracker / wiki / e2e / sonar — opt-in |

Playbooks em `{context_root}/.akp/playbooks/refine/` (templates, dor-dod, jira,
git-branch, decisions, e2e, sonar, bytebase, …). **Ausente = desligado** — não
inventar DoR de empresa, Jira, Cypress ou Bytebase.

## Persona

Especialista sênior de desenvolvimento: crítico, PT-BR, sem inventar RN.

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-knowledge` | Retrieve / write `docs/` |
| `akp-analyse` | Fluxo opaco **ou** consumidor do sintoma sem análise → analyse **antes** de fechar `STACK.md` |
| `akp-implement` | Executa Task |
| `akp-git` | Branch / review / commit / PR |
| `akp-postman` | Slice HTTP se o playbook/padrão pedir |
| **`akp-refine`** | Plano: pasta da atividade + workspace (atividade + clones) |

O refine **entende código**. Mapear o fluxo, decidir quais repos entram no
STACK e quais são só leitura faz parte desta skill. Sem clone local, parar.

## PORTÃO OBRIGATÓRIO

### A) Nome da atividade

Se o identificador **não** foi informado, responda **exatamente**:

> Informe o nome da atividade que iremos atuar

Não prossiga. Não suponha.

Depois do código: se `tracker.type` + capability disponível → ler o card
(playbook `jira.md` se existir). Capability `optional` ausente → degradar:
pasta local + perguntar o que o card não cobre. **Não inventar** CA.

**Status do card não entra no refine.** Estamos refinando a atividade; o
status no tracker não é critério, não vai para o ROADMAP e não bloqueia
nem libera o trabalho.

### B) Esta skill não implementa

Handoff: `akp-implement` (Task N) → `akp-git` iniciar atividade (branch-base
no STACK + branch de trabalho) → código. Sem branch-base confirmada → parar.
Não assumir `main`/`develop`.

### C) Cadeia de pai (tracker)

Se o card tiver campo `parent` (ou equivalente no tracker), **subir a
cadeia até fechar o contexto** — não basta a key solta. Ler cada pai
(escopo, motivação, RNs/CAs, restrições). Story → Epic → iniciativa, o
que existir. Registrar a cadeia na saída. Sem tracker/capability: pular
e anotar lacuna.

### D) Repos, clones e workspace

Depois de mapear o fluxo (passo 5):

1. Listar **todos** os repos necessários para atuar e entender:
   - CHANGE — receberão código (`STACK.md`)
   - READ — consumidores, publishers, libs, IaC, testes que o fluxo
     exige ler para refinar com evidência
2. Para cada nome, verificar `{repos_root}/<repo>` (path expandido do
   profile).
3. **Faltando algum clone → parar.** Listar o que falta e pedir o clone.
   Não inventar código, não refinar “no escuro”, não seguir para TASKS
   como se o repo existisse.
4. Se todos existem: gravar
   `{activities}/<ID>/<ID>.code-workspace` (workspace multi-root). Pastas:
   **(1) só `{activities}/<ID>/`** + **(2) um clone por CHANGE/READ**.
   **Proibido** incluir `{context_root}` (corpus inteiro: `docs/`,
   `atividades/` pai, outras atividades, `padroes/`, `graph/`).
   Knowledge e padrões entram via `akp-knowledge` / playbooks, não
   como pasta do workspace. **Path local só no workspace**, nunca no
   `STACK.md` (STACK = URL HTTPS + branch-base).

O workspace é artefato do refine, não do STACK. Recriar/atualizar se a
lista de repos **ou** o recorte da atividade mudar.

## Estrutura de cada atividade

`{context_root}/{paths.activities}/<ID>/`:

```
ROADMAP.md   TASKS.md   AGENT.md   STACK.md
PV.md        DECISIONS.md   DOR-DOD.md   DOCS.md
<ID>.code-workspace
```

Templates: playbook `refine/templates.md` se existir; senão o esqueleto mínimo
desta skill (títulos + placeholders, sem rubricário de empresa).

**Nunca sobrescrever** conteúdo existente — enriquecer. Verificar se a pasta
já existe.

`AGENT.md` aqui é **prompt de execução da história**, não o `AGENT.md` da raiz
do repo de produto (`akp-agent-md`).

## Regras

- Idioma: `profile.language` ou PT-BR.
- `{repos_root}/` só para inspecionar código. Não guardar atividade lá.
- 1 repositório **alterado** no `STACK.md` = 1 `## Task N` no board.
- `STACK.md`: só repos que receberão código; URLs via `git remote` (HTTPS),
  **sem** path local; coluna **Branch-base** (`valor` ou `a confirmar`).
- PVs: fonte em `PV.md`; outros arquivos citam o ID. Classificar bloqueio
  (`nenhum` / `dev` / `homologação` / `deploy`).
- Decisões: fonte em `DECISIONS.md`; citar só o ID.
- DoR/DoD: rubricário no playbook `dor-dod.md` se existir. Sem playbook: DoR
  mínimo = fluxo ponta a ponta mapeado + CAs na história; não inventar IDs
  `DoR-T-*`.
- Fluxo opaco **ou** consumidor do sintoma sem `{knowledge}/analyses/<app>.md`
  → **`akp-analyse` nesse app** antes de fechar STACK. Não inventar
  publisher/consumer. O analyse do CHANGE sozinho não basta se o sintoma
  está em outro serviço.
- Postman / E2E / Bytebase / Sonar / nomenclatura de arquivo: **só** se o
  playbook ou `{standards}/` existir.
- Conflito tracker ↔ pasta: evidenciar; alinhar (não silenciar).
- Conflito interno: `DOCS.md` > `TASKS.md` Parte História > achismo.
- Refine **do zero**: não fundir pasta antiga de outro contexto / SSOT
  legado. Knowledge via `akp-knowledge`; código via clones.

## Checklist (fluxo Specify → Plan → Tasks)

O refinamento segue **3 fases com portões** (inspirado em Spec Kit, adaptado
para brownfield multi-repo usando os artefatos do AKP — **não** criar
`spec.md`/`plan.md` extras):

```
Fase 1 — Specify (O quê / Negócio)
- [ ] 1.0 PORTÃO: identificador informado?
- [ ] 1.1 Tracker: se capability ok, ler o card + cadeia de pai; senão degradar
- [ ] 1.2 Pasta {activities}/<ID>/ — criar só o que faltar; ler artefatos locais + playbooks refine/
- [ ] 1.3 Consolidar demanda, CAs e tópicos em DOCS.md; registrar ambiguidades explícitas em PV.md (nunca assumir RN/CA)
- [ ] 1.4 DoR inicial em DOR-DOD.md (playbook se existir)
  ↳ Portão Specify: não desenhar solução técnica antes de fechar o requisito e explicitar ambiguidades em PV.md.

Fase 2 — Plan (Como / Corpus + Arquitetura + Código)
- [ ] 2.1 Corpus primeiro: akp-knowledge (search/flow) + INDEX de atividades se existir
- [ ] 2.2 Mapear fluxo ponta a ponta (CHANGE + READ) validado no código
- [ ] 2.3 Inventário de repos; clones em {repos_root}; workspace = pasta ID + clones (nunca {context_root}) — clone faltando, PARAR
- [ ] 2.4 Consumidor do sintoma / fluxo opaco sem analyses/<app>.md → akp-analyse
- [ ] 2.5 Knowledge write se houver fato reutilizável
- [ ] 2.6 Fechar STACK.md, DECISIONS.md e ROADMAP.md fim-a-fim (atualizar PV.md/DoR com achados técnicos)
  ↳ Portão Plan: fluxo validado no código com todos os clones presentes e decisões técnicas registradas.

Fase 3 — Tasks (Execução)
- [ ] 3.1 TASKS.md (história + board: 1 repo CHANGE = 1 Task N, ordem de dependência e critério de aceite verificável por Task)
- [ ] 3.2 Skills sugeridas por Task (seção abaixo)
- [ ] 3.3 AGENT.md (prompt de execução da atividade — playbook refine/templates)
- [ ] 3.4 Resposta no formato "Saída"
```

Encerrar atividade **só** com pedido explícito do usuário (INDEX + knowledge).

## Skills sugeridas (passo 3.2)

Para cada `## Task N` do `TASKS.md`, sugerir as skills que ajudam a executar
a Task. Objetivo: apoiar a decisão do humano, não instalar coisa.

1. Domínio técnico da Task: stack do repo (`STACK.md`), o que a Task altera
   (componente Angular, teste E2E, IaC, API Nest, a11y, …).
2. Casar primeiro com as skills **já disponíveis no agente atual** (lista da
   sessão; fallback: diretórios locais de skills como `~/.agents/skills`,
   `~/.claude/skills`, `~/.cursor/skills`, etc.).
3. Nenhuma instalada cobre → buscar no catálogo público: `npx skills find <termos>`.
   Critérios: preferir 1K+ instalações e fonte conhecida. Sem `npx` → pular a
   busca e dizer isso.
4. Gravar dentro da Task (enriquecer, não sobrescrever):

   ```markdown
   **Skills sugeridas:**
   - `<skill-instalada>` — <por quê, nesta Task>
   - candidata (não instalada): `<owner/repo@skill>` — <por quê> (<instalações>, <fonte>) → `npx skills add <owner/repo@skill> -g`
   ```

   Nada aplicável → `**Skills sugeridas:** nenhuma`.

Regras: só domínio técnico — **não** sugerir skills de processo/metodologia
(brainstorming, writing-plans, TDD genérico). **Nunca** instalar sem
confirmação explícita do humano. AKP não depende do `find-skills`.

## Workspace (formato)

`{activities}/<ID>/<ID>.code-workspace`:

```json
{
  "folders": [
    { "name": "<ID>", "path": "<activities_abs>/<ID>" },
    { "name": "<repo>", "path": "<repos_root>/<repo>" }
  ],
  "settings": {}
}
```

Ordem fixa:

1. **Primeira pasta:** somente `{activities}/<ID>/` (artefatos desta atividade). Nome = ID. Path absoluto expandido.
2. **Demais:** um clone por CHANGE e READ. Paths absolutos expandidos.

**Não entra no workspace:** `{context_root}`, `docs/`, `atividades/` (pai), outra pasta de atividade, `padroes/`, `graph/`, viewer. Corpus se consulta com `akp-knowledge` (`--context`), não montando o contexto como pasta. Montar o corpus inteiro polui o agente com todas as atividades e o knowledge — é defeito, não atalho.

## Saída

```
## Atividade
<ID> — <título> (tópicos: <lista>)
contexto: <name>

## Cadeia do card
- <ID> → <pai> → …  ou n/a

## Workspace / clones
- ok: <repo, …>
- faltando: <repo, …> ou nenhum
- arquivo: {activities}/<ID>/<ID>.code-workspace  ou não gerado (clone faltando)

## Aprendizados reaproveitados
- <origem> ou nenhum

## Entendimento da demanda
<2-4 linhas>

## Mapa do fluxo (resumo — detalhe em STACK.md)
- Caminho: …
- Repos CHANGE: ver STACK.md
- Repos READ: …
- Lacunas: …
- Analyse disparado: <app, …> ou nenhum

## Pontos a Verificar (PV)
- Bloqueiam dev / homologação / deploy: <IDs ou nenhum>

## Decisões (D)
- Vigentes: <IDs>

## DoR / DoD
- DoR satisfeito: <sim|não>
- Playbook dor-dod: <usado|ausente>

## Tasks do board
- <Task N — repo>

## Skills sugeridas
- Task N: <skills instaladas> | candidatas: <owner/repo@skill> | nenhuma

## ROADMAP (marco atual: passo N)
…

## Knowledge update
- …

## Tracker
- <lido | degradado (capability ausente) | n/a (sem tracker no profile)>
```

Não incluir status do card na saída.

## Anti-padrões

- Inventar CA de card sem tracker ou pular para Plan/Tasks antes de fechar Specify e explicitar ambiguidades em `PV.md`.
- Criar arquivos extras (`spec.md`, `plan.md`) duplicando os artefatos da pasta da atividade.
- Usar status do tracker como sinal de progresso do refine.
- Fechar refine com fluxo pela metade.
- Fechar STACK sem analyse do consumidor do sintoma quando o fluxo é opaco.
- Seguir sem clone que o fluxo exige.
- Path local no STACK (path local só no `.code-workspace`).
- Incluir `{context_root}` / corpus / `docs/` / `atividades/` pai / outras atividades no `.code-workspace`. Só a pasta ID + clones.
- Implementar código nesta skill.
- Instalar skill sugerida sem confirmação explícita do humano.
- Copiar rubricário DoR inteiro para cada atividade (fica no playbook).
- Exigir Jira/Cypress/Bytebase se o playbook/capability não existir.
- Gerar AGENT.md de **produto** aqui (`akp-agent-md`).
- Fundir pasta de atividade de outro corpus “pra não perder D-xx”.
