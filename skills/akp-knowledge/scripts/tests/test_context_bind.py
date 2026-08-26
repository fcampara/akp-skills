from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import build_graph as bg
import build_search_index as bsi
import context_root as cr
import retrieve_knowledge as rk
import sdg_catalog

CERC_CORPUS = Path.home() / "projects" / "context" / "cerc"


def _isolated_env(tmp_path: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "AKP_CONTEXT"}
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(home)
    env["PYTHONPATH"] = str(SCRIPTS)
    return env


def test_schema_path_does_not_require_context(monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    monkeypatch.setattr(cr, "REGISTRY_PATH", Path("/tmp/akp-does-not-exist.yml"))
    path = sdg_catalog.schema_path()
    assert path.is_file()
    assert path == SCRIPTS.parent / "contracts" / "sdg.schema.json"


def test_load_edges_yaml_uses_passed_root_without_env(tmp_path, monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    monkeypatch.setattr(cr, "REGISTRY_PATH", Path("/tmp/akp-does-not-exist.yml"))
    catalog = tmp_path / "docs" / "architecture" / "graph"
    catalog.mkdir(parents=True)
    (catalog / "edges.yaml").write_text(
        "edges:\n  - {from: svc:a, to: db:x, rel: uses}\n",
        encoding="utf-8",
    )
    edges = sdg_catalog.load_edges_yaml(root=tmp_path)
    assert edges[0]["from"] == "svc:a"
    assert edges[0]["to"] == "db:x"


def test_cli_context_validate_without_akp_context(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "validate_knowledge.py"),
            "--context",
            str(CERC_CORPUS),
            "--forbid-related",
        ],
        cwd=tmp_path,
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout


def test_retrieve_context_rebinds_fingerprint_root(tmp_path, monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    monkeypatch.setattr(cr, "REGISTRY_PATH", Path("/tmp/akp-does-not-exist.yml"))
    monkeypatch.setattr(bsi, "CERC", tmp_path)
    monkeypatch.setattr(bsi, "ARCH", tmp_path / "docs" / "architecture")
    monkeypatch.setattr(bsi, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(bsi, "DOMAINS", tmp_path / "docs" / "domains")
    monkeypatch.setattr(bsi, "GRAPH", tmp_path / "graph")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "retrieve_knowledge.py",
            "--context",
            str(CERC_CORPUS),
            "--mode",
            "search",
            "--query",
            "PU",
            "--limit",
            "1",
        ],
    )

    assert rk.main() == 0
    assert bsi.CERC == CERC_CORPUS.resolve()


def test_import_without_context_does_not_fallback_to_cwd(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import build_graph as bg; print(repr(bg.CERC))",
        ],
        cwd=tmp_path,
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
    )
    out = result.stdout.strip()
    assert "PosixPath('.')" not in out
    assert out not in {".", str(tmp_path), str(tmp_path.resolve())}
    assert not (tmp_path / "graph").exists()


def test_build_graph_missing_context_exits_without_writing_cwd(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "build_graph.py")],
        cwd=tmp_path,
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert not (tmp_path / "graph").exists()


def test_retrieve_missing_context_exits_nonzero(monkeypatch):
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    monkeypatch.setattr(cr, "REGISTRY_PATH", Path("/tmp/akp-does-not-exist.yml"))
    monkeypatch.setattr(rk, "INDEX", None)
    monkeypatch.setattr(rk, "EDGES", None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["retrieve_knowledge.py", "--mode", "search", "--query", "x"],
    )
    assert rk.main() != 0
