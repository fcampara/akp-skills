from __future__ import annotations

from datetime import date

from cfg_helpers import ENGINE_ROOT, full_profile, make_context

import checks

TODAY = date(2026, 12, 17)


def _levels(findings):
    return {(f.level, f.item) for f in findings}


def _models(**over):
    m = {
        "source": {"kind": "doc", "ref": ".akp/standards/models/consulta.md"},
        "checked_at": "2026-12-10",
        "available": [{"id": "m-forte"}, {"id": "m-medio"}, {"id": "m-leve"}],
        "tiers": {
            "reasoning": {"model": "m-forte", "fallback": ["m-medio"]},
            "strong": {"model": "m-forte", "fallback": ["m-medio"]},
            "standard": {"model": "m-medio", "fallback": ["m-leve"]},
            "subagent_read": {"model": "m-leve", "fallback": ["m-medio"]},
        },
    }
    m.update(over)
    return {"models": m}


def test_manifest_has_models_block_for_every_tier():
    tiers, default = checks.load_team_models(ENGINE_ROOT)
    assert tiers == ["reasoning", "strong", "standard", "subagent_read"]
    assert set(default["tiers"]) == set(tiers)
    assert {"source", "checked_at", "available", "tiers"} <= set(default)


def test_no_models_is_warning():
    (f,) = checks.check_models({}, ENGINE_ROOT, TODAY)
    assert f.level == "aviso" and "não configurado" in f.message


def test_legacy_model_map_is_warning():
    (f,) = checks.check_models({"team": {"model_map": {"standard": "x"}}}, ENGINE_ROOT, TODAY)
    assert f.level == "aviso" and "model_map" in f.message


def test_full_catalog_is_ok():
    fs = checks.check_models(_models(), ENGINE_ROOT, TODAY)
    assert not [f for f in fs if f.level != "ok"], fs


def test_model_not_available_is_error():
    p = _models(); p["models"]["tiers"]["reasoning"]["model"] = "m-sumiu"
    assert ("erro", "models.tiers.reasoning") in _levels(checks.check_models(p, ENGINE_ROOT, TODAY))


def test_fallback_same_model_is_error():
    p = _models(); p["models"]["tiers"]["standard"]["fallback"] = ["m-medio"]
    assert ("erro", "models.tiers.standard") in _levels(checks.check_models(p, ENGINE_ROOT, TODAY))


def test_old_check_is_warning():
    fs = checks.check_models(_models(checked_at="2026-10-01"), ENGINE_ROOT, TODAY)
    assert ("aviso", "models.checked_at") in _levels(fs)


def test_never_checked_and_no_ref_are_warnings():
    fs = checks.check_models(_models(checked_at=None, source={"kind": "doc"}), ENGINE_ROOT, TODAY)
    lv = _levels(fs)
    assert ("aviso", "models.checked_at") in lv and ("aviso", "models.source") in lv


def test_source_tool_requires_tool_active():
    src = {"kind": "tool", "ref": "ai-models"}
    off = checks.check_models(_models(source=src), ENGINE_ROOT, TODAY)
    assert ("aviso", "models.source") in _levels(off)
    on = checks.check_models({**_models(source=src), "tools": ["ai-models"]}, ENGINE_ROOT, TODAY)
    assert ("ok", "models.source") in _levels(on)


def test_missing_tier_falls_back_to_manifest_default():
    p = _models(); del p["models"]["tiers"]["strong"]
    fs = checks.check_models(p, ENGINE_ROOT, TODAY)
    assert ("aviso", "models.tiers.strong") in _levels(fs)


def test_unknown_tier_is_warning():
    p = _models(); p["models"]["tiers"]["turbo"] = {"model": "m-forte", "fallback": ["m-medio"]}
    assert ("aviso", "models.tiers.turbo") in _levels(checks.check_models(p, ENGINE_ROOT, TODAY))


def test_profile_with_models_passes_schema_without_unknown_keys(env_home):
    p = full_profile(str(env_home)); p.update(_models())
    ctx = make_context(env_home, profile=p)
    fs = checks.check_profile(ctx, ENGINE_ROOT)
    assert ("ok", "profile") in _levels(fs)
    assert not [f for f in fs if f.item.startswith("chave:models")], fs


def test_bad_date_fails_schema(env_home):
    p = full_profile(str(env_home)); p.update(_models(checked_at="17/12/2026"))
    ctx = make_context(env_home, profile=p)
    assert ("erro", "profile") in _levels(checks.check_profile(ctx, ENGINE_ROOT))
