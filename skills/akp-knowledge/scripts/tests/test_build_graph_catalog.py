from __future__ import annotations

import csv
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import build_graph as bg
from sdg_catalog import EDGE_ID


def test_yaml_wins_over_md_related() -> None:
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    bg.add_edge(edges, "svc:a", "topic:t", "publishes", "md", "validated")
    catalog = [
        {
            "from": "svc:a",
            "to": "topic:t",
            "rel": "publishes",
            "confidence": "validated",
            "evidence": ["code"],
        }
    ]

    bg.apply_catalog_edges(
        nodes,
        edges,
        catalog,
        source_label="docs/architecture/graph/edges.yaml",
    )

    edge = edges[EDGE_ID("svc:a", "topic:t", "publishes")]
    assert edge["source"] == "docs/architecture/graph/edges.yaml"
    assert edge["confidence"] == "validated"


def test_ingest_can_skip_md_related_but_keeps_belongs_to(
    tmp_path: Path,
    monkeypatch,
) -> None:
    path = tmp_path / "service.md"
    path.write_text(
        """---
id: svc:a
type: service
domain: settlement
related:
  - { id: topic:t, rel: publishes }
---
""",
        encoding="utf-8",
    )
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    monkeypatch.setattr(bg, "DOCS", tmp_path)

    bg.ingest_entity_file(
        path,
        nodes,
        edges,
        include_md_related=False,
    )

    assert EDGE_ID("svc:a", "topic:t", "publishes") not in edges
    assert EDGE_ID("svc:a", "domain:settlement", "belongs_to") in edges


def test_catalog_edges_create_stub_nodes_for_both_endpoints() -> None:
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    catalog = [
        {
            "from": "svc:publisher",
            "to": "topic:events",
            "rel": "publishes",
            "confidence": "validated",
        }
    ]

    bg.apply_catalog_edges(nodes, edges, catalog, source_label="catalog")

    assert nodes["svc:publisher"]["type"] == "service"
    assert nodes["svc:publisher"]["attrs"]["stub"] is True
    assert nodes["topic:events"]["type"] == "topic"
    assert nodes["topic:events"]["attrs"]["stub"] is True


def test_catalog_unknown_rel_is_preserved() -> None:
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    catalog = [
        {
            "from": "svc:a",
            "to": "svc:b",
            "rel": "custom_relation",
            "confidence": "validated",
        }
    ]

    bg.apply_catalog_edges(nodes, edges, catalog, source_label="catalog")

    edge = edges[EDGE_ID("svc:a", "svc:b", "custom_relation")]
    assert edge["type"] == "custom_relation"
    assert EDGE_ID("svc:a", "svc:b", "references") not in edges


def test_write_edges_csv_uses_expected_columns_and_sorted_ids(tmp_path: Path) -> None:
    edges: dict[str, dict] = {}
    bg.add_edge(edges, "svc:b", "topic:t", "consumes", "b.md", "validated")
    bg.add_edge(edges, "svc:a", "topic:t", "publishes", "a.md", "inferred")
    path = tmp_path / "edges.csv"

    bg.write_edges_csv(edges, path)

    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
        assert stream.seek(0) == 0
        assert stream.readline().strip() == "id,from,to,type,confidence,source"
    assert [row["id"] for row in rows] == sorted(row["id"] for row in rows)


def test_build_disables_glossary_body_inference(tmp_path: Path, monkeypatch) -> None:
    glossary = tmp_path / "glossary"
    glossary.mkdir()
    (glossary / "concept.md").write_text(
        """---
id: concept:test
type: concept
domain: platform
---
**Serviços relacionados:** `service-with-hyphen`
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(bg, "GLOSSARY", glossary)
    monkeypatch.setattr(bg, "DOCS", tmp_path)
    monkeypatch.setattr(bg, "DOMAINS", tmp_path / "domains")
    monkeypatch.setattr(bg, "ARCH", tmp_path / "architecture")
    monkeypatch.setattr(bg, "QUEUES", tmp_path / "queues.md")
    monkeypatch.setattr(bg, "load_edges_yaml", lambda: [])

    _, edges, _ = bg.build()

    assert EDGE_ID("concept:test", "svc:service-with-hyphen", "uses") not in edges


def test_topic_hint_requires_namespace() -> None:
    text = "veja `update-unit-price.topic` e `acme.orders.created.topic`"
    found = [m.group(1) for m in bg.TOPIC_HINT.finditer(text)]
    assert "update-unit-price.topic" not in found
    assert found == ["acme.orders.created.topic"]


def test_concept_topic_alias_is_generic() -> None:
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    bg.ensure_node(
        nodes,
        "concept:acme.orders.created.topic",
        ntype="concept",
        label="acme.orders.created.topic",
        domain="billing",
        source="docs/domains/billing/concepts/x.md",
    )
    bg.apply_concept_topic_aliases(nodes, edges)
    assert "topic:acme.orders.created.topic" in nodes
    assert (
        EDGE_ID(
            "concept:acme.orders.created.topic",
            "topic:acme.orders.created.topic",
            "references",
        )
        in edges
    )


def test_load_queues_uses_profile_defaults(tmp_path: Path, monkeypatch) -> None:
    queues = tmp_path / "queues.md"
    queues.write_text(
        "| CODE-01 | `uuid-1` | `acme.orders.created.topic` |\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(bg, "QUEUES", queues)
    monkeypatch.setattr(bg, "GLOSSARY", tmp_path / "glossary")
    monkeypatch.setattr(
        bg,
        "_queue_settings",
        lambda: {
            "domain": "billing",
            "topic_tags": ["pubsub"],
            "layout_tags": ["tio"],
            "attrs": {"deploy_platform": "cloud", "gcp_project_pattern": "p-{env}"},
        },
    )
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    bg.load_queues(nodes, edges)
    topic = nodes["topic:acme.orders.created.topic"]
    assert topic["domain"] == "billing"
    assert topic["attrs"]["gcp_project_pattern"] == "p-{env}"
    layout = nodes["layout:CODE-01"]
    assert layout["tags"] == ["tio"]
    assert layout["attrs"]["layoutId"] == "uuid-1"
    assert layout["attrs"]["deploy_platform"] == "cloud"


def test_build_ignores_md_related_by_default(tmp_path: Path, monkeypatch) -> None:
    architecture = tmp_path / "architecture"
    services = architecture / "services"
    services.mkdir(parents=True)
    (services / "publisher.md").write_text(
        """---
id: svc:publisher
type: service
domain: platform
related:
  - { id: topic:events, rel: publishes }
---
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(bg, "GLOSSARY", architecture / "glossary")
    monkeypatch.setattr(bg, "DOCS", tmp_path)
    monkeypatch.setattr(bg, "DOMAINS", tmp_path / "domains")
    monkeypatch.setattr(bg, "ARCH", architecture)
    monkeypatch.setattr(bg, "QUEUES", architecture / "queues.md")
    monkeypatch.setattr(bg, "load_edges_yaml", lambda: [])

    _, edges, _ = bg.build()

    assert EDGE_ID("svc:publisher", "topic:events", "publishes") not in edges


def test_lift_facade_copies_svc_http_onto_owned_api() -> None:
    edges: dict[str, dict] = {}
    bg.add_edge(edges, "svc:front", "api:front", "owns", "yaml", "validated")
    bg.add_edge(
        edges, "svc:front", "svc:bff", "integrates_with", "yaml", "validated"
    )
    bg.lift_facade_http_edges(edges)
    lifted = edges[EDGE_ID("api:front", "svc:bff", "integrates_with")]
    assert lifted["source"] == "derived:facade"
    assert lifted["confidence"] == "validated"


def test_promote_hub_and_role(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "topic.md"
    path.write_text(
        """---
id: topic:out
type: topic
domain: platform
label: out
status: active
confidence: validated
hub: true
role: egress
---
""",
        encoding="utf-8",
    )
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    monkeypatch.setattr(bg, "DOCS", tmp_path)
    bg.ingest_entity_file(path, nodes, edges, include_md_related=False)
    assert nodes["topic:out"]["attrs"]["hub"] is True
    assert nodes["topic:out"]["attrs"]["role"] == "egress"


PRODUCT_MD = """---
id: product:alpha
type: product
service: svc:alpha
domain: platform
label: "alpha: produto"
sdg_include: {include}
---
# alpha (produto)
"""


def test_product_never_becomes_node_even_in_scanned_folder(tmp_path: Path, monkeypatch) -> None:
    architecture = tmp_path / "architecture"
    services = architecture / "services"
    services.mkdir(parents=True)
    (services / "alpha.md").write_text(
        "---\nid: svc:alpha\ntype: service\ndomain: platform\n---\n# alpha\n", encoding="utf-8"
    )
    monkeypatch.setattr(bg, "GLOSSARY", architecture / "glossary")
    monkeypatch.setattr(bg, "DOCS", tmp_path)
    monkeypatch.setattr(bg, "DOMAINS", tmp_path / "domains")
    monkeypatch.setattr(bg, "ARCH", architecture)
    monkeypatch.setattr(bg, "QUEUES", architecture / "queues.md")
    monkeypatch.setattr(bg, "load_edges_yaml", lambda: [])
    before_nodes, before_edges, _ = bg.build()

    # lugar certo (docs/produto/) e, de propósito, pasta escaneada com sdg_include: true
    (tmp_path / "produto").mkdir()
    (tmp_path / "produto" / "alpha.md").write_text(PRODUCT_MD.format(include="false"), encoding="utf-8")
    (services / "alpha-produto.md").write_text(PRODUCT_MD.format(include="true"), encoding="utf-8")
    nodes, edges, _ = bg.build()

    assert set(nodes) == set(before_nodes)
    assert set(edges) == set(before_edges)
    assert not any(str(nid).startswith("product:") for nid in nodes)
    assert bg.should_include_in_sdg({"type": "product", "sdg_include": True}) is False
