from __future__ import annotations

import json

import pytest

from cfg_helpers import ENGINE_ROOT, full_profile, make_context, write_registry

import akp_config
import checks


@pytest.fixture(autouse=True)
def no_preflight(monkeypatch):
    monkeypatch.setattr(checks, "run_preflight", lambda root: [])


def _reg(home, contexts, default=None):
    data = {"engine_root": str(ENGINE_ROOT), "contexts": contexts}
    if default:
        data["default_context"] = default
    write_registry(home, data)


def test_check_json_exit_0_on_warnings_only(env_home, capsys):
    ctx = make_context(env_home, "a")
    (ctx / ".akp" / "profile.yml").write_text(
        (ENGINE_ROOT / "skills/akp-init/templates/context/profile.yml").read_text(), encoding="utf-8")
    _reg(env_home, [{"name": "a", "context_root": str(ctx)}])
    code = akp_config.main(["check", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["ok"] is True
    assert any(f["level"] == "aviso" for f in out["findings"])


def test_check_exit_1_on_error(env_home, capsys):
    p = full_profile(str(env_home / "nao-existe"))
    ctx = make_context(env_home, "a", profile=p)
    _reg(env_home, [{"name": "a", "context_root": str(ctx)}])
    assert akp_config.main(["check"]) == 1
    assert "erro" in capsys.readouterr().out


def test_check_stops_when_registry_missing(env_home, capsys):
    code = akp_config.main(["check", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 1
    assert [f["item"] for f in out["findings"]] == ["registry"]


def test_check_ambiguous_context_is_exit_0(env_home, capsys):
    a = make_context(env_home, "a", profile=full_profile(str(env_home)))
    b = make_context(env_home, "b", profile=full_profile(str(env_home)))
    _reg(env_home, [{"name": "a", "context_root": str(a)}, {"name": "b", "context_root": str(b)}])
    assert akp_config.main(["check"]) == 0


def test_check_all_iterates_contexts(env_home, capsys):
    a = make_context(env_home, "a", profile=full_profile(str(env_home)))
    b = make_context(env_home, "b", profile=full_profile(str(env_home)))
    _reg(env_home, [{"name": "a", "context_root": str(a)}, {"name": "b", "context_root": str(b)}])
    akp_config.main(["check", "--all", "--json"])
    items = [f["item"] for f in json.loads(capsys.readouterr().out)["findings"]]
    assert "a/profile" in items and "b/profile" in items


def test_preflight_lines_become_findings(env_home, monkeypatch):
    monkeypatch.undo()
    fs = checks.parse_preflight("ok|python3|/usr/bin/python3|\nerro|fnm|fnm ausente|curl -fsSL https://fnm.vercel.app/install | bash\n")
    assert fs[1] == checks.Finding("erro", "fnm", "fnm ausente", "curl -fsSL https://fnm.vercel.app/install | bash")
