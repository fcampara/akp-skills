---
name: akp-agent-md
description: >-
  Gera ou atualiza AGENT.md na raiz de um repo de produto a partir do analyse
  completo (akp-analyse). Use quando o usuário pedir gerar AGENT.md, atualizar
  AGENT.md, akp-agent-md, onboarding do repo, ou AGENT.md de produto. Não
  misturar com akp-knowledge (retrieve/write) nem com AGENT.md da pasta de
  atividade (akp-refine). Exige analyses/<app>.md.
---

# AKP — AGENT.md de produto

Skill **só** para gerar/atualizar `AGENT.md` na raiz de um repositório clonável.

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
- [ ] 4. Escrever AGENT.md na raiz do repo de produto.
```

**Exceção libs** (pacote sem runtime: sem `Dockerfile` / charts / entrypoint):
aceitar `analyses/<lib>.md` **ou** ficha `libs/<lib>.md` + manifesto de deps.
Microsserviço com `Dockerfile` / `charts/` / entrypoint: **sempre** exige analyse.

Playbook pode apertar a exceção (ex.: família de libs internas).

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-analyse` | Pré-requisito: produz `analyses/<app>.md` |
| `akp-knowledge` | Opcional: retrieve URLs/fichas; **não** gera AGENT.md |
| `akp-refine` | `{activities}/<ticket>/AGENT.md` — outro artefato |
| **`akp-agent-md`** | `AGENT.md` versionável no repo de produto |

## Pipeline

1. Ler `{knowledge}/analyses/<app>.md` (fonte primária).
2. Cruzar manifesto, runtime pin, charts, src, README do repo alvo.
3. Montar §3 **Repositórios relacionados** a partir do mapa de fluxo do analyse
   + deps do manifesto + IaC citado. Se já existir `AGENT.md`, **preservar**
   repos vinculados úteis cuja URL esteja confirmada.
4. URLs: analyse/`repo_url` → `git remote` → `profile.git.url_template`
   (substituir `{org}`, `{project}`, `{repo}`). **Confirmar** project. Não inventar.
5. Escrever artefato sem as proibições abaixo.

## Proibições no `AGENT.md` versionado (CRÍTICO)

| Proibido | Exemplos |
|---|---|
| Paths de máquina | `~/projects/...`, `/home/...` |
| Corpus / context | `docs/architecture/...`, `analyses/...`, `retrieve_knowledge.py`, pasta de atividade |
| Skills internas | nomes de skills do pipeline de conhecimento |
| Secrets | PAT, tokens |
| IDs de grafo como campo | `svc:...`, `concept:...` em tabela (ok nomes humanos de serviço/tópico) |

**Permitido:** URLs do git host do profile, tópicos/filas, paths relativos ao repo,
comandos de build, Helm `charts/...`.

## Esqueleto obrigatório

Playbook pode substituir. Fallback:

```markdown
# AGENT.md — <nome-do-repo>

Guia para agentes/devs neste repositório. Não inventar publisher, RN ou fluxo —
cruzar com código, charts e repositórios relacionados abaixo.

| Campo | Valor |
|---|---|
| **Domínio** | <negócio> |
| **Namespace** | <`deploy_namespace` do analyse — obrigatório se houver K8s; senão n/a> |
| **Deploy** | <platform / env / cluster se o analyse tiver> |
| **Este repo** | <url git> |

## 1) O que este serviço faz
## 2) Fluxo
## 3) Repositórios relacionados
### Domínio …
### Pipeline / entrada …
### Libs …
### Infra e testes …
## 4) Stack e comandos (este repo)
## 5) Erros de domínio (se o analyse listar)
## 6) Regras para o agente
## 7) Lacunas conhecidas
```

Mapear analyse → seções: resumo→§1; mapa fluxo→§2; deps/pubs→§3; stack→§4;
erros de domínio→§5; riscos→§7.

**Não** incluir “mapa de código” (tabela path→arquivo) salvo o playbook pedir.
Se um dispatcher/handler crítico precisar de âncora, cite **um** path no §1 ou §2.

## Saída

```
## Agent-md
<app> — <criado|atualizado|bloqueado>
contexto: <name>

## Fonte
{knowledge}/analyses/<app>.md (e código do repo se cruzado)

## Repos vinculados
- <contagem / grupos>

## Lacunas
- <ausência de analyse | URLs não confirmadas | …>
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

- Gerar AGENT.md sem analyse full de microsserviço.
- Colocar paths/skills/corpus no arquivo versionado.
- Fundir com `{activities}/<ticket>/AGENT.md`.
- Esvaziar §3 e deixar só o próprio repo — o valor é o **mapa de repos**.
- Apagar tabelas de repos do AGENT anterior sem evidência de que estavam erradas.
- Inventar URL de git host.
- Omitir **Namespace** no AGENT.md se o analyse tiver `deploy_namespace`.
