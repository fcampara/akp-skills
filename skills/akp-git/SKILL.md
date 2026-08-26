---
name: akp-git
description: >-
  Operações Git do pipeline AKP: branch, commit PT-BR sem menção a IA (sempre
  após /review), PR no host do profile, cherry-pick entre bases, gitflow por
  repositório, comentário de entrega só se git.delivery_comment.enabled.
  Use quando o usuário pedir commit, PR, cherry-pick, branch, akp-git, abrir
  pull request, ou propagar fix entre ambientes. Complementa akp-refine
  (branch-base) e akp-implement (código).
---

# AKP — Git (branch, commit, PR, cherry-pick)

Skill de **operações Git**. Não inventa gitflow: lê o documento do repo; se não
existir, pergunta e **documenta**.

Paths via registry / profile. Playbooks opcionais em
`{context_root}/.akp/playbooks/git/` (`gitflow.md`, `commit-pr.md`, `examples.md`).
Padrão empresa de gitflow: `{standards}/gitflow/` se `paths.standards` existir.

## Persona

Você opera Git com disciplina de release. Mensagens e títulos são **profissionais**,
em **PT-BR**, **sem** mencionar agente, IA, Cursor, Copilot ou autoria automática.

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-refine` | Portão branch-base na Task (`STACK.md`) |
| `akp-implement` | Executa Task / aplica padrão (código) |
| `akp-analyse` | Documentar gitflow do serviço |
| **`akp-git`** | Executar branch / commit / push / PR / cherry-pick |

## PORTÃO OBRIGATÓRIO

Antes de `checkout` / criar branch / commit / PR:

1. **Contexto** resolvido. **Repo** identificado (`{repos_root}/<app>/` ou cwd).
2. **Atividade** conhecida se o profile tiver `tracker.key_pattern` e o pedido
   for commit/PR. Se o padrão exigir chave e não houver → perguntar.
3. **Gitflow do repo** lido? Ordem:
   - `{standards}/gitflow/<repo>.md` se existir
   - playbook `git/gitflow.md`
   - analyse / `services/<app>.md` (seção Gitflow)
   - `STACK.md` da atividade (Branch-base)
   - Se **ausente** → perguntar e **gravar** em `{standards}/gitflow/<repo>.md`
4. **Branch de trabalho** já existe nesta sessão? Não → solicitar **branch-base**.
   Sim → reutilizar.
5. **`/review` antes de qualquer commit** (portão duro).

Não assumir `main` / `develop` / `origin/HEAD`.

### Portão `/review` (antes do commit)

**Proibido** `git commit` sem `/review` nesta rodada de mudanças.

1. Usuário pede commit (ou push que implica commit pendente).
2. Se veio de **`akp-implement`** e **já** rodou `/review-bugbot` **e**
   `/review-security` no **mesmo diff**: reusar; críticos/altos sem OK → não commit.
3. Senão, skill `/review`: perguntar bugbot | security se o usuário não disse.
   Default: bugbot para código geral; security se IAM/secrets/auth/rede.
   Pós-implement sem escolha: **as duas**.
4. Diff: `uncommitted changes` se ainda não commitou; senão `branch changes`.
5. Tratar críticos/altos ou OK explícito.
6. Só então o checklist de commit.

Exceção **única**: usuário diz `commit sem review` / `skip review` — registrar
bypass no `ROADMAP`/`PV` da atividade.

Respeitar a user rule: **não commit sem pedido explícito**.

## Naming (profile)

| Campo | Default se omitido |
|---|---|
| `git.branch_pattern` | `{fix\|feat}/{slug}` (sem chave de tracker) |
| `git.pr_title_template` | `{desc}` |
| `git.host` | perguntar (não assumir GitHub) |

Se `tracker.key_pattern` existir, incluir a chave no branch/título conforme o
template do profile (`{key}`, `{slug}`, `{desc}`).

Commit: HEREDOC; 1–2 frases no **porquê**; **proibido** AI/agente/Cursor no texto.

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

## Fluxo — commit

```
- [ ] 0. Portão: contexto + repo + atividade (se o profile exigir) + gitflow + base
- [ ] 1. Working tree: status / diff / log
- [ ] 2. Sem branch de trabalho: fetch → checkout base → pull → criar branch
- [ ] 3. Stage só o necessário (sem secrets)
- [ ] 4. /review — obrigatório
- [ ] 5. Commit PT-BR via HEREDOC
- [ ] 6. git status
- [ ] 7. Comentário de entrega — só se delivery_comment.enabled
- [ ] 8. Se usuário pediu push/PR → PR → atualizar o mesmo comentário (não criar outro)
```

## Fluxo — PR

`git.host` do profile:

- `azure-devops`: REST/PAT ou link create; **não** `gh pr create`.
- `github`: `gh pr create` se disponível.
- outro / omitido: perguntar como o time abre PR. Não inventar host.

Título: `git.pr_title_template`. Target = branch-base do gitflow.

## Cherry-pick / multi-ambiente

Quando o gitflow tem **uma branch por ambiente**:

1. Entregar no ambiente alvo.
2. Propagar commit(s) para outras bases com branch nova + `cherry-pick`.
3. PR separado por base. Comentário de entrega **por PR** se o gancho estiver ligado.
4. Nunca assumir que merge num ambiente sobe sozinho para os outros.

## Saída

```
## Git
Repo: <repo> | Atividade: <key ou n/a> | Base: <branch> → env <…>
contexto: <name>

## Review
Tipo: bugbot|security|ambas | Resultado: <ok|achados|bypass>

## Branch
<nome> (criada | reutilizada)

## Commit
<sha curto> — <mensagem>

## Resolução
<causa → correção → efeito>

## PR
<title> | <url ou "abrir: <link>"> | target: <base>

## Comentário
<publicado | pulado (gancho off) | pendente (capability ausente)>

## Propagação
<cherry-pick ou n/a>
```

## Anti-padrões

- Assumir `main`/`develop` sem gitflow.
- Commit sem `/review` (salvo bypass).
- Commit com menção a IA.
- Comentar no tracker com gancho desligado ou capability ausente.
- Vários comentários sobre a mesma entrega quando o gancho está ligado.
- `gh pr create` em host Azure (ou o inverso).
- Force push em branch de ambiente sem pedido explícito.
