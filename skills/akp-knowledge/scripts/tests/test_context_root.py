from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import context_root as cr


def test_cli_wins(tmp_path, monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    got = cr.resolve_context_root(str(tmp_path))
    assert got == tmp_path.resolve()


def test_env_used_when_no_cli(tmp_path, monkeypatch):
    monkeypatch.setenv("AKP_CONTEXT", str(tmp_path))
    got = cr.resolve_context_root(None)
    assert got == tmp_path.resolve()


def test_repos_root_from_profile(tmp_path, monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    (tmp_path / ".akp").mkdir()
    (tmp_path / ".akp" / "profile.yml").write_text(
        "schema_version: 1\ncontext: sample\nlabel: Sample\n"
        "paths:\n  repos_root: ~/projects/sample\n",
        encoding="utf-8",
    )
    got = cr.repos_root(tmp_path)
    assert got == (Path.home() / "projects" / "sample").resolve()


def test_load_profile_missing_is_empty(tmp_path):
    assert cr.load_profile(tmp_path) == {}


def test_missing_raises(monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    monkeypatch.setattr(cr, "REGISTRY_PATH", Path("/tmp/akp-does-not-exist.yml"))
    try:
        cr.resolve_context_root(None)
        raise AssertionError("should have raised")
    except cr.ContextRootError:
        pass
