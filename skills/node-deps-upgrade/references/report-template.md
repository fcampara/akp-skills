# Template — Dependency Upgrade Report

**ALWAYS** emitir este relatório (Fase 8) **antes** de qualquer `ncu -u`, install de bump, `audit --fix` ou alteração de `FROM`/`image:`/ARG de imagem. Sem o relatório + aprovação do usuário → não mutar.

Agente-agnóstico: Cursor, Claude Code, Codex, Gemini, etc. Mesmo formato.

```markdown
## Dependency Upgrade Report

### Summary
- Projeto: <path raiz>
- Manager / lockfile: pnpm + pnpm-lock.yaml (ex.)
- Node pin: <versão> (fonte: .nvmrc | engines | Dockerfile | runtime)
- Monorepo: sim/não (<workspaces>)
- Bump prévio em curso: sim/não
- Pacotes com update disponível: N (major=X minor=Y patch=Z)
- Audit: critical=A high=B moderate=C low=D (comando: …)
- Overrides/resolutions: N · a remover: X · a manter: Y · sem motivo: Z
- Docker images inventariadas: N · Node alinhado nvmrc: sim/não · scan: ok/skipped
- Baseline qualidade: build ✅/❌ · lint · tsc · test (falhas pré-existentes: …)

### Inventory (destaques)
| Pacote | Atual | Disponível | Tipo bump | Criticidade | Categoria |
|--------|-------|------------|-----------|-------------|-----------|
| … | … | … | major/minor/patch | alta/média/baixa | Framework/… |

### Security
| Advisory | Severidade | Pacote | Fix via bump? | Ação proposta |
|----------|------------|--------|---------------|---------------|
| GHSA-… | high | foo@1.2.3 | sim → 1.2.4 | lote patch |
| … | critical | bar (transitiva) | não | aceite / override / adiar |

### Overrides / resolutions
Princípio: entender o **motivo** → ainda necessário? **manter** : **remover**.

| Override | Onde | Motivo (entendido) | Ainda necessário? | Veredito | Evidência |
|----------|------|--------------------|-------------------|----------|-----------|
| bson@7.3.3 | root `pnpm.overrides` | … / desconhecido | sim/não | manter \| atualizar \| **remover** | `pnpm why bson` |
| react: $react | packages/ui | peer/hoist | sim | manter | React partilhado |

### Docker images
| Imagem / ARG | Pin atual | Alvo / disponível | Ficheiro | Alinhado Node? | Scan | Ação |
|--------------|-----------|-------------------|----------|----------------|------|------|
| NODE_VERSION | 24 | 24 (.nvmrc …) | docker/Dockerfile.api | sim | skipped | manter |
| keycloak | 26.0 | … | apps/keycloak/Dockerfile | n/a | … | … |
| redis | 8.6.3 | … | docker/docker-compose.yaml | n/a | … | … |

### Proposed batches (ordem)
Declarar **nível de validação** (T1/T2/T3) por lote — ver `validation-strategy.md`.
Não validar após cada pacote; só no fecho do lote (+ T3 no fecho do ciclo).

1. **Security-driven** — [pkgs e/ou imagens] — validação **T2** + re-audit
2. **Patch** — [lista] — risco baixo — **T1** smoke
3. **Minor** — [lista] — risco médio — **T2**
4. **Major** (pkgs) — [lista] — **T3** + migração
5. **Docker major** — [Keycloak/Node/DB…] — lote **separado** + rebuild/smoke (+ T3 se Node/base)

### Ecosystem diffs (fora de package.json)
| Componente | Atual → proposto | Obrigatório? | Fonte | Risco |
|------------|------------------|--------------|-------|-------|
| Docker/CI/engines/… | … | sim/não | url | … |

### Memory
- Ficheiro: `docs/dependency-upgrade-analysis.md` (ou `.upgrade-memory.md`)

### Issues / blockers
- [release notes em falta, bump prévio, audit sem fix, …]

### Recommended next step
Pedir aprovação explícita para o(s) lote(s) X. Sem «sim» → parar.
```

## Diff format (propostas de infra / memória)

Quando propor alteração fora do lockfile/`package.json` de bump:

```markdown
### Update: <path>

**Why:** <uma frase>

\`\`\`diff
- linha antiga
+ linha nova
\`\`\`
```

## Final report (Fase 12)

Depois das ondas (ou se o ciclo parou só em análise — sem fingir execução):

```markdown
## Dependency Upgrade Final Report

### Counts
- Analisados / atualizados / mantidos / revertidos

### Packages
| Pacote | Anterior → nova | Status | Breaking | Migração | Validação | Rollback |
|--------|-----------------|--------|----------|----------|-----------|----------|

### Security (before → after)
- critical/high/moderate/low

### Overrides
| Override | Antes → depois | Status |
|----------|----------------|--------|
| … | presente → removido / pin atualizado / mantido | … |

### Docker images
| Imagem | Anterior → nova | Rebuild | Scan | Status |
|--------|-----------------|---------|------|--------|

### Quality
- build / lint / typecheck / testes / validate

### Residual risks & next
- majors adiados, overrides, débitos, tags float, imagens sem scan
```
