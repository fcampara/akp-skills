from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import retrieve_knowledge as rk  # noqa: E402


def _search_args(query: str) -> argparse.Namespace:
    return argparse.Namespace(
        query=query,
        type=None,
        domain=None,
        include_inferred=False,
        include_stubs=False,
        limit=10,
    )


def _index() -> dict:
    return {
        "schema_version": 2,
        "corpus_fingerprint": "sha256:test",
        "chunks": [
            {
                "id": "svc:a-reference",
                "chunk_id": "svc:a-reference#body",
                "type": "service",
                "label": "Reference Worker",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/reference.md",
                "section": None,
                "text": "Menciona liquidação expressa.",
                "search_text": (
                    "svc:a-reference reference worker menciona liquidacao expressa."
                ),
            },
            {
                "id": "svc:settlement",
                "chunk_id": "svc:settlement#body",
                "type": "service",
                "label": "Settlement Service",
                "aliases": ["Liquidação Expressa"],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/service.md",
                "section": None,
                "text": "Processa eventos.",
                "search_text": (
                    "svc:settlement settlement service liquidacao expressa "
                    "processa eventos."
                ),
            }
        ],
    }


def test_search_compound_alias_boost_preserves_query_order(monkeypatch) -> None:
    monkeypatch.setattr(rk, "_load_json", lambda _: _index())
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))

    result = rk.mode_search(_search_args("LIQUIDAÇÃO EXPRESSA"))

    assert result["results"][0]["id"] == "svc:settlement"
    assert result["results"][0]["label"] == "Settlement Service"
    assert result["results"][0]["score"] > result["results"][1]["score"]
    assert result["index_stale"] is False
    assert result["index_stale_reason"] is None


def test_search_falls_back_when_search_text_is_missing(monkeypatch) -> None:
    index = _index()
    alias_chunk = index["chunks"][1]
    alias_chunk.pop("search_text")
    monkeypatch.setattr(rk, "_load_json", lambda _: index)
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))

    result = rk.mode_search(_search_args("LIQUIDAÇÃO EXPRESSA"))

    assert result["results"][0]["id"] == "svc:settlement"


def test_search_ranks_partial_label_match_above_body_only_match(monkeypatch) -> None:
    index = {
        "schema_version": 2,
        "corpus_fingerprint": "sha256:test",
        "chunks": [
            {
                "id": "svc:a-body-match",
                "chunk_id": "svc:a-body-match#body",
                "type": "service",
                "label": "Reference Worker",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/body-match.md",
                "section": None,
                "text": "Processes aurora events.",
                "search_text": (
                    "svc:a-body-match reference worker processes aurora events."
                ),
            },
            {
                "id": "svc:z-label-match",
                "chunk_id": "svc:z-label-match#body",
                "type": "service",
                "label": "Aurora Processing Service",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/label-match.md",
                "section": None,
                "text": "Processes events.",
                "search_text": (
                    "svc:z-label-match aurora processing service processes events."
                ),
            },
        ],
    }
    monkeypatch.setattr(rk, "_load_json", lambda _: index)
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))

    result = rk.mode_search(_search_args("aurora"))

    assert [item["id"] for item in result["results"]] == [
        "svc:z-label-match",
        "svc:a-body-match",
    ]
    assert result["results"][0]["score"] > result["results"][1]["score"]


def test_search_deduplicates_entities_before_applying_limit(monkeypatch) -> None:
    index = _index()
    settlement = index["chunks"][1]
    index["chunks"].extend(
        [
            {**settlement, "chunk_id": "svc:settlement#details"},
            {**settlement, "chunk_id": "svc:settlement#flow"},
        ]
    )
    monkeypatch.setattr(rk, "_load_json", lambda _: index)
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))
    args = _search_args("LIQUIDAÇÃO EXPRESSA")
    args.limit = 2

    result = rk.mode_search(args)

    assert [item["id"] for item in result["results"]] == [
        "svc:settlement",
        "svc:a-reference",
    ]
    assert result["results"][0]["chunk_id"] == "svc:settlement#body"


def test_flow_resolves_compound_alias_preserving_query_order(monkeypatch) -> None:
    index = _index()
    monkeypatch.setattr(
        rk,
        "_load_json",
        lambda path: index if path == rk.INDEX else [],
    )
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))
    args = argparse.Namespace(id="LIQUIDAÇÃO EXPRESSA", hops=0)

    result = rk.mode_flow(args)

    assert result["root"] == "svc:settlement"


def test_index_freshness_reports_mismatch(monkeypatch) -> None:
    monkeypatch.setattr(rk, "current_corpus_fingerprint", lambda: "sha256:new")

    fresh, reason = rk._index_freshness(
        {"schema_version": 2, "corpus_fingerprint": "sha256:old"}
    )

    assert fresh is False
    assert reason == "corpus fingerprint mismatch"


def test_index_freshness_reports_missing_fingerprint() -> None:
    fresh, reason = rk._index_freshness({"schema_version": 2})

    assert fresh is False
    assert reason == "missing corpus fingerprint"


def test_validate_index_schema_rejects_incompatible_version() -> None:
    with pytest.raises(ValueError, match="schema_version=2"):
        rk._validate_index_schema({"schema_version": 1})


def test_search_preserves_existing_fields_when_index_is_stale(monkeypatch) -> None:
    monkeypatch.setattr(rk, "_load_json", lambda _: _index())
    monkeypatch.setattr(
        rk,
        "_index_freshness",
        lambda _: (False, "corpus fingerprint mismatch"),
    )

    result = rk.mode_search(_search_args("liquidacao"))

    assert {"mode", "query", "count", "results"} <= result.keys()
    assert result["index_stale"] is True
    assert result["index_stale_reason"] == "corpus fingerprint mismatch"


def test_classify_service_edges_by_relation_semantics() -> None:
    root = "svc:worker"
    assert rk._classify_edge_for_root(
        {"from": root, "to": "topic:input", "type": "consumes"}, root
    ) == "upstream"
    assert rk._classify_edge_for_root(
        {"from": root, "to": "topic:output", "type": "publishes"}, root
    ) == "downstream"
    assert rk._classify_edge_for_root(
        {"from": root, "to": "db:main", "type": "uses"}, root
    ) == "runtime"
    assert rk._classify_edge_for_root(
        {"from": root, "to": "svc:legacy-hotel-search", "type": "contains"}, root
    ) == "runtime"
    assert rk._classify_edge_for_root(
        {
            "from": "svc:nginx-brands-proxy",
            "to": root,
            "type": "integrates_with",
        },
        root,
    ) == "upstream"


def test_classify_topic_edges_by_publisher_and_consumer() -> None:
    root = "topic:event"
    assert rk._classify_edge_for_root(
        {"from": "svc:producer", "to": root, "type": "publishes"}, root
    ) == "upstream"
    assert rk._classify_edge_for_root(
        {"from": "svc:consumer", "to": root, "type": "consumes"}, root
    ) == "downstream"


def test_ambiguous_relation_falls_back_to_references() -> None:
    assert rk._classify_edge_for_root(
        {"from": "analysis:a", "to": "svc:b", "type": "references"},
        "svc:b",
    ) == "references"


def test_flow_exposes_semantic_edge_groups(monkeypatch) -> None:
    index = {
        "schema_version": 2,
        "corpus_fingerprint": "sha256:test",
        "chunks": [
            {
                "id": "svc:worker",
                "chunk_id": "svc:worker#body",
                "type": "service",
                "label": "Worker",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/worker.md",
                "section": None,
                "text": "Worker service.",
            },
            {
                "id": "topic:input",
                "chunk_id": "topic:input#body",
                "type": "topic",
                "label": "Input",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/input.md",
                "section": None,
                "text": "Input topic.",
            },
            {
                "id": "topic:output",
                "chunk_id": "topic:output#body",
                "type": "topic",
                "label": "Output",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/output.md",
                "section": None,
                "text": "Output topic.",
            },
            {
                "id": "db:main",
                "chunk_id": "db:main#body",
                "type": "database",
                "label": "Main DB",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/db.md",
                "section": None,
                "text": "Database.",
            },
        ],
    }
    edges = [
        {"from": "svc:worker", "to": "topic:input", "type": "consumes"},
        {"from": "svc:worker", "to": "topic:output", "type": "publishes"},
        {"from": "svc:worker", "to": "db:main", "type": "uses"},
        {"from": "analysis:a", "to": "svc:worker", "type": "references"},
    ]
    monkeypatch.setattr(
        rk,
        "_load_json",
        lambda path: index if path == rk.INDEX else edges,
    )
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))
    args = argparse.Namespace(id="svc:worker", hops=1)

    result = rk.mode_flow(args)

    assert result["edges"]
    assert len(result["upstream"]) == 1
    assert result["upstream"][0]["type"] == "consumes"
    assert len(result["downstream"]) == 1
    assert result["downstream"][0]["type"] == "publishes"
    assert len(result["runtime"]) == 1
    assert result["runtime"][0]["type"] == "uses"
    assert len(result["references"]) == 1
    assert result["references"][0]["type"] == "references"


def test_flow_keeps_incoming_integrates_with_when_contains_fill_cap(
    monkeypatch,
) -> None:
    """Monorepo com 80+ contains não pode esconder o proxy de borda no upstream."""
    root = "svc:hub"
    child_ids = [f"svc:child-{index:03d}" for index in range(80)]
    proxy = "svc:nginx-brands-proxy"
    chunks = [
        {
            "id": nid,
            "chunk_id": f"{nid}#body",
            "type": "service",
            "label": nid,
            "aliases": [],
            "tags": [],
            "confidence": "validated",
            "status": "active",
            "stub": False,
            "path": f"docs/{nid}.md",
            "section": None,
            "text": "Service.",
        }
        for nid in [root, proxy, *child_ids]
    ]
    index = {
        "schema_version": 2,
        "corpus_fingerprint": "sha256:test",
        "chunks": chunks,
    }
    edges = [
        {"from": root, "to": child_id, "type": "contains"} for child_id in child_ids
    ] + [{"from": proxy, "to": root, "type": "integrates_with"}]
    monkeypatch.setattr(
        rk,
        "_load_json",
        lambda path: index if path == rk.INDEX else edges,
    )
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))
    args = argparse.Namespace(id=root, hops=1)

    result = rk.mode_flow(args)

    assert any(
        edge["from"] == proxy and edge["type"] == "integrates_with"
        for edge in result["upstream"]
    )
    assert any(
        edge["from"] == proxy and edge["to"] == root
        for edge in result["edges"]
    )


def test_flow_semantic_groups_only_expose_visible_edges(monkeypatch) -> None:
    root = "svc:hub"
    topic_ids = [f"topic:{index:03d}" for index in range(90)]
    index = {
        "schema_version": 2,
        "corpus_fingerprint": "sha256:test",
        "chunks": [
            {
                "id": root,
                "chunk_id": f"{root}#body",
                "type": "service",
                "label": "Hub",
                "aliases": [],
                "tags": [],
                "confidence": "validated",
                "status": "active",
                "stub": False,
                "path": "docs/hub.md",
                "section": None,
                "text": "Hub service.",
            },
            *[
                {
                    "id": topic_id,
                    "chunk_id": f"{topic_id}#body",
                    "type": "topic",
                    "label": topic_id,
                    "aliases": [],
                    "tags": [],
                    "confidence": "validated",
                    "status": "active",
                    "stub": False,
                    "path": f"docs/{topic_id}.md",
                    "section": None,
                    "text": "Topic.",
                }
                for topic_id in topic_ids
            ],
        ],
    }
    edges = [
        {"from": root, "to": topic_id, "type": "references"}
        for topic_id in topic_ids
    ]
    monkeypatch.setattr(
        rk,
        "_load_json",
        lambda path: index if path == rk.INDEX else edges,
    )
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))
    args = argparse.Namespace(id=root, hops=1)

    result = rk.mode_flow(args)

    assert result["edge_count"] == 90
    assert len(result["edges"]) == 80

    visible = {(edge["from"], edge["to"], edge["type"]) for edge in result["edges"]}
    grouped = [
        edge
        for name in ("upstream", "downstream", "runtime", "references")
        for edge in result[name]
    ]
    grouped_keys = {(edge["from"], edge["to"], edge["type"]) for edge in grouped}

    assert grouped_keys <= visible
    assert len(grouped) == len(result["edges"])
    assert grouped_keys == visible


def test_flow_preserves_existing_fields_when_index_is_stale(monkeypatch) -> None:
    monkeypatch.setattr(
        rk,
        "_load_json",
        lambda path: _index() if path == rk.INDEX else [],
    )
    monkeypatch.setattr(
        rk,
        "_index_freshness",
        lambda _: (False, "corpus fingerprint mismatch"),
    )
    args = argparse.Namespace(id="svc:settlement", hops=1)

    result = rk.mode_flow(args)

    assert {
        "mode",
        "root",
        "hops",
        "node_count",
        "edge_count",
        "edges",
        "upstream",
        "downstream",
        "runtime",
        "references",
        "nodes",
        "hint",
        "deploy",
    } <= result.keys()
    assert result["index_stale"] is True
    assert result["index_stale_reason"] == "corpus fingerprint mismatch"


def test_main_integrates_freshness_payload_and_stderr_warning(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    index_path = tmp_path / "search-index.json"
    index_path.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "corpus_fingerprint": "sha256:not-the-current-corpus",
                "chunks": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(rk, "INDEX", index_path)
    monkeypatch.setattr(
        sys,
        "argv",
        ["retrieve_knowledge.py", "--mode", "search", "--query", "liquidacao"],
    )

    assert rk.main() == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["index_stale"] is True
    assert payload["index_stale_reason"] == "corpus fingerprint mismatch"
    assert "WARN" not in captured.out
    assert captured.err == (
        "WARN search-index desatualizado: corpus fingerprint mismatch"
        " — execute: python3 skills/akp-knowledge/scripts/build_graph.py --context <context_root>\n"
    )


def test_index_graph_nodes_from_list() -> None:
    raw = [
        {"id": "svc:a", "attrs": {"deploy_namespace": "ns-a"}},
        {"id": "svc:b", "attrs": {}},
    ]
    mapped = rk.index_graph_nodes(raw)
    assert mapped["svc:a"]["attrs"]["deploy_namespace"] == "ns-a"
    assert "svc:b" in mapped


def test_deploy_view_extracts_k8s_fields() -> None:
    node = {
        "id": "svc:bff",
        "attrs": {
            "deploy_namespace": "corp-dig-booking",
            "deploy_env": "qa",
            "runtime": "k8s",
            "stub": True,
        },
    }
    view = rk.deploy_view(node)
    assert view == {
        "deploy_namespace": "corp-dig-booking",
        "deploy_env": "qa",
        "runtime": "k8s",
    }


def test_deploy_view_empty_when_no_deploy_attrs() -> None:
    assert rk.deploy_view({"id": "svc:x", "attrs": {"status": "active"}}) is None
    assert rk.deploy_view(None) is None


def test_flow_surfaces_root_deploy_from_nodes_json(monkeypatch) -> None:
    index = _index()
    nodes = [
        {
            "id": "svc:settlement",
            "attrs": {
                "deploy_namespace": "corp-dig-booking",
                "deploy_env": "qa",
                "runtime": "k8s",
            },
        }
    ]

    def _load(path):
        if path == rk.INDEX:
            return index
        if str(path).endswith("nodes.json"):
            return nodes
        return []

    monkeypatch.setattr(rk, "_load_json", _load)
    monkeypatch.setattr(rk, "_index_freshness", lambda _: (True, None))
    result = rk.mode_flow(argparse.Namespace(id="svc:settlement", hops=0))
    assert result["deploy"]["deploy_namespace"] == "corp-dig-booking"
    ego = next(n for n in result["nodes"] if n["id"] == "svc:settlement")
    assert ego["deploy"]["deploy_namespace"] == "corp-dig-booking"
