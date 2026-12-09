# Audit de vulnerabilidades (obrigatório)

Ler nas Fases 4 e 11 (re-audit pós-ondas). Não inventar advisory.

## Comando por manager

Detectar o manager na Fase 1 e usar **só** o correspondente. Cwd = raiz do projeto (ou workspace raiz em monorepo).

| Manager | Comando de leitura | Fix automático |
|---------|--------------------|----------------|
| pnpm | `pnpm audit --json` (fallback: `pnpm audit`) | `pnpm audit --fix` **só com aprovação** |
| npm | `npm audit --json` (fallback: `npm audit`) | `npm audit fix` **só com aprovação** |
| yarn (classic) | `yarn audit --json` | `yarn audit` não tem fix seguro genérico — mapear bumps |
| yarn (berry) | `yarn npm audit --json` | bumps manuais / `yarn up` aprovado |
| bun | `bun audit` (se disponível; senão `npm audit` com lock npm) | bumps manuais aprovados |

Sem lockfile: **não** inventar audit. Registar `audit=skipped` + motivo na memória e no relatório.

## Severidade

Contar e listar por severidade: `critical` | `high` | `moderate` | `low` | `info`.

| Severidade | Tratamento no ciclo |
|------------|---------------------|
| critical / high | Prioridade no plano. Pacote fixável por bump entra no lote; se **não** houver fix via upgrade, bloquear fecho «seguro» até mitigação documentada (override justificado, pin, remoção, ou aceite explícito do usuário). |
| moderate | Incluir no plano se o bump for baixo risco; senão débito documentado. |
| low / info | Débito opcional; não bloquear sozinho. |

## O que extrair de cada advisory

- ID / URL (GHSA, CVE, advisory do registry)
- Pacote afetado + intervalo vulnerável
- Versão instalada (via lockfile / árvore)
- Fix disponível? versão mínima segura
- Path de dependência (direta vs transitiva)
- Pode resolver com bump do ciclo? (`sim` / `não` / `parcial`)

## Regras

1. **Audit é leitura até aprovação.** `audit --fix` / `audit fix` = mutação = mesmo portão da Fase 9 (aprovação explícita).
2. Não afirmar «sem vulnerabilidades» sem ter corrido o comando com sucesso.
3. Não inventar CVE. Sem JSON/parseável → colar resumo textual do CLI na memória.
4. Overrides (`pnpm.overrides`, `resolutions`, `overrides` no npm):
   higiene completa em [overrides.md](overrides.md). Novos só com
   justificação + link do advisory + **plano de remoção**. Existentes:
   revalidar **sempre** (manter / atualizar / remover).
5. Re-auditar após lotes security / fecho de advisory (e no fecho do
   ciclo se houve claim). Comparar contagens before/after.
6. Monorepo: preferir audit na raiz do workspace; se o manager exigir por pacote, auditar os workspaces tocados e agregar no relatório.

## Saída mínima (memória + relatório)

```markdown
### Security audit
- Manager: pnpm
- Comando: `pnpm audit --json`
- Antes: critical=0 high=2 moderate=5 low=1
- Depois (se aplicável): critical=0 high=0 moderate=2 low=1
- Fixáveis por bump neste ciclo: [lista]
- Exigem aceite/mitigação: [lista + link]
- Overrides: ver secção Overrides / [overrides.md](overrides.md)
```
