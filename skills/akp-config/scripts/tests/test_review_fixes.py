from __future__ import annotations

import yaml

import akp_config
import checks
import edit
import engine
from cfg_helpers import ENGINE_ROOT, full_profile, make_context, write_registry

SCHEMA = checks.load_schema(ENGINE_ROOT)


def _apply(change):
    return edit.apply_change(change, yes=True, allow_unknown=False,
                             allow_comment_loss=False, allow_delivery_comment=False)


# Important 1 — YAML quebrado não gera traceback
def test_set_profile_broken_yaml_is_blocker(env_home):
    ctx = make_context(env_home)
    (ctx / ".akp" / "profile.yml").write_text("a: [\n")
    ch = edit.plan_profile_set(ctx, "label", "z", SCHEMA)
    assert any("YAML inválido" in b for b in ch.blockers)


def test_set_registry_broken_yaml_is_blocker(env_home):
    write_registry(env_home, "engine_root: [\n")
    ch = edit.plan_default(engine.registry_path(), "a")
    assert any("YAML inválido" in b for b in ch.blockers)


def test_set_profile_invalid_value_yaml_is_blocker(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    ch = edit.plan_profile_set(ctx, "tracker.key_pattern_x", "[a", SCHEMA)
    assert any("valor" in b for b in ch.blockers)


def test_check_broken_packs_yml_is_finding(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    p = ctx / ".akp" / "packs" / "packs.yml"
    p.parent.mkdir(parents=True)
    p.write_text("active: [\n")
    fs = checks.check_packs(ctx)
    assert any(f.level == "erro" and "YAML inválido" in f.message for f in fs)


def test_registry_non_mapping_contexts_reported(env_home):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "contexts": ["a", {"x": 1}]})
    fs = checks.check_registry(engine.registry_path())
    assert any(f.level == "erro" and f.item == "contexts" for f in fs)
    assert edit.plan_default(engine.registry_path(), "a").blockers  # sem AttributeError


def test_registry_contexts_as_dict_reported(env_home):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "contexts": {"a": 1}})
    fs = checks.check_registry(engine.registry_path())
    assert any(f.level == "erro" and f.item == "contexts" for f in fs)


# Important 2 — erros pré-existentes não travam correção incremental
def test_set_fixes_one_of_two_preexisting_errors(env_home):
    p = full_profile(str(env_home)); p["context"] = 5; p["label"] = 6
    ctx = make_context(env_home, profile=p)
    ch = edit.plan_profile_set(ctx, "context", "x", SCHEMA)
    assert not ch.blockers
    assert _apply(ch) == 0


def test_set_still_blocks_new_error(env_home):
    p = full_profile(str(env_home)); p["label"] = 6
    ctx = make_context(env_home, profile=p)
    assert edit.plan_profile_set(ctx, "schema_version", "2", SCHEMA).blockers


# Important 3 — path relativo vira absoluto
def test_context_add_relative_path_stored_absolute(env_home, monkeypatch):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "contexts": []})
    (env_home / "c2").mkdir()
    monkeypatch.chdir(env_home)
    _apply(edit.plan_context_add(engine.registry_path(), "b", "c2"))
    reg = yaml.safe_load(engine.registry_path().read_text())
    assert reg["contexts"][0]["context_root"] == str((env_home / "c2").resolve())


def test_engine_root_relative_path_stored_absolute(env_home, monkeypatch):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "contexts": []})
    monkeypatch.chdir(ENGINE_ROOT.parent)
    _apply(edit.plan_engine_root(engine.registry_path(), ENGINE_ROOT.name))
    reg = yaml.safe_load(engine.registry_path().read_text())
    assert reg["engine_root"] == str(ENGINE_ROOT.resolve())


# Important 4 — packs no profile validado e não sobrescreve não-mapa
def test_pack_add_refuses_non_mapping_profile(env_home):
    ctx = make_context(env_home)
    (ctx / ".akp" / "profile.yml").write_text("- a\n- b\n")
    d = ctx / ".akp" / "packs" / "p"; d.mkdir(parents=True); (d / "pack.yml").write_text("id: p\n")
    ch = edit.plan_pack(ctx, "add", "p", SCHEMA)
    assert ch.blockers
    assert _apply(ch) == 1
    assert (ctx / ".akp" / "profile.yml").read_text() == "- a\n- b\n"


def test_pack_add_profile_runs_schema(env_home, monkeypatch):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    d = ctx / ".akp" / "packs" / "p"; d.mkdir(parents=True); (d / "pack.yml").write_text("id: p\n")
    called = {}
    real = checks.schema_errors
    monkeypatch.setattr(checks, "schema_errors", lambda prof, sch: called.setdefault("ok", real(prof, sch)))
    edit.plan_pack(ctx, "add", "p", SCHEMA)
    assert "ok" in called


# Melhorias — set --context inexistente
def test_cli_set_profile_missing_context_path(env_home, capsys):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "contexts": []})
    code = akp_config.main(["set", "profile", "label", "x", "--context", str(env_home / "typo"), "--yes"])
    out = capsys.readouterr().out
    assert code == 1
    assert "inexistente" in out
    assert not (env_home / "typo").exists()


def test_cli_packs_missing_context_path(env_home, capsys):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "contexts": []})
    assert akp_config.main(["set", "packs", "add", "p", "--context", str(env_home / "typo")]) == 1
    assert "inexistente" in capsys.readouterr().out


# Melhorias — plan_pack recebe o schema, edit.py não lê o registry
def test_plan_pack_requires_schema(env_home):
    import pytest

    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    with pytest.raises(TypeError):
        edit.plan_pack(ctx, "add", "p")


def test_cli_packs_passes_schema(env_home, monkeypatch):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    seen = {}

    def fake(context_root, action, pack_id, schema):
        seen["schema"] = schema
        return edit.Change(ctx / ".akp" / "profile.yml", "", "", blockers=["stop"])

    monkeypatch.setattr(edit, "plan_pack", fake)
    akp_config.main(["set", "packs", "add", "p", "--context", str(ctx)])
    assert seen["schema"].get("title") == "AKP context profile"
