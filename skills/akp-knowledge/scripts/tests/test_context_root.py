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


def test_missing_raises(monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    monkeypatch.setattr(cr, "REGISTRY_PATH", Path("/tmp/akp-does-not-exist.yml"))
    try:
        cr.resolve_context_root(None)
        raise AssertionError("should have raised")
    except cr.ContextRootError:
        pass
