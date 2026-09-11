# AKP Git start-activity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O implement só escreve código depois do `akp-git` resolver a branch de trabalho; commit/PR sem autoria de agente e com resumo do que a atividade implementou.

**Architecture:** Predicado C no `git_guard.py` (`resolve-work-branch`). Skills só agem no `status=`. Implement chama esse fluxo como portão 0 (Task e aplicar padrão; auditoria Modo B dispensa). Detector de IA passa a cobrir frases no corpo da mensagem.

**Tech Stack:** Python 3, pytest, Markdown das skills `akp-git` / `akp-implement` / `akp-refine` / `using-akp`.

## Global Constraints

- Spec: `docs/superpowers/specs/2026-08-27-akp-git-start-activity-design.md`. Não alargar não-objetivos.
- TDD: teste falha primeiro; sem código de produção antes.
- Guard **não** interpola `git.branch_pattern`, **não** cria branch, **não** inspeciona working tree suja.
- Exit codes novos: `ambiguous=6`, `none=7`, `no-key=8`. Não reusar 2 (`on-base`).
- Matching da key: substring case-insensitive no nome normalizado. Bases fora. `origin/x` = `x`.
- Autoria IA: sem `\bcursor\b` solto no corpo.
- `cerc-implement` em `~/.cursor/skills`: **não** mexer.
- Commits só se o humano pedir. Passos “Commit” abaixo: preparar a mensagem, não `git commit` até pedido explícito.
- Idioma PT-BR nas skills. Runtime já aponta `~/.agents/skills/akp-*` → este clone; não copiar skill.

---

## File map

| Path | Responsabilidade |
|---|---|
| `skills/akp-git/scripts/git_guard.py` | `resolve_work_branch`, CLI, frases de IA no corpo |
| `skills/akp-git/scripts/tests/test_git_guard.py` | TDD do guard |
| `skills/akp-git/SKILL.md` | Fluxo iniciar atividade + red flags |
| `skills/akp-git/commit-pr.md` | Receita do resumo no PR |
| `skills/akp-implement/SKILL.md` | Portão 0; retirar “Não opera Git” |
| `skills/akp-refine/SKILL.md` | Handoff: git no início do implement |
| `skills/using-akp/SKILL.md` | Tabela: Task → git iniciar + implement |

---

### Task 1: Frases de autoria de IA no corpo do commit

**Files:**
- Modify: `skills/akp-git/scripts/git_guard.py` (`AI_BODY_RE`, `_is_ai_attribution_line` / `find_ai_attribution`)
- Test: `skills/akp-git/scripts/tests/test_git_guard.py`

**Interfaces:**
- Consumes: `find_ai_attribution(message: str) -> list[str]`, `assert_message`, `sanitize_message` já existentes; status continua `ai-trailer` (exit 3)
- Produces: linha com frase canônica de autoria entra no hit; “cursor pagination” não entra

- [ ] **Step 1: Write the failing tests**

Acrescentar no fim de `skills/akp-git/scripts/tests/test_git_guard.py`:

```python
def test_body_generated_with_claude_detected():
    msg = "fix: foo\n\nResumo: bar.\n\nGenerated with Claude\n"
    hits = gg.find_ai_attribution(msg)
    assert hits
    status, code = gg.assert_message(msg)
    assert status == "ai-trailer" and code == gg.EXIT_AI_TRAILER


def test_body_gerado_pelo_cursor_detected():
    msg = "fix: foo\n\nResumo: bar.\n\nGerado pelo Cursor\n"
    assert gg.find_ai_attribution(msg)


def test_body_robot_generated_detected():
    msg = "fix: foo\n\nResumo: bar.\n\n🤖 Generated\n"
    assert gg.find_ai_attribution(msg)


def test_cursor_pagination_not_flagged():
    msg = (
        "fix: foo\n\n"
        "Resumo: usei cursor pagination no endpoint de lista.\n"
    )
    assert gg.find_ai_attribution(msg) == []
    status, code = gg.assert_message(msg)
    assert status == "ok" and code == 0


def test_sanitize_strips_body_ai_phrase():
    msg = (
        "fix: foo\n\n"
        "Resumo: bar.\n\n"
        "Generated with Claude\n"
        "Co-authored-by: Ana Silva <ana@empresa.com>\n"
    )
    out = gg.sanitize_message(msg)
    assert "Claude" not in out
    assert "Ana Silva" in out
    assert "Resumo: bar." in out
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
python3 -m pytest skills/akp-git/scripts/tests/test_git_guard.py::test_body_generated_with_claude_detected skills/akp-git/scripts/tests/test_git_guard.py::test_body_gerado_pelo_cursor_detected skills/akp-git/scripts/tests/test_git_guard.py::test_body_robot_generated_detected skills/akp-git/scripts/tests/test_git_guard.py::test_cursor_pagination_not_flagged skills/akp-git/scripts/tests/test_git_guard.py::test_sanitize_strips_body_ai_phrase -v
```

Expected: FAIL (`assert hits` false ou `status == "ok"` no caso Claude — hoje só trailer conta).

- [ ] **Step 3: Write minimal implementation**

Em `skills/akp-git/scripts/git_guard.py`, depois de `MADE_WITH_RE`:

```python
AI_BODY_RE = re.compile(
    r"(?i)(?:"
    r"generated\s+with\s+(?:claude|cursor|copilot|chatgpt|openai|gemini|anthropic)|"
    r"generated\s+by\s+(?:claude|cursor|copilot|chatgpt|openai|gemini|anthropic|an?\s+ai)|"
    r"made\s+with\s+cursor|"
    r"gerado\s+pel[oa]\s+(?:cursor|claude|copilot|ia)|"
    r"gerado\s+por\s+(?:cursor|claude|copilot|ia)|"
    r"🤖\s*generated"
    r")"
)
```

Alterar `_is_ai_attribution_line` para, **depois** dos checks de co-author / made-with, retornar `True` se `AI_BODY_RE.search(s)`:

```python
def _is_ai_attribution_line(line: str) -> bool:
    s = line.strip()
    m = COAUTHOR_RE.match(s)
    if m and AI_NAME_RE.search(m.group(1)):
        return True
    m = MADE_WITH_RE.match(s)
    if m and AI_NAME_RE.search(m.group(1)):
        return True
    if re.match(r"(?i)^made with cursor\s*$", s):
        return True
    if AI_BODY_RE.search(s):
        return True
    return False
```

Não usar `\bcursor\b` solto. `find_ai_attribution` / `sanitize_message` / `assert_message` não mudam de assinatura.

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
python3 -m pytest skills/akp-git/scripts/tests/test_git_guard.py -v
```

Expected: PASS (suite inteira, inclusive testes antigos de trailer).

- [ ] **Step 5: Commit (só se o humano pedir)**

```
fix(akp-git): detectar autoria de IA no corpo do commit
```

---

### Task 2: Função `resolve_work_branch`

**Files:**
- Modify: `skills/akp-git/scripts/git_guard.py`
- Test: `skills/akp-git/scripts/tests/test_git_guard.py`

**Interfaces:**
- Consumes: `normalize_branch`, `parse_gitflow_bases` (não chamar gitflow aqui — o caller passa `bases`)
- Produces:

```python
EXIT_AMBIGUOUS = 6
EXIT_NONE = 7
EXIT_NO_KEY = 8

def resolve_work_branch(
    key: str | None,
    current: str,
    branches: list[str],
    bases: list[str],
) -> tuple[str, int, str, list[str]]:
    """status, exit_code, reuse_branch, candidates (normalizados, únicos, sorted)."""
```

Status: `reuse` (0) | `ambiguous` (6) | `none` (7) | `no-key` (8). `reuse_branch` só preenchido em `reuse`. `candidates` preenchido em `ambiguous` (e pode ir vazio nos outros).

Algoritmo (spec §6):

1. key None ou `key.strip()==""` → `("no-key", 8, "", [])`
2. `candidates` = nomes normalizados em `branches` que contêm a key (casefold), **exceto** bases normalizadas; dedup; `sorted`
3. `cur = normalize_branch(current)`
4. se `cur` ∈ candidates → `("reuse", 0, cur, [])`
5. senão 1 candidata → `("reuse", 0, essa, [])`
6. senão 2+ → `("ambiguous", 6, "", candidates)`
7. 0 → `("none", 7, "", [])`

- [ ] **Step 1: Write the failing tests**

Acrescentar em `test_git_guard.py`:

```python
def test_resolve_reuse_single_candidate_while_on_base():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-3685",
        "dev",
        ["dev", "feat/DEP-3685-foo", "origin/main"],
        ["dev", "main"],
    )
    assert status == "reuse" and code == 0
    assert branch == "feat/DEP-3685-foo"
    assert cands == []


def test_resolve_reuse_current_even_if_other_candidates():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "feat/DEP-1-aaa",
        ["feat/DEP-1-aaa", "feat/DEP-1-bbb", "dev"],
        ["dev"],
    )
    assert status == "reuse" and code == 0
    assert branch == "feat/DEP-1-aaa"
    assert cands == []


def test_resolve_ambiguous_when_current_not_a_candidate():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "dev",
        ["feat/DEP-1-aaa", "feat/DEP-1-bbb", "dev"],
        ["dev"],
    )
    assert status == "ambiguous" and code == gg.EXIT_AMBIGUOUS
    assert branch == ""
    assert cands == ["feat/DEP-1-aaa", "feat/DEP-1-bbb"]


def test_resolve_none():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-9",
        "dev",
        ["dev", "feat/other"],
        ["dev"],
    )
    assert status == "none" and code == gg.EXIT_NONE
    assert branch == "" and cands == []


def test_resolve_no_key():
    status, code, branch, cands = gg.resolve_work_branch(
        None, "dev", ["feat/DEP-1-x"], ["dev"]
    )
    assert status == "no-key" and code == gg.EXIT_NO_KEY
    status2, code2, _, _ = gg.resolve_work_branch("  ", "dev", ["feat/DEP-1-x"], ["dev"])
    assert status2 == "no-key" and code2 == gg.EXIT_NO_KEY


def test_resolve_dedupes_origin():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "dev",
        ["origin/feat/DEP-1-foo", "feat/DEP-1-foo", "dev"],
        ["dev"],
    )
    assert status == "reuse" and code == 0
    assert branch == "feat/DEP-1-foo"
    assert cands == []


def test_resolve_base_containing_key_is_not_candidate():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "main",
        ["main", "hotfix-DEP-1-prod"],
        ["main", "hotfix-DEP-1-prod"],
    )
    assert status == "none" and code == gg.EXIT_NONE
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
python3 -m pytest skills/akp-git/scripts/tests/test_git_guard.py::test_resolve_reuse_single_candidate_while_on_base -v
```

Expected: FAIL (`AttributeError: module 'git_guard' has no attribute 'resolve_work_branch'`).

- [ ] **Step 3: Write minimal implementation**

Em `git_guard.py`, junto dos outros `EXIT_*`:

```python
EXIT_AMBIGUOUS = 6
EXIT_NONE = 7
EXIT_NO_KEY = 8
```

Função (logo após `assert_not_base`):

```python
def resolve_work_branch(
    key: str | None,
    current: str,
    branches: list[str],
    bases: list[str],
) -> tuple[str, int, str, list[str]]:
    raw = (key or "").strip()
    if not raw:
        return "no-key", EXIT_NO_KEY, "", []
    needle = raw.lower()
    base_set = {normalize_branch(b) for b in bases if normalize_branch(b)}
    seen: set[str] = set()
    candidates: list[str] = []
    for b in branches:
        n = normalize_branch(b)
        if not n or n in base_set or n in seen:
            continue
        if needle not in n.lower():
            continue
        seen.add(n)
        candidates.append(n)
    candidates.sort()
    cur = normalize_branch(current)
    if cur in seen:
        return "reuse", EXIT_OK, cur, []
    if len(candidates) == 1:
        return "reuse", EXIT_OK, candidates[0], []
    if len(candidates) > 1:
        return "ambiguous", EXIT_AMBIGUOUS, "", candidates
    return "none", EXIT_NONE, "", []
```

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
python3 -m pytest skills/akp-git/scripts/tests/test_git_guard.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit (só se o humano pedir)**

```
feat(akp-git): resolver branch de trabalho pela chave da atividade
```

---

### Task 3: CLI `resolve-work-branch`

**Files:**
- Modify: `skills/akp-git/scripts/git_guard.py` (`cmd_resolve_work_branch`, `build_parser`, `_list_branches`)
- Test: `skills/akp-git/scripts/tests/test_git_guard.py`

**Interfaces:**
- Consumes: `resolve_work_branch`, `_split_bases`, `_read_current_branch`, `_emit`, `parse_gitflow_bases`
- Produces: subcomando

```
python3 git_guard.py resolve-work-branch \
  [--key K] [--current B] [--base B] [--bases a,b] [--gitflow PATH] \
  [--repo PATH] [--branches a,b,c]
```

Stdout sempre `status=` e `current=`. Se `reuse`: `branch=`. Se `ambiguous`: `candidates=` (comma-separated na ordem da lista). Exit = código da função.

`--key` omitido/vazio → `no-key` (8), `current=` ainda emitido se resolvido.
`--branches` omitido → `_list_branches(repo)` via `git -C <repo> branch -a --format=%(refname:short)`. Falha git → `status=not-git` exit 5.
`--current` omitido → `_read_current_branch` (igual `assert-not-base`).

- [ ] **Step 1: Write the failing tests**

```python
def test_cli_resolve_reuse(capsys):
    code = gg.main(
        [
            "resolve-work-branch",
            "--key",
            "DEP-2",
            "--current",
            "dev",
            "--base",
            "dev",
            "--branches",
            "dev,feat/DEP-2-x",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "status=reuse" in out
    assert "branch=feat/DEP-2-x" in out


def test_cli_resolve_no_key(capsys):
    code = gg.main(
        [
            "resolve-work-branch",
            "--current",
            "dev",
            "--base",
            "dev",
            "--branches",
            "feat/DEP-2-x",
        ]
    )
    assert code == gg.EXIT_NO_KEY
    assert "status=no-key" in capsys.readouterr().out


def test_cli_resolve_ambiguous(capsys):
    code = gg.main(
        [
            "resolve-work-branch",
            "--key",
            "DEP-2",
            "--current",
            "dev",
            "--base",
            "dev",
            "--branches",
            "feat/DEP-2-a,feat/DEP-2-b,dev",
        ]
    )
    assert code == gg.EXIT_AMBIGUOUS
    out = capsys.readouterr().out
    assert "status=ambiguous" in out
    assert "candidates=feat/DEP-2-a,feat/DEP-2-b" in out
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
python3 -m pytest skills/akp-git/scripts/tests/test_git_guard.py::test_cli_resolve_reuse -v
```

Expected: FAIL (`invalid choice` / argparse — subcomando inexistente).

- [ ] **Step 3: Write minimal implementation**

```python
def _list_branches(repo: Path) -> list[str]:
    import subprocess

    r = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "branch",
            "-a",
            "--format=%(refname:short)",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise FileNotFoundError("not a git repo")
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def cmd_resolve_work_branch(args: argparse.Namespace) -> int:
    bases = _split_bases(args.bases)
    if args.base:
        bases = [args.base, *bases]
    if args.gitflow:
        text = Path(args.gitflow).read_text(encoding="utf-8")
        bases.extend(parse_gitflow_bases(text))
    repo = Path(args.repo or os.getcwd())
    current = args.current
    if not current:
        try:
            current = _read_current_branch(repo)
        except FileNotFoundError:
            _emit({"status": "not-git", "current": ""})
            return EXIT_NOT_GIT
    if args.branches is not None:
        branches = _split_bases(args.branches)
    else:
        try:
            branches = _list_branches(repo)
        except FileNotFoundError:
            _emit({"status": "not-git", "current": normalize_branch(current)})
            return EXIT_NOT_GIT
    status, code, branch, candidates = resolve_work_branch(
        args.key, current, branches, bases
    )
    payload = {
        "current": normalize_branch(current),
        "status": status,
    }
    if branch:
        payload["branch"] = branch
    if candidates:
        payload["candidates"] = ",".join(candidates)
    _emit(payload)
    return code
```

No `build_parser`:

```python
    r = sub.add_parser("resolve-work-branch")
    r.add_argument("--key")
    r.add_argument("--current")
    r.add_argument("--base")
    r.add_argument("--bases")
    r.add_argument("--gitflow")
    r.add_argument("--repo")
    r.add_argument("--branches")
    r.set_defaults(func=cmd_resolve_work_branch)
```

`--branches` com default `None` (omitido ≠ string vazia). Não usar `default=""` — vazio seria “lista vazia” e mascararia o git.

- [ ] **Step 4: Run tests to verify they pass**

Run:

```bash
python3 -m pytest skills/akp-git/scripts/tests/test_git_guard.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit (só se o humano pedir)**

```
feat(akp-git): CLI resolve-work-branch
```

---

### Task 4: Skill `akp-git` + receita de PR

**Files:**
- Modify: `skills/akp-git/SKILL.md`
- Modify: `skills/akp-git/commit-pr.md`

**Interfaces:**
- Consumes: CLI da Task 3 (`status=reuse|ambiguous|none|no-key`)
- Produces: fluxo **iniciar atividade** que o implement vai apontar; PR com resumo da atividade no slot do template

- [ ] **Step 1: Atualizar frontmatter e relação**

`description` do `akp-git` — acrescentar gatilho (sem resumir o workflow):

```yaml
description: >-
  Use quando o usuário pedir commit, PR, cherry-pick, branch, akp-git,
  abrir pull request, ou propagar fix entre ambientes; quando akp-implement
  for iniciar Task ou aplicar padrão (checkout da branch de trabalho);
  ou quando o commit estiver prestes a ocorrer em main/develop/base, ao
  preencher descrição de PR, ou quando aparecer Co-authored-by de
  Cursor/Copilot.
```

Na tabela **Relação com outras skills**, linha `akp-implement`:

```
| `akp-implement` | Código **depois** do fluxo iniciar atividade desta skill; commit/PR também aqui |
```

Linha `**akp-git**`:

```
| **`akp-git`** | Iniciar atividade (checkout) / commit / push / PR / cherry-pick |
```

- [ ] **Step 2: Inserir fluxo “iniciar atividade”**

Colocar **depois** de `## PORTÃO OBRIGATÓRIO` (o bloco “Antes de checkout…”) e **antes** de `### Portão de branch (antes de git add)`. Título: `### Fluxo — iniciar atividade (portão do implement)`.

Texto a colar (não parafrasear a política). O bloco bash interno usa indentação de 4 espaços, não fence:

~~~~markdown
### Fluxo — iniciar atividade (portão do implement)

**REQUIRED:** `akp-implement` (Task ou aplicar padrão) chama este fluxo
**antes** de escrever arquivo. Auditoria Modo B (só listar violações) não
chama. Sem branch de trabalho resolvida → a implementação **não começa**.

1. Contexto + repo + gitflow + **branch-base** (`STACK.md` confirmada ou
   pergunta). Sem base → parar. Não assumir `main` / `develop`.
2. `git status`. Se a working tree estiver suja **e** o próximo passo for
   checkout ou criar branch → **parar e perguntar**. Sem stash.
3. `git fetch`.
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
Aí: checkout da base, pull, `git checkout -b <nome>`. Trabalho da
atividade nunca na base. `assert-not-base` no commit **não some**.
~~~~

- [ ] **Step 3: Checklist, red flags, racionalizações, saída**

No `## Fluxo — commit`, o item 0 já cita portão. Acrescentar **antes** do fluxo commit um checklist `## Fluxo — iniciar atividade`:

```
- [ ] 0. Contexto + repo + gitflow + branch-base (STACK ou pergunta)
- [ ] 1. git status — WT suja + checkout necessário → perguntar
- [ ] 2. git fetch
- [ ] 3. git_guard resolve-work-branch
- [ ] 4. reuse → checkout | ambiguous/none/no-key → perguntar | not-git → parar
- [ ] 5. Só então devolver o controle ao akp-implement
```

Em `## Saída`, acrescentar após `## Branch`:

```
## Iniciar
status: reuse|ambiguous|none|no-key | branch: <nome ou n/a>
```

Em **Red flags — parar**, acrescentar:

```
- akp-implement escreveu código sem resolve-work-branch nesta rodada
- “já estou numa feat, segue” e o nome **não** contém a key desta atividade
- criar `feat/…` em `none` sem o usuário confirmar
- stash silencioso para trocar de branch
```

Em **Racionalizações**, acrescentar as linhas da spec §11 (as que ainda não existem):

```
| “Não opera Git, implement só código” | Portão 0 é iniciar atividade. Sem checkout resolvido, não implementa. |
| “Branch-base no STACK já basta” | Base ≠ branch de trabalho. |
| “Já estou numa feat, segue” | Só se o nome contém a key desta atividade. |
| “Crio a branch no commit” | Tarde. Checkout antes de escrever. |
| “WT suja, stash e checkout” | Parar e perguntar. |
```

Em **Anti-padrões**:

```
- Implementar na branch-base ou numa feat de outra atividade.
- Inventar slug/`branch_pattern` sem o usuário confirmar (`none`/`no-key`).
```

- [ ] **Step 4: `commit-pr.md` — PR**

Na seção `## Template de PR`, depois de `` `template=<path>` → preencher **esse** arquivo (manter headings). ``, acrescentar (fence ~~~~ para não quebrar o fallback interno):

~~~~markdown
Slot de resumo: heading `Summary` / `Descrição` / equivalente. Conteúdo
**obrigatório**: o que a **atividade implementou** (1–3 frases, causa →
correção → efeito). Não listar arquivos. Não criar `## Summary` paralelo
se o template já tem o slot.

`template=none` → playbook do contexto; senão o fallback:

    ## Summary
    <o que a atividade implementou e por quê>

    ## Test plan
    - [ ] <como validar>
~~~~

Substituir o bloco fallback antigo (`## Summary` / `<o que mudou e por quê>`) por esse. Título continua `git.pr_title_template`. Sem menção a IA.

Na tabela Artefato da seção comentário, nada muda no commit (já pede resumo da atividade).

- [ ] **Step 5: Verificar o texto**

Conferir que `SKILL.md` contém `resolve-work-branch`, a tabela de `status`, e “Não cria sozinho”. Conferir que `commit-pr.md` contém “o que a atividade implementou”.

- [ ] **Step 6: Commit (só se o humano pedir)**

```
docs(akp-git): fluxo iniciar atividade e resumo da atividade no PR
```

---

### Task 5: Implement, refine, using-akp

**Files:**
- Modify: `skills/akp-implement/SKILL.md`
- Modify: `skills/akp-refine/SKILL.md` (bloco B, ~linha 72)
- Modify: `skills/using-akp/SKILL.md` (tabela gatilho)

**Interfaces:**
- Consumes: fluxo iniciar atividade da Task 4
- Produces: portão 0 no implement; refine/using-akp apontando para o mesmo

- [ ] **Step 1: `akp-implement` frontmatter + abertura**

`description` — acrescentar gatilho de checkout, manter “Não commit”:

```yaml
description: >-
  Executa Tasks geradas pelo akp-refine (AGENT.md / TASKS.md / STACK.md) ou
  audita/aplica padrões do contexto em repos de produto. Antes de escrever
  código (Task ou aplicar padrão), carrega akp-git para identificar e fazer
  checkout da branch de trabalho. Após implementar, obriga /review-bugbot,
  /review-security e revisão de impacto em fluxos. Use quando o usuário pedir
  implementar Task, executar AGENT.md da atividade, aplicar padrão, ou
  akp-implement. Complementa akp-refine, akp-git e akp-knowledge. Não commit.
```

Substituir o parágrafo “Skill de **implementação**. Não refina… Não opera Git…” por:

```markdown
Skill de **implementação**. Não refina (`akp-refine`). Não analisa sistema
(`akp-analyse`). **Não** commit/PR. Checkout da branch de trabalho **antes**
de escrever código → **REQUIRED SUB-SKILL:** `akp-git` fluxo iniciar atividade.
```

Tabela relação, linha `akp-git`:

```
| `akp-git` | Portão 0: iniciar atividade. Depois: `/review` de commit / PR |
```

- [ ] **Step 2: Modo A e Modo B**

Modo A — **antes** do passo “Implementar só o escopo” (hoje passo 5), inserir e renumerar:

```
4. Branch-base: se `a confirmar` → **parar**.
5. **Portão 0 — `akp-git` iniciar atividade** (fetch, `resolve-work-branch`,
   checkout). Sem `reuse` (ou confirmação do usuário em ambiguous/none/no-key)
   → **parar**. Não escrever arquivo.
6. Implementar só o escopo da Task no repo do `STACK.md`.
```

(Os antigos 6–9 viram 7–10. O antigo passo 4 “Branch-base… Git → akp-git” **some**; o git não é mais só “se a confirmar”.)

Modo B — depois de “Auditar primeiro”, deixar explícito:

```
3. **Auditar** primeiro (arquivo:linha) — na branch atual, sem checkout.
4. **Aplicar** só após o usuário confirmar o escopo **e** após o mesmo
   portão 0 `akp-git` iniciar atividade. Sem branch resolvida → não aplica.
```

- [ ] **Step 3: Portões, checklist, anti-padrões, saída**

Tabela Portões:

```
| 2 | Branch-base não confirmada → parar |
| 2b | Task ou aplicar padrão: sem `akp-git` iniciar atividade resolvido → parar. Auditoria Modo B dispensa |
```

(Manter o 2 original e acrescentar 2b, ou fundir 2 numa linha com as duas regras — desde que as duas estejam. Preferir duas linhas: 2 base, 2b work branch.)

Checklist — inserir depois do item 2:

```
- [ ] 2b. akp-git iniciar atividade (exceto auditoria Modo B)
```

Anti-padrões:

```
- Escrever código na branch-base ou numa feat de outra key.
- “Não opera Git” como desculpa para pular o portão 0.
```

Em `## Saída`, depois de `## Escopo`:

```
## Branch
<nome> | iniciar: reuse|criada-após-confirmação|bloqueado
```

- [ ] **Step 4: Refine + using-akp**

`skills/akp-refine/SKILL.md` bloco B, substituir:

```
Handoff: `akp-implement` (Task N) → `akp-git` iniciar atividade (branch-base
no STACK + branch de trabalho) → código. Sem branch-base confirmada → parar.
Não assumir `main`/`develop`.
```

`skills/using-akp/SKILL.md` tabela, linha implementar:

```
| Implementar Task do refine | `akp-git` iniciar atividade, depois `akp-implement` |
```

- [ ] **Step 5: Grep de regressão**

Run:

```bash
rg -n "Não opera Git" skills/akp-implement/SKILL.md
rg -n "iniciar atividade" skills/akp-git/SKILL.md skills/akp-implement/SKILL.md
rg -n "resolve-work-branch" skills/akp-git/SKILL.md
```

Expected: zero hits de “Não opera Git” em `akp-implement`; hits de iniciar atividade e `resolve-work-branch`.

- [ ] **Step 6: Commit (só se o humano pedir)**

```
docs(akp-implement): portão 0 via akp-git antes de escrever código
```

---

## Self-review (spec coverage)

| Spec | Task |
|---|---|
| §4 Portão implement → git (A / B apply / B audit) | 5 |
| §5 Fluxo iniciar + dirty tree + fetch + agir no status | 4 |
| §6 `resolve-work-branch` algoritmo + exits 6/7/8 | 2, 3 |
| §7 Frases de IA no corpo, sem `\bcursor\b` solto | 1 |
| §8 PR resumo da atividade no slot do template | 4 |
| §9 Arquivos listados | 1–5 |
| §10 Casos de teste do guard | 1–3 |
| §11 Racionalizações | 4, 5 |
| §12 `cerc-implement` fora | Global Constraints |

Placeholders: nenhum TBD. Assinatura `resolve_work_branch(...) -> tuple[str, int, str, list[str]]` é a mesma nas Tasks 2 e 3.
