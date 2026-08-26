from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import build_graph as bg  # noqa: E402
import retrieve_knowledge as rk  # noqa: E402


def _corpus(tmp_path: Path) -> Path:
    arch = tmp_path / "docs" / "architecture"
    (arch / "graph").mkdir(parents=True)
    (arch / "services").mkdir()
    (arch / "topics").mkdir()
    (arch / "graph" / "edges.yaml").write_text(
        "schema_version: 1\n"
        "edges:\n"
        "  - from: svc:alpha\n"
        "    to: topic:orders.created\n"
        "    rel: publishes\n"
        "    confidence: validated\n"
        "    evidence:\n"
        "      - fixture\n"
        "  - from: svc:beta\n"
        "    to: topic:orders.created\n"
        "    rel: consumes\n"
        "    confidence: validated\n"
        "    evidence:\n"
        "      - fixture\n",
        encoding="utf-8",
    )
    (arch / "services" / "alpha.md").write_text(
        "---\nid: svc:alpha\ntype: service\ndomain: payments\nlabel: Alpha\n"
        "status: active\nconfidence: validated\n---\n\n# Alpha publishes orders\n",
        encoding="utf-8",
    )
    (arch / "services" / "beta.md").write_text(
        "---\nid: svc:beta\ntype: service\ndomain: payments\nlabel: Beta\n"
        "status: active\nconfidence: validated\n---\n\n# Beta consumes orders\n",
        encoding="utf-8",
    )
    (arch / "topics" / "orders-created.md").write_text(
        "---\nid: topic:orders.created\ntype: topic\ndomain: payments\n"
        "label: orders.created\nstatus: active\nconfidence: validated\n---\n\n# Orders\n",
        encoding="utf-8",
    )
    return tmp_path


def test_search_returns_topic_and_flow_has_groups(tmp_path, monkeypatch):
    corpus = _corpus(tmp_path)
    monkeypatch.setattr(sys, "argv", ["build_graph.py", "--context", str(corpus)])
    assert bg.main() == 0

    import argparse

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AKP_CONTEXT", str(corpus))
    _, rk.INDEX, rk.EDGES = rk._paths(str(corpus))

    result = rk.mode_search(
        argparse.Namespace(
            query="orders",
            type="topic",
            domain=None,
            include_inferred=False,
            include_stubs=False,
            limit=10,
        )
    )
    assert result["results"]
    assert any(item["id"] == "topic:orders.created" for item in result["results"])

    flow = rk.mode_flow(argparse.Namespace(id="svc:alpha", hops=1))
    assert flow["downstream"]
    assert flow["upstream"] is not None
