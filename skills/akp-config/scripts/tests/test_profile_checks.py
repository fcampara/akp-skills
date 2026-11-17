from __future__ import annotations

import shutil

from cfg_helpers import ENGINE_ROOT, full_profile, make_context, write_registry

import checks


def _levels(findings):
    return {(f.level, f.item) for f in findings}


def _reg(home, contexts, default=None):
    data = {"engine_root": str(ENGINE_ROOT), "contexts": contexts}
    if default:
        data["default_context"] = default
    write_registry(home, data)
    return data


def test_two_contexts_no_default_is_warning(env_home):
    a = make_context(env_home, "a"); b = make_context(env_home, "b")
    reg = _reg(env_home, [{"name": "a", "context_root": str(a)}, {"name": "b", "context_root": str(b)}])
    root, fs = checks.resolve_context(reg, None, ENGINE_ROOT)
    assert root is None
    assert ("aviso", "contexto") in _levels(fs)
    assert any("akp-config set default" in f.fix for f in fs)


def test_no_contexts_is_warning(env_home):
    reg = _reg(env_home, [])
    root, fs = checks.resolve_context(reg, None, ENGINE_ROOT)
    assert root is None and ("aviso", "contexto") in _levels(fs)


def test_cli_context_wins(env_home):
    a = make_context(env_home, "a"); b = make_context(env_home, "b")
    reg = _reg(env_home, [{"name": "a", "context_root": str(a)}, {"name": "b", "context_root": str(b)}])
    root, fs = checks.resolve_context(reg, str(b), ENGINE_ROOT)
    assert root == b.resolve() and ("ok", "contexto") in _levels(fs)


def test_profile_missing(env_home):
    ctx = make_context(env_home)
    assert ("erro", "profile") in _levels(checks.check_profile(ctx, ENGINE_ROOT))


def test_profile_schema_invalid(env_home):
    p = full_profile(str(env_home)); p["schema_version"] = 2
    ctx = make_context(env_home, profile=p)
    fs = checks.check_profile(ctx, ENGINE_ROOT)
    assert ("erro", "profile") in _levels(fs)
    assert any("schema_version" in f.message for f in fs)


def test_profile_skeleton_is_warning(env_home):
    ctx = make_context(env_home)
    shutil.copy(ENGINE_ROOT / "skills/akp-init/templates/context/profile.yml", ctx / ".akp" / "profile.yml")
    fs = checks.check_profile(ctx, ENGINE_ROOT)
    assert not [f for f in fs if f.level == "erro"], fs
    (f,) = [f for f in fs if f.item == "profile" and f.level == "aviso"]
    assert "context" in f.message and "label" in f.message and "paths.repos_root" in f.message


def test_relative_path_missing(env_home):
    p = full_profile(str(env_home)); p["paths"]["knowledge"] = "docs/architecture"
    ctx = make_context(env_home, profile=p)
    assert ("erro", "paths.knowledge") in _levels(checks.check_profile(ctx, ENGINE_ROOT))


def test_relative_path_present(env_home):
    p = full_profile(str(env_home)); p["paths"]["knowledge"] = "docs/architecture"
    ctx = make_context(env_home, profile=p, dirs=("docs/architecture",))
    assert ("ok", "paths.knowledge") in _levels(checks.check_profile(ctx, ENGINE_ROOT))


def test_repos_root_missing(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home / "nada")))
    assert ("erro", "paths.repos_root") in _levels(checks.check_profile(ctx, ENGINE_ROOT))


def test_repos_root_tilde_expanded(env_home):
    (env_home / "repos").mkdir()
    ctx = make_context(env_home, profile=full_profile("~/repos"))
    assert ("ok", "paths.repos_root") in _levels(checks.check_profile(ctx, ENGINE_ROOT))


def test_unknown_key_warning(env_home):
    p = full_profile(str(env_home)); p["paths"]["repo_root"] = "x"; p["trackr"] = {"type": "jira"}
    ctx = make_context(env_home, profile=p)
    lv = _levels(checks.check_profile(ctx, ENGINE_ROOT))
    assert ("aviso", "chave:paths.repo_root") in lv
    assert ("aviso", "chave:trackr") in lv


def test_capabilities_and_graph_not_flagged(env_home):
    p = full_profile(str(env_home))
    p["capabilities"] = {"jira": {"level": "optional", "qualquer": 1}}
    p["graph"] = {"queues": {"domain": "x"}}
    p["packs"] = []
    ctx = make_context(env_home, profile=p)
    assert not [f for f in checks.check_profile(ctx, ENGINE_ROOT) if f.item.startswith("chave:")]
