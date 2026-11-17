from __future__ import annotations

from cfg_helpers import ENGINE_ROOT, write_registry

import checks
import engine


def _levels(findings):
    return {(f.level, f.item) for f in findings}


def test_registry_path_follows_home(env_home):
    assert engine.registry_path() == env_home / ".akp" / "config.yml"


def test_registry_missing(env_home):
    fs = checks.check_registry(engine.registry_path())
    assert ("erro", "registry") in _levels(fs)
    assert any(f.fix == "rode akp-init" for f in fs)


def test_registry_invalid_yaml(env_home):
    write_registry(env_home, "engine_root: [quebrado\n")
    fs = checks.check_registry(engine.registry_path())
    (f,) = [f for f in fs if f.item == "registry"]
    assert f.level == "erro"
    assert "Traceback" not in f.message


def test_registry_empty_file(env_home):
    write_registry(env_home, "")
    fs = checks.check_registry(engine.registry_path())
    assert ("erro", "registry") in _levels(fs)
    assert any("vazio" in f.message for f in fs)


def test_engine_root_missing(env_home):
    write_registry(env_home, {"engine_root": str(env_home / "nao-existe"), "contexts": []})
    assert ("erro", "engine_root") in _levels(checks.check_registry(engine.registry_path()))


def test_context_root_missing(env_home):
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT),
                              "contexts": [{"name": "a", "context_root": str(env_home / "x")}]})
    assert ("erro", "context:a") in _levels(checks.check_registry(engine.registry_path()))


def test_default_context_orphan(env_home):
    (env_home / "a").mkdir()
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "default_context": "b",
                              "contexts": [{"name": "a", "context_root": str(env_home / "a")}]})
    assert ("erro", "default_context") in _levels(checks.check_registry(engine.registry_path()))


def test_registry_ok(env_home):
    (env_home / "a").mkdir()
    write_registry(env_home, {"engine_root": str(ENGINE_ROOT), "default_context": "a",
                              "contexts": [{"name": "a", "context_root": str(env_home / "a")}]})
    fs = checks.check_registry(engine.registry_path())
    assert all(f.level == "ok" for f in fs), fs


def test_engine_root_from_registry(env_home):
    assert engine.engine_root({"engine_root": str(ENGINE_ROOT)}) == ENGINE_ROOT


def test_engine_root_fallback_to_clone(env_home):
    assert engine.engine_root({}) == ENGINE_ROOT


def test_context_root_module_imports(env_home):
    mod = engine.context_root_module(ENGINE_ROOT)
    assert hasattr(mod, "resolve_context_root")
    assert engine.schema_path(ENGINE_ROOT).is_file()
    assert (engine.template_dir(ENGINE_ROOT) / "profile.yml").is_file()
