---
name: akp-refine
description: >-
  Conduz o refinamento técnico de uma atividade: TASKS/STACK/ROADMAP/AGENT,
  DoR/DoD, PV/DECISIONS e stress-test (grilling) de ambiguidades. Consulta
  corpus via akp-knowledge e histórico de atividades antes de perguntar ao
  humano. Tracker (Jira etc.) só se o profile declarar capability e ela estiver
  disponível. Use quando o usuário mencionar refinamento, refinar, akp-refine,
  refinamento técnico, atividade, ticket no padrão do tracker, estressar/grill
  de um refinamento, "grill me", "me grelha" ou "estressa esse plano" (modo sob
  demanda, também sem atividade). Não implementa código (akp-implement), não faz
  engenharia reversa (akp-analyse).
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
| `akp-analyse` | Serviço do card sem análise → linha `Sem análise:` no TASKS.md; a análise vira Task do dev ("Mapa sob demanda" do `akp-analyse`). O refine lê o código, não grava a análise |
| `akp-implement` | Executa Task |
| `akp-git` | Branch / review / commit / PR |
| `akp-postman` | Slice HTTP se o playbook/padrão pedir |
| **`akp-refine`** | Plano: pasta da atividade + workspace (atividade + clones) |

O refine **entende código**. Mapear o fluxo, decidir quais repos entram no
STACK e quais são só leitura faz parte desta skill. Sem clone local: clonar
só leitura conforme `policies.clone_readonly`; sem permissão ou sem acesso,
parar.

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
no STACK + branch de trabalho a partir de `origin/<base>` atualizado) →
código. Sem branch-base confirmada → parar. Não assumir `main`/`develop`.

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
3. **Faltando algum clone:** clonar só leitura se `policies.clone_readonly`
   for `card_aprovado` (o ok para começar o refinamento conta como card
   aprovado); senão, ou sem acesso, **parar**, listar o que falta e pedir o
   clone. Não inventar código, não refinar “no escuro”, não seguir para
   TASKS como se o repo existisse.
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

Aprovações no `AGENT.md`: não repetir nem endurecer as regras de ok (push,
MR, merge, publicação, Jira). Escrever só "aprovações: `policies` do profile
e gitflow do repo". Trava a mais só por decisão do humano, citada com as
palavras dele e a data, no `DECISIONS.md`. Trava sem essa citação não vale e
quem a encontra segue o `policies`.

## Regras

- Idioma: `profile.language` ou PT-BR.
- `{repos_root}/` só para inspecionar código. Não guardar atividade lá.
- 1 repositório **alterado** no `STACK.md` = 1 `## Task N` no board.
- `STACK.md`: só repos que receberão código; URLs via `git remote` (HTTPS),
  **sem** path local; coluna **Branch-base** obrigatória em **todo** repo
  (`valor` ou `a confirmar`; nunca vazia).
- Branch-base — fonte, nesta ordem: ficha do repo no knowledge
  (`services/<app>.md`: `branch_base` no frontmatter ou seção Gitflow) →
  gitflow do repo (`{standards}/gitflow/<repo>.md` / playbook `git/gitflow.md`)
  → nenhuma = **perguntar** e gravar `a confirmar` até a resposta. Nunca
  adivinhar (`main`/`develop`/`origin/HEAD` não são prova).
- Branch-base **descoberta** (resposta do humano ou evidência nova) → gravar
  no `STACK.md` **e** na ficha do repo via `akp-knowledge` (frontmatter
  `branch_base`), para a próxima atividade não perguntar de novo.
- PVs: fonte em `PV.md`; outros arquivos citam o ID. Classificar bloqueio
  (`nenhum` / `dev` / `homologação` / `deploy`).
- Decisões: fonte em `DECISIONS.md`; citar só o ID.
- DoR/DoD: rubricário no playbook `dor-dod.md` se existir. Sem playbook: DoR
  mínimo = fluxo ponta a ponta mapeado + CAs na história; não inventar IDs
  `DoR-T-*`.
- Fluxo opaco **ou** consumidor do sintoma sem `{knowledge}/analyses/<app>.md`
  → ler o código desse app (sub-agente só leitura) antes de fechar STACK e
  listar o app em `Sem análise:` no TASKS.md; a análise gravada no corpus é
  Task do dev ("Mapa sob demanda" do `akp-analyse`). Não inventar
  publisher/consumer. Ler só o CHANGE não basta se o sintoma está em outro
  serviço.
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
- [ ] 1.3 Consolidar demanda, CAs e tópicos em DOCS.md; registrar ambiguidades explícitas em PV.md (nunca assumir RN/CA). Se o requisito estiver raso demais para mapear o fluxo, fazer mini-rodada de Grilling após checar conceitos no akp-knowledge
- [ ] 1.4 DoR inicial em DOR-DOD.md (playbook se existir)
  ↳ Portão Specify: não desenhar solução técnica antes de fechar o requisito e explicitar ambiguidades em PV.md.

Fase 2 — Plan (Como / Corpus + Arquitetura + Código)
- [ ] 2.1 Corpus primeiro: akp-knowledge (search/flow) + INDEX/histórico de atividades relacionadas se existir (pode rodar em sub-agent de pesquisa em paralelo com 2.2)
- [ ] 2.2 Mapear fluxo ponta a ponta (CHANGE + READ) validado no código (se 2+ repos, despachar 1 sub-agent somente leitura por repo — seção abaixo)
- [ ] 2.3 Inventário de repos; clones em {repos_root}; workspace = pasta ID + clones (nunca {context_root}) — clone faltando: `policies.clone_readonly`; sem permissão ou acesso, PARAR
- [ ] 2.4 Serviço do card sem análise (falta analyses/<app>.md ou a ficha services/; consumidor do sintoma, fluxo opaco, contrato consumido): ler o código e listar em `Sem análise:`; não gravar a análise
- [ ] 2.5 Grilling (seção abaixo): auto-resolver fatos com corpus/atividades/código; perguntar o que sobrar em rodadas de frontier (com escape hatch)
- [ ] 2.6 Knowledge write se houver fato reutilizável
- [ ] 2.7 Fechar STACK.md, DECISIONS.md e ROADMAP.md fim-a-fim (atualizar PV.md/DoR com achados e decisões do Grilling)
  ↳ Portão Plan: fluxo validado no código com todos os clones CHANGE/READ presentes, serviços sem análise listados em `Sem análise:`, ambiguidades críticas estressadas e decisões técnicas registradas.

Fase 3 — Tasks (Execução)
- [ ] 3.1 TASKS.md (história + board: 1 repo CHANGE = 1 Task N, ordem de dependência e critério de aceite verificável por Task); linha final `Sem análise: <serviços | nenhum>` (nunca omitida)
- [ ] 3.2 Skills sugeridas por Task (seção abaixo)
- [ ] 3.3 AGENT.md (prompt de execução da atividade — playbook refine/templates)
- [ ] 3.4 Resposta no formato "Saída"
```

Encerrar atividade **só** com pedido explícito do usuário (INDEX + knowledge).

## Pesquisa com sub-agentes (passos 2.1–2.5)

Para manter a janela do agente principal limpa para arquitetura e Grilling,
delegar a **busca de fatos** (somente leitura) para sub-agentes com contexto
novo sempre que a atividade tocar 2+ repos ou exigir cruzar corpus + código, e
durante o Grilling quando surgir fato novo a checar.

- **Divisão em paralelo (read-only):**
  - *Corpus & histórico:* executa `akp-knowledge` (`search`/`flow`) + lê `INDEX`
    e atividades relacionadas; devolve fatos, `D-xx` anteriores e lacunas.
  - *Código (1 por repo `CHANGE`/`READ`):* mapeia entrypoints, contratos,
    publishers/consumers, testes e pontos de alteração com evidência `arquivo:linha`.
- **Contrato de retorno (enxuto):** cada sub-agente devolve apenas:
  1. Fatos encontrados com fonte (`arquivo:linha` ou path do corpus);
  2. Lacunas (o que não existe ou não ficou provado);
  3. Sinais de fluxo opaco (candidato a `Sem análise:`).
  **Proibido** devolver dumps inteiros de arquivos.
- **Papel do agente principal:** consolidar os achados, validar clones, montar
  a linha `Sem análise:`, conduzir o Grilling com o humano e gravar os artefatos.
- **Degradação graciosa (multi-agent):** se o agente atual não suportar
  sub-agentes, executar a mesma divisão sequencialmente mantendo o mesmo
  resumo enxuto.

## Grilling (stress-test de PVs e decisões)

Origem: adaptação de `grilling` e `grill-me` (mattpocock/skills, MIT, ver
`skills/recommended.yml`). O AKP mantém o método (árvore de decisões, uma
recomendação por pergunta, fatos buscados antes de perguntar) e troca o destino:
o que fecha vai para os arquivos da atividade, nunca para glossário ou ADR à parte.

Sempre que restarem ambiguidades de requisito/RN, trade-offs de arquitetura ou
lacunas técnicas após o levantamento de evidências (passo 2.5), conduzir uma
entrevista estruturada antes de congelar `STACK.md`, `DECISIONS.md` e
`ROADMAP.md`. Também pode ser acionado sob demanda sobre uma atividade já
existente em `{activities}/<ID>/`.

Modelo: **árvore de decisões** trabalhada em **rodadas de frontier**. O frontier
é o conjunto de decisões cujos pré-requisitos já estão resolvidos — perguntas
que dá para fazer agora sem chutar respostas ainda não ouvidas.

1. **Fatos são do agente, decisões são do humano.** Antes de perguntar, para
   cada dúvida verificar nesta ordem:
   - `akp-knowledge` (`search` / `flow`: conceitos, serviços, análises, regras já documentadas);
   - histórico de atividades (`INDEX` / pastas de atividades relacionadas no mesmo contexto);
   - código dos clones (`CHANGE` / `READ`) — a partir do passo 2.5 (na mini-rodada do Specify/1.3, usar apenas `akp-knowledge` + histórico de atividades).
   Se o fato exigir varredura de código/arquivos, despachar **sub-agente com contexto novo** para encontrá-lo. Nunca pedir ao humano um fato que pode ser buscado.
   O que for respondido com evidência registra-se direto com a fonte (e marca-se para `knowledge write` se for reutilizável).
2. **Rodadas de frontier:** cada rodada faz **todas** as perguntas do frontier, numeradas. Formato:
   - `❓ **Q<n>** - **<título>**: <corpo da pergunta; pode ter múltiplas opções>`
   - `➡️ <resposta recomendada>`
   - Redigir cada pergunta de modo que "sim" aceite a recomendação.
   - Incluir, quando couber, o que já foi apurado no corpus/atividades/código e o trade-off curto da recomendação.
   Depois da rodada, **esperar as respostas**. Cada resposta reconfigura a árvore: recalcular o frontier e seguir. Pergunta que depende de outra ainda aberta vai para rodada posterior.
3. **Persistência (sem criar arquivo extra):**
   - Decisão fechada pelo humano → registrar `D-xx` em `DECISIONS.md` (ou marcar
     `PV-xx` como resolvido em `PV.md`) e seguir para os ramos dependentes.
   - Depende de terceiro (PO, outro time, infra) → manter em `PV.md` com
     classificação de bloqueio (`nenhum` / `dev` / `homologação` / `deploy`) e
     responsável/próximo passo.
4. **Perguntas não grilláveis:** se a resposta só sai ao reagir a algo concreto
   (ex.: layout, forma de interação, desempenho de uma lib), parar de perguntar e
   abrir um `PV-xx` com bloqueio `dev` e uma `## Task 0 (spike)` no `TASKS.md`
   para o tech-lead (skill `prototype`, se instalada): código descartável, fora
   da branch da entrega, com a pergunta e o critério de resposta escritos. Voltar
   ao Grilling com a resposta em uma linha no `PV.md`.
5. **Parada e confirmação:** o Grilling termina quando o frontier está vazio —
   todos os ramos visitados, todos os fatos buscados, nada assumido em silêncio.
   Não agir sobre o resultado (congelar `STACK.md`/`DECISIONS.md`/`ROADMAP.md`)
   antes de o humano confirmar o entendimento compartilhado. Não estressar
   microdetalhes de implementação (pertencem ao `akp-implement`).
   Fluxo com 3+ serviços ou mudança de arquitetura: oferecer um diagrama para a
   confirmação (skill `archify`, se instalada; senão Mermaid na resposta). O
   arquivo gerado fica fora de `{activities}/<ID>/` e não é publicado.
6. **Escape hatch:** se o humano pedir para seguir antes ("segue com o que temos",
   "pode fechar o plano"), registrar o que ficou aberto em `PV.md` com o nível
   de bloqueio e avançar sem travar o fluxo.
7. **Papel do humano:** o humano dirige o escopo. Responder "não sei" é resposta
   válida, e o agente deve tratá-la como pendência, não como preenchimento. Se as
   respostas forem só "concordo" sem discordância, sinalizar isso antes de fechar.
8. **Modo sob demanda (`grill me`):** o humano pede para estressar um plano,
   ideia ou design sem passar pelas fases.
   - Sem atividade: as mesmas regras 1–7, tudo na conversa, nenhum arquivo
     criado; no fim, resumo das decisões e do que ficou aberto. Se virar
     trabalho, oferecer abrir a atividade e levar o resumo como entrada do 1.0.
   - Com atividade (`{activities}/<ID>/` existe): persistir como no item 3.

## Skills sugeridas (passo 3.2)

Para cada `## Task N` do `TASKS.md`, sugerir as skills que ajudam a executar
a Task. Objetivo: apoiar a decisão do humano, não instalar coisa.

1. Domínio técnico da Task: stack do repo (`STACK.md`), o que a Task altera
   (componente Angular, teste E2E, IaC, API Nest, a11y, …).
2. Casar primeiro com as skills **já disponíveis no agente atual** (lista da
   sessão; fallback: diretórios locais de skills como `~/.agents/skills`,
   `~/.claude/skills`, `~/.cursor/skills`, etc.). Atalhos do catálogo do AKP
   (instaladas pelo papel quando o contexto usa o catálogo):
   - tela, componente, estado visual → `impeccable`, `frontend-design`;
   - comportamento novo ou corrigido → `tdd`;
   - auth, sessão, segredo, upload, URL no servidor → `security-review`;
   - mudança de arquitetura ou acoplamento → `archify`;
   - landing, cadastro, onboarding, texto de conversão (contexto com
     marketing ligado) → `product-marketing`, `copywriting`, `cro`, `signup`, `onboarding`.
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
(brainstorming, writing-plans). `tdd` e `prototype` já vêm pelo papel; citar
só quando a Task pede (comportamento a provar, spike). **Nunca** instalar sem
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
- Sem análise (linha do TASKS.md): <app, …> ou nenhum

## Pontos a Verificar (PV)
- Resolvidos (evidência / Grilling): <IDs ou nenhum>
- Abertos (bloqueiam dev / homologação / deploy): <IDs ou nenhum>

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
- Perguntar ao humano o que já está respondido no corpus (`akp-knowledge`), no histórico de atividades ou no código dos clones.
- Perguntar ao humano um fato que pode ser buscado (corpus, histórico, código via sub-agente).
- Fazer perguntas sem recomendação ou formuladas de modo que "sim" não aceite a recomendação.
- Dar por encerrado o Grilling, ou congelar STACK/DECISIONS/ROADMAP, sem confirmação do humano.
- Criar arquivos extras (`spec.md`, `plan.md`, `grill.md`) duplicando os artefatos da pasta da atividade.
- Usar status do tracker como sinal de progresso do refine.
- Fechar refine com fluxo pela metade.
- Fechar STACK sem ler o código do consumidor do sintoma quando o fluxo é opaco.
- Gravar análise no corpus no refine (é Task do dev) ou omitir a linha `Sem análise:`.
- Seguir sem clone que o fluxo exige.
- Path local no STACK (path local só no `.code-workspace`).
- Repo no STACK sem Branch-base, ou base descoberta e não gravada na ficha do repo.
- Incluir `{context_root}` / corpus / `docs/` / `atividades/` pai / outras atividades no `.code-workspace`. Só a pasta ID + clones.
- Implementar código nesta skill.
- Instalar skill sugerida sem confirmação explícita do humano.
- Copiar rubricário DoR inteiro para cada atividade (fica no playbook).
- Exigir Jira/Cypress/Bytebase se o playbook/capability não existir.
- Gerar AGENT.md de **produto** aqui (`akp-agent-md`).
- Fundir pasta de atividade de outro corpus “pra não perder D-xx”.
