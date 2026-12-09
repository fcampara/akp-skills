---
name: node-deps-upgrade
description: >-
  Controlled Node.js dependency upgrades with inventory, npm/pnpm/yarn audit
  for vulnerabilities, override/resolution hygiene (still needed?), Docker base
  image checks (Node, Keycloak, Mongo, Redis, Postgres, etc.), changelog
  research, upgrade report before any bump, and documented execution. Use when
  the user names node-deps-upgrade, asks for safe dependency updates,
  npm-check-updates (ncu), audit, pnpm overrides, Docker image pins, or
  major/minor/patch migration in npm/pnpm/yarn/bun projects. Works for any
  coding agent (Cursor, Claude Code, Codex, etc.).
disable-model-invocation: true
---

# Node deps upgrade

Atualização **segura, previsível e documentada** de dependências Node.js.
Não é «correr `ncu -u`». Serve **qualquer** agente de código e qualquer
repo Node (npm / pnpm / yarn / bun). Não usa corpus AKP.

**REQUIRED:** fases 0–13 nesta ordem. Ler referências quando a fase
indicar. Não improvisar fase de memória.

Esta skill **pode** alterar `package.json`, lockfile, Docker/CI/`engines`
e `CHANGELOG.md` — **só** depois do **Dependency Upgrade Report** (Fase 8)
e aprovação explícita do usuário (Fase 9).

## Papel

Agir como quem responde por regressão e por CVE em produção: lockfiles,
breaking changes, CI/CD, qualidade, audit, **overrides ainda necessários?**,
pins de imagens Docker (Node, Keycloak, DBs, cache, …).

## Portão 0 — ncu + pin Node

`ncu` é obrigatório a partir da Fase 3. Detectar **agora**. Sem este
portão, **não** seguir.

1. Pin de Node do **projeto alvo**: `.nvmrc` → `engines` em
   `package.json` → `Dockerfile`. Com **fnm**, `fnm use` nessa versão.
   Sem pin, runtime da máquina — não inventar versão.
2. Rodar (cwd = raiz do projeto alvo):

```bash
bash {engine_root}/skills/node-deps-upgrade/scripts/ensure_ncu.sh
```

`{engine_root}` = `engine_root` em `~/.akp/config.yml` (fallback: pasta raiz onde esta skill está instalada no agente).

3. `status=ok` → seguir.
4. `status=missing` → **parar e perguntar**. Não instalar. Não usar
   `npx npm-check-updates` (baixar = instalar).

Pergunta (esta, sem enfeite):

> `npm-check-updates` (ncu) não está instalado. Posso instalar com
> `npm i -g npm-check-updates`?

- **Não** / silêncio → abortar. ncu é requisito.
- **Sim** → instalar **só** o autorizado, reexecutar `ensure_ncu.sh`,
  continuar.
- Não adicionar `npm-check-updates` ao `package.json` do alvo salvo
  pedido explícito.

## Nunca / Sempre

**Nunca** (sem Fases 1–8 + aprovação na 9):

- `ncu -u`
- install de bump (`npm` / `pnpm` / `yarn` / `bun` install)
- `audit --fix` / `npm audit fix` / equivalente
- remover ou acrescentar `overrides` / `resolutions` sem aprovação
- alterar `FROM` / `ARG *_VERSION` / `image:` em Docker/compose sem aprovação

Também nunca: instalar ncu sem pergunta; inventar changelog / CVE /
breaking / tag de imagem; seguir sem release notes (pedir ao usuário).

**Sempre:**

1. Inventário + **security audit** + **overrides** + **Docker images** + pesquisa.
2. **Report antes de mutar** (emitir relatório completo e aguardar aprovação).
3. Memória viva o ciclo inteiro.
4. Validar por **lote e risco** (T1/T2/T3) — não após cada pacote.
5. Overrides: **entender o motivo** → necessário? manter : remover;
   reavaliar após ondas.
6. Após ondas: `CHANGELOG.md` na raiz (Fase 13).
7. Citar fonte oficial. Sem fonte, não afirmar.
8. Alinhar `NODE_VERSION` / imagens Node com `.nvmrc` / `engines`.

## Fluxo

| Fase | Nome | Porta |
|------|------|-------|
| 0 | ncu + pin Node | `ensure_ncu.sh`; sem ncu → perguntar |
| 1 | Discovery | manager, lockfile, monorepo, bump prévio, **overrides** |
| 2 | Inventário | tabela por pacote + categoria |
| 3 | Descoberta ncu | **só** `ncu` (sem `-u`) |
| 4 | Security audit + overrides | [security-audit.md](references/security-audit.md) · [overrides.md](references/overrides.md) |
| 5 | Pesquisa | releases / CHANGELOG / migration / issues |
| 6 | Memória | `docs/dependency-upgrade-analysis.md` |
| 7 | Plano + ecossistema + Docker + baseline | [ecosystem.md](references/ecosystem.md) · [docker-images.md](references/docker-images.md) |
| 8 | **Upgrade Report** | [report-template.md](references/report-template.md) — **antes** de mutar |
| 9 | Execução | **só após aprovação**; lotes; validação **por risco** — [validation-strategy.md](references/validation-strategy.md) |
| 10 | Correções | diagnóstico; revalidar no **mesmo nível** do lote |
| 11 | Rollback | justificado, nunca silencioso |
| 12 | Relatório final | números + security before/after |
| 13 | CHANGELOG raiz | só se houve execução |

---

## Phase 1 — Discovery

Existe? `package.json`, `package-lock.json`, `pnpm-lock.yaml`,
`yarn.lock`, `bun.lock` / `bun.lockb`, `nx.json`, `turbo.json`,
`lerna.json`, `workspace.json`.

Manager: npm | pnpm | yarn | bun. Monorepo: packages / apps / libs.

Listar **overrides / resolutions** já presentes (raiz + workspaces) —
ver [references/overrides.md](references/overrides.md). Não remover ainda.

### Bump prévio

Working tree, lockfile, commits recentes de dependência.

Se já houver atualização em curso: **PARE**. Mapear pacotes, versões,
commits, ficheiros. Isso é o ponto de partida — não um segundo ciclo
em cima.

---

## Phase 2 — Inventário

Tabela: pacote, versão atual, última disponível, tipo (dep / dev /
peer / optional), criticidade, uso, impacto.

Categorias: Runtime, Build, Testing, Lint, Formatting, Bundler,
Framework, UI, Infra, Observabilidade, Banco, Autenticação, Cloud.

---

## Phase 3 — Descoberta (ncu)

Só `ncu`. **Não** `ncu -u`.

Relatório: pacote, atual, disponível, Major | Minor | Patch.

---

## Phase 4 — Security audit + overrides

**Obrigatória.** Ler e seguir
[references/security-audit.md](references/security-audit.md) e
[references/overrides.md](references/overrides.md).

1. Correr o audit de **leitura** do manager (`pnpm audit` / `npm audit`
   / etc.). Preferir `--json` quando existir.
2. Contar critical / high / moderate / low.
3. Mapear advisories → bumps que os fecham (priorizar no plano).
4. Para **cada** override/resolution: **primeiro** entender o motivo
   (doc, commit, advisory, `pnpm why`/`npm ls`). Só depois: ainda
   necessário? → **manter** (ou atualizar pin) : **remover**
   (ou substituir por bump do parent).
5. **Não** correr `audit fix` / `--fix` nem apagar overrides aqui.

Sem audit bem-sucedido: registar bloqueio/skip com motivo — não afirmar
«limpo». Override cujo motivo **não** foi entendido = débito explícito
(não «manter por precaução» em silêncio).

---

## Phase 5 — Pesquisa

Para **cada** pacote que vai subir. Fontes, nesta ordem:

1. GitHub Releases
2. CHANGELOG.md
3. docs oficiais
4. blog oficial
5. RFC
6. discussões oficiais
7. Issues / advisories (GHSA, CVE)

Procurar: breaking, deprecações, APIs removidas, migration guide,
regressões, incompatibilidades, fixes de segurança.

Sem changelog: **não inventar**. Pedir notes ao usuário e pausar
aquele pacote.

---

## Phase 6 — Memória

Criar/manter `docs/dependency-upgrade-analysis.md` (ou
`.upgrade-memory.md` se o repo já usar).

Por pacote: Nome, atual → nova, resumo, breaking, APIs, migração,
ficheiros afetados, riscos, rollback, links, status
(`pendente` | `analisado` | `migrado` | `validado`).

Secções **Security audit**, **Overrides** e **Docker images**
(before; after após ondas). Atualizar a memória em **todas** as fases
seguintes.

---

## Phase 7 — Plano + ecossistema + Docker + baseline

### Plano

Ordem típica: **security-driven** → **Docker bases** (se CVE/desalinhamento)
→ Framework → Build → TypeScript → Lint → Testes → UI → Utilitários.
Lotes: patch → minor → major. Major de imagem = lote separado.

Por item: porquê, risco, esforço, alteração manual, impacto, deps
relacionadas, advisory / imagem ligada (se houver).

### Ecossistema

Críticos (Node, package manager, Turbo, Nx, TS, Next, Nest, …) →
ler [references/ecosystem.md](references/ecosystem.md).

Matriz: Componente | Impacto | Alteração | Obrigatória | Risco.

Diff fora de `package.json` + fonte + **aprovação** antes de aplicar.
Após lote crítico na Fase 9, reexecutar se Docker/CI/`engines`
desalinharem.

### Docker images (obrigatório)

Ler e seguir
[references/docker-images.md](references/docker-images.md).

1. Inventariar `FROM`, `ARG *_VERSION`, `image:` (Dockerfile, compose, CI,
   devcontainer).
2. Validar Node nas imagens vs `.nvmrc` / `engines`.
3. Checar Keycloak, Mongo, Postgres, Redis e outras bases presentes —
   pin atual vs disponível (fonte oficial).
4. Scan opcional (`docker scout` / `trivy` / `grype`) se instalado;
   senão `scan=skipped` + motivo.
5. Propor bumps de imagem no Report; **não** editar Dockerfiles/compose
   antes da Fase 9.

### Baseline qualidade

Correr o que o repo **já tem** (não inventar stack):

| Tipo | Sinais |
|------|--------|
| Build | `build` |
| Testes | Jest, Vitest, Mocha, Cypress, Playwright, node:test |
| Lint | ESLint, Biome, TSLint |
| Formatter | Prettier, Biome |
| Typecheck | `tsc`, `vue-tsc` |
| Outros | `verify`, `validate`, `check`, `ci`, `quality` |
| Security | audit (Fase 4) — incluir contagens na baseline |
| Docker | inventário de imagens (acima) — pins + alinhamento Node |

Anotar comando, resultado, tempo, falhas **pré-existentes**.
Baseline = **uma vez**. Não repetir a suite inteira entre lotes.

No plano de lotes (Report), declarar o **nível de validação**
previsto por lote (T1/T2/T3) — ver
[references/validation-strategy.md](references/validation-strategy.md).

---

## Phase 8 — Upgrade Report (obrigatório antes de mutar)

**Sempre** emitir o relatório completo **antes** de qualquer bump, `audit fix`
ou alteração de infra.

Formato canónico:
[references/report-template.md](references/report-template.md).

Incluir no mínimo: summary, inventory, **security**, **overrides**,
**Docker images**, lotes propostos, diffs de ecossistema, blockers,
next step = pedir aprovação.

**Depois do relatório, perguntar confirmação.** Sem «sim» → parar.
Não mutar «só um patch» sem este gate.

---

## Phase 9 — Execução

**Somente após aprovação.** Lotes pequenos. Nunca tudo de uma vez.
Ordem: Patch → Minor → Major (security-driven pode abrir o ciclo).

### Validação — não após cada alteração

**Não** correr a suite completa depois de cada pacote. Isso queima
tokens sem ganho. Seguir
[references/validation-strategy.md](references/validation-strategy.md):

1. Dentro do lote: install / lockfile (T0). Sem `validate` por pacote.
2. **Fecho do lote** → nível por risco: **T1** smoke (patch baixo),
   **T2** standard (minor / security fix), **T3** full (major /
   framework / Node / fecho do ciclo).
3. **Re-audit** só se o lote for security-driven ou fechar advisory
   (e uma vez no fecho do ciclo se houve claim de security).
4. **Overrides:** após lotes que toquem parents / fechem advisory,
   re-confirmar o motivo; se já não for necessário → remover (com
   aprovação). Ver [overrides.md](references/overrides.md).
5. **Docker rebuild/smoke** só se o lote tocou imagem/Dockerfile/
   compose.
6. Higiene: resumir output no chat (só exit code + erros curtos ≤30 linhas;
   usar utilitário de resumo de terminal se o ambiente tiver); em monorepo,
   usar `--filter` quando o lote for localizado.
7. Se as rules do projeto proibirem o agente de correr
   `tsc`/`lint`/`validation`: marcar `gate=operator` no Report e
   não burlar.

Erro no nível do lote → **não continuar** (Fase 10). Falha já
vista na baseline ≠ regressão nova.

`audit --fix`, remoção de override e bump de `FROM`/`image:` só se
o usuário aprovou explicitamente esse item.

---

## Phase 10 — Correções

Diagnóstico: motivo, origem, stacktrace, ficheiro:linha, breaking
ou advisory responsável, sugestão, correção. Revalidar no **mesmo
nível** (T1/T2/T3) do lote que partiu — não saltar para T3 «por
medo» salvo major/framework.

---

## Phase 11 — Rollback

Corrigir vs reverter com justificação (incompatibilidade, dep que
bloqueia, API removida, advisory sem fix seguro, impacto futuro).

Rollback sem justificativa = proibido.

---

## Phase 12 — Relatório final

Usar secção Final Report em
[references/report-template.md](references/report-template.md).

- Contagens: analisados / atualizados / mantidos / revertidos
- Tabela de pacotes + security before → after
- Overrides: mantidos / atualizados / **removidos** / débitos sem motivo
- Tabela de imagens Docker (pin anterior → novo, rebuild, scan)
- Qualidade: build, lint, testes, typecheck
- Riscos / majors adiados / tags float

---

## Phase 13 — CHANGELOG na raiz

Obrigatória se houve execução. Sem ela o ciclo **não** fechou.

- Só depois de ondas + validação (ou rollback documentado) + Fase 12
- Ciclo só em análise: **não** inventar entrada «atualizado»
- `CHANGELOG.md` na raiz (criar se não existir)
- [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/)
- Cabeçalho `## [AAAA-MM-DD HH:mm]` — fuso **America/Sao_Paulo**
- Entrada mais recente no topo
- Tipos: Adicionado, Modificado, Corrigido, Segurança, Removido, Obsoleto
- Língua do projeto (preferência: PT-BR)

Agrupar o que subiu; o que ficou de fora e porquê; migração visível;
security residual; link à memória. Não colar ncu raw.

```markdown
## [2026-12-08 06:15]

### Segurança

- Audit: high 2 → 0 via bumps X/Y (ciclo `node-deps-upgrade`).
- Redis `8.6.2` → `8.6.3` (compose); Keycloak 26.0 mantido.

### Modificado

- Dependências: Next 16.3.1 → 16.3.2; pnpm 11.22.0 → 11.23.0.
- `ARG NODE_VERSION` alinhado a `.nvmrc` nos Dockerfiles api/web.
- TypeScript 7 **não** subiu (Compiler API).
- Memória: `docs/dependency-upgrade-analysis.md`.
```

Prepend. Nunca apagar histórico.

---

## Sucesso

Só com: discovery + inventário + ncu + **audit** + **overrides
avaliados** + pesquisa + plano + memória + ecossistema + **Docker
images** + baseline + **Upgrade Report** + aprovação + ondas
validadas (ou paragem só em análise) + relatório final + CHANGELOG
(se executou) + re-audit documentado.

## Red flags — parar

- `ncu -u` / install de bump / `audit fix` / bump de imagem antes do Report + aprovação
- `status=missing` e mesmo assim `npx npm-check-updates`
- Instalar ncu sem «sim»
- Changelog, CVE ou tag de imagem inventados
- Tudo num único `ncu -u && install`
- Declarar concluído sem Fase 13 depois de ondas
- Ignorar bump prévio na working tree
- Afirmar «sem vulnerabilidades» sem audit corrido
- Ignorar Dockerfiles/compose ou Node na imagem ≠ `.nvmrc`
- Ignorar `pnpm.overrides` / `overrides` / `resolutions` (não revalidar)

## Racionalizações

| Excuse | Reality |
|--------|---------|
| «npx já resolve» | npx baixa o pacote = instalar. Perguntar. |
| «só audito deps, security depois» | Fase 4 é obrigatória antes do Report. |
| «ncu -u para ver o diff» | `-u` escreve `package.json`. Só na Fase 9. |
| «major = breaking óbvio» | Sem notes oficiais, não afirmar. |
| «audit fix é seguro» | Mutação. Mesmo portão da Fase 9. |
| «Docker é outro ciclo» | Fase 7 obriga inventário de imagens; drift = CVE/runtime. |
| «valido tudo após cada pacote» | Só no fecho do lote, nível por risco. Ver validation-strategy. |
| «override fica, sempre foi assim» | Entender o motivo; necessário → manter; senão → remover. |
| «instalo ncu no package.json do alvo» | Polui o projeto. |

## Anti-padrões

- Começar pelo install, rodar `ncu -u`/`audit fix` antes da Fase 9 ou aplicar tudo num único lote.
- Tratar ncu, audit, overrides ou imagens Docker como opcionais, ou acumular overrides sem motivo/plano de remoção.
- Rodar suite completa após cada pacote individual do lote ou colar logs gigantes no chat.
- Misturar major de framework/runtime com patches cosméticos no mesmo lote, ou rebuildar todas as imagens sem necessidade.
- Fechar sem memória, Report ou CHANGELOG, ou usar instruções presas a um único agente de IA.
