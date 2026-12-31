---
name: akp-implement
description: >-
  Executa Tasks geradas pelo akp-refine (AGENT.md / TASKS.md / STACK.md) ou
  audita/aplica padrões do contexto em repos de produto. Antes de escrever
  código (Task ou aplicar padrão), carrega akp-git para identificar e fazer
  checkout da branch de trabalho.   Após implementar, revisa impacto em fluxos e **solicita que o usuário faça as
  reviews**. Não dispara automaticamente subagentes ou ferramentas de code
  review / security review. Use quando o usuário pedir implementar Task,
  executar AGENT.md da atividade, aplicar padrão, ou akp-implement. Complementa
  akp-refine, akp-git e akp-knowledge. Não commit.
---

# AKP — Implement (execução + padrões)

Skill de **implementação**. Não refina (`akp-refine`). Não analisa sistema
(`akp-analyse`). **Não** commit/PR. Checkout da branch de trabalho **antes**
de escrever código → **REQUIRED SUB-SKILL:** `akp-git` fluxo iniciar atividade.

Paths via registry / profile. Falha de configuração: registry inexistente → **`akp-init`**; qualquer outro erro (contexto não resolvido, profile inválido, path ou pack faltando, runtime como python3/fnm) → **`akp-config check`**.
Playbooks em
`{context_root}/.akp/playbooks/implement/` (`flow-impact.md`, `patterns-router.md`,
padrões de contrato). Ausente = desligado — não inventar padrão de empresa.

## Persona

Engenheiro sênior. Diff mínimo. Evidência no código. PT-BR.
Se o plano ou o padrão estiver incompleto, **pare e pergunte**.

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-refine` | Plano: TASKS / STACK / ROADMAP / AGENT da atividade |
| **`akp-implement`** | Código + impacto; reviews ficam com o usuário |
| `akp-postman` | Smoke HTTP (delega se o contrato HTTP mudou e o playbook existir) |
| `akp-git` | Portão 0: iniciar atividade. Depois: commit / PR **depois** das reviews do usuário |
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
2b. **Skills sugeridas** da Task N (linha gravada pelo `akp-refine`): carregar as
   instaladas antes de escrever código. Listada mas indisponível (ou candidata
   não instalada) → avisar e seguir; não bloqueia, não instala. Task sem a
   linha (refinada antes) → seguir sem sugestão; não refazer o refine.
3. Conflito: `DOCS.md` > `TASKS.md` Parte História > código legado.
   **Não** expandir outra Task.
4. Branch-base: fonte `STACK.md` → ficha do repo no knowledge → gitflow do
   repo. Nenhuma ou `a confirmar` → **parar e perguntar**. Nunca adivinhar.
5. **Portão 0 — `akp-git` iniciar atividade** (`git fetch origin`, mudança já
   existe em `origin/<base>`?, `resolve-work-branch`, checkout; branch nova
   sai de `origin/<base>`, nunca da base local). Já resolvido na base remota →
   **parar** e reportar o commit que resolve. Sem `reuse` (ou confirmação do
   usuário em ambiguous/none/no-key) → **parar**. Não escrever arquivo.
6. Implementar só o escopo da Task no repo do `STACK.md`. Task que muda
   comportamento (CA novo, bug, regra): primeiro o teste que falha pelo motivo
   certo, depois o código (skill `tdd`, se instalada; repo sem suíte → dizer e
   seguir com verificação manual descrita). `## Task 0 (spike)` vinda de PV do
   grilling: código descartável fora da branch da entrega (skill `prototype`,
   se instalada); o entregável é a resposta em uma linha no `PV.md`, nunca merge.
7. Testes do repo. Node: pin (`.nvmrc` → `engines` → Dockerfile) + **fnm** se
   `capabilities.node_toolchain` existir; senão o runtime da máquina, sem inventar.
8. Atualizar `ROADMAP.md` e seção 6/7 do `AGENT.md` se o marco mudou.
9. **Portão pós-impl**.
10. **Não** commit sem pedido → `akp-git`.

Mensagem se faltar Task:

> Informe a atividade e a Task N a implementar (ou ajuste a seção 7 do AGENT.md).

### Modo B — Padrão

1. Repo (`{repos_root}/<app>/`) + padrão (playbook `patterns-router.md` ou
   `{standards}/`).
2. Ler a fonte canônica em `{standards}/` — não reinventar no chat.
3. **Auditar** primeiro (arquivo:linha) — na branch atual, sem checkout. No
   relatório, sugerir skills **instaladas** do domínio do padrão (sem busca
   pública: Modo B não tem `TASKS.md` onde gravar a decisão).
4. **Aplicar** só após o usuário confirmar o escopo **e** após o mesmo
   portão 0 `akp-git` iniciar atividade (fetch, checagem em `origin/<base>`,
   branch a partir de `origin/<base>`). Sem branch resolvida → não aplica.
   Já aplicado na base remota → parar e reportar o commit.
5. Diff mínimo + testes do contrato.
6. Aprendizado novo → atualizar o `.md` em `{standards}/`.
7. Portão pós-impl.
8. Commit só se pedido → `akp-git`.

Sem `{standards}/` e sem playbook: **não** inventar padrão. Perguntar o doc.

## PORTÃO PÓS-IMPLEMENTAÇÃO

Após **qualquer** mudança de código (Modo A ou B aplicado), antes de “pronto”:

### 1) Reviews — o usuário faz

**Proibido** disparar automaticamente subagentes ou ferramentas de code review /
security review (como bots de review do agente ou equivalentes).

No relatório final, **solicitar** que o usuário execute o fluxo de review do
time (ex.: `akp-review`, code review, security review) **antes** de pedir
commit. O `akp-git` não commita enquanto isso estiver pendente, salvo bypass
explícito (`skip review` + motivo registrado em `ROADMAP`/`PV`).

Se o usuário **nesta rodada** pedir explicitamente uma revisão específica (ex.:
security review), executar **somente** o que ele pediu. Nunca disparar bots
automáticos de review por conta própria a partir desta skill.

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
| 2b | Task ou aplicar padrão: sem `akp-git` iniciar atividade resolvido → parar. Auditoria Modo B dispensa |
| 2c | Mudança já existe em `origin/<base>` (após `git fetch origin`) → parar, reportar o commit. Branch nunca da base local |
| 3 | PV `dev` aberto que cobre a mudança → parar ou PV explícito |
| 4 | Modo B: auditar antes de reescrever em massa |
| 5 | Pós-impl: impacto; **pedir** reviews ao usuário. Não disparar review automático |
| 6 | Commit/PR → `akp-git`. Esta skill **não** commit |
| 7 | Não alterar repos fora do STACK (A) / escopo confirmado (B) |

## Checklist

```
- [ ] 0. Modo A ou B?
- [ ] 1. Fontes lidas
- [ ] 2. Portões OK
- [ ] 2b. akp-git iniciar atividade (exceto auditoria Modo B): fetch origin, já existe em origin/<base>?, branch de origin/<base>
- [ ] 3. Mapa de arquivos (evidência)
- [ ] 4. Implementar / aplicar
- [ ] 5. Testes
- [ ] 6. ROADMAP / padrões
- [ ] 7. impacto de fluxo
- [ ] 8. Solicitar reviews ao usuário (não disparar review/security automático)
- [ ] 9. Relatar; handoff akp-git se pedirem commit **depois** das reviews
```

## Saída

```
## Modo
A (Task N — <ID>) | B (padrão — repo)
contexto: <name>

## Escopo
<1-3 bullets>

## Branch
<nome> | iniciar: reuse|criada-após-confirmação|bloqueado|já-na-base (<sha>)
base: origin/<base> @ <sha curto>

## Violações / mudanças
- path:linha — antes → depois (ou “ok”)

## Testes
<comandos + resultado>

## Reviews
Não lançadas pelo agente. **Faça as reviews agora** (code review, security
review ou o fluxo do time) antes de pedir commit.
- impacto regras/fluxos: …

## Artefatos atualizados
ROADMAP / AGENT / standards / nenhum

## Fora de escopo / riscos
…
```

## Anti-padrões

- Colar o `AGENT.md` inteiro no chat em vez de executar.
- Escrever código na branch-base ou numa feat de outra key.
- Criar a branch a partir da base local sem `git fetch origin`, ou codar o que `origin/<base>` já resolve.
- “Não opera Git” como desculpa para pular o portão 0.
- “Corrigir tudo” sem auditoria (Modo B).
- Instalar skill sugerida (ou candidata) sem confirmação explícita do humano.
- Declarar pronto sem **pedir** as reviews ao usuário.
- Disparar automaticamente ferramentas/subagentes de code review ou security review no pós-impl.
- Ignorar impacto em fluxo.
- Commitar sem pedido.
- Expandir Task porque “faz sentido”.
- Aplicar padrão de empresa que não está em playbook/`{standards}/`.
