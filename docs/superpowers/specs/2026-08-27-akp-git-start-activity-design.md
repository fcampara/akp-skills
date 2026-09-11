# AKP Git — iniciar atividade antes do implement (design)

Data: 2026-08-27
Status: em revisão do spec escrito; pendente de plano de implementação
Repo: `~/projects/akp` (engine). Skills `akp-git` / `akp-implement`.

## 1. Problema

O `akp-implement` confirma só a *branch-base* no `STACK.md`. Se estiver preenchida, escreve código na branch em que o cwd já está. O `akp-git` só cria a branch da atividade na hora do **commit**, se `assert-not-base` disser `on-base`.

Consequência: implementação em cima de `dev`/`hml`/base; working tree suja; branch da atividade nasce tarde demais. O playbook CERC `git-branch.md` já descreve fetch → checkout da base → `fix|feat/{key}-{slug}` → depois código, mas isso vive no refine/padrão, não no implement.

Autoria de agente no commit já é portão (`assert-message` + sanitize). O detector só pega *linha* `Co-authored-by` / `Made with`. Frase no corpo (“Generated with Claude”, “gerado pelo Cursor”) passa.

PR: o fallback tem `## Summary`, mas não há contrato de **resumo da atividade** (o que foi implementado) quando o repo já tem template.

## 2. Objetivo

1. Antes de qualquer escrita de código (Task, ou aplicar padrão), o implement **invoca `akp-git` “iniciar atividade”**: identificar branch de trabalho, checkout seguindo o gitflow/`git.branch_pattern`. Sem branch resolvida → não implementa.
2. Política de branch **C**: se existir branch local/remota cujo nome contém a chave da atividade, reutilizar; senão **perguntar** se cria pela pattern. Não criar sozinho. Não inventar nome.
3. Modo B **B**: auditoria na branch atual; **aplicar** código = mesmo portão do Modo A.
4. Commit: mensagem nunca afirma autoria de agente (trailer **e** frases no corpo). Guard bloqueia push se falhar.
5. PR: resumo da atividade (o que implementamos) no slot do template do repo, ou `## Summary` se não houver template.

**Não-objetivos:**

- `cerc-implement` em `~/.cursor/skills` (cópia gorda; alias é outro PR).
- Stash automático.
- Interpolar `git.branch_pattern` no Python.
- Commit/PR sem pedido explícito.
- Force-push. Amend na base.
- Mudar setting de Attribution do Cursor (continua fallback; não substitui o guard).
- Reescrever playbooks CERC (`git-branch.md`) — já descrevem o fluxo; naming não duplica.

## 3. Decisões fechadas

| Tema | Escolha |
|---|---|
| Abordagem | Skill + comando `git_guard.py resolve-work-branch`. Implement não fala Git. |
| Branch de trabalho | C: match pela key; 0 candidatas → perguntar se cria; 2+ e atual não serve → perguntar qual. |
| Modo B | Auditar sem checkout. Aplicar = portão iniciar atividade (`no-key` → perguntar a branch). |
| Working tree suja | Skill: `git status`. Se checkout for necessário e WT suja → parar e perguntar. Sem stash. |
| Autoria IA | Ampliar `assert-message` / `sanitize-message` para frases no corpo, sem `\bcursor\b` solto. |
| Corpo do PR | Preencher o template do repo; slot Summary/Descrição = resumo da atividade. Sem template: Summary + Test plan. |
| Runtime | Skills do engine (`~/.agents/skills/akp-*` já apontam para este clone). Sem copiar skill. |

## 4. Portão implement → git

`akp-implement` **não** commit/PR. Checkout de trabalho **não** é opcional.

```
pedido de implementar
  ├─ Modo A (Task)              → akp-git “iniciar atividade”  → só então código
  ├─ Modo B aplicar padrão      → o mesmo portão
  └─ Modo B só auditar          → branch atual, sem checkout
```

Sem branch de trabalho resolvida → **parar**. Não escreve arquivo.

Texto a retirar: “Não opera Git”. Substituir: “Não commit/PR. Iniciar atividade → `akp-git` (portão 0).”

Description do implement deve disparar leitura do `akp-git` **antes** de código (Task / aplicar padrão), não só “Não commit”.

## 5. Fluxo `akp-git` — iniciar atividade

Ordem:

1. Contexto + repo + gitflow + **branch-base** (`STACK.md` confirmada ou pergunta). Sem base → parar. Não assumir `main`/`develop`.
2. `git status`. Working tree suja **e** o próximo passo seria checkout/criar → parar e perguntar.
3. `git fetch`.
4. `git_guard.py resolve-work-branch`.
5. Agir no `status=` — sem inventar nome.

| `status` | Ação da skill |
|---|---|
| `reuse` | checkout `branch=` se current ≠ branch; se já está nela, não mexe |
| `ambiguous` | perguntar qual das `candidates=` |
| `none` | perguntar se cria pela `git.branch_pattern` a partir da base. **Não cria sozinho.** |
| `no-key` | perguntar a branch (Modo B apply, ou Task sem key no profile) |

Matching (guard): nome da branch contém a chave (`DEP-3685`), case-insensitive. `origin/feat/X` e `feat/X` = a mesma. Branches de ambiente (gitflow + `--base`) **fora** dos candidatos.

Se a branch atual já contém a key e não é base → `reuse` nela, mesmo existindo outras. `ambiguous` só quando a atual **não** serve e há 2+ candidatas.

Commit na base continua proibido (`assert-not-base`). O fluxo iniciar **antecipa** a criação; o portão de commit não some.

## 6. `resolve-work-branch`

```bash
python3 git_guard.py resolve-work-branch \
  --key DEP-3685 \
  --current <branch> \
  --base <branch-base> \
  --gitflow <path> \
  --branches "a,b,c"
```

`--branches` é para teste. Em runtime, se omitido, o comando lê branches locais + remotas do `--repo` (ou cwd). `--current` omitido → HEAD, igual `assert-not-base`.

Stdout `key=value` (mesmo estilo dos outros subcomandos):

- sempre: `status=` `current=`
- `reuse`: `branch=`
- `ambiguous`: `candidates=` (nomes normalizados, sem `origin/`, únicos, ordenados)

Exit codes (distintos; o agente não pode tratar tudo como 0):

| status | exit |
|---|---|
| `reuse` | 0 |
| `ambiguous` | 6 |
| `none` | 7 |
| `no-key` | 8 |
| `not-git` | 5 (já existe) |
| usage | 1 |

O guard **não** interpola pattern, **não** cria branch, **não** vê dirty tree.

Algoritmo:

1. Sem `--key` (vazio/omitido) → `no-key`.
2. Bases = `--base` + `--bases` + gitflow `## Branches de ambiente`.
3. Normalizar lista (`origin/` strip, dedup). Candidatas = branches cujo nome contém a key, **exceto** bases.
4. Se current (normalizado) está nas candidatas → `reuse`, `branch=current`.
5. Senão, 1 candidata → `reuse`, `branch=` essa.
6. Senão, 2+ → `ambiguous`.
7. 0 → `none`.

## 7. Commit — zero autoria de agente

Permanece: HEREDOC, sem `--trailer`, subject + corpo (resumo da atividade), `assert-message` pós-commit, sanitize+amend se HEAD desta rodada e sem push.

Aperto: `find_ai_attribution` / `assert-message` também flagra **frases de autoria** em qualquer linha do corpo, não só trailer.

Padrões (case-insensitive), exemplos canônicos:

- `generated with claude`, `generated with cursor`, `generated by copilot`
- `made with cursor` (já existe como linha)
- `gerado pelo cursor`, `gerado por claude`, `gerado por ia`
- `co-authored-by:` com nome de ferramenta (já existe)
- `🤖 generated`

**Proibido** usar `\bcursor\b` solto no corpo (falso positivo: “cursor pagination”). O hit de “cursor” só em contexto de autoria (`generated` / `made with` / `gerado pel[oa]` / `co-authored-by`).

`sanitize-message` remove as linhas hit. Push bloqueado enquanto o segundo assert falhar.

## 8. PR — resumo da atividade

Depois de `find-pr-template`:

- `template=<path>`: preencher **esse** markdown. Manter headings. O resumo da atividade vai no slot `Summary` / `Descrição` / equivalente — **o que a atividade implementou** (1–3 frases, causa → correção → efeito). Não changelog de arquivos. Não inventar `## Summary` paralelo se o template já tem o slot.
- `template=none`: playbook do contexto; senão `## Summary` (resumo da atividade) + `## Test plan`.
- Título: `git.pr_title_template`. Zero menção a IA no título/corpo.

## 9. Arquivos

| Arquivo | Mudança |
|---|---|
| `skills/akp-git/scripts/git_guard.py` | `resolve-work-branch`; frases de IA no corpo |
| `skills/akp-git/scripts/tests/test_git_guard.py` | TDD dos casos da §6 e §7 |
| `skills/akp-git/SKILL.md` | fluxo iniciar atividade; checklist; red flags; description também no implement |
| `skills/akp-git/commit-pr.md` | receita do resumo no PR |
| `skills/akp-implement/SKILL.md` | portão 0; checklist; description; retirar “Não opera Git” |
| `skills/akp-refine/SKILL.md` | handoff: implement chama git no **início** |
| `skills/using-akp/SKILL.md` | uma linha: Task → iniciar git + implement |

## 10. Teste

TDD no guard **antes** de código novo. Casos mínimos:

- key na lista, 1 candidata, current na base → `reuse` essa candidata
- current já contém a key → `reuse` current, mesmo com outra candidata
- 2 candidatas, current na base → `ambiguous`
- 0 candidatas → `none`
- sem key → `no-key`
- `origin/feat/DEP-1-foo` e `feat/DEP-1-foo` = uma candidata
- base com a key no nome **não** entra como candidata
- corpo com “Generated with Claude” → `ai-trailer` (ou status equivalente de autoria); “cursor pagination” no corpo **não** flagra
- sanitize remove a linha de IA e mantém co-author humano

Skill: portão + tabela de racionalização + red flags. Alvo: “já estou numa feat, segue”. Sem bateria de subagents nesta fatia — o predicado C é o comando.

## 11. Racionalizações a fechar na skill

| Excuse | Reality |
|---|---|
| “Não opera Git, implement só código” | Portão 0 é `akp-git` iniciar. Sem checkout resolvido, não há implementação. |
| “Branch-base no STACK já basta” | Base ≠ branch de trabalho. |
| “Já estou numa feat, segue” | Só se o nome contém a key desta atividade. Senão perguntar. |
| “Crio a branch no commit” | Tarde. Checkout **antes** de escrever. |
| “Não sei o slug, invento” | `none` / `no-key` / `ambiguous` → perguntar. |
| “WT suja, stash e checkout” | Parar e perguntar. |
| “O harness coloca Co-authored-by sozinho” | Assert pós-commit; sanitize antes do push. |
| “O subject já resume o PR” | Corpo do PR: o que a atividade implementou. |

## 12. Fora / deriva

`cerc-implement` (`~/.cursor/skills`) **não** herda este spec. Continua dizendo “Não opera Git”. Tratar como débito: virar alias de `akp-implement`, igual `cerc-git` → `akp-git`.
