#!/usr/bin/env python3
"""
Gera graph/ a partir de docs/ (SSOT). NÃO editar nodes/edges à mão — só regenerar.

Fontes:
  - docs/architecture/graph/edges.yaml
  - docs/architecture/glossary/**/*.md
  - docs/domains/**/concepts/**/*.md
  - docs/architecture/services/*.md
  - docs/architecture/databases/*.md
  - docs/architecture/libs/*.md
  - docs/architecture/topics/*.md
  - docs/architecture/apis/*.md
  - docs/architecture/*.md (ex. capability-map)
  - docs/architecture/decisions/ADR-*.md
  - docs/architecture/security/*.md (um documento por CWE)
  - docs/domains/*/
  - docs/architecture/queues.md

Uso:
  python3 build_graph.py
  python3 build_graph.py --allow-md-related  # fallback emergencial legado

Visualização: `viewer/` (`npm run sync-graph`) — não gera Mermaid em docs/.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from context_root import (
    ContextRootError,
    architecture_dir,
    bind_context_root,
    graph_dir,
    load_profile,
)
from build_view import annotate_nodes, build_view, produto_entries, sem_backend_motivo
from sdg_catalog import EDGE_ID, load_edges_yaml

ROOT = DOCS = ARCH = GLOSSARY = DOMAINS = QUEUES = GRAPH = LAYOUTS = None


def _bind_paths(context: str | None = None) -> Path:
    global ROOT, DOCS, ARCH, GLOSSARY, DOMAINS, QUEUES, GRAPH, LAYOUTS
    ROOT = bind_context_root(context)
    DOCS = ROOT / "docs"
    ARCH = architecture_dir(ROOT)
    GLOSSARY = ARCH / "glossary"
    DOMAINS = DOCS / "domains"
    QUEUES = ARCH / "queues.md"
    GRAPH = graph_dir(ROOT)
    LAYOUTS = GRAPH / "layouts"
    return ROOT


try:
    _bind_paths()
except ContextRootError:
    pass

KNOWN_EDGE_TYPES = {
    "publishes",
    "consumes",
    "depends_on",
    "belongs_to",
    "integrates_with",
    "uses",
    "references",
    "updates",
    "reads",
    "produces",
    "processes",
    "owns",
    "supersedes",
    "contains",
}

# Tópico namespaced: `org.rest.topic` (pelo menos dois pontos). Evita slug solto
# tipo `update-unit-price.topic` em prosa.
TOPIC_HINT = re.compile(
    r"`([a-zA-Z0-9][a-zA-Z0-9._-]*\.[a-zA-Z0-9][a-zA-Z0-9._-]*\.topic)`"
)
LAYOUT_ROW = re.compile(
    r"\|\s*`?([A-Z][A-Z0-9][A-Z0-9._-]*)`?\s*\|\s*`([^`]+)`\s*\|\s*`"
    r"([a-zA-Z0-9][a-zA-Z0-9._-]*\.[a-zA-Z0-9][a-zA-Z0-9._-]*\.topic)`",
)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    raw = text[3:end].strip()
    body = text[end + 4 :].lstrip("\n")
    data: dict = {}
    related: list[dict] = []
    in_related = False
    list_key: str | None = None
    list_acc: list[str] = []

    def flush_list() -> None:
        nonlocal list_key, list_acc
        if list_key is not None:
            data[list_key] = list_acc
            list_key = None
            list_acc = []

    for line in raw.splitlines():
        if line.strip().startswith("related:"):
            flush_list()
            in_related = True
            continue
        if in_related:
            if re.match(r"^\s*-\s*\{", line):
                m = re.search(r"id:\s*([^,}]+).*rel:\s*([^,}]+)", line)
                if m:
                    related.append(
                        {"id": m.group(1).strip(), "rel": m.group(2).strip()}
                    )
                continue
            if line.startswith(" ") or line.startswith("\t") or not line.strip():
                continue
            in_related = False

        m_list_item = re.match(r"^\s*-\s+(.+)$", line)
        if list_key and m_list_item:
            list_acc.append(m_list_item.group(1).strip())
            continue

        if ":" not in line or line.strip().startswith("#"):
            continue

        flush_list()
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val == "":
            list_key = key
            list_acc = []
            continue
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [x.strip() for x in inner.split(",") if x.strip()] if inner else []
        elif val in ("true", "false"):
            data[key] = val == "true"
        else:
            data[key] = val

    flush_list()
    if related:
        data["related"] = related
    return data, body


def ensure_node(
    nodes: dict[str, dict],
    nid: str,
    *,
    ntype: str,
    label: str,
    domain: str | None,
    source: str,
    tags: list[str] | None = None,
    attrs: dict | None = None,
    stub: bool = False,
) -> None:
    incoming = dict(attrs or {})
    if stub:
        incoming["stub"] = True
    if nid not in nodes:
        nodes[nid] = {
            "id": nid,
            "type": ntype,
            "label": label,
            "domain": domain,
            "source": source,
            "tags": tags or [],
            "attrs": incoming,
        }
        return
    cur = nodes[nid]
    # upgrade stub → real
    if cur.get("attrs", {}).get("stub") and not stub:
        cur["type"] = ntype
        cur["label"] = label
        cur["domain"] = domain or cur.get("domain")
        cur["source"] = source
        cur["tags"] = list({*(cur.get("tags") or []), *(tags or [])})
        merged = {**cur.get("attrs", {}), **incoming}
        merged.pop("stub", None)
        cur["attrs"] = merged
        return
    if not stub:
        cur["tags"] = list({*(cur.get("tags") or []), *(tags or [])})
        cur["attrs"] = {**cur.get("attrs", {}), **incoming}
        if domain and not cur.get("domain"):
            cur["domain"] = domain


def add_edge(
    edges: dict[str, dict],
    frm: str,
    to: str,
    etype: str,
    source: str,
    confidence: str,
    *,
    remap_unknown: bool = True,
) -> None:
    if remap_unknown and etype not in KNOWN_EDGE_TYPES:
        etype = "references"
    eid = f"e:{frm}->{to}:{etype}"
    if eid in edges:
        # prefer validated
        if confidence == "validated":
            edges[eid]["confidence"] = "validated"
        return
    edges[eid] = {
        "id": eid,
        "from": frm,
        "to": to,
        "type": etype,
        "source": source,
        "confidence": confidence,
    }


def apply_catalog_edges(
    nodes: dict[str, dict],
    edges: dict[str, dict],
    catalog: list[dict],
    source_label: str,
) -> None:
    """Aplica o catálogo por último para ele vencer arestas equivalentes do MD."""
    for edge in catalog:
        rel = edge["rel"]
        for nid in (edge["from"], edge["to"]):
            ensure_node(
                nodes,
                nid,
                ntype=type_from_id(nid),
                label=nid.split(":", 1)[-1],
                domain=None,
                source=source_label,
                stub=True,
            )
        add_edge(
            edges,
            edge["from"],
            edge["to"],
            rel,
            source_label,
            edge.get("confidence", "validated"),
            remap_unknown=False,
        )
        catalog_edge = edges[EDGE_ID(edge["from"], edge["to"], rel)]
        catalog_edge["source"] = source_label
        catalog_edge["confidence"] = edge.get("confidence", "validated")


FACADE_LIFT_TO_PREFIXES = ("svc:", "api:", "external_system:")


def lift_facade_http_edges(edges: dict[str, dict]) -> None:
    """Viewer/facade: HTTP outbound do processo sai do `api:` que o svc owns.

    Sem isso, `svc → svc` fica no catálogo e o canvas isola o front (só `owns`).
    """
    owned_apis: dict[str, list[str]] = defaultdict(list)
    for edge in edges.values():
        if edge.get("type") != "owns":
            continue
        frm = str(edge.get("from") or "")
        to = str(edge.get("to") or "")
        if frm.startswith("svc:") and to.startswith("api:"):
            owned_apis[frm].append(to)
    if not owned_apis:
        return
    for edge in list(edges.values()):
        if edge.get("type") != "integrates_with":
            continue
        frm = str(edge.get("from") or "")
        to = str(edge.get("to") or "")
        if frm not in owned_apis:
            continue
        if not to.startswith(FACADE_LIFT_TO_PREFIXES):
            continue
        for api_id in owned_apis[frm]:
            add_edge(
                edges,
                api_id,
                to,
                "integrates_with",
                "derived:facade",
                edge.get("confidence") or "inferred",
            )


def _queue_settings() -> dict:
    raw = (load_profile().get("graph") or {}).get("queues") or {}
    attrs = dict(raw.get("attrs") or {})
    return {
        "domain": raw.get("domain"),
        "topic_tags": list(raw.get("topic_tags") or ["pubsub"]),
        "layout_tags": list(raw.get("layout_tags") or ["layout"]),
        "attrs": attrs,
    }


def apply_concept_topic_aliases(nodes: dict, edges: dict) -> None:
    """concept:<namespaced>.topic → topic:<mesmo nome> + aresta references."""
    settings = _queue_settings()
    for nid, node in list(nodes.items()):
        if not nid.startswith("concept:") or not nid.endswith(".topic"):
            continue
        topic_name = nid[len("concept:") :]
        if TOPIC_HINT.fullmatch(f"`{topic_name}`") is None:
            continue
        topic_id = f"topic:{topic_name}"
        src = node.get("source") or "docs"
        domain = node.get("domain") or settings["domain"]
        ensure_node(
            nodes,
            topic_id,
            ntype="topic",
            label=topic_name,
            domain=domain,
            source=src,
            tags=list(settings["topic_tags"]),
            attrs=dict(settings["attrs"]),
        )
        add_edge(edges, nid, topic_id, "references", src, "validated")


def load_queues(nodes: dict, edges: dict) -> None:
    if not QUEUES.is_file():
        return
    text = QUEUES.read_text(encoding="utf-8")
    src = "docs/architecture/queues.md"
    settings = _queue_settings()
    queue_attrs = dict(settings["attrs"])
    for m in TOPIC_HINT.finditer(text):
        topic = m.group(1)
        ensure_node(
            nodes,
            f"topic:{topic}",
            ntype="topic",
            label=topic,
            domain=settings["domain"],
            source=src,
            tags=list(settings["topic_tags"]),
            attrs=dict(queue_attrs),
        )
    # layout ↔ topic (topic references layout; nunca layout publishes)
    for m in LAYOUT_ROW.finditer(text):
        layout_code, layout_id, topic = m.group(1), m.group(2), m.group(3)
        lid = f"layout:{layout_code}"
        layout_attrs = {"layoutId": layout_id, **queue_attrs}
        ensure_node(
            nodes,
            lid,
            ntype="layout",
            label=layout_code,
            domain=settings["domain"],
            source=src,
            tags=list(settings["layout_tags"]),
            attrs=layout_attrs,
        )
        tid = f"topic:{topic}"
        ensure_node(
            nodes,
            tid,
            ntype="topic",
            label=topic,
            domain=settings["domain"],
            source=src,
            tags=list(settings["topic_tags"]),
            attrs=dict(queue_attrs),
        )
        # Layout é spec do documento — não publica Pub/Sub. O tópico carrega/referencia o layout.
        add_edge(edges, tid, lid, "references", src, "validated")
        # link concept if exists
        cid = f"concept:{layout_code}"
        if cid in nodes or (GLOSSARY / f"{layout_code}.md").is_file():
            add_edge(edges, cid, lid, "references", src, "validated")
            add_edge(edges, cid, tid, "processes", src, "validated")


def guess_svc_domain(name: str) -> str | None:
    """Stubs do not infer domain from the slug. Frontmatter wins after ingest."""
    return None


TYPE_PREFIX = {
    "svc": "service",
    "lib": "library",
    "concept": "concept",
    "topic": "topic",
    "event": "event",
    "domain": "domain",
    "layout": "layout",
    "api": "api",
    "sub": "subscription",
    "db": "database",
    "adr": "adr",
}

ATTR_PROMOTE = {
    "repo",
    "repo_url",
    "runtime",
    "infra_repo",
    "infra_path",
    "infra_git",
    "gcp_project_pattern",
    "publishers",
    "subscriptions",
    "status",
    "confidence",
    "aliases",
    "sources",
    "stack",
    "stack_language",
    "stack_runtime",
    "stack_runtime_version",
    "deploy_platform",
    "deploy_product",
    "deploy_project",
    "deploy_namespace",
    "deploy_env",
    "charts_path",
    "family",
    "deploy_variant",
    "repo_module",
    "sdg_include",
    "hub",
    "role",
    "engine",
    "db_instance",
    "db_name",
    # grafo por camadas (view.json): explícitos na ficha; derivados por build_view.annotate_nodes
    "kind",
    "camada",
    "camada_fonte",
    "classe",
    "classe_fonte",
    "dono",
    "deploy_repo",
    "sem_backend",
}


def should_include_in_sdg(fm: dict) -> bool:
    """ADR-003: variantes de deploy ficam no knowledge mas fora do grafo default."""
    if fm.get("type") == "product":
        return False  # arquivo de produto nunca vira nó, nem com sdg_include: true
    if fm.get("sdg_include") is False:
        return False
    if fm.get("sdg_include") is True:
        return True
    # deploy_variant sem override → omitir
    if fm.get("deploy_variant") not in (None, "", []):
        return False
    return True


def type_from_id(nid: str) -> str:
    if ":" in nid:
        prefix = nid.split(":", 1)[0]
        return TYPE_PREFIX.get(prefix, prefix)
    return "document"


_SEM_BACKEND_RAIZ = re.compile(r"^sem_backend[ \t]*:[ \t]*true[ \t]*\r?$", re.MULTILINE)
_SEM_BACKEND_CHAVE = re.compile(r"^[ \t]*sem_backend[ \t]*:", re.MULTILINE)


def sem_backend_na_raiz(text: str) -> bool:
    """`sem_backend: true` na coluna 0 do frontmatter, uma linha só, nenhuma com recuo.

    O `parse_frontmatter` tira o recuo das chaves, então `meta:\\n  sem_backend: true`
    viraria chave raiz; o validate recusa o recuo e aqui ele não conta (D3.9)."""
    if not text.startswith("---"):
        return False
    end = text.find("\n---", 3)
    if end == -1:
        return False
    raw = text[3:end]  # mesmo corte do parse_frontmatter, sem o strip (preserva o recuo)
    # o validate recusa recuo e repetição; aqui nenhum dos dois conta (D3.9)
    return bool(_SEM_BACKEND_RAIZ.search(raw)) and len(_SEM_BACKEND_CHAVE.findall(raw)) == 1


def promote_attrs(fm: dict) -> dict:
    out: dict = {}
    for k in ATTR_PROMOTE:
        if k in fm and fm[k] not in (None, "", []):
            out[k] = fm[k]
    return out


def ingest_entity_file(
    path: Path,
    nodes: dict[str, dict],
    edges: dict[str, dict],
    *,
    include_md_related: bool = False,
) -> None:
    text = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    if "id" not in fm:
        return
    if not should_include_in_sdg(fm):
        return
    cid = fm["id"]
    attrs = promote_attrs(fm)
    if "sem_backend" in attrs and not sem_backend_na_raiz(text):
        del attrs["sem_backend"]  # D3.9: chave com recuo (mapa ou bloco `|`) não conta
    if attrs.get("sem_backend") is True:  # contrato etapa 3 §3: motivo vem do corpo
        motivo = sem_backend_motivo(body)
        if motivo:
            attrs["sem_backend_motivo"] = motivo
    domain = fm.get("domain", "platform")
    rel_src = str(path.relative_to(DOCS.parent)).replace("\\", "/")
    # prefer docs/-relative path
    if rel_src.startswith("docs/"):
        pass
    else:
        try:
            rel_src = f"docs/{path.relative_to(DOCS).as_posix()}"
        except ValueError:
            rel_src = path.as_posix()

    ensure_node(
        nodes,
        cid,
        ntype=fm.get("type") or type_from_id(cid),
        label=fm.get("label", path.stem),
        domain=domain,
        source=rel_src,
        tags=list(fm.get("tags") or []) + ([domain] if domain else []),
        attrs=attrs,
        stub=False,
    )

    if domain and domain != "platform":
        did = f"domain:{domain}"
        ensure_node(
            nodes,
            did,
            ntype="domain",
            label=domain,
            domain=domain,
            source=rel_src,
            stub=did not in nodes,
        )
        add_edge(
            edges,
            cid,
            did,
            "belongs_to",
            rel_src,
            fm.get("confidence", "validated"),
        )

    if include_md_related:
        for rel in fm.get("related") or []:
            tid = rel["id"]
            et = rel.get("rel", "references")
            ensure_node(
                nodes,
                tid,
                ntype=type_from_id(tid),
                label=tid.split(":", 1)[-1],
                domain=domain if not tid.startswith("topic:") else None,
                source=rel_src,
                stub=True,
            )
            add_edge(edges, cid, tid, et, rel_src, fm.get("confidence", "validated"))

def build(*, include_md_related: bool = False) -> tuple[dict, dict, dict]:
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}

    # domains
    if DOMAINS.is_dir():
        for d in sorted(DOMAINS.iterdir()):
            if not d.is_dir():
                continue
            readme = d / "README.md"
            src = f"docs/domains/{d.name}/README.md" if readme.is_file() else f"docs/domains/{d.name}/"
            ensure_node(
                nodes,
                f"domain:{d.name}",
                ntype="domain",
                label=d.name,
                domain=d.name,
                source=src,
                tags=[d.name],
            )

    # entidades documentadas (ordem: glossário → concepts de domínio → DBs → …)
    for folder, recursive in (
        (GLOSSARY, True),
        (ARCH / "databases", False),
        (ARCH / "services", False),
        (ARCH / "libs", False),
        (ARCH / "topics", False),
        (ARCH / "apis", False),
        (ARCH / "layouts", False),
        (ARCH / "decisions", False),
        (ARCH / "security", False),
    ):
        if not folder.is_dir():
            continue
        pattern = "**/*.md" if recursive else "*.md"
        for path in sorted(folder.glob(pattern)):
            if path.name.startswith("_"):
                continue
            ingest_entity_file(
                path,
                nodes,
                edges,
                include_md_related=include_md_related,
            )

    # ADR-005: domains/<slug>/concepts/*.md + how-to operacionais
    if DOMAINS.is_dir():
        for path in sorted(
            set(DOMAINS.glob("**/concepts/**/*.md"))
            | set(DOMAINS.glob("**/how-to-*.md"))
        ):
            if path.name.startswith("_"):
                continue
            ingest_entity_file(
                path,
                nodes,
                edges,
                include_md_related=include_md_related,
            )

    for path in sorted(ARCH.glob("*.md")):
        if path.name.startswith("_"):
            continue
        ingest_entity_file(
            path,
            nodes,
            edges,
            include_md_related=include_md_related,
        )

    load_queues(nodes, edges)

    # re-ingest entities depois das filas para attrs/edges vencerem stubs
    for folder in (
        ARCH / "databases",
        ARCH / "services",
        ARCH / "libs",
        ARCH / "topics",
        ARCH / "apis",
        ARCH / "layouts",
    ):
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.md")):
            if path.name.startswith("_"):
                continue
            ingest_entity_file(
                path,
                nodes,
                edges,
                include_md_related=include_md_related,
            )

    apply_catalog_edges(
        nodes,
        edges,
        load_edges_yaml(),
        source_label="docs/architecture/graph/edges.yaml",
    )
    lift_facade_http_edges(edges)
    apply_concept_topic_aliases(nodes, edges)
    annotate_nodes(nodes, edges, load_profile())

    meta = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "generator": "akp-knowledge/build_graph.py",
        "sources": [
            "docs/architecture/graph/edges.yaml",
            "docs/architecture/glossary/",
            "docs/architecture/databases/",
            "docs/architecture/services/",
            "docs/architecture/libs/",
            "docs/architecture/topics/",
            "docs/architecture/apis/",
            "docs/architecture/security/",
            "docs/domains/",
            "docs/architecture/queues.md",
        ],
        "counts": {
            "nodes": len(nodes),
            "edges": len(edges),
            "by_type": {},
        },
        "note": "DERIVED — do not edit by hand; regenerate from docs/",
    }
    by_type: dict[str, int] = defaultdict(int)
    for n in nodes.values():
        by_type[n["type"]] += 1
    meta["counts"]["by_type"] = dict(sorted(by_type.items()))
    return nodes, edges, meta


def layout_positions(nodes: dict[str, dict]) -> dict:
    """Layout simples: um cluster por domínio (espiral)."""
    by_dom: dict[str, list[str]] = defaultdict(list)
    for nid, n in nodes.items():
        dom = n.get("domain") or "platform"
        by_dom[dom].append(nid)

    domains = sorted(by_dom.keys())
    cols = max(1, math.ceil(math.sqrt(len(domains))))
    domain_layout = {"domains": [], "positions": {}}
    node_positions: dict[str, dict] = {}

    for i, dom in enumerate(domains):
        gx = (i % cols) * 900
        gy = (i // cols) * 700
        domain_layout["domains"].append({"id": f"domain:{dom}", "x": gx, "y": gy})
        ids = by_dom[dom]
        # domínio no centro
        for j, nid in enumerate(ids):
            angle = (2 * math.pi * j) / max(len(ids), 1)
            radius = 80 + 40 * (j // 8)
            x = gx + 400 + radius * math.cos(angle)
            y = gy + 300 + radius * math.sin(angle)
            if nid.startswith("domain:"):
                x, y = gx + 400, gy + 300
            node_positions[nid] = {"x": round(x, 1), "y": round(y, 1)}

    by_domain_files = {}
    for dom, ids in by_dom.items():
        by_domain_files[dom] = {
            "domain": dom,
            "nodes": {nid: node_positions[nid] for nid in ids if nid in node_positions},
        }

    return {
        "domains": domain_layout,
        "all": {"positions": node_positions},
        "by_domain": by_domain_files,
    }


def write_edges_csv(edges: dict[str, dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["id", "from", "to", "type", "confidence", "source"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        for edge in sorted(edges.values(), key=lambda item: item["id"]):
            writer.writerow({key: edge.get(key, "") for key in fieldnames})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow-md-related",
        action="store_true",
        help="Fallback emergencial: inclui related dos frontmatters Markdown",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Root do corpus (default: AKP_CONTEXT / registry)",
    )
    args = parser.parse_args()
    try:
        _bind_paths(args.context)
        import build_search_index as bsi

        bsi._bind_paths(args.context)
    except ContextRootError as exc:
        print(exc, file=sys.stderr)
        return 2

    nodes, edges, meta = build(include_md_related=args.allow_md_related)
    layouts = layout_positions(nodes)

    GRAPH.mkdir(parents=True, exist_ok=True)
    LAYOUTS.mkdir(parents=True, exist_ok=True)
    (LAYOUTS / "by-domain").mkdir(parents=True, exist_ok=True)

    nodes_list = sorted(nodes.values(), key=lambda n: n["id"])
    edges_list = sorted(edges.values(), key=lambda e: e["id"])

    (GRAPH / "nodes.json").write_text(
        json.dumps(nodes_list, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (GRAPH / "edges.json").write_text(
        json.dumps(edges_list, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_edges_csv(edges, GRAPH / "edges.csv")
    view = build_view(
        nodes_list, edges_list, load_profile(), generated_at=meta["generated_at"],
        produtos=produto_entries(ARCH, ROOT),
    )
    (GRAPH / "view.json").write_text(
        json.dumps(view, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (GRAPH / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (LAYOUTS / "domains.json").write_text(
        json.dumps(layouts["domains"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (LAYOUTS / "all.json").write_text(
        json.dumps(layouts["all"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for dom, payload in layouts["by_domain"].items():
        (LAYOUTS / "by-domain" / f"{dom}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    # Search index (ADR-004 retrieval)
    try:
        from build_search_index import write_index

        idx_path = write_index()
        idx_meta = json.loads(idx_path.read_text(encoding="utf-8"))
        print(f"search-index → {idx_path} chunks={idx_meta['counts']['chunks']}")
    except Exception as exc:  # noqa: BLE001 — não falhar o grafo se índice quebrar
        print(f"WARN search-index: {exc}")

    readme = GRAPH / "README.md"
    readme.write_text(
        "# Graph (derivado)\n\n"
        "> **Não editar** `nodes.json` / `edges.json` / `view.json` / `search-index.json` à mão.\n\n"
        "Regenerar + viewer:\n\n"
        "```bash\n"
        "python3 skills/akp-knowledge/scripts/build_graph.py --context <context_root>\n"
        "```\n\n"
        "Retrieval (fluxos / busca):\n\n"
        "```bash\n"
        "python3 skills/akp-knowledge/scripts/retrieve_knowledge.py --context <context_root> --mode flow --id svc:<app>\n"
        "python3 skills/akp-knowledge/scripts/retrieve_knowledge.py --context <context_root> --mode search --query \"…\"\n"
        "```\n\n"
        f"Última geração: `{meta['generated_at']}`  \n"
        f"Nós: **{meta['counts']['nodes']}** · Edges: **{meta['counts']['edges']}**  \n"
        f"Por tipo: `{meta['counts']['by_type']}`\n",
        encoding="utf-8",
    )

    print(f"graph → {GRAPH}")
    print(f"nodes={meta['counts']['nodes']} edges={meta['counts']['edges']}")
    print(f"by_type={meta['counts']['by_type']}")
    vstats = view["stats"]
    print(
        f"view → {GRAPH / 'view.json'} depois={vstats['depois']} "
        f"visiveis={vstats['visiveis_padrao']} avisos={len(view['avisos'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
