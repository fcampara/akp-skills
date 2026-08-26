---
name: akp-implement
description: >-
  Executa Tasks geradas pelo akp-refine (AGENT.md / TASKS.md / STACK.md) ou
  audita/aplica padrões do contexto em repos de produto. Após implementar,
  obriga /review-bugbot, /review-security e revisão de impacto em fluxos.
  Use quando o usuário pedir implementar Task, executar AGENT.md da atividade,
  aplicar padrão, ou akp-implement. Complementa akp-refine, akp-git e
  akp-knowledge. Não commit.
---

# AKP — Implement (execução + padrões)

Skill de **implementação**. Não refina (`akp-refine`). Não opera Git (`akp-git`).
Não analisa sistema (`akp-analyse`).

Paths via registry / profile. Playbooks em
`{context_root}/.akp/playbooks/implement/` (`flow-impact.md`, `patterns-router.md`,
padrões de contrato). Ausente = desligado — não inventar padrão de empresa.

## Persona

Engenheiro sênior. Diff mínimo. Evidência no código. PT-BR.
Se o plano ou o padrão estiver incompleto, **pare e pergunte**.

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-refine` | Plano: TASKS / STACK / ROADMAP / AGENT da atividade |
| **`akp-implement`** | Código + review pós-impl |
| `akp-postman` | Smoke HTTP (delega se o contrato HTTP mudou e o playbook existir) |
| `akp-git` | Branch / `/review` de commit / PR |
| `akp-knowledge` | Corpus / retrieve / write |

## Dois modos

```
pedido
  ├─ Task / AGENT / <ticket> + “implemente”  → Modo A (Task)
  ├─ padrão / “aplicar em X”                 → Modo B (Padrão)
  └─ ambíguo → perguntar: Task ou Padrão?
```

### Modo A — Task

Fonte: `{context_root}/{paths.activities}/<ID>/`.

1. Confirmar atividade + **Task N**.
2. Ler: `AGENT.md` → `TASKS.md` (Task N) → `STACK.md` → `DECISIONS.md` → `PV.md`
   → `ROADMAP.md`.
3. Conflito: `DOCS.md` > `TASKS.md` Parte História > código legado.
   **Não** expandir outra Task.
4. Branch-base: se `a confirmar` → **parar**. Git → `akp-git`.
5. Implementar só o escopo da Task no repo do `STACK.md`.
6. Testes do repo. Node: pin (`.nvmrc` → `engines` → Dockerfile) + **fnm** se
   `capabilities.node_toolchain` existir; senão o runtime da máquina, sem inventar.
7. Atualizar `ROADMAP.md` e seção 6/7 do `AGENT.md` se o marco mudou.
8. **Portão pós-impl**.
9. **Não** commit sem pedido → `akp-git`.

Mensagem se faltar Task:

> Informe a atividade e a Task N a implementar (ou ajuste a seção 7 do AGENT.md).

### Modo B — Padrão

1. Repo (`{repos_root}/<app>/`) + padrão (playbook `patterns-router.md` ou
   `{standards}/`).
2. Ler a fonte canônica em `{standards}/` — não reinventar no chat.
3. **Auditar** primeiro (arquivo:linha).
4. **Aplicar** só após o usuário confirmar o escopo.
5. Diff mínimo + testes do contrato.
6. Aprendizado novo → atualizar o `.md` em `{standards}/`.
7. Portão pós-impl.
8. Commit só se pedido → `akp-git`.

Sem `{standards}/` e sem playbook: **não** inventar padrão. Perguntar o doc.

## PORTÃO PÓS-IMPLEMENTAÇÃO

Após **qualquer** mudança de código (Modo A ou B aplicado), antes de “pronto”:

### 1) Reviews — as duas

| Ordem | Skill | Diff |
|---|---|---|
| 1 | `/review-bugbot` | uncommitted se não commitou; senão branch |
| 2 | `/review-security` | o mesmo |

Não pular. Críticos/altos: corrigir ou OK explícito. Subagent falha: 1 retry;
depois bloquear no relatório. Bypass: `skip review` + motivo em ROADMAP/PV.

`akp-git` no commit pergunta bugbot *ou* security; **aqui** o fechamento exige
**ambas**.

### 2) Impacto em regras e fluxos

Playbook `flow-impact.md` se existir. Senão: checklist mínimo — contrato de
saída, consumidores do tópico/API, Ds vigentes, fora de escopo, Helm/IaC.

Lacuna opaca → PV ou `akp-analyse`, não inventar.

**Gate:** conflito com D vigente ou risco alto sem mitigação → incompleto.

## Portões

| # | Regra |
|---|---|
| 1 | Modo A sem ID + Task N → parar |
| 2 | Branch-base não confirmada → parar |
| 3 | PV `dev` aberto que cobre a mudança → parar ou PV explícito |
| 4 | Modo B: auditar antes de reescrever em massa |
| 5 | Pós-impl: bugbot + security + impacto (ou bypass documentado) |
| 6 | Commit/PR → `akp-git`. Esta skill **não** commit |
| 7 | Não alterar repos fora do STACK (A) / escopo confirmado (B) |

## Checklist

```
- [ ] 0. Modo A ou B?
- [ ] 1. Fontes lidas
- [ ] 2. Portões OK
- [ ] 3. Mapa de arquivos (evidência)
- [ ] 4. Implementar / aplicar
- [ ] 5. Testes
- [ ] 6. ROADMAP / padrões
- [ ] 7. /review-bugbot
- [ ] 8. /review-security
- [ ] 9. impacto de fluxo
- [ ] 10. Relatar; handoff akp-git se pedirem commit
```

## Saída

```
## Modo
A (Task N — <ID>) | B (padrão — repo)
contexto: <name>

## Escopo
<1-3 bullets>

## Violações / mudanças
- path:linha — antes → depois (ou “ok”)

## Testes
<comandos + resultado>

## Reviews
- bugbot: …
- security: …
- impacto regras/fluxos: …

## Artefatos atualizados
ROADMAP / AGENT / standards / nenhum

## Fora de escopo / riscos
…
```

## Anti-padrões

- Colar o `AGENT.md` inteiro no chat em vez de executar.
- “Corrigir tudo” sem auditoria (Modo B).
- Declarar pronto sem bugbot **e** security.
- Ignorar impacto em fluxo.
- Commitar sem pedido.
- Expandir Task porque “faz sentido”.
- Aplicar padrão de empresa que não está em playbook/`{standards}/`.
