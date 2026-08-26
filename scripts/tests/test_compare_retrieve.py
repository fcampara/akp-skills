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


def test_graph_edges_ignores_key_order(tmp_path: Path) -> None:
    actual = tmp_path / "actual.json"
    other = tmp_path / "other.json"
    actual.write_text(
        json.dumps(
            [{"id": "e:a->b:uses", "from": "a", "to": "b", "type": "uses", "source": "x"}]
        ),
        encoding="utf-8",
    )
    other.write_text(
        json.dumps(
            [{"type": "uses", "id": "e:a->b:uses", "source": "x", "to": "b", "from": "a"}]
        ),
        encoding="utf-8",
    )
    assert cr.compare_graph_edges(actual, other)


def test_verify_sh_graph_nodes_is_not_same_run_copy() -> None:
    """Paridade AKP vs docs/tools, não cópia pré-build da mesma execução."""
    source = (SCRIPTS / "verify.sh").read_text(encoding="utf-8")
    assert "docs/tools/build_graph.py" in source
    assert "nodes-baseline.json" not in source
    copies_nodes = 'cp "$CONTEXT/graph/nodes.json"' in source or "nodes-baseline" in source
    compares_that_copy = "graph-nodes" in source and (
        "nodes-baseline.json" in source or "$TMP/nodes-baseline.json" in source
    )
    assert not (copies_nodes and compares_that_copy)


def test_verify_sh_flow_id_comes_from_golden_root_not_filename() -> None:
    """flow-svc-expiration.json não pode virar --id svc-expiration."""
    source = (SCRIPTS / "verify.sh").read_text(encoding="utf-8")
    assert '["root"]' in source
    assert "id=\"${name#flow-}\"" not in source
