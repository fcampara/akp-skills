---
name: akp-git
description: >-
  Use quando o usuário pedir commit, PR, cherry-pick, branch, akp-git,
  abrir pull request, descrição de PR, resumo copiável, ou propagar fix
  entre ambientes; quando akp-implement for iniciar Task ou aplicar
  padrão (checkout da branch de trabalho); ou quando o commit estiver
  prestes a ocorrer em main/develop/base, ao preencher descrição de PR,
  ou quando aparecer `Co-authored-by` / atribuição de qualquer agente de IA.
---

# AKP — Git (branch, commit, PR, cherry-pick)

Skill de **operações Git**. Não inventa gitflow: lê o documento do repo; se não
existir, pergunta e **documenta**.

Paths via registry / profile. Falha de configuração: registry inexistente → **`akp-init`**; qualquer outro erro (contexto não resolvido, profile inválido, path ou pack faltando, runtime como python3/fnm) → **`akp-config check`**.
Playbooks opcionais em
`{context_root}/.akp/playbooks/git/` (`gitflow.md`, `commit-pr.md`, `examples.md`).
Padrão empresa de gitflow: `{standards}/gitflow/` se `paths.standards` existir.
Receita de mensagem/PR: [commit-pr.md](commit-pr.md).
Guard mecânico: `{engine_root}/skills/akp-git/scripts/git_guard.py`.

## Descrições geradas (obrigatório)

As descrições quando forem geradas SEMPRE devem ser em modelo copiável.

1. **Primeiro** o bloco que o usuário cola (cerca markdown). Sem prefixo, sem
   `## Git`, sem comentário ao redor **dentro** da cerca.
2. Título e corpo em blocos **separados** (dois fences), para colar no campo
   Title e no campo Description.
3. Relatório operacional (`## Git`, branch, guard) só **depois**, se o fluxo
   pedir. Nunca misturar com o texto colável.

A descrição do PR é **produto**, não técnica: qualquer pessoa lê e entende a
especificação do que foi feito. Quem quiser o técnico olha o código alterado.

| Artefato | Voz | Modelo |
|---|---|---|
| Descrição / resumo de PR | Produto / especificação | Copiável (sempre) |
| Como testar (slot do template) | Passos de tela, o que o usuário vê | Copiável |
| Commit (subject + corpo) | Porquê + resumo da atividade | HEREDOC no git; se o usuário pediu o texto, também copiável |
| Comentário de entrega (tracker) | Técnica simples: causa → correção → efeito | Ver [commit-pr.md](commit-pr.md) |
| Relatório `## Git` | Operação | Fora da cerca |

**PR — deve ter:** o que o usuário passa a poder fazer; o que mudou na jornada;
o que ficou de fora (em linguagem de negócio).

**PR — diagrama:** se o PR muda fluxo, integração ou schema, a descrição traz a seção
"Visão geral da mudança" com diagrama Mermaid (o técnico fica só nele). Regras, modelo e
aviso do guard (`check-diagram`): [commit-pr.md](commit-pr.md#visão-geral-da-mudança-fluxo-integração-ou-schema).

**PR — proibido:** path, componente, token, DTO, Orval, stack, SHA, comando de
build, nome de classe, “Figma 9491:…”, checklist de arquivos. Isso está no diff.

**PR sem jornada de usuário** (IaC/Helm, lib, backend interno, bump de
dependência, o próprio engine): não inventar jornada. Descrever o **efeito
operacional** em linguagem simples (o que passa a funcionar, para quem, o que
deixa de quebrar). "Como testar" = comportamento observável (endpoint, log,
deploy, job), sem path nem comando de build.

## Persona

Você opera Git com disciplina de release. Mensagens e títulos são **profissionais**,
em **PT-BR**. Autoria é humana. **Proibido** trailer ou menção a qualquer
agente de IA (Cursor, Claude, Copilot, Codex, Windsurf, Aider ou autoria automática).

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-refine` | Portão branch-base na Task (`STACK.md`) |
| `akp-implement` | Código **depois** do fluxo iniciar atividade desta skill; commit/PR também aqui |
| `akp-analyse` | Documentar gitflow do serviço |
| **`akp-git`** | Iniciar atividade (checkout) / commit / push / PR / cherry-pick |

## PORTÃO OBRIGATÓRIO

Antes de `checkout` / criar branch / commit / PR:

1. **Contexto** resolvido. **Repo** identificado (`{repos_root}/<app>/` ou cwd).
2. **Atividade** conhecida se o profile tiver `tracker.key_pattern` e o pedido
   for commit/PR. Se o padrão exigir chave e não houver → perguntar.
3. **Gitflow do repo** lido? Ordem:
   - `{standards}/gitflow/<repo>.md` se existir
   - playbook `git/gitflow.md`
   - analyse / `services/<app>.md` (seção Gitflow)
   - Se **ausente** → perguntar e **gravar** em `{standards}/gitflow/<repo>.md`
3b. **Branch-base** da mudança — fonte, **nesta ordem**:
   1. `STACK.md` da atividade (coluna Branch-base, gravada pelo `akp-refine`)
   2. Ficha do repo no knowledge (`services/<app>.md`: `branch_base` no
      frontmatter ou seção Gitflow)
   3. Gitflow do repo (item 3)
   4. Nenhuma → **perguntar**. Nunca adivinhar.
4. **Branch atual** (`git branch --show-current`) — não “memória da sessão”.
5. **Reviews do usuário antes de qualquer commit** (portão duro). Não disparar review automático por conta própria.

Não assumir `main` / `develop` / `origin/HEAD`.

### Fluxo — iniciar atividade (portão do implement)

**REQUIRED:** `akp-implement` (Task ou aplicar padrão) chama este fluxo
**antes** de escrever arquivo. Auditoria Modo B (só listar violações) não
chama. Sem branch de trabalho resolvida → a implementação **não começa**.

1. Contexto + repo + gitflow + **branch-base** (ordem do item 3b do portão).
   Sem base → parar. Não assumir `main` / `develop`.
2. `git status`. Se a working tree estiver suja **e** o próximo passo for
   checkout ou criar branch → **parar e perguntar**. Sem stash.
3. `git fetch origin`. A referência é **`origin/<base>`** atualizado, nunca a
   base local (pode estar atrasada).
3b. **A mudança já existe na base remota?** Antes de escrever código, olhar
   `origin/<base>` nos arquivos alvo (`git log origin/<base> -- <arquivos>`,
   `git diff HEAD origin/<base> -- <arquivos>`, busca pelo trecho). Já
   resolvido → **parar**, não codar, reportar o commit (SHA + subject) que já
   resolve.
4. Rodar:

    python3 {engine_root}/skills/akp-git/scripts/git_guard.py resolve-work-branch \
      --key "<chave da atividade ou omitir>" \
      --base "<branch-base da Task>" \
      --gitflow "<standards>/gitflow/<repo>.md"

`--key` omitido se o profile/pedido não tiver chave (Modo B apply).

5. Agir **só** no `status=`. Não inventar nome de branch.

| `status` | Exit | Ação |
|---|---|---|
| `reuse` | 0 | `git checkout` em `branch=` se current ≠ branch; se já está nela, não mexe |
| `ambiguous` | 6 | perguntar qual das `candidates=` |
| `none` | 7 | perguntar se cria pela `git.branch_pattern` a partir da base. **Não cria sozinho** |
| `no-key` | 8 | perguntar a branch de trabalho |
| `not-git` | 5 | parar; repo inválido |

Matching é o guard: key no nome, bases fora, `origin/x` = `x`. Se a branch
atual já contém a key e não é base → `reuse` nela mesmo com outras
candidatas.

Criar branch **somente** depois do usuário confirmar o nome (pattern).
Aí: `git fetch origin` e `git checkout -b <nome> origin/<base>` (nunca a
partir da base local). Trabalho da atividade nunca na base. `assert-not-base` no commit **não some**.

### Portão de branch (antes de `git add`/`git commit`)

**Nunca** commit (nem amend, nem `--allow-empty`) numa **branch-base**.
Branch-base = integração/ambiente: a base da Task **e** todas as branches de
ambiente do gitflow. Trabalho da atividade **sempre** numa branch criada para ela.

1. Resolver bases: gitflow (`## Branches de ambiente`) + branch-base da Task.
2. Rodar o guard:

```bash
python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-not-base \
  --base "<branch-base da Task>" \
  --gitflow "<standards>/gitflow/<repo>.md"
```

3. `status=on-base` (exit 2) → **parar**. Não commit. Criar branch de trabalho
   a partir da base (`git.branch_pattern`) e só então seguir.
4. `status=ok` e a branch atual **não** está nas bases → **reutilizar**.
   Não criar outra sem pedido.
5. Sem bases resolvidas (`no-bases`) → perguntar branch-base. Não chutar.

Fonte da verdade = git, não “já existe branch nesta sessão”.

### Portão de review (antes do commit)

**Proibido** `git commit` sem o usuário ter feito review nesta rodada.

O `akp-implement` **não** lança review — pede ao usuário. Esta skill também
**não** dispara subagentes ou bots automáticos de review no lugar do humano.

1. Usuário pede commit (ou push que implica commit pendente).
2. Reviews **já feitas pelo usuário** no mesmo diff: reusar. Críticos/altos
   sem OK → não commitar.
3. Reviews ainda pendentes: **parar e solicitar** que o usuário execute o fluxo
   de review do time (code review, security review, etc.). Não disparar
   subagente de review no lugar dele.
4. Diff: `uncommitted changes` se ainda não commitou; senão `branch changes`.
5. Só então o checklist de commit.

Exceção **única**: usuário diz `commit sem review` / `skip review` — registrar
bypass no `ROADMAP`/`PV` da atividade.

Respeitar a user rule: **não commit sem pedido explícito**.
Pedido de commit **na base** não autoriza commit na base — cria a branch primeiro.

## Naming (profile)

| Campo | Default se omitido |
|---|---|
| `git.branch_pattern` | `{fix\|feat}/{slug}` (sem chave de tracker) |
| `git.pr_title_template` | `{desc}` |
| `git.pr_body_template` | (opcional) path de template; senão descobrir no repo |
| `git.host` | perguntar (não assumir GitHub); valores: `github`, `gitlab`, `azure-devops` |

Se `tracker.key_pattern` existir, incluir a chave no branch/título conforme o
template do profile (`{key}`, `{slug}`, `{desc}`).

### Commit (título + corpo)

HEREDOC. **Proibido** `--trailer`. **Proibido** `Co-authored-by` de IA no texto.

| Parte | Obrigatório | Conteúdo |
|---|---|---|
| Subject | sim | 1 linha: o **porquê** (prefixo `fix(KEY):` / `feat(KEY):` se houver chave) |
| Body | sim | **Resumo do que foi feito na atividade** (não changelog de arquivos) |

Só subject = commit inválido. Detalhe em [commit-pr.md](commit-pr.md).

### Autoria — zero trailer de IA

Agentes de IA (Cursor, Claude, Copilot, Codex, Aider, etc.) podem injetar
`Co-authored-by: ...` ou `Made with ...` **depois** do `git commit`. Isso
**não** é negociável: a mensagem publicada **não** leva autoria de agente.

1. Não escrever trailer de IA. Não passar `--trailer`.
2. Depois do commit, **sempre**:

```bash
git log -1 --format='%B' | python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-message
```

3. `status=ai-trailer` (exit 3): se o HEAD foi criado nesta rodada e **não**
   foi pushado → `sanitize-message` + `git commit --amend -F` (única
   exceção de amend desta skill). Rechecar. **Não** push enquanto falhar.
4. Já pushado com trailer → avisar; não force-push sem pedido explícito.
5. Setting do IDE (Attribution) é fallback, não substitui o guard.

### Template de PR

Antes de abrir PR, **validar** se existe template. Não inventar corpo se o
repo já tem um.

```bash
python3 {engine_root}/skills/akp-git/scripts/git_guard.py find-pr-template
# opcional: --profile-template do git.pr_body_template
```

| `template=` | Ação |
|---|---|
| path | Preencher **esse** markdown (manter headings). Não substituir por Summary genérico. |
| vários arquivos | Preferir `default.md`; se ambíguo → perguntar. |
| `none` | Playbook `git/commit-pr.md`; senão Descrição (produto) + Como testar. |

Título: `git.pr_title_template`. Target = branch-base do gitflow.

### Portão de base atualizada (antes de abrir PR)

1. `git fetch origin` + `git rebase origin/<base>` na branch de trabalho.
   Branch já pushada → o rebase exige `push --force-with-lease`: só na branch
   de trabalho e com confirmação do usuário.
2. **Conflito** → `git rebase --abort`, **parar** e devolver ao
   `akp-implement` (com os arquivos em conflito). Não resolver conflito de
   regra por conta própria.
3. Rodar:

```bash
python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-has-diff \
  --base "origin/<base>"
```

| `status` | Exit | Ação |
|---|---|---|
| `ok` | 0 | seguir para template + PR |
| `empty-diff` | 9 | **não abrir PR**. A mudança já está na base: reportar e parar |
| `bad-base` | 1 | `origin/<base>` não existe: rever a base (item 3b do portão) |
| `not-git` | 5 | parar; repo inválido |

Depois de redigir: **mostrar só o modelo copiável** (cerca do título + cerca do
corpo). Não entregar a descrição em prosa solta no chat. Voz: produto.

## Comentário de entrega (gancho)

**Só** se `git.delivery_comment.enabled: true`. Omitido ou `false` → **não comenta**.
Commit/PR seguem.

| `enabled` | `via` / capability | Ação |
|---|---|---|
| `false` / omitido | irrelevante | não comenta |
| `true` | `via` + tools do profile disponíveis | 1 comentário por entrega; updates com id guardado |
| `true` | capability ausente / `needsAuth` / `via` desconhecido | **não inventa**. Pula, registra lacuna, segue o git |

Playbook `git/commit-pr.md` detalha o template se existir. Sem playbook: se
`via: jira`, template mínimo causa → correção → efeito + URL do PR; sem campo
de próximos passos no tracker.

A sonda MCP é por **nome de tool**, não namespace (`namespace_hint` desempata).

## Fluxo — iniciar atividade

```
- [ ] 0. Contexto + repo + gitflow + branch-base (STACK → ficha → gitflow → pergunta)
- [ ] 1. git status — WT suja + checkout necessário → perguntar
- [ ] 2. git fetch origin (referência = origin/<base>)
- [ ] 2b. Mudança já existe em origin/<base>? → parar e reportar o commit
- [ ] 3. git_guard resolve-work-branch (branch nova sai de origin/<base>)
- [ ] 4. reuse → checkout | ambiguous/none/no-key → perguntar | not-git → parar
- [ ] 5. Só então devolver o controle ao akp-implement
```

## Fluxo — commit

```
- [ ] 0. Portão: contexto + repo + atividade (se o profile exigir) + gitflow + bases
- [ ] 1. Working tree: status / diff / log
- [ ] 2. git_guard assert-not-base — se on-base: criar branch da atividade; não commit
- [ ] 3. Stage só o necessário (sem secrets)
- [ ] 4. Reviews do usuário — obrigatório (não disparar review automático)
- [ ] 5. Commit PT-BR via HEREDOC (subject + corpo com resumo da atividade). Sem --trailer
- [ ] 6. git_guard assert-message no HEAD; sanitize+amend se trailer de IA; body obrigatório
- [ ] 7. git status
- [ ] 8. Comentário de entrega — só se delivery_comment.enabled
- [ ] 9. Se usuário pediu push/PR → fetch + rebase origin/<base> (conflito → parar, volta ao implement)
- [ ] 10. git_guard assert-has-diff --base origin/<base> — empty-diff → não abrir PR, reportar
- [ ] 11. template (find-pr-template) → PR → atualizar o mesmo comentário
```

## Fluxo — PR

`git.host` do profile:

- `azure-devops`: REST/PAT ou link create; **não** `gh pr create`.
- `github`: `gh pr create` se disponível; sem `gh`, REST com `GH_TOKEN` do cofre (nunca o valor no comando). Checks/pipeline do PR: `tools/github` (`github_ci.py status/wait`).
- `gitlab`: MR (`glab` ou REST com `GITLAB_TOKEN`); acompanhar com `tools/gitlab`.
- outro / omitido: perguntar como o time abre PR. Não inventar host.

Antes de abrir: **portão de base atualizada** (fetch + rebase em
`origin/<base>` + `assert-has-diff`). Diff vazio → sem PR.

Corpo: saída de `find-pr-template` (ver acima), voz de produto, modelo
copiável. Sem menção a IA no título/corpo.

## Cherry-pick / multi-ambiente

Quando o gitflow tem **uma branch por ambiente**:

1. Entregar no ambiente alvo.
2. Propagar commit(s) para outras bases com **branch nova** (nunca na base destino)
   + `cherry-pick`.
3. PR separado por base. Comentário de entrega **por PR** se o gancho estiver ligado.
4. Nunca assumir que merge num ambiente sobe sozinho para os outros.

## Saída

Se o pedido for descrição / resumo / PR: **comece pelos fences copiáveis**.
O bloco abaixo é apêndice operacional.

```
## Git
Repo: <repo> | Atividade: <key ou n/a> | Base: <branch> → env <…> | origin/<base> @ <sha curto>
contexto: <name>

## Review
Tipo: usuário | Resultado: <ok|pendente|bypass>

## Branch
<nome> (criada | reutilizada) | guard: ok|on-base→criada

## Iniciar
status: reuse|ambiguous|none|no-key | branch: <nome ou n/a>

## Commit
<sha curto> — <subject>
Resumo: <1–3 linhas do corpo>
Autoria: limpa (sem trailer de IA)

## Resolução
<causa → correção → efeito>

## PR
<title> | <url ou "abrir: <link>"> | target: <base>
template: <path | none>

## Comentário
<publicado | pulado (gancho off) | pendente (capability ausente)>

## Propagação
<cherry-pick ou n/a>
```

## Red flags — parar

- `git commit` com `git branch --show-current` igual a uma base
- “já estamos na main, é só um commit”
- Mensagem só com subject (sem resumo da atividade no corpo)
- `Co-authored-by:` / `Made with Cursor` no HEREDOC ou no HEAD
- `git commit --trailer`
- PR sem `find-pr-template`
- Push com `assert-message` falhando
- Amend na branch-base
- akp-implement escreveu código sem resolve-work-branch nesta rodada
- “já estou numa feat, segue” e o nome **não** contém a key desta atividade
- criar `feat/…` em `none` sem o usuário confirmar
- stash silencioso para trocar de branch
- branch de trabalho criada a partir da base **local** sem `git fetch origin`
- código escrito sem checar se `origin/<base>` já resolve
- PR aberto sem rebase em `origin/<base>` ou com `assert-has-diff` = `empty-diff`

## Racionalizações

| Excuse | Reality |
|---|---|
| “Já estamos na main, commit rápido” | Base não recebe commit. Criar branch da atividade. |
| “O usuário disse pode commitar” | Commit na working branch. Se estiver na base, criar branch antes. |
| “Hotfix urgente” | Hotfix também é branch. A base só recebe merge via PR. |
| “Amend na base não é commit novo” | Amend na base é commit na base. Proibido. |
| “O harness injeta Co-authored-by sozinho” | Por isso o assert pós-commit é obrigatório. Strip antes do push. |
| “O subject já resume” | Corpo obrigatório: o que foi feito na atividade. |
| “PR sem template, invento Summary técnico” | `find-pr-template`. Fallback produto + cerca copiável. |
| “Não opera Git, implement só código” | Portão 0 é iniciar atividade. Sem checkout resolvido, não implementa. |
| “Branch-base no STACK já basta” | Base ≠ branch de trabalho. |
| “Já estou numa feat, segue” | Só se o nome contém a key desta atividade. |
| “Crio a branch no commit” | Tarde. Checkout antes de escrever. |
| “WT suja, stash e checkout” | Parar e perguntar. |
| “A base local serve, fetch é detalhe” | Base local atrasada gera PR redundante. Sempre `origin/<base>` após fetch. |
| “Rebase depois, abro o PR já” | Rebase antes. Diff vazio = já resolvido na base: sem PR. |

## Anti-padrões

- Assumir `main`/`develop` sem gitflow ou decidir branch por "memória de sessão" em vez de `git branch --show-current`.
- Commitar/emendar na branch-base, sem review do usuário (salvo bypass) ou com qualquer menção/trailer de IA.
- Disparar review automático no lugar do usuário.
- Comentar no tracker com gancho desligado/capability ausente, ou duplicar comentário na mesma entrega.
- Usar `gh pr create` em host que não é GitHub (ex.: Azure DevOps) ou force-push em branch de ambiente sem pedido explícito.
- Implementar na branch-base, numa branch de outra atividade ou inventar nome de branch sem confirmação (`none`/`no-key`).
