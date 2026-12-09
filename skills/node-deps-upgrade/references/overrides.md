# Overrides / resolutions — motivo primeiro

Princípio (não negociável):

> **Sempre** entender **por que** cada entrada está em override /
> resolution. Se o motivo ainda for válido → **manter** (ou atualizar
> o pin). Se não for → **remover**.

Não é «listar e esquecer». Não é «remover tudo por higiene». É
**compreender → decidir manter ou remover**.

Obrigatório em **todo** ciclo (Discovery + Report + pós-ondas).
Override sem motivo compreendido = débito explícito, nunca «ok implícito».

## Onde procurar

| Manager | Campos / ficheiros |
|---------|-------------------|
| pnpm | `pnpm.overrides` no `package.json` (raiz e workspaces); `packageExtensions`; `.pnpmfile.cjs` / `.pnpmfile.mjs` |
| npm | `overrides` no `package.json` |
| yarn classic | `resolutions` |
| yarn berry | `resolutions` / `packageExtensions` em `package.json` ou `.yarnrc.yml` |
| bun | `overrides` se usado |

Monorepo: inventariar **raiz + cada workspace** que declare overrides
(ex. pacote UI com `overrides` de `react`).

## Passo 1 — Entender o motivo (obrigatório)

Para **cada** entrada, antes de qualquer veredito:

1. Pacote alvo + versão/range forçado
2. **Motivo** — procurar nesta ordem (não inventar):
   - comentário / doc junto ao `package.json`
   - memória do ciclo (`dependency-upgrade-analysis.md`)
   - mensagem de commit que introduziu o override
   - advisory / CVE ligado
   - `pnpm why` / `npm ls` / `yarn why` (quem puxa, porquê força)
3. Tipo do motivo: **security** | **peer/hoist** | **bug transitivo** | **desconhecido**

`motivo=desconhecido` → **não** «manter por precaução» sem o usuário
aceitar o débito. Investigar ou perguntar. Inventar CVE/motivo = red flag.

## Passo 2 — Manter ou remover

Com o motivo claro:

| Veredito | Quando |
|----------|--------|
| **manter** | Motivo ainda válido (ex.: peer/hoist `$react`; advisory aberto sem fix no parent) |
| **atualizar pin** | Motivo válido, mas a versão forçada está desatualizada |
| **remover** | Motivo **deixou de aplicar** (parent já resolve o fix; advisory fechado; override órfão; bug upstream corrigido) |
| **substituir** | Motivo válido, mas o caminho certo é bump do parent directo — depois remover o override |

Regra de ouro: **necessário → manter; desnecessário → remover.**
«Atualizar pin» e «substituir» são variantes de «ainda necessário, mas
corrigir a forma».

### Verificação (leitura)

1. Com override activo: versão instalada (`pnpm why <pkg>`).
2. Sem o override (hipótese): o parent / lockfile **já** satisfaz o
   que o override forçava?
3. Security: se o bump do ciclo fecha o advisory → preferir bump +
   **remover** override.
4. Peer aliases (`"react": "$react"`): motivo = hoist/peer de workspace —
   **manter** enquanto React for partilhado; documentar como peer, não CVE.

**Não** apagar na Fase 1–8. Report propõe; Fase 9 aplica com aprovação
(install + lockfile).

## Regras

1. Inventário + **motivo** = obrigatório mesmo se ncu não reportar nada.
2. Override **novo** (ex. mitigação de audit): motivo + link + versão +
   plano de remoção («sair quando parent ≥ X»).
3. Após ondas que toquem parents: **re-entender** o motivo; se caiu →
   remover no mesmo ciclo.
4. Fechar ciclo com `motivo=desconhecido` sem aceite explícito = falha
   de higiene (débito no Report final).
5. Não misturar na mesma lógica mental: pin de CVE vs hoist de React.

## Saída mínima (memória + relatório)

```markdown
### Overrides / resolutions
| Override | Onde | Motivo (entendido) | Ainda necessário? | Veredito | Evidência |
|----------|------|--------------------|-------------------|----------|-----------|
| bson@7.3.3 | root pnpm.overrides | … ou desconhecido | sim/não | manter \| remover \| atualizar | `pnpm why bson` |
| react: $react | packages/ui | peer/hoist workspace | sim | manter | React único |
```
