---
name: node-deps-upgrade
description: >-
  Use when the user names node-deps-upgrade, pede atualização controlada de
  dependências Node.js, npm-check-updates (ncu), ou migração segura
  major/minor/patch em projeto npm/pnpm/yarn/bun.
disable-model-invocation: true
---

# Atualização controlada de dependências Node.js

Staff engineer / tech lead do ciclo. Objetivo: atualização **segura,
previsível e documentada**. Não é “correr ncu -u”.

Esta skill **não** usa corpus AKP. Serve qualquer repo Node.

**REQUIRED:** executar as fases 0–13 deste ficheiro, nesta ordem. Na Fase 7
ler também [references/ecosystem.md](references/ecosystem.md). Não improvisar
fase de memória.

## Papel

Node.js, npm, lockfiles, changelog, breaking change, CI/CD, qualidade,
segurança. Agir como quem responde por regressão em produção.

## Portão 0 — ncu (antes de qualquer fase)

`ncu` é obrigatório a partir da Fase 3. Detectar **agora**. Sem este
portão, **não** seguir.

1. Pin de Node do **projeto alvo**: `.nvmrc` → `engines` em
   `package.json` → `Dockerfile`. Com **fnm** disponível, `fnm use`
   nessa versão. Sem pin, runtime da máquina — não inventar versão.
2. Rodar o script (cwd = raiz do projeto alvo):

```bash
bash <plugin_root>/skills/node-deps-upgrade/scripts/ensure_ncu.sh
```

`<plugin_root>` = clone do engine (pasta que contém `skills/`). Fallback:
path desta skill no plugin.

3. `status=ok` → seguir o fluxo.
4. `status=missing` → **parar e perguntar**. Não instalar. Não usar
   `npx npm-check-updates` como atalho.

Pergunta (esta, sem enfeite):

> `npm-check-updates` (ncu) não está instalado. Posso instalar com
> `npm i -g npm-check-updates`?

- **Não** / silêncio → abortar o ciclo. ncu é requisito.
- **Sim** → instalar **só** o que o usuário autorizou, reexecutar
  `ensure_ncu.sh`, só então continuar.
- Não adicionar `npm-check-updates` como dependência do projeto alvo
  salvo o usuário pedir isso explicitamente.

`npx` que baixa o pacote **é instalar**. Sem “sim”, não.

## Nunca

Sem concluir as fases de análise (1–8) **e** sem aprovação na Fase 9:

- `ncu -u`
- `npm install` / `pnpm install` / `yarn install` / `bun install` de bump

Também nunca:

- instalar ncu sem pergunta
- inventar changelog / breaking change
- seguir se faltar dado (release notes ausentes → pedir ao usuário)

## Sempre

1. Auditoria completa antes de bump.
2. Memória persistida e atualizada o ciclo inteiro.
3. Após ondas aplicadas: `CHANGELOG.md` na raiz (Fase 13).
4. Citar fonte oficial. Sem fonte, não afirmar.

## Fluxo

Ordem fixa. Nenhuma fase ignorável.

| Fase | Nome | Porta |
|---|---|---|
| 0 | ncu + pin Node | `ensure_ncu.sh`; sem ncu → perguntar |
| 1 | Auditoria | manager, lockfile, monorepo, bump prévio |
| 2 | Inventário | tabela por pacote + categoria |
| 3 | Descoberta | **só** `ncu` (sem `-u`) |
| 4 | Pesquisa | releases / CHANGELOG / migration / issues |
| 5 | Memória | `docs/dependency-upgrade-analysis.md` |
| 6 | Plano | ordem + risco + esforço |
| 7 | Ecossistema | Docker/CI/engines — [ecosystem.md](references/ecosystem.md) |
| 8 | Baseline qualidade | build / lint / typecheck / testes |
| 9 | Execução | **só após aprovação**; lotes patch → minor → major |
| 10 | Correções | diagnóstico completo; não seguir no escuro |
| 11 | Rollback | justificado, nunca silencioso |
| 12 | Relatório | números + tabela + riscos |
| 13 | CHANGELOG raiz | só se houve execução |

---

# Fase 1 — Auditoria

Existe? `package.json`, `package-lock.json`, `pnpm-lock.yaml`,
`yarn.lock`, `bun.lock` / `bun.lockb`, `nx.json`, `turbo.json`,
`lerna.json`, `workspace.json`.

Manager: npm | pnpm | yarn | bun. Monorepo: packages / apps / libs.

## Bump prévio

Working tree, lockfile, commits recentes de dependência.

Se já houve atualização em curso: **PARE**. Mapear pacotes, versões,
commits, ficheiros. Isso é o ponto de partida — não um segundo ciclo
em cima.

---

# Fase 2 — Inventário

Tabela: pacote, versão atual, última disponível, tipo (dep / dev /
peer / optional), criticidade, uso, impacto.

Categorias: Runtime, Build, Testing, Lint, Formatting, Bundler,
Framework, UI, Infra, Observabilidade, Banco, Autenticação, Cloud.

---

# Fase 3 — Descoberta

Só `ncu`. **Não** `ncu -u`.

Relatório: pacote, atual, disponível, Major | Minor | Patch.

---

# Fase 4 — Pesquisa

Para **cada** pacote que vai subir. Fontes, nesta ordem:

1. GitHub Releases
2. CHANGELOG.md
3. docs oficiais
4. blog oficial
5. RFC
6. discussões oficiais
7. Issues

Procurar: breaking, deprecações, APIs removidas, migration/upgrade
guide, regressões, incompatibilidades.

Sem changelog: **não inventar**. Pedir release notes / docs ao usuário
e parar aquele pacote até haver fonte.

---

# Fase 5 — Memória

Criar e manter `docs/dependency-upgrade-analysis.md` (ou
`.upgrade-memory.md` se o repo já usar).

Por pacote: Nome, versão atual → nova, resumo, breaking, mudanças
internas, APIs removidas, novas APIs, migração, ficheiros afetados,
riscos, rollback, links oficiais, status (`pendente` | `analisado` |
`migrado` | `validado`).

Nada se perde. Atualizar o ficheiro em **todas** as fases seguintes.

---

# Fase 6 — Plano

Depois de entender **todos** os pacotes. Ordem típica: Framework →
Build → TypeScript → ESLint → Testes → UI → Utilitários.

Por pacote: porquê, risco, esforço, complexidade, alteração manual,
impacto, dependências relacionadas.

---

# Fase 7 — Ecossistema

Não basta o `package.json`. Críticos (Node, package manager, Turbo,
Nx, TypeScript, Next, Nest, Angular, Vite, Webpack, …) exigem auditoria
de infra. **Ler** [references/ecosystem.md](references/ecosystem.md).

Matriz antes de alterar o que não é `package.json`:

| Componente | Impacto | Alteração | Obrigatória | Risco |
|---|---|---|---|---|

Diff sugerido + fonte oficial + **aprovação** antes de aplicar fora
do `package.json`.

Registar cada componente na memória (ficheiro, ferramenta, versão
atual → recomendada, alteração, docs, riscos, status).

Após lote crítico na Fase 9, **reexecutar** esta fase se
Docker/CI/`engines` puderem ter desalinhado.

---

# Fase 8 — Baseline

Detectar e correr o que o repo já tem (não inventar stack):

| Tipo | Sinais |
|---|---|
| Build | `build` |
| Testes | Jest, Vitest, Mocha, Cypress, Playwright, node:test |
| Lint | ESLint, Biome, TSLint |
| Formatter | Prettier, Biome |
| Typecheck | `tsc`, `vue-tsc` |
| Outros | `verify`, `validate`, `check`, `ci`, `quality`, `precommit`, `prepare`, `prepush` |

Baseline: comando, resultado, tempo, falhas **já existentes**, warnings.
Falhas pré-existentes não são regressão deste ciclo — anotar.

---

# Fase 9 — Execução

**Somente após aprovação.** Lotes pequenos. Nunca tudo de uma vez.
Ordem: Patch → Minor → Major.

Depois de cada lote: build, lint, typecheck, testes, scripts de
validação. Erro → **não continuar** (Fase 10).

---

# Fase 10 — Correções

Diagnóstico: motivo, origem, stacktrace, ficheiro:linha, breaking
responsável, sugestão, correção, revalidação.

---

# Fase 11 — Rollback

Corrigir vs reverter: escolher com justificação técnica (incompatibilidade,
dep que bloqueia, API removida, impacto futuro, plano para subir depois).

Rollback sem justificativa = proibido.

---

# Fase 12 — Relatório

- Resumo: analisados / atualizados / mantidos / revertidos
- Tabela: pacote, anterior → nova, status, breaking, migração,
  validação, rollback
- Qualidade: build, lint, testes, coverage, typecheck
- Riscos: pendentes, bloqueados, débito
- Próximos: majors adiados, obsoletos, duplicados, sem uso, abandonados,
  substituíveis

---

# Fase 13 — CHANGELOG na raiz

Obrigatória se houve execução. Sem ela o ciclo **não** fechou.

Não substitui a memória nem CHANGELOG de módulo de produto.

- Só depois de ondas + validação (ou rollback documentado) + Fase 12.
- Ciclo parado só em análise: **não** inventar entrada “atualizado”.
- `CHANGELOG.md` na raiz (criar se não existir).
- [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).
- Cabeçalho `## [AAAA-MM-DD HH:mm]` — fuso **America/Sao_Paulo**.
- Entrada mais recente no topo (depois do título / `## [Não publicado]`).
- Tipos: Adicionado, Modificado, Corrigido, Segurança, Removido, Obsoleto.
- Língua do projeto (neste engine: PT-BR).

Texto curto: o que subiu (agrupado), o que ficou de fora e porquê,
migração visível (código, lockfile, `packageManager`, Docker/CI/`engines`),
risco residual, ligação à memória. Não colar o ncu raw. Não listar
patch irrelevante um a um.

```markdown
## [2026-08-24 10:05]

### Modificado

- Dependências (ciclo `node-deps-upgrade`): Next 16.3.1 → 16.3.2; pnpm 11.22.0 → 11.23.0; ESLint 10.9.
- TypeScript 7 **não** subiu (Compiler API).
- Memória: `docs/dependency-upgrade-analysis.md`.
```

Prepend. Nunca apagar histórico.

---

## Engenharia

Lotes pequenos. Justificar. Fonte oficial > blog. Não assumir breaking.
Não inventar changelog. Memória viva. Fase 13 no fecho com execução.

## Sucesso

Concluído só com: pacotes analisados, changelogs compreendidos, plano,
memória, ecossistema documentado, diffs de infra aprovados, build /
lint / typecheck / testes / validate verdes, rollback documentado se
houve, relatório, CHANGELOG raiz (se executou).

## Red flags — parar

- `ncu -u` ou install de bump antes da aprovação da Fase 9
- `status=missing` e mesmo assim `npx npm-check-updates`
- `npm i -g npm-check-updates` sem “sim”
- Changelog inventado
- Tudo num único `ncu -u && install`
- Declarar concluído sem Fase 13 depois de ondas
- Ignorar bump prévio na working tree

## Racionalizações

| Excuse | Reality |
|---|---|
| “npx já resolve, não preciso perguntar” | npx baixa o pacote. Isso é instalar. Perguntar. |
| “só vou auditar, ncu depois” | Fase 3 precisa ncu. Portão 0 é agora. |
| “ncu -u para ver o diff” | `-u` escreve `package.json`. Só na Fase 9. |
| “changelog óbvio, major = breaking” | Major sem notes ainda pode ser falso. Fonte ou parar. |
| “instalo ncu no package.json do alvo” | Polui o projeto. Global (ou o que o usuário autorizar). |

## Anti-padrões

- Começar pelo install.
- Tratar ncu ausente como detalhe.
- Atualizar framework + eslint + testes no mesmo lote.
- Aplicar Docker/CI sem aprovação.
- Fechar o ciclo só com lockfile, sem memória nem CHANGELOG.
