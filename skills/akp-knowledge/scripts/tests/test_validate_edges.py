from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from sdg_catalog import (  # noqa: E402
    collect_node_ids,
    collect_node_ids_with_errors,
    validate_catalog,
)

FIX = Path(__file__).parent / "fixtures" / "mini_docs"


def test_collect_node_ids_reads_frontmatter_and_domains():
    assert collect_node_ids(FIX / "architecture") == {
        "svc:alpha",
        "topic:orders.created",
        "domain:payments",
    }


def test_orphan_id_fails():
    edges = [
        {
            "from": "svc:alpha",
            "to": "topic:missing.topic",
            "rel": "publishes",
            "confidence": "validated",
            "evidence": ["x"],
        }
    ]
    errs = validate_catalog(
        edges, {"svc:alpha"}, forbid_frontmatter_related=False, md_paths=[]
    )
    assert any(
        "órfão" in e or "orphan" in e.lower() or "não existe" in e for e in errs
    )


def test_integrates_with_svc_svc_requires_evidence():
    nodes = {"svc:a", "svc:b"}
    edges = [
        {
            "from": "svc:a",
            "to": "svc:b",
            "rel": "integrates_with",
            "confidence": "validated",
            "evidence": [],
        }
    ]
    errs = validate_catalog(
        edges, nodes, forbid_frontmatter_related=False, md_paths=[]
    )
    assert any("evidence" in e.lower() or "evidência" in e.lower() for e in errs)


def test_integrates_with_when_message_path_exists_fails():
    nodes = {"svc:a", "svc:b", "topic:t1"}
    edges = [
        {
            "from": "svc:a",
            "to": "topic:t1",
            "rel": "publishes",
            "confidence": "validated",
            "evidence": ["c"],
        },
        {
            "from": "svc:b",
            "to": "topic:t1",
            "rel": "consumes",
            "confidence": "validated",
            "evidence": ["c"],
        },
        {
            "from": "svc:a",
            "to": "svc:b",
            "rel": "integrates_with",
            "confidence": "validated",
            "evidence": ["http"],
        },
    ]
    errs = validate_catalog(
        edges, nodes, forbid_frontmatter_related=False, md_paths=[]
    )
    assert any(
        "mensagem" in e.lower() or "message" in e.lower() or "dedup" in e.lower()
        for e in errs
    )


def test_publishes_must_touch_topic():
    nodes = {"svc:a", "svc:b"}
    edges = [
        {
            "from": "svc:a",
            "to": "svc:b",
            "rel": "publishes",
            "confidence": "validated",
            "evidence": ["x"],
        }
    ]
    errs = validate_catalog(
        edges, nodes, forbid_frontmatter_related=False, md_paths=[]
    )
    assert any(
        "publishes" in e
        and ("topic" in e or "matriz" in e.lower() or "tipo" in e.lower())
        for e in errs
    )


def test_malformed_message_edge_returns_error_instead_of_crashing():
    nodes = {"svc:a", "svc:b"}
    edges = [
        {"rel": "publishes", "confidence": "inferred"},
        {
            "from": "svc:a",
            "to": "svc:b",
            "rel": "integrates_with",
            "confidence": "validated",
            "evidence": ["http"],
        },
    ]
    errs = validate_catalog(
        edges, nodes, forbid_frontmatter_related=False, md_paths=[]
    )
    assert any("obrigatórios" in e for e in errs)


def test_non_dict_edge_returns_error_instead_of_crashing():
    errs = validate_catalog(
        ["invalid"],
        {"svc:a"},
        forbid_frontmatter_related=False,
        md_paths=[],
    )
    assert any("objeto" in e for e in errs)


def test_collect_node_ids_reports_duplicate_paths(tmp_path):
    arch = tmp_path / "architecture"
    services = arch / "services"
    topics = arch / "topics"
    services.mkdir(parents=True)
    topics.mkdir()
    (services / "alpha.md").write_text("---\nid: svc:duplicate\n---\n")
    (topics / "duplicate.md").write_text("---\nid: svc:duplicate\n---\n")

    ids, errs = collect_node_ids_with_errors(arch)

    assert ids == {"svc:duplicate"}
    assert len(errs) == 1
    assert "alpha.md" in errs[0]
    assert "duplicate.md" in errs[0]


def test_collect_node_ids_skips_hidden_and_system_domains(tmp_path):
    arch = tmp_path / "architecture"
    arch.mkdir()
    domains = tmp_path / "domains"
    (domains / "payments").mkdir(parents=True)
    (domains / ".cache").mkdir()
    (domains / "__pycache__").mkdir()

    assert collect_node_ids(arch) == {"domain:payments"}


def test_forbid_frontmatter_related_fails():
    path = FIX / "architecture" / "services" / "alpha.md"
    errs = validate_catalog(
        [],
        collect_node_ids(FIX / "architecture"),
        forbid_frontmatter_related=True,
        md_paths=[path],
    )
    assert any("related residual" in e for e in errs)


def test_forbid_frontmatter_related_allows_empty_and_rejects_non_empty(tmp_path):
    empty = tmp_path / "empty.md"
    populated = tmp_path / "populated.md"
    empty.write_text("---\nid: svc:empty\nrelated: []\n---\n")
    populated.write_text(
        "---\nid: svc:populated\nrelated: [{type: svc, id: svc:other}]\n---\n"
    )

    errs = validate_catalog(
        [],
        {"svc:empty", "svc:populated"},
        forbid_frontmatter_related=True,
        md_paths=[empty, populated],
    )

    assert not any(str(empty) in e for e in errs)
    assert any(str(populated) in e for e in errs)
