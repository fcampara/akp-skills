# Gate 0 — detectar o workspace (obrigatório)

Nunca assumir monorepo, package, runner de testes, hosting nem reviewers de outro projeto.

O overlay **pode** declarar `project: <slug>` (nome canónico do produto).
Sem esse campo, a Fase 4 pergunta. Não assumir CERC nem outro contexto.

## 1. Overlay do workspace

Procurar **nesta ordem**; ler o **primeiro** que existir (e só esse, salvo o overlay apontar para mais):

| Prioridade | Sinal |
|------------|--------|
| 1 | `<workspace>/.cursor/skills/bugfix-tdd/overlay.md` |
| 2 | `<workspace>/.claude/skills/bugfix-tdd/overlay.md` |
| 3 | `<workspace>/.agents/skills/bugfix-tdd/overlay.md` |
| 4 | Docs locais: `CONTRIBUTING`, `ARCHITECTURE`, `AGENT.md` na raiz, rules de bugfix/changelog |

Se **não** houver overlay: seguir só esta skill global. Não importar convenções Seagende/CERC/outro repo.

## 2. Memória de domínio

| Sinal | Acção |
|-------|--------|
| `AGENT.md` no módulo/rota tocado | Ler **antes** do fix |
| `specs/` ou `.specify/` | Cruzar FR com o sintoma se houver ligação |
| Playbooks em `.cursor/agents/reviewers/` (ou equivalente) | Só se o overlay/domínio o exigir |

## 3. Como corre o projeto

Anotar com evidência no workspace (package.json, Makefile, pyproject, cargo, go.mod):

- Gestor: pnpm / npm / yarn / bun / poetry / cargo / go / outro
- Node: `.nvmrc` → `engines` → Dockerfile (se stack Node)
- Scripts reais: `test`, `lint`, `tsc` / typecheck
- Apps tocadas (paths), não nomes inventados

## 4. Produção / logs

Só se o bug **pode** ser runtime/deploy:

- Overlay aponta hosting (Railway, k8s, Cloud Run, …) → seguir o ficheiro do overlay
- Sem overlay de logs → pedir ao operador o canal (log, trace, correlation id). Não inventar project/service IDs.

**Default:** datastores de produção são **read-only**. Sem DELETE/UPDATE/DROP/FLUSH salvo o operador pedir explicitamente.

## 5. Validação — quem corre o quê

| Evidência | Quem executa |
|-----------|----------------|
| Overlay/rules: `tsc`/`lint`/`validation` = operador | Agente **não** corre esses comandos |
| Sem essa regra | Agente pode correr typecheck/lint **só** se o operador pedir ou o cenário exigir e for barato |
| Testes do cenário | Agente corre (TDD) no package certo |
| Review bot (Bugbot, etc.) | Só se o operador pedir |

## 6. Excepção TDD (IaC / dashboards)

Skip TDD **só** se o overlay (ou o diff) for **apenas** IaC de observabilidade / dashboards sem runner (ex.: Grafana Terraform, JSON de dashboard Cloud). Sem overlay a dizer isso → **não** saltar TDD.

## 7. Saída obrigatória do Gate 0

```text
Overlay: <path ou nenhum>
AGENT módulo: <paths ou nenhum>
Apps/packages: <paths + names evidenciados>
Test runner: <comando real>
tsc/lint: <operador | agente-se-pedido | n/a>
Hosting/logs: <procedimento overlay ou nenhum>
Skip TDD IaC: <sim justificado | não>
Língua: <overlay / docs do repo / língua do usuário>
Projeto: <slug do overlay/contexto/repo ou perguntar>
```
