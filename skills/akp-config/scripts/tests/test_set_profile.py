from __future__ import annotations

import yaml

from cfg_helpers import ENGINE_ROOT, full_profile, make_context

import checks
import edit

SCHEMA = checks.load_schema(ENGINE_ROOT)


def _ctx(env_home, extra=None):
    p = full_profile(str(env_home))
    p.update(extra or {})
    return make_context(env_home, profile=p)


def _profile(ctx):
    return yaml.safe_load((ctx / ".akp" / "profile.yml").read_text(encoding="utf-8"))


def _apply(change, **kw):
    opts = dict(yes=False, allow_unknown=False, allow_comment_loss=False, allow_delivery_comment=False)
    opts.update(kw)
    return edit.apply_change(change, **opts)


def test_set_without_yes_does_not_write(env_home, capsys):
    ctx = _ctx(env_home)
    ch = edit.plan_profile_set(ctx, "label", "Novo", SCHEMA)
    assert _apply(ch) == 0
    assert _profile(ctx)["label"] == "Ctx"
    out = capsys.readouterr().out
    assert "+label: Novo" in out and "--yes" in out


def test_set_valid_writes(env_home):
    ctx = _ctx(env_home)
    assert _apply(edit.plan_profile_set(ctx, "tracker.type", "jira", SCHEMA), yes=True) == 0
    assert _profile(ctx)["tracker"] == {"type": "jira"}


def test_set_invalid_schema_not_written(env_home):
    ctx = _ctx(env_home)
    ch = edit.plan_profile_set(ctx, "schema_version", "2", SCHEMA)
    assert ch.blockers
    assert _apply(ch, yes=True) == 1
    assert _profile(ctx)["schema_version"] == 1


def test_set_string_field_keeps_string(env_home):
    ctx = _ctx(env_home)
    _apply(edit.plan_profile_set(ctx, "paths.repos_root", "1", SCHEMA), yes=True)
    assert _profile(ctx)["paths"]["repos_root"] == "1"


def test_set_non_string_field_parses_yaml(env_home):
    ctx = _ctx(env_home)
    _apply(edit.plan_profile_set(ctx, "git.delivery_comment.enabled", "false", SCHEMA), yes=True)
    assert _profile(ctx)["git"]["delivery_comment"]["enabled"] is False


def test_set_unknown_key_requires_flag(env_home):
    ctx = _ctx(env_home)
    ch = edit.plan_profile_set(ctx, "paths.repo_root", "/x", SCHEMA)
    assert _apply(ch, yes=True) == 1
    assert "repo_root" not in _profile(ctx)["paths"]
    assert _apply(ch, yes=True, allow_unknown=True) == 0
    assert _profile(ctx)["paths"]["repo_root"] == "/x"


def test_set_with_comments_requires_flag(env_home):
    ctx = _ctx(env_home)
    f = ctx / ".akp" / "profile.yml"
    f.write_text("# comentário\n" + f.read_text(encoding="utf-8"), encoding="utf-8")
    ch = edit.plan_profile_set(ctx, "label", "X", SCHEMA)
    assert _apply(ch, yes=True) == 1
    assert _apply(ch, yes=True, allow_comment_loss=True) == 0


def test_hash_inside_quotes_is_not_comment():
    assert not edit.has_comments("pattern: '^(A|B)#x'\nlabel: \"a # b\"\n")
    assert edit.has_comments("label: x  # nota\n")


def test_set_delivery_comment_requires_flag(env_home):
    ctx = _ctx(env_home)
    ch = edit.plan_profile_set(ctx, "git.delivery_comment.enabled", "true", SCHEMA)
    assert _apply(ch, yes=True) == 1
    assert _apply(ch, yes=True, allow_delivery_comment=True) == 0
    assert _profile(ctx)["git"]["delivery_comment"]["enabled"] is True


def test_set_preserves_key_order(env_home):
    ctx = _ctx(env_home)
    _apply(edit.plan_profile_set(ctx, "label", "Y", SCHEMA), yes=True)
    assert list(_profile(ctx).keys()) == ["schema_version", "context", "label", "paths"]


def test_cli_set_profile_writes_and_rechecks(env_home, capsys):
    import akp_config
    from cfg_helpers import write_registry

    ctx = _ctx(env_home)
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT),
                              "contexts": [{"name": "c", "context_root": str(ctx)}]})
    code = akp_config.main(["set", "profile", "label", "Pelo CLI", "--yes"])
    assert code == 0
    assert _profile(ctx)["label"] == "Pelo CLI"
    assert "schema válido" in capsys.readouterr().out


def test_cli_set_profile_dry_run_flag(env_home):
    import akp_config

    ctx = _ctx(env_home)
    code = akp_config.main(["set", "profile", "label", "Z", "--context", str(ctx), "--dry-run", "--yes"])
    assert code == 0 and _profile(ctx)["label"] == "Ctx"
