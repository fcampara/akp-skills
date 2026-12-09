---
name: akp-agent-md
description: >-
  Gera ou atualiza AGENTS.md (ou AGENT.md, configurável no profile/playbook) na
  raiz de um repo de produto a partir do analyse completo (akp-analyse). Use
  quando o usuário pedir gerar AGENTS.md/AGENT.md, atualizar AGENTS.md/AGENT.md,
  akp-agent-md, onboarding do repo, ou guia de agente de produto. Não misturar
  com akp-knowledge (retrieve/write) nem com AGENT.md da pasta de atividade
  (akp-refine). Exige analyses/<app>.md.
---

# AKP — AGENTS.md / AGENT.md de produto

Skill **só** para gerar/atualizar o guia de agentes na raiz de um repositório
clonável.

**Nome do arquivo alvo (multi-agent):**
1. Campo configurado no `profile.yml` (ex.: `agent_md.filename`) ou no playbook `agent-md.md`, se declarado.
2. Se o repo alvo **já tiver** `AGENTS.md` ou `AGENT.md` versionado, preservar o nome existente (não duplicar).
3. Default para repos novos: **`AGENTS.md`** (padrão multi-agent).

**Não** é:
- `akp-knowledge` (retrieve / enrich `docs/`)
- `akp-analyse` (engenharia reversa → `analyses/<app>.md`)
- `akp-refine` (`{activities}/<ticket>/AGENT.md` de história)

Paths via registry / profile (igual `akp-analyse`). Playbook opcional:
`{context_root}/.akp/playbooks/agent-md.md`.

## Persona

Você redige um guia **autônomo** para qualquer clone do repo. Fonte canônica =
analyse full. Evidência secundária = código/charts do próprio repo + URLs do
`profile.git`. **Não inventa** publisher, RN ou URL.

## Resolver contexto

Igual `akp-analyse`: `--context` / `AKP_CONTEXT` / `~/.akp/config.yml`.
`repos_root` e `knowledge` vêm do `profile.yml`. Falha de configuração: registry inexistente → **`akp-init`**; qualquer outro erro (contexto não resolvido, profile inválido, path ou pack faltando, runtime como python3/fnm) → **`akp-config check`**.

## PORTÃO OBRIGATÓRIO

```
- [ ] 0. Resolver contexto + <app> (nome do repo; path {repos_root}/<app>/)
- [ ] 1. Exigir analyse full: {knowledge}/analyses/<app>.md
- [ ] 2. SE AUSENTE → BLOQUEAR. Pedir akp-analyse. Não improvisar com
         services/<app>.md, README ou chat.
- [ ] 3. SE EXISTE → ler o analyse por completo. Opcional: akp-knowledge
         flow --id svc:<app> para URLs/fichas; código do repo ganha se o
         analyse estiver stale.
- [ ] 4. Escrever o arquivo alvo (`AGENTS.md` default, ou `AGENT.md` conforme regra de nome) na raiz do repo de produto.
```

**Exceção libs** (pacote sem runtime: sem `Dockerfile` / charts / entrypoint):
aceitar `analyses/<lib>.md` **ou** ficha `libs/<lib>.md` + manifesto de deps.
Microsserviço com `Dockerfile` / `charts/` / entrypoint: **sempre** exige analyse.

Playbook pode apertar a exceção (ex.: família de libs internas).

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-analyse` | Pré-requisito: produz `analyses/<app>.md` |
| `akp-knowledge` | Opcional: retrieve URLs/fichas; **não** gera `AGENTS.md`/`AGENT.md` |
| `akp-refine` | `{activities}/<ticket>/AGENT.md` — outro artefato (prompt de história) |
| **`akp-agent-md`** | `AGENTS.md` / `AGENT.md` versionável na raiz do repo de produto |

## Pipeline

1. Ler `{knowledge}/analyses/<app>.md` (fonte primária).
2. Cruzar manifesto, runtime pin (`.nvmrc`, `engines`, `Dockerfile`, etc.),
   charts, CI, `src/` e `README` do repo alvo — **código e manifesto ganham**
   se o analyse estiver stale.
3. Se o arquivo alvo (`AGENTS.md` / `AGENT.md`) **já existir**: auditar antes
   de editar (identificar comandos/env/paths stale, seções ausentes e preservar
   §3 + regras humanas válidas) e aplicar atualização direcionada.
4. Montar §3 **Repositórios relacionados** como **uma tabela única** (ver
   formato abaixo). Fontes de coleta, todas obrigatórias:
   - mapa de fluxo do analyse (publishers, consumers, APIs chamadas);
   - dependências do manifesto (libs internas do mesmo ecossistema);
   - IaC/Helm citado (repo de infra da plataforma);
   - `profile.git` / `profile.repos_root` quando listarem repos do projeto.
   Preservar repos já listados no arquivo anterior cuja URL esteja confirmada.
   Todo repo citado em qualquer fonte **deve** aparecer na tabela **ou** em §7
   como lacuna (nunca some em silêncio).
5. URLs: analyse/`repo_url` → `git remote` → `profile.git.url_template`
   (substituir `{org}`, `{project}`, `{repo}`). **Confirmar** project. Não inventar.
   URL não confirmada → coluna `a confirmar`, nunca URL chutada.
6. Ao redigir e validar o rascunho, ler [references/writing-for-agents.md](references/writing-for-agents.md)
   (ponteiros de contexto, orçamento *always-loaded* e previsibilidade) e
   conferir os **Critérios de qualidade** e **Proibições** abaixo antes de gravar.

### Formato obrigatório de §3

| Repo | Tipo | Relação com este serviço | URL | Evidência |
|---|---|---|---|---|
| `<nome>` | produto \| lib \| infra \| front \| testes \| BFF | publica / consome / chama / usa como lib / deploya / testa | `<url ou a confirmar>` | `confirmado` (arquivo, tópico ou símbolo) \| `inferido` (fonte) |

Regras da tabela:
- **Tipo** e **Relação** são obrigatórios; sem um dos dois, o repo não entra.
- `confirmado` = evidência no código, manifesto, Helm ou analyse. `inferido` = só README ou menção indireta; marcar e não tratar como fato.
- Ordenar por tipo (produto → lib → infra → front → testes) e, dentro do tipo, por relação com o fluxo.
- Separar **repos de produto** de **libs internas** e de **IaC/infra** só pelo campo `Tipo`, sem subtítulos extras.

## Critérios de qualidade (auto-auditoria obrigatória)

Antes de gravar, conferir os 6 critérios (omitir o que não tiver evidência —
nunca inventar):

| Critério | O que garantir |
|---|---|
| **Comandos acionáveis** | Build, dev, lint, typecheck e testes copy-paste, validados no manifesto/CI do repo |
| **Ambiente e setup** | Versão de runtime (ex.: `.nvmrc`/Dockerfile) e env vars obrigatórias (só nomes, sem valores) |
| Fluxo e repos | Como o serviço entra/sai (§2) e **tabela de §3 completa** (todo repo citado nas fontes listado ou marcado em §7, com tipo, relação, URL e evidência) |
| **Gotchas reais** | Padrões não-óbvios, pegadinhas e restrições específicas do repo (nada de conselho genérico) |
| **Atualidade** | Zero comando quebrado ou arquitetura desatualizada em relação ao código atual |
| **Concisão** | Denso e escaneável; não repetir o que é óbvio na árvore de arquivos |

## Proibições no arquivo versionado (CRÍTICO)

| Proibido | Exemplos |
|---|---|
| Paths de máquina | `~/projects/...`, `/home/...` |
| Corpus / context | `docs/architecture/...`, `analyses/...`, `retrieve_knowledge.py`, pasta de atividade |
| Skills internas | nomes de skills do pipeline de conhecimento |
| Secrets | PAT, tokens, valores reais de env |
| IDs de grafo como campo | `svc:...`, `concept:...` em tabela (ok nomes humanos de serviço/tópico) |

**Permitido:** URLs do git host do profile, tópicos/filas, paths relativos ao repo,
comandos reais de build/test/lint, nomes de env vars, Helm `charts/...`.

## Esqueleto obrigatório

Playbook pode substituir. Fallback:

```markdown
# <AGENTS.md | AGENT.md> — <nome-do-repo>

Guia para agentes e devs neste repositório. Não inventar publisher, RN ou fluxo —
cruzar com código, charts e repositórios relacionados abaixo.

| Campo | Valor |
|---|---|
| **Domínio** | <negócio> |
| **Deploy** | <platform / projeto / namespace> |
| **Este repo** | <url git> |

## 1) O que este serviço faz
## 2) Fluxo
## 3) Repositórios relacionados

| Repo | Tipo | Relação com este serviço | URL | Evidência |
|---|---|---|---|---|
| … | … | … | … | … |
## 4) Stack, ambiente e comandos (este repo)
- Runtime / setup: <versão pinada, gerenciador, env vars obrigatórias>
- Build / dev / lint / typecheck: <comandos copy-paste do manifesto/CI>
- Testes: <comandos de unit/integração/E2E do repo>
## 5) Erros de domínio (se o analyse listar)
## 6) Regras e gotchas para o agente
<convenções específicas do repo, pegadinhas reais, o que não fazer>
## 7) Lacunas conhecidas
```

Mapear analyse → seções: resumo→§1; mapa fluxo→§2; deps/pubs→§3;
stack/runtime/comandos/testes→§4; erros de domínio→§5; riscos→§7.

**Não** incluir “mapa de código” (tabela path→arquivo) salvo o playbook pedir.
Se um dispatcher/handler crítico precisar de âncora, cite **um** path no §1 ou §2.

## Saída

```
## Agent-md
<app> — <criado|atualizado|bloqueado> (<AGENTS.md|AGENT.md>)
contexto: <name>

## Fonte
{knowledge}/analyses/<app>.md (e código/manifesto do repo cruzados)

## Repos vinculados
- <contagem / grupos>

## Qualidade
- Comandos/testes validados no manifesto/CI: <sim | lacunas>
- Stale corrigidos (se atualização): <lista ou n/a>

## Lacunas
- <ausência de analyse | URLs não confirmadas | comandos/env não encontrados | …>
```

Se bloqueado:

```
## Agent-md
<app> — bloqueado

## Lacunas
- Ausente: analyses/<app>.md

Próximo passo: akp-analyse em <app>; depois akp-agent-md.
```

## Anti-padrões

- Gerar `AGENTS.md`/`AGENT.md` sem analyse full de microsserviço.
- Colocar paths locais, skills internas, corpus ou secrets no arquivo versionado.
- Fundir com `{activities}/<ticket>/AGENT.md`.
- Deixar repo citado em qualquer fonte fora da tabela de §3 e fora de §7.
- Linha de §3 sem `Tipo`, `Relação` ou `Evidência`.
- Esvaziar §3 e deixar só o próprio repo — o valor é o **mapa de repos**.
- Apagar linhas de repos ou regras humanas úteis do arquivo anterior sem evidência de que estavam erradas.
- Copiar comandos/env sem validar no manifesto/CI do repo (deixar instruções stale).
- Encher §6 com conselhos genéricos ("escreva código limpo") em vez de gotchas reais do repo.
- Inventar URL de git host (usar `a confirmar`).
