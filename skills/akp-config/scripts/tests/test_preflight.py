from __future__ import annotations

from cfg_helpers import make_stub

ITEMS = ["python3", "pyyaml", "jsonschema", "fnm", "node", "git", "npx"]


def test_all_present(run_preflight, stubs_all_ok):
    r = run_preflight(env=stubs_all_ok)
    assert r.returncode == 0
    assert [l.split("|")[1] for l in r.lines] == ITEMS
    assert [l.split("|")[0] for l in r.lines] == ["ok"] * 7


def test_python_missing(run_preflight, stubs_all_ok):
    r = run_preflight(env={"AKP_PREFLIGHT_PYTHON": "python3-nao-existe"})
    assert r.returncode == 1
    assert r.item("python3") == ("erro", "instale Python 3")
    assert r.item("pyyaml")[0] == "erro"
    assert r.item("jsonschema")[0] == "erro"


def test_python_without_yaml(run_preflight, stubs_all_ok, fake_bin):
    make_stub(fake_bin, "py-sem-yaml", 'if [ "${1:-}" = -c ]; then exit 1; fi')
    r = run_preflight(env={"AKP_PREFLIGHT_PYTHON": "py-sem-yaml"})
    assert r.returncode == 1
    level, fix = r.item("pyyaml")
    assert level == "erro"
    assert fix.startswith("pip install -r ")
    assert fix.endswith("skills/akp-knowledge/scripts/requirements.txt")


def test_fnm_missing(run_preflight, stubs_all_ok):
    r = run_preflight(env={"AKP_PREFLIGHT_FNM": "fnm-nao-existe"})
    assert r.returncode == 1
    assert r.item("fnm") == ("erro", "curl -fsSL https://fnm.vercel.app/install | bash")
    assert r.item("node")[0] == "aviso"


def test_fnm_found_in_home_dir(run_preflight, stubs_all_ok, home):
    make_stub(home / ".local" / "share" / "fnm", "fnm",
              'if [ "${1:-}" = current ]; then echo v22.1.0; fi')
    r = run_preflight(env={"AKP_PREFLIGHT_FNM": "fnm-nao-existe"})
    assert r.item("fnm")[0] == "ok"
    assert r.item("node")[0] == "ok"
    assert r.returncode == 0


def test_fnm_found_in_legacy_home_dir(run_preflight, stubs_all_ok, home):
    make_stub(home / ".fnm", "fnm", 'if [ "${1:-}" = current ]; then echo v22.1.0; fi')
    r = run_preflight(env={"AKP_PREFLIGHT_FNM": "fnm-nao-existe"})
    assert r.item("fnm")[0] == "ok"


def test_fnm_without_node_is_warning(run_preflight, stubs_all_ok, fake_bin):
    make_stub(fake_bin, "fnm-sem-node", 'if [ "${1:-}" = current ]; then echo none; fi')
    r = run_preflight(env={"AKP_PREFLIGHT_FNM": "fnm-sem-node"})
    assert r.item("node") == ("aviso", "fnm install --lts && fnm default lts-latest")
    assert r.returncode == 0


def test_git_missing_is_error(run_preflight, stubs_all_ok):
    r = run_preflight(env={"AKP_PREFLIGHT_GIT": "git-nao-existe"})
    assert r.item("git") == ("erro", "instale git")
    assert r.returncode == 1


def test_npx_missing_is_warning(run_preflight, stubs_all_ok):
    r = run_preflight(env={"AKP_PREFLIGHT_NPX": "npx-nao-existe"})
    assert r.item("npx")[0] == "aviso"
    assert r.returncode == 0


def test_fnm_env_not_applied_uses_default(run_preflight, stubs_all_ok, fake_bin):
    make_stub(fake_bin, "fnm-sem-env",
              'case "${1:-}" in current) echo "fnm env was not applied" >&2; exit 1;; '
              'default) echo v24.16.0;; esac')
    r = run_preflight(env={"AKP_PREFLIGHT_FNM": "fnm-sem-env"})
    assert r.item("node")[0] == "ok"
