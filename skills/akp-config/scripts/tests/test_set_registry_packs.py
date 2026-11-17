from __future__ import annotations

import yaml

from cfg_helpers import ENGINE_ROOT, full_profile, make_context, write_registry

import edit
import engine
import checks

SCHEMA = checks.load_schema(ENGINE_ROOT)


def _apply(change, **kw):
    opts = dict(yes=True, allow_unknown=False, allow_comment_loss=False, allow_delivery_comment=False)
    opts.update(kw)
    return edit.apply_change(change, **opts)


def _reg(home):
    return yaml.safe_load(engine.registry_path().read_text(encoding="utf-8"))


def _base(home, contexts=(), default=None):
    data = {"engine_root": str(ENGINE_ROOT), "contexts": list(contexts)}
    if default:
        data["default_context"] = default
    write_registry(home, data)


def test_context_add_writes_registry(env_home):
    _base(env_home)
    (env_home / "novo").mkdir()
    assert _apply(edit.plan_context_add(engine.registry_path(), "novo", str(env_home / "novo"))) == 0
    assert _reg(env_home)["contexts"] == [{"name": "novo", "context_root": str(env_home / "novo")}]


def test_context_add_duplicate_blocked(env_home):
    (env_home / "a").mkdir()
    _base(env_home, [{"name": "a", "context_root": str(env_home / "a")}])
    assert edit.plan_context_add(engine.registry_path(), "a", str(env_home / "a")).blockers


def test_context_add_missing_dir_blocked(env_home):
    _base(env_home)
    assert edit.plan_context_add(engine.registry_path(), "x", str(env_home / "nada")).blockers


def test_context_add_copies_skeleton_without_overwrite(env_home):
    _base(env_home)
    (env_home / "novo").mkdir()
    ch = edit.plan_context_add(engine.registry_path(), "novo", str(env_home / "novo"))
    assert ch.copy_skeleton is True
    assert edit.copy_skeleton(engine.template_dir(ENGINE_ROOT), env_home / "novo") is True
    assert (env_home / "novo" / ".akp" / "profile.yml").is_file()
    (env_home / "novo" / ".akp" / "profile.yml").write_text("meu: conteudo\n")
    assert edit.copy_skeleton(engine.template_dir(ENGINE_ROOT), env_home / "novo") is False
    assert (env_home / "novo" / ".akp" / "profile.yml").read_text() == "meu: conteudo\n"


def test_context_remove_keeps_corpus_folder(env_home):
    (env_home / "a").mkdir()
    _base(env_home, [{"name": "a", "context_root": str(env_home / "a")}])
    assert _apply(edit.plan_context_remove(engine.registry_path(), "a")) == 0
    assert _reg(env_home)["contexts"] == []
    assert (env_home / "a").is_dir()


def test_remove_default_context_clears_default(env_home):
    (env_home / "a").mkdir()
    _base(env_home, [{"name": "a", "context_root": str(env_home / "a")}], default="a")
    ch = edit.plan_context_remove(engine.registry_path(), "a")
    assert any("default_context" in w for w in ch.warnings)
    _apply(ch)
    assert "default_context" not in _reg(env_home)


def test_default_unknown_name_blocked(env_home):
    _base(env_home)
    assert edit.plan_default(engine.registry_path(), "nada").blockers


def test_default_sets(env_home):
    (env_home / "a").mkdir()
    _base(env_home, [{"name": "a", "context_root": str(env_home / "a")}])
    _apply(edit.plan_default(engine.registry_path(), "a"))
    assert _reg(env_home)["default_context"] == "a"


def test_engine_root_without_skills_blocked(env_home):
    _base(env_home)
    assert edit.plan_engine_root(engine.registry_path(), str(env_home)).blockers


def _pack(ctx, pid):
    d = ctx / ".akp" / "packs" / pid
    d.mkdir(parents=True)
    (d / "pack.yml").write_text(f"id: {pid}\n")


def test_pack_add_missing_pack_yml_blocked(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    assert edit.plan_pack(ctx, "add", "nada", SCHEMA).blockers


def test_pack_add_edits_packs_yml_when_profile_empty(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    _pack(ctx, "a"); _pack(ctx, "b")
    (ctx / ".akp" / "packs" / "packs.yml").write_text("active:\n- a\n")
    ch = edit.plan_pack(ctx, "add", "b", SCHEMA)
    assert ch.path.name == "packs.yml"
    _apply(ch)
    assert yaml.safe_load((ctx / ".akp" / "packs" / "packs.yml").read_text())["active"] == ["a", "b"]
    assert "packs" not in yaml.safe_load((ctx / ".akp" / "profile.yml").read_text())


def test_pack_add_edits_profile_when_profile_has_packs(env_home):
    p = full_profile(str(env_home)); p["packs"] = ["a"]
    ctx = make_context(env_home, profile=p)
    _pack(ctx, "a"); _pack(ctx, "b")
    _apply(edit.plan_pack(ctx, "add", "b", SCHEMA))
    assert yaml.safe_load((ctx / ".akp" / "profile.yml").read_text())["packs"] == ["a", "b"]


def test_pack_add_creates_profile_list_when_nothing(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    _pack(ctx, "a")
    _apply(edit.plan_pack(ctx, "add", "a", SCHEMA))
    assert yaml.safe_load((ctx / ".akp" / "profile.yml").read_text())["packs"] == ["a"]


def test_pack_remove(env_home):
    p = full_profile(str(env_home)); p["packs"] = ["a", "b"]
    ctx = make_context(env_home, profile=p)
    _pack(ctx, "a"); _pack(ctx, "b")
    _apply(edit.plan_pack(ctx, "remove", "a", SCHEMA))
    assert yaml.safe_load((ctx / ".akp" / "profile.yml").read_text())["packs"] == ["b"]


def test_pack_remove_absent_blocked(env_home):
    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    assert edit.plan_pack(ctx, "remove", "a", SCHEMA).blockers


def test_cli_context_add_with_skeleton(env_home):
    import akp_config

    _base(env_home)
    (env_home / "n").mkdir()
    assert akp_config.main(["set", "context", "add", "n", str(env_home / "n"), "--skeleton", "--yes"]) == 0
    assert (env_home / "n" / ".akp" / "profile.yml").is_file()
    assert _reg(env_home)["contexts"][0]["name"] == "n"


def test_cli_packs_add(env_home):
    import akp_config

    ctx = make_context(env_home, profile=full_profile(str(env_home)))
    _pack(ctx, "a")
    assert akp_config.main(["set", "packs", "add", "a", "--context", str(ctx), "--yes"]) == 0
    assert yaml.safe_load((ctx / ".akp" / "profile.yml").read_text())["packs"] == ["a"]


def test_cli_default(env_home):
    import akp_config

    (env_home / "a").mkdir()
    _base(env_home, [{"name": "a", "context_root": str(env_home / "a")}])
    assert akp_config.main(["set", "default", "a", "--yes"]) == 0
    assert _reg(env_home)["default_context"] == "a"
