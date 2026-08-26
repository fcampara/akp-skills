from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import compare_retrieve as cr  # noqa: E402


def _write_nodes(path: Path, tags: list[str]) -> None:
    path.write_text(
        json.dumps(
            [
                {
                    "id": "svc:alpha",
                    "type": "service",
                    "label": "Alpha",
                    "domain": None,
                    "source": "docs/example.md",
                    "tags": tags,
                    "attrs": {"z": 1, "a": 2},
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def test_graph_nodes_ignores_tag_order(tmp_path: Path) -> None:
    actual = tmp_path / "actual.json"
    golden = tmp_path / "golden.json"
    _write_nodes(actual, ["beta", "alpha"])
    _write_nodes(golden, ["alpha", "beta"])
    assert cr.compare_graph_nodes(actual, golden)


def test_graph_nodes_fails_on_id_mismatch(tmp_path: Path) -> None:
    actual = tmp_path / "actual.json"
    golden = tmp_path / "golden.json"
    _write_nodes(actual, ["a"])
    golden.write_text(
        json.dumps([{"id": "svc:other", "type": "service", "tags": []}]),
        encoding="utf-8",
    )
    assert not cr.compare_graph_nodes(actual, golden)
