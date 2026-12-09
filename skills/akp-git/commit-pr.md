# Commit e PR (akp-git)

Guard: `{engine_root}/skills/akp-git/scripts/git_guard.py`.

## Commit — só sob pedido, após o usuário fazer as reviews, fora da base

Ordem fixa:

1. `git status` / `git diff` (staged + unstaged) / `git log -5 --oneline`
2. `git_guard.py assert-not-base` — `on-base` → criar branch da atividade; **não** commit
3. Não staged secrets (`.env`, credentials, etc.)
4. **Reviews do usuário (obrigatório)** — não disparar review automático; pedir se pendente
5. Mensagem PT-BR via HEREDOC — subject (porquê) + **corpo (resumo do que foi feito)**
6. `git log -1 --format='%B' | git_guard.py assert-message`
7. Comentário de entrega — só se `git.delivery_comment.enabled`

### Forma da mensagem

```bash
git commit -m "$(cat <<'EOF'
fix(DEP-3434): restaurar path GCS ATC sem prefixo BCB_REPORTS

Resumo: o job ATC lia o bucket com prefixo BCB_REPORTS e quebrava o
relatório em INT. Removi o prefixo no path HML e alinhei o conf ao
layout ATC. Sem mudança de schema.

EOF
)"
```

| Parte | Função |
|---|---|
| Subject | Porquê, 1 linha |
| Corpo após linha em branco | O que foi feito na atividade (causa → correção → efeito). Não listar arquivos. |

**Proibido:** `--trailer`; `Co-authored-by` de Cursor/Copilot/Claude/IA; subject sem corpo;
commit/`amend` na branch-base.

### Trailer de IA no HEAD

O harness pode injetar trailer **depois** do commit. Se `assert-message` sair
`ai-trailer` e o commit for desta rodada **sem** push:

```bash
git log -1 --format='%B' \
  | python3 {engine_root}/skills/akp-git/scripts/git_guard.py sanitize-message \
  > /tmp/akp-commit-msg
python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-message --file /tmp/akp-commit-msg
git commit --amend -F /tmp/akp-commit-msg
git log -1 --format='%B' | python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-message
```

Não push enquanto o segundo assert falhar. Co-author **humano** permanece.

## Template de PR

Voz e formato: regra única em [SKILL.md § Descrições geradas](SKILL.md#descrições-geradas-obrigatório)
(modelo copiável, voz de produto, caso de PR sem jornada de usuário).

Preencher o template do repo **sem** transformar Descrição/Contexto em
changelog de implementação (sem path, DTO, token, comando, SHA).

```bash
python3 {engine_root}/skills/akp-git/scripts/git_guard.py find-pr-template --repo .
```

Procura, nesta ordem: `git.pr_body_template` do profile (se o arquivo existir);
`.github/pull_request_template.md`; `.github/PULL_REQUEST_TEMPLATE.md`;
`docs/pull_request_template.md`; raiz `pull_request_template.md`;
`.azuredevops/pull_request_template.md`; globs
`.github/PULL_REQUEST_TEMPLATE/*`, `.gitlab/merge_request_templates/*`.

`template=<path>` → preencher **esse** arquivo (manter headings).
Slot de resumo: heading `Summary` / `Descrição` / equivalente. Conteúdo
**obrigatório**: especificação de produto (jornada / o que o usuário ganhou;
sem jornada → efeito operacional, ver SKILL.md).
Não listar arquivos. Não criar `## Summary` paralelo se o template já tem o slot.

`template=none` → playbook do contexto; senão o fallback:

    ## Descrição
    <o que o usuário passa a ver ou fazer, e o que ficou de fora>

    ## Como testar
    - [ ] <passo de tela, ou comportamento observável se não houver tela>

Título: `git.pr_title_template`. Sem menção a IA.

Entregar no chat: cerca do título, cerca do corpo. Nada de prosa solta.

## Comentário de entrega (se o gancho estiver ligado)

**Tom:** simples, direto, técnico. Causa → correção → efeito.

| Artefato | Conteúdo |
|---|---|
| Commit | Subject = porquê; corpo = resumo da atividade |
| Tracker (1 comentário) | **Resolução** + **PR** — sem chave duplicada, Commit, Próximo, target |

```markdown
### <repo>

**Resolução:** <causa>. <correção (onde)>. <efeito>.

**PR:** <url>
```

**Anti-spam:** 1º post guarda `comment.id` no `ROADMAP.md`; updates usam id.
Nunca recriar o mesmo tema.
