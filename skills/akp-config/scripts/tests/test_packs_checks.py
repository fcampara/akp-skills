from __future__ import annotations

import yaml

from cfg_helpers import full_profile, make_context

import checks


def _levels(findings):
    return {(f.level, f.item) for f in findings}


def _pack(ctx, pid, with_yml=True):
    d = ctx / ".akp" / "packs" / pid
    d.mkdir(parents=True)
    if with_yml:
        (d / "pack.yml").write_text("id: %s\n" % pid, encoding="utf-8")


def _packs_yml(ctx, ids):
    p = ctx / ".akp" / "packs" / "packs.yml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump({"active": ids}), encoding="utf-8")


def test_pack_without_pack_yml_is_error(env_home):
    p = full_profile(str(env_home)); p["packs"] = ["a"]
    ctx = make_context(env_home, profile=p)
    _pack(ctx, "a", with_yml=False)
    assert ("erro", "pack:a") in _levels(checks.check_packs(ctx))


def test_pack_missing_folder_is_error(env_home):
    p = full_profile(str(env_home)); p["packs"] = ["x"]
    ctx = make_context(env_home, profile=p)
    assert ("erro", "pack:x") in _levels(checks.check_packs(ctx))


def test_packs_from_packs_yml_when_profile_empty(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    _pack(ctx, "b"); _packs_yml(ctx, ["b"])
    assert checks.active_pack_source(ctx) == ("packs.yml", ["b"])
    assert ("ok", "pack:b") in _levels(checks.check_packs(ctx))


def test_profile_source_when_nothing(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    assert checks.active_pack_source(ctx) == ("profile", [])


def test_profile_and_packs_yml_diverge_warning(env_home):
    p = full_profile(str(env_home)); p["packs"] = ["a"]
    ctx = make_context(env_home, profile=p)
    _pack(ctx, "a"); _pack(ctx, "b"); _packs_yml(ctx, ["b"])
    fs = checks.check_packs(ctx)
    assert checks.active_pack_source(ctx) == ("profile", ["a"])
    assert any(f.level == "aviso" and "profile prevalece" in f.message for f in fs)


def test_capability_cli_missing_optional_warning():
    prof = {"capabilities": {"node": {"level": "optional", "cli": ["bin-que-nao-existe-xyz"]}}}
    assert ("aviso", "capability:node") in _levels(checks.check_capabilities(prof))


def test_capability_cli_missing_required_error():
    prof = {"capabilities": {"node": {"level": "required", "cli": ["bin-que-nao-existe-xyz"]}}}
    assert ("erro", "capability:node") in _levels(checks.check_capabilities(prof))


def test_capability_without_cli_is_ok_unverified():
    fs = checks.check_capabilities({"capabilities": {"jira": {"level": "optional"}}})
    (f,) = fs
    assert f.level == "ok" and "MCP não verificado" in f.message
