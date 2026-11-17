# AKP Config Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Skill `akp-config` que confere (`check`) e altera (`set`) a configuração do AKP, com preflight em shell (python3, fnm, git, npx, PyYAML/jsonschema) avisado no hook de sessão.

**Architecture:** `preflight.sh` (bash puro) checa runtime e roda no hook `session-start`. `akp_config.py` (CLI argparse) delega a `engine.py` (acha `engine_root` e importa `context_root.py`/schema/template do clone), `checks.py` (registry, contexto, profile, packs, capabilities → `Finding`) e `edit.py` (set com validação, diff e escrita). As skills passam a apontar para `akp-config` em vez de repetir a resolução.

**Tech Stack:** bash, Python 3 + PyYAML + jsonschema (já em `skills/akp-knowledge/scripts/requirements.txt`), pytest.

**Spec:** `docs/superpowers/specs/2026-11-17-akp-config-design.md`

## Global Constraints

- Sem dependência nova (PyYAML, jsonschema, pytest apenas). `yaml.safe_dump(..., sort_keys=False, allow_unicode=True)`.
- Não alterar `skills/akp-knowledge/contracts/profile.schema.json` nem a ordem de resolução em `context_root.py`.
- Níveis de `Finding`: exatamente `ok`, `aviso`, `erro`. Exit `0` sem `erro`; `1` com `erro`.
- `set` nunca grava sem `--yes`; sem `--yes` imprime o diff e sai `0` (equivale a `--dry-run`).
- Hook nunca muda exit code nem quebra o JSON; preflight com timeout de 5 s.
- Nada de nome/path de empresa em código ou SKILL.md (CERC só em fixtures se inevitável — preferir nomes neutros).
- Commits: `git add` só dos arquivos da task (o repo tem alterações locais do humano em `skills/akp-git/` e `.gitignore` que **não** entram). Trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Testes: `python3 -m pytest skills/akp-config/scripts/tests -q`; hook: `bash tests/hooks/test-session-start.sh`.

## Review Focus

- `fnm` instalado mas fora do `PATH` do hook (shell não interativo) → deve achar em `~/.local/share/fnm/fnm` ou `~/.fnm/fnm`, não acusar ausente. (Task 1: `test_fnm_found_in_home_dir`.)
- `~/.akp/config.yml` vazio ou com YAML quebrado → `erro` legível, sem traceback. (Task 2: `test_registry_invalid_yaml`, `test_registry_empty_file`.)
- `profile.yml` com `paths.repos_root` usando `~` → expandir antes de testar existência. (Task 3: `test_repos_root_tilde_expanded`.)
- `set paths.repos_root` com valor que parece número/bool (`"1"`, `"true"`) → gravar string quando o schema pede string. (Task 5: `test_set_string_field_keeps_string`.)
- `context remove` do contexto que é `default_context` → remover também `default_context` e avisar. (Task 6: `test_remove_default_context_clears_default`.)

---

### Task 1: `preflight.sh`

**Files:**
- Create: `skills/akp-config/scripts/preflight.sh` (executável)
- Test: `skills/akp-config/scripts/tests/test_preflight.py`
- Create: `skills/akp-config/scripts/tests/conftest.py`

**Interfaces:**
- Produces: `preflight.sh` — stdout uma linha por item no formato `<nivel>|<item>|<mensagem>|<correcao>` (nivel ∈ `ok|aviso|erro`; correcao pode ser vazia). Itens, nesta ordem: `python3`, `pyyaml`, `jsonschema`, `fnm`, `node`, `git`, `npx`. Exit `1` se houver `erro`, senão `0`.
- Overrides para teste (env): `AKP_PREFLIGHT_PYTHON` (default `python3`), `AKP_PREFLIGHT_FNM` (default `fnm`), `AKP_PREFLIGHT_GIT` (default `git`), `AKP_PREFLIGHT_NPX` (default `npx`).
- `conftest.py` produz fixtures `fake_bin(tmp_path) -> Path` (diretório para scripts stub) e `make_stub(dir, name, stdout="", code=0)`.

Regras (spec 4.2 bloco 1):
- `python3` ausente → `erro`, correção `instale Python 3`; `pyyaml`/`jsonschema` viram `erro` com mensagem `python3 ausente` (não tentar import).
- import falha → `erro`, correção `pip install -r <engine_root>/skills/akp-knowledge/scripts/requirements.txt` (engine_root = `$(cd "$(dirname "$0")/../../.." && pwd)`).
- `fnm`: procurar `command -v`, depois `$HOME/.local/share/fnm/fnm`, depois `$HOME/.fnm/fnm`. Ausente → `erro`, correção `curl -fsSL https://fnm.vercel.app/install | bash`. Presente e `fnm current` imprime `none` (ou falha) → item `node` `aviso`, correção `fnm install --lts && fnm default lts-latest`; senão `node` `ok`. Sem fnm → `node` `aviso` `fnm ausente`.
- `git` ausente → `erro` `instale git`. `npx` ausente → `aviso` `afeta só o install multi-harness`.

- [ ] **Step 1: Write the failing tests**

```python
def test_all_present(run_preflight, stubs_all_ok):
    r = run_preflight(env=stubs_all_ok)
    assert r.returncode == 0
    assert [l.split("|")[0] for l in r.lines] == ["ok"] * 7

def test_python_missing(run_preflight, stubs_all_ok):
    r = run_preflight(env={**stubs_all_ok, "AKP_PREFLIGHT_PYTHON": "python3-nao-existe"})
    assert r.returncode == 1
    assert r.item("python3") == ("erro", "instale Python 3")
    assert r.item("pyyaml")[0] == "erro"

def test_fnm_missing(run_preflight, stubs_all_ok):
    r = run_preflight(env={**stubs_all_ok, "AKP_PREFLIGHT_FNM": "fnm-nao-existe"})
    assert r.returncode == 1
    assert r.item("fnm") == ("erro", "curl -fsSL https://fnm.vercel.app/install | bash")

def test_fnm_found_in_home_dir(run_preflight, stubs_all_ok, tmp_path):
    # stub em $HOME/.local/share/fnm/fnm, AKP_PREFLIGHT_FNM aponta para nome inexistente no PATH
    ...
    assert r.item("fnm")[0] == "ok"

def test_fnm_without_node_is_warning(run_preflight, stubs_all_ok):
    # stub fnm cujo `current` imprime "none"
    assert r.item("node") == ("aviso", "fnm install --lts && fnm default lts-latest")
    assert r.returncode == 0

def test_npx_missing_is_warning(run_preflight, stubs_all_ok):
    assert r.item("npx")[0] == "aviso" and r.returncode == 0
```

`run_preflight` (fixture em `conftest.py`) roda `bash preflight.sh` com `env -i`, `PATH=<fake_bin>:/usr/bin:/bin`, `HOME=tmp_path/home` + overrides; retorna objeto com `returncode`, `lines`, `item(name) -> (nivel, correcao)`. `stubs_all_ok` cria stubs `fnm` (`current` → `v20.0.0`), `git`, `npx` em `fake_bin` e usa o `python3` real.

- [ ] **Step 2: Run** `python3 -m pytest skills/akp-config/scripts/tests/test_preflight.py -q` → FAIL (script inexistente).
- [ ] **Step 3: Implement `preflight.sh`** conforme regras acima; `set -u` sem `set -e`; cada checagem isolada.
- [ ] **Step 4: Run** o mesmo comando → PASS.
- [ ] **Step 5: Commit** `feat(akp-config): preflight de runtime (python3, fnm, git, npx)`.

---

### Task 2: `engine.py`, `Finding` e checagem do registry

**Files:**
- Create: `skills/akp-config/scripts/engine.py`, `skills/akp-config/scripts/checks.py`
- Test: `skills/akp-config/scripts/tests/test_registry_checks.py`

**Interfaces:**
- Produces (`engine.py`):
  - `REGISTRY_PATH = Path.home() / ".akp" / "config.yml"` (avaliado em chamada: função `registry_path() -> Path` para respeitar `HOME` nos testes).
  - `class EngineError(RuntimeError)`.
  - `engine_root(registry: dict | None = None) -> Path` — `registry["engine_root"]` expandido; fallback `Path(__file__).resolve().parents[3]` se contiver `skills/akp-knowledge/scripts/context_root.py`; senão `EngineError("rode akp-init")`.
  - `context_root_module(root: Path) -> ModuleType` — importa `{root}/skills/akp-knowledge/scripts/context_root.py` via `importlib.util`.
  - `schema_path(root) -> Path`, `template_dir(root) -> Path` (`skills/akp-init/templates/context`).
- Produces (`checks.py`):
  - `@dataclass(frozen=True) class Finding: level: str; item: str; message: str; fix: str = ""`.
  - `load_registry_safe(path: Path) -> tuple[dict | None, list[Finding]]`.
  - `check_registry(path: Path) -> list[Finding]` — itens `registry`, `engine_root`, `context:<nome>`, `default_context`.

Regras: arquivo ausente → `erro` fix `rode akp-init`; YAML inválido ou não-dict → `erro` com a mensagem do parser (sem traceback); vazio → `erro` `registry vazio`; `engine_root` inexistente → `erro`; `context_root` inexistente → `erro` por contexto; `default_context` apontando para nome que não existe → `erro`.

- [ ] **Step 1: Write the failing tests**: `test_registry_missing`, `test_registry_invalid_yaml`, `test_registry_empty_file`, `test_engine_root_missing`, `test_context_root_missing`, `test_default_context_orphan`, `test_registry_ok` (todos via `tmp_path` + `monkeypatch.setenv("HOME", ...)`; assertam `(f.level, f.item)` esperados, ex. `("erro", "default_context")`).
- [ ] **Step 2: Run** `python3 -m pytest skills/akp-config/scripts/tests/test_registry_checks.py -q` → FAIL.
- [ ] **Step 3: Implement** `engine.py` e `check_registry`.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(akp-config): checagem do registry`.

---

### Task 3: contexto resolvido e profile

**Files:**
- Modify: `skills/akp-config/scripts/checks.py`
- Create: `skills/akp-config/scripts/known_keys.py`
- Test: `skills/akp-config/scripts/tests/test_profile_checks.py`

**Interfaces:**
- Consumes: `engine.context_root_module`, `engine.schema_path`, `Finding`.
- Produces:
  - `resolve_context(registry: dict, cli: str | None, root: Path) -> tuple[Path | None, list[Finding]]` — usa `context_root_module(root).resolve_context_root(cli)`; `ContextRootError` com 0 contextos ou 2+ sem default → `aviso` item `contexto`, fix `akp-config set default <nome> | --context <path>`, retorna `None`.
  - `check_profile(context_root: Path, root: Path) -> list[Finding]`.
  - `known_keys.KNOWN: dict` — árvore de chaves conhecidas derivada das `properties` do schema + `packs` e `graph`; `known_keys.unknown_paths(profile: dict, schema: dict) -> list[str]` (caminhos pontuados; não desce em `capabilities.*` nem `graph`).

Regras (spec 4.2 bloco 4): profile ausente → `erro` fix `akp-config set` / copiar esqueleto; schema inválido → `erro` com `path` do erro jsonschema; `context`/`label`/`paths.repos_root` vazios → um `aviso` item `profile` `não preenchido: <campos>`; `paths.<x>` relativo inexistente em `context_root` → `erro`; `repos_root` (expandir `~`) inexistente → `erro`; cada chave desconhecida → `aviso` item `chave:<path>`.

- [ ] **Step 1: Write the failing tests**: `test_two_contexts_no_default_is_warning`, `test_no_contexts_is_warning`, `test_profile_missing`, `test_profile_schema_invalid` (`schema_version: 2` → erro), `test_profile_skeleton_is_warning` (template real de `skills/akp-init/templates/context/profile.yml`), `test_relative_path_missing`, `test_repos_root_tilde_expanded` (`repos_root: ~/repos` com `HOME/repos` existente → sem erro), `test_unknown_key_warning` (`paths.repo_root` e `trackr` → dois avisos), `test_capabilities_and_graph_not_flagged`.
- [ ] **Step 2: Run** `python3 -m pytest skills/akp-config/scripts/tests/test_profile_checks.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(akp-config): checagem de contexto e profile`.

---

### Task 4: packs, capabilities e o comando `check`

**Files:**
- Modify: `skills/akp-config/scripts/checks.py`
- Create: `skills/akp-config/scripts/akp_config.py`
- Test: `skills/akp-config/scripts/tests/test_packs_checks.py`, `skills/akp-config/scripts/tests/test_check_cli.py`

**Interfaces:**
- Produces:
  - `active_pack_source(context_root: Path) -> tuple[str, list[str]]` — `("profile", ids)` se `packs:` não vazio; senão `("packs.yml", ids)` se o arquivo existir (`active` ou `packs`); senão `("profile", [])`. Mesma regra de `skills/akp-analyse/scripts/packs.py::_pack_ids`.
  - `check_packs(context_root: Path) -> list[Finding]` — pack sem `.akp/packs/<id>/pack.yml` → `erro` item `pack:<id>`; profile e `packs.yml` ambos não vazios e diferentes → `aviso` `profile prevalece; packs.yml ignorado`.
  - `check_capabilities(profile: dict) -> list[Finding]` — para cada capability com `cli`, `shutil.which` de cada binário; ausente → `erro` se `level == "required"`, senão `aviso`. Sem `cli` → `ok` com mensagem `MCP não verificado pelo script`.
  - `run_check(cli_context: str | None, all_contexts: bool) -> list[Finding]` — preflight (via `subprocess` em `preflight.sh`, convertendo linhas em `Finding`) → registry → contexto → profile → packs → capabilities, parando quando um bloco impede o próximo (spec 4.2).
  - CLI: `akp_config.py check [--context PATH] [--all] [--json]` — tabela texto `nivel  item  mensagem  (fix)` ou JSON `{"findings":[{level,item,message,fix}], "ok": bool}`; exit `1` se houver `erro`.

- [ ] **Step 1: Write the failing tests**: `test_pack_without_pack_yml_is_error`, `test_packs_from_packs_yml_when_profile_empty`, `test_profile_and_packs_yml_diverge_warning`, `test_capability_cli_missing_optional_warning`, `test_capability_cli_missing_required_error`; CLI: `test_check_json_exit_0_on_warnings_only`, `test_check_exit_1_on_error`, `test_check_all_iterates_contexts` (dois contextos, ambos com item prefixado pelo nome).
- [ ] **Step 2: Run** `python3 -m pytest skills/akp-config/scripts/tests -q` → FAIL nos novos.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(akp-config): check com packs, capabilities e CLI`.

---

### Task 5: `set` no profile (chave pontuada)

**Files:**
- Create: `skills/akp-config/scripts/edit.py`
- Modify: `skills/akp-config/scripts/akp_config.py`
- Test: `skills/akp-config/scripts/tests/test_set_profile.py`

**Interfaces:**
- Consumes: `engine.schema_path`, `known_keys.unknown_paths`, `checks.check_profile`.
- Produces:
  - `@dataclass class Change: path: Path; before: str; after: str; warnings: list[str]; blockers: list[str]`.
  - `plan_profile_set(context_root: Path, key: str, raw_value: str, schema: dict) -> Change` — parse do valor com `yaml.safe_load`, mas se o schema declarar `type: string` no caminho, mantém o texto cru; valida o profile resultante; erro de schema → `blockers`.
  - `apply_change(change: Change, *, yes: bool, allow_unknown: bool, allow_comment_loss: bool, allow_delivery_comment: bool) -> int` — imprime diff unificado sempre; grava só com `yes` e sem bloqueio; exit `0` gravou ou só mostrou, `1` bloqueado.
  - Bloqueios que exigem flag: chave desconhecida (`--allow-unknown`), arquivo com comentário `#` fora de string (`--allow-comment-loss`), `git.delivery_comment.enabled` → `true` (`--allow-delivery-comment`).
  - CLI: `akp_config.py set profile <chave> <valor> [--context PATH] [--yes] [--dry-run] [--allow-unknown] [--allow-comment-loss] [--allow-delivery-comment]`. Após gravar, imprime `check_profile` do contexto.

- [ ] **Step 1: Write the failing tests**: `test_set_without_yes_does_not_write`, `test_set_valid_writes`, `test_set_invalid_schema_not_written` (`schema_version 2`), `test_set_string_field_keeps_string` (`paths.repos_root 1` grava `'1'`), `test_set_unknown_key_requires_flag`, `test_set_with_comments_requires_flag`, `test_set_delivery_comment_requires_flag`, `test_set_preserves_key_order`.
- [ ] **Step 2: Run** `python3 -m pytest skills/akp-config/scripts/tests/test_set_profile.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(akp-config): set de chaves do profile com validação`.

---

### Task 6: `set` no registry e packs

**Files:**
- Modify: `skills/akp-config/scripts/edit.py`, `skills/akp-config/scripts/akp_config.py`
- Test: `skills/akp-config/scripts/tests/test_set_registry_packs.py`

**Interfaces:**
- Consumes: `Change`, `apply_change`, `engine.template_dir`, `checks.active_pack_source`.
- Produces:
  - `plan_context_add(registry_path, name, context_root) -> Change` (+ flag `copy_skeleton: bool` no retorno quando `{context_root}/.akp` não existe); `plan_context_remove(registry_path, name) -> Change` (remove `default_context` se igual, com warning); `plan_default(registry_path, name) -> Change` (nome inexistente → blocker); `plan_engine_root(registry_path, path) -> Change` (path sem `skills/` → blocker).
  - `copy_skeleton(template_dir: Path, context_root: Path) -> bool` — copia só se `.akp/` não existir; nunca sobrescreve.
  - `plan_pack(context_root, action: Literal["add","remove"], pack_id) -> Change` — `add` exige `.akp/packs/<id>/pack.yml`; edita o arquivo indicado por `active_pack_source`.
  - CLI: `set context add <nome> <path> [--skeleton]`, `set context remove <nome>`, `set default <nome>`, `set engine_root <path>`, `set packs add|remove <id> [--context PATH]`, todos com `--yes`/`--dry-run`. Após gravar: registry → imprime `check_registry`; packs → imprime `check_packs`.

- [ ] **Step 1: Write the failing tests**: `test_context_add_writes_registry`, `test_context_add_copies_skeleton_without_overwrite`, `test_context_remove_keeps_corpus_folder`, `test_remove_default_context_clears_default`, `test_default_unknown_name_blocked`, `test_pack_add_missing_pack_yml_blocked`, `test_pack_add_edits_packs_yml_when_profile_empty`, `test_pack_add_edits_profile_when_profile_has_packs`, `test_pack_remove`.
- [ ] **Step 2: Run** `python3 -m pytest skills/akp-config/scripts/tests/test_set_registry_packs.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(akp-config): set de registry e packs`.

---

### Task 7: hook `session-start`

**Files:**
- Modify: `hooks/session-start`
- Modify: `tests/hooks/test-session-start.sh`

**Interfaces:**
- Consumes: `preflight.sh` (Task 1) e seus overrides de env.
- Produces: quando o preflight tem linha `erro`, o contexto injetado ganha, após `plugin_root=...`, a linha exata `AKP: runtime incompleto (<itens com erro separados por vírgula>). Rode akp-config check antes de skills akp-*.` Sem erro → contexto idêntico ao atual.

Implementação: `timeout 5 bash "$PLUGIN_ROOT/skills/akp-config/scripts/preflight.sh" 2>/dev/null || true`, capturado em variável; se `timeout` não existir, rodar sem ele; extrair itens com `erro` em bash puro (sem `awk` obrigatório). Nada disso pode disparar `set -e`.

- [ ] **Step 1: Write the failing tests** em `test-session-start.sh`: caso `AKP_PREFLIGHT_PYTHON=python3-nao-existe` → saída contém `AKP: runtime incompleto (python3` e exit 0 nos três shapes (`nested`, `cursor`, `sdk`); caso `AKP_PREFLIGHT_FNM=fnm-nao-existe` com `HOME` vazio → contém `fnm`; caso com stubs ok → não contém `runtime incompleto`.
- [ ] **Step 2: Run** `bash tests/hooks/test-session-start.sh` → FAIL nos novos.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → todos PASS (inclusive os pré-existentes).
- [ ] **Step 5: Commit** `feat(hooks): avisar runtime incompleto via preflight do akp-config`.

---

### Task 8: `SKILL.md` do akp-config e roteamento

**Files:**
- Create: `skills/akp-config/SKILL.md`
- Modify: `.skills.json` (incluir `"skills/akp-config"` após `akp-init`)
- Modify: `skills/using-akp/SKILL.md` (seção "Contexto e scripts": rota de config + script `{plugin_root}/skills/akp-config/scripts/`)

Conteúdo do SKILL.md (frontmatter `name: akp-config`; description em pt-BR com gatilhos: "configurar AKP", "alterar configuração", "validar instalação", "dependência faltando", "python3/fnm ausente", "registrar outro contexto", "ligar pack", "akp-config"; e "Não instala o plugin (akp-init)"). Seções no padrão das outras skills: Persona; PORTÃO (registry inexistente → `akp-init`); Modos `check` e `set` com os comandos da Task 4–6; regra de sempre mostrar diff e pedir confirmação ao humano antes de `--yes`; fronteira init × config (tabela da spec 4.7); Saída; Anti-padrões (gravar sem confirmação, inventar pack, ligar `delivery_comment` sem pedido, instalar dependência sozinho).

- [ ] **Step 1: Verify** `python3 -c "import json;assert 'skills/akp-config' in json.load(open('.skills.json'))['skills']"` falha.
- [ ] **Step 2: Write** os três arquivos.
- [ ] **Step 3: Verify** o comando do Step 1 passa e `bash tests/hooks/test-session-start.sh` segue verde (o hook injeta `using-akp`).
- [ ] **Step 4: Commit** `feat(akp-config): skill e roteamento`.

---

### Task 9: `akp-init` e referências nas demais skills

**Files:**
- Modify: `skills/akp-init/SKILL.md` (checklist passo 10 e seção "Relatório de dependências")
- Modify: `skills/akp-analyse/SKILL.md`, `skills/akp-knowledge/SKILL.md`, `skills/akp-agent-md/SKILL.md`, `skills/akp-refine/SKILL.md`, `skills/akp-git/SKILL.md`, `skills/akp-implement/SKILL.md`

- `akp-init`: substituir a tabela de runtime por: rodar `{engine_root}/skills/akp-config/scripts/preflight.sh`; se exit 0, rodar `python3 {engine_root}/skills/akp-config/scripts/akp_config.py check` e colar; exit 1 do check é exibido e não bloqueia. Ao final, se registrou contexto, oferecer `akp-config set`. Manter a proibição de preencher profile no init.
- Demais skills: trocar a tabela "Situação | Ação" de resolução por um bloco de 3 linhas: ordem `--context` → `AKP_CONTEXT` → `~/.akp/config.yml`; registry inexistente → `akp-init`; qualquer outro erro de configuração/runtime → `akp-config check`. Manter regras próprias (ex.: analyse pergunta `repos_root` vazio e grava via `akp-config set profile paths.repos_root <path>` após confirmação).
- `akp-git/SKILL.md` tem alterações locais não commitadas do humano: **antes de editar, rodar `git diff skills/akp-git/SKILL.md`; se houver diff, pular esse arquivo e reportar** (não misturar com o trabalho do humano).

- [ ] **Step 1: Verify** `grep -c "Registry ausente" skills/akp-*/SKILL.md` lista as ocorrências atuais.
- [ ] **Step 2: Edit** os arquivos.
- [ ] **Step 3: Verify** `grep -n "akp-config" skills/akp-{init,analyse,knowledge,agent-md,refine,implement}/SKILL.md` encontra a referência em cada um, e `python3 -m pytest skills -q` + `bash tests/hooks/test-session-start.sh` verdes.
- [ ] **Step 4: Commit** `refactor(skills): resolução de contexto aponta para akp-config`.
