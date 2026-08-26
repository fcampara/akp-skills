import json
import os
from pathlib import Path

CERC = Path(os.environ["AKP_CONTEXT"])
EDGES = json.loads((CERC / "graph" / "edges.json").read_text(encoding="utf-8"))


def _edges_from(svc: str):
    return [e for e in EDGES if e["from"] == svc]


def test_securities_api_has_pubsub_and_db():
    outs = _edges_from("svc:securities-api")
    assert any(
        e["to"].startswith("topic:") and e["type"] == "consumes" for e in outs
    )
    assert any(
        e["to"].startswith("topic:") and e["type"] == "publishes" for e in outs
    )
    assert any(e["type"] == "uses" and e["to"].startswith("db:") for e in outs)


def test_securities_api_not_integrates_with_expiration():
    bad = [
        e
        for e in EDGES
        if e["type"] == "integrates_with"
        and {e["from"], e["to"]} == {"svc:securities-api", "svc:expiration"}
    ]
    assert bad == []
