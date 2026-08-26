import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import build_graph as bg  # noqa: E402


def test_catalog_edges_include_pubsub(tmp_path, monkeypatch):
    arch = tmp_path / "docs" / "architecture"
    (arch / "graph").mkdir(parents=True)
    (arch / "services").mkdir()
    (arch / "topics").mkdir()
    (arch / "databases").mkdir()
    (arch / "graph" / "edges.yaml").write_text(
        "schema_version: 1\n"
        "edges:\n"
        "  - from: svc:alpha\n"
        "    to: topic:orders.created\n"
        "    rel: consumes\n"
        "    confidence: validated\n"
        "    evidence: [fixture]\n"
        "  - from: svc:alpha\n"
        "    to: topic:orders.done\n"
        "    rel: publishes\n"
        "    confidence: validated\n"
        "    evidence: [fixture]\n"
        "  - from: svc:alpha\n"
        "    to: db:orders\n"
        "    rel: uses\n"
        "    confidence: validated\n"
        "    evidence: [fixture]\n",
        encoding="utf-8",
    )
    (arch / "services" / "alpha.md").write_text(
        "---\nid: svc:alpha\ntype: service\ndomain: payments\nlabel: Alpha\n"
        "status: active\nconfidence: validated\n---\n\n# Alpha\n",
        encoding="utf-8",
    )
    (arch / "topics" / "orders-created.md").write_text(
        "---\nid: topic:orders.created\ntype: topic\ndomain: payments\n"
        "label: orders.created\nstatus: active\nconfidence: validated\n---\n",
        encoding="utf-8",
    )
    (arch / "topics" / "orders-done.md").write_text(
        "---\nid: topic:orders.done\ntype: topic\ndomain: payments\n"
        "label: orders.done\nstatus: active\nconfidence: validated\n---\n",
        encoding="utf-8",
    )
    (arch / "databases" / "orders.md").write_text(
        "---\nid: db:orders\ntype: database\ndomain: payments\nlabel: orders\n"
        "status: active\nconfidence: validated\n---\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", ["build_graph.py", "--context", str(tmp_path)])
    assert bg.main() == 0
    edges = json.loads((tmp_path / "graph" / "edges.json").read_text(encoding="utf-8"))
    outs = [e for e in edges if e["from"] == "svc:alpha"]
    assert any(e["to"].startswith("topic:") and e["type"] == "consumes" for e in outs)
    assert any(e["to"].startswith("topic:") and e["type"] == "publishes" for e in outs)
    assert any(e["type"] == "uses" and e["to"].startswith("db:") for e in outs)
