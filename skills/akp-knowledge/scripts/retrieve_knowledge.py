#!/usr/bin/env python3
"""Retrieval estruturado sobre graph/search-index.json + edges.

Uso:
  retrieve_knowledge.py --mode flow --id svc:<app>
  retrieve_knowledge.py --mode search --query "..." --type topic
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from build_search_index import current_corpus_fingerprint
from context_root import ContextRootError, bind_context_root, graph_dir
from retrieval_common import normalize_search_text


INDEX = None
EDGES = None


def _paths(context: str | None = None):
    root = bind_context_root(context)
    g = graph_dir(root)
    return root, g / "search-index.json", g / "edges.json"


try:
    _, INDEX, EDGES = _paths()
except ContextRootError:
    pass

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9._:-]{1,}", re.I)
SUPPORTED_SCHEMA_VERSION = 2
EXACT_LABEL_BOOST = 1.0
CONTAINED_LABEL_BOOST = 0.6

RUNTIME_RELATIONS = {
    "uses",
    "depends_on",
    "integrates_with",
    "reads",
    "updates",
    "contains",
}

DEPLOY_ATTR_KEYS = (
    "deploy_namespace",
    "deploy_env",
    "deploy_platform",
    "deploy_product",
    "deploy_project",
    "runtime",
    "charts_path",
)


def index_graph_nodes(raw) -> dict[str, dict]:
    """Indexa `graph/nodes.json` (lista ou mapa) por id."""
    if isinstance(raw, list):
        return {
            str(node["id"]): node
            for node in raw
            if isinstance(node, dict) and node.get("id")
        }
    if isinstance(raw, dict):
        inner = raw.get("nodes")
        if isinstance(inner, list):
            return index_graph_nodes(inner)
        return {
            str(key): value
            for key, value in raw.items()
            if isinstance(value, dict)
        }
    return {}


def deploy_view(node: dict | None) -> dict | None:
    """Subset operacional para Datadog/kubectl. None se o nó não tiver deploy."""
    if not node:
        return None
    attrs = node.get("attrs") if isinstance(node.get("attrs"), dict) else {}
    out = {
        key: attrs[key]
        for key in DEPLOY_ATTR_KEYS
        if attrs.get(key) not in (None, "", [])
    }
    return out or None


def _load_graph_nodes_raw():
    if EDGES is None:
        return []
    path = Path(EDGES).parent / "nodes.json"
    try:
        return _load_json(path)
    except SystemExit:
        return []


def _owned_apis(edges: list, root: str) -> set[str]:
    return {
        str(e.get("to"))
        for e in edges
        if e.get("from") == root
        and (e.get("type") or e.get("rel")) == "owns"
        and str(e.get("to") or "").startswith("api:")
    }


def _classify_edge_for_root(
    edge: dict, root: str, owned_apis: set[str] | None = None
) -> str:
    relation = str(edge.get("type") or "")
    source = str(edge.get("from") or "")
    target = str(edge.get("to") or "")
    owned = owned_apis or set()

    if root.startswith("svc:"):
        if source == root and relation == "consumes":
            return "upstream"
        if target == root and relation == "integrates_with":
            return "upstream"
        if source == root and relation == "owns" and target.startswith("api:"):
            return "runtime"
        if source == root and relation in {"publishes", "produces"}:
            return "downstream"
        if source in owned and relation in {"publishes", "produces"}:
            return "downstream"
        if source == root and relation in RUNTIME_RELATIONS:
            return "runtime"
        if source in owned and relation in RUNTIME_RELATIONS:
            return "runtime"
    if root.startswith("topic:") and target == root:
        if relation in {"publishes", "produces"}:
            return "upstream"
        if relation == "consumes":
            return "downstream"
    return "references"


def _load_json(path: Path):
    if not path.is_file():
        print(
            f"missing {path} — run: python3 skills/akp-knowledge/scripts/build_graph.py --context <context_root>",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return json.loads(path.read_text(encoding="utf-8"))


def _tokens(query: str) -> set[str]:
    return {token for token in TOKEN_RE.findall(normalize_search_text(query))}


def _validate_index_schema(index: dict) -> None:
    if index.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
        raise ValueError(
            "search-index incompatível: esperado "
            f"schema_version={SUPPORTED_SCHEMA_VERSION}; "
            "regenere com build_graph.py"
        )


def _index_freshness(index: dict) -> tuple[bool, str | None]:
    _validate_index_schema(index)
    expected = index.get("corpus_fingerprint")
    if not expected:
        return False, "missing corpus fingerprint"
    if current_corpus_fingerprint() != expected:
        return False, "corpus fingerprint mismatch"
    return True, None


def _score_chunk(
    chunk: dict,
    qtokens: set[str],
    normalized_query: str,
    *,
    prefer_validated: bool,
) -> float:
    if not qtokens:
        return 0.0
    blob = chunk.get("search_text") or normalize_search_text(
        " ".join(
            [
                str(chunk.get("id") or ""),
                str(chunk.get("label") or ""),
                " ".join(chunk.get("aliases") or []),
                str(chunk.get("section") or ""),
                " ".join(chunk.get("tags") or []),
                str(chunk.get("text") or "")[:2000],
            ]
        )
    )
    hits = sum(1 for t in qtokens if t in blob)
    if hits == 0:
        return 0.0
    score = hits / len(qtokens)
    # Exact id / label boost
    cid = normalize_search_text(chunk.get("id"))
    if any(t == cid or t in cid for t in qtokens):
        score += 1.5
    aliases = {
        normalize_search_text(alias) for alias in chunk.get("aliases") or []
    }
    normalized_label = normalize_search_text(chunk.get("label"))
    if normalized_query == normalized_label:
        score += EXACT_LABEL_BOOST
    elif normalized_query in normalized_label:
        score += CONTAINED_LABEL_BOOST
    if normalized_query in aliases:
        score += 1.0
    if chunk.get("section") and re.search(
        r"mapa|fluxo|flow|pubsub|entrada", str(chunk["section"]), re.I
    ):
        score += 0.35
    conf = chunk.get("confidence") or "inferred"
    status = chunk.get("status") or "active"
    if prefer_validated:
        if conf == "validated":
            score += 0.4
        elif conf == "inferred":
            score -= 0.15
        if status == "draft":
            score -= 0.5
        if chunk.get("stub"):
            score -= 0.8
        if status == "deprecated":
            score -= 1.0
    return score


def _filter_chunk(
    chunk: dict,
    *,
    types: set[str] | None,
    domain: str | None,
    include_inferred: bool,
    include_stubs: bool,
) -> bool:
    if types:
        ctype = str(chunk.get("type") or "")
        cid = str(chunk.get("id") or "")
        ok_type = ctype in types or any(cid.startswith(f"{t}:") for t in types)
        if not ok_type:
            return False
    if domain and chunk.get("domain") != domain:
        return False
    if not include_stubs and chunk.get("stub"):
        return False
    if not include_inferred and chunk.get("status") == "deprecated":
        return False
    return True


def mode_search(args: argparse.Namespace) -> dict:
    index = _load_json(INDEX)
    _validate_index_schema(index)
    index_fresh, stale_reason = _index_freshness(index)
    normalized_query = normalize_search_text(args.query).strip()
    qtokens = _tokens(normalized_query)
    types = set(args.type.split(",")) if args.type else None
    hits = []
    for chunk in index.get("chunks", []):
        if not _filter_chunk(
            chunk,
            types=types,
            domain=args.domain,
            include_inferred=args.include_inferred,
            include_stubs=args.include_stubs,
        ):
            continue
        # Default: skip hard stubs unless searching explicitly
        if chunk.get("stub") and not args.include_stubs:
            continue
        if chunk.get("status") == "deprecated" and not args.include_inferred:
            continue
        sc = _score_chunk(
            chunk,
            qtokens,
            normalized_query,
            prefer_validated=not args.include_inferred,
        )
        if sc <= 0:
            continue
        hits.append((sc, chunk))
    hits.sort(key=lambda x: (-x[0], x[1].get("id") or ""))
    unique_hits = []
    seen_ids = set()
    for hit in hits:
        chunk_id = hit[1].get("id")
        if chunk_id in seen_ids:
            continue
        seen_ids.add(chunk_id)
        unique_hits.append(hit)
    results = []
    for sc, ch in unique_hits[: args.limit]:
        results.append(
            {
                "score": round(sc, 3),
                "id": ch.get("id"),
                "chunk_id": ch.get("chunk_id"),
                "type": ch.get("type"),
                "domain": ch.get("domain"),
                "label": ch.get("label"),
                "confidence": ch.get("confidence"),
                "status": ch.get("status"),
                "section": ch.get("section"),
                "path": ch.get("path"),
                "excerpt": (ch.get("text") or "")[:500],
            }
        )
    return {
        "mode": "search",
        "query": args.query,
        "count": len(results),
        "results": results,
        "index_stale": not index_fresh,
        "index_stale_reason": stale_reason,
    }


def _neighbor_ids(edges: list[dict], root: str, hops: int) -> set[str]:
    adj: dict[str, set[str]] = defaultdict(set)
    for e in edges:
        a, b = e.get("from"), e.get("to")
        if not a or not b:
            continue
        # Prefer flow-ish rels but keep all for neighborhood
        adj[a].add(b)
        adj[b].add(a)
    seen = {root}
    frontier = {root}
    for _ in range(max(hops, 0)):
        nxt: set[str] = set()
        for n in frontier:
            nxt |= adj.get(n, set())
        nxt -= seen
        seen |= nxt
        frontier = nxt
        if not frontier:
            break
    return seen


def mode_flow(args: argparse.Namespace) -> dict:
    index = _load_json(INDEX)
    _validate_index_schema(index)
    index_fresh, stale_reason = _index_freshness(index)
    edges = _load_json(EDGES)
    root = args.id
    if not root:
        print("--id obrigatório no modo flow (ex.: svc:securities-api)", file=sys.stderr)
        raise SystemExit(2)

    # Resolve root by search if not exact
    ids_in_index = {c.get("id") for c in index.get("chunks", [])}
    if root not in ids_in_index:
        # try label search
        normalized_root = normalize_search_text(root).strip()
        q = _tokens(normalized_root)
        best = None
        best_sc = 0.0
        for ch in index.get("chunks", []):
            sc = _score_chunk(
                ch,
                q,
                normalized_root,
                prefer_validated=True,
            )
            if sc > best_sc:
                best_sc, best = sc, ch.get("id")
        if best and best_sc >= 0.5:
            root = best

    nodes = _neighbor_ids(edges, root, args.hops)
    # Facade BFF: api owned + efeitos (publishes / runtime) a 1 hop do svc
    owned_apis = _owned_apis(edges, root)
    if owned_apis:
        nodes |= owned_apis
        for e in edges:
            rel = e.get("type") or e.get("rel")
            if e.get("from") in owned_apis and rel in {
                "publishes",
                "produces",
                *RUNTIME_RELATIONS,
            }:
                if e.get("to"):
                    nodes.add(str(e.get("to")))
    # Edge list involving root neighborhood
    edge_hits = [
        {
            "from": e.get("from"),
            "to": e.get("to"),
            "type": e.get("type") or e.get("rel"),
            "confidence": e.get("confidence"),
        }
        for e in edges
        if e.get("from") in nodes and e.get("to") in nodes
    ]
    # Prefer publishes/consumes/uses first in listing
    def edge_key(e: dict) -> tuple:
        order = {
            "publishes": 0,
            "consumes": 1,
            "uses": 2,
            "produces": 3,
            "integrates_with": 4,
            "documents": 5,
            "owns": 6,
            "contains": 7,
        }
        rel = str(e.get("type") or "")
        src = e.get("from") or ""
        tgt = e.get("to") or ""
        incident = 0 if src == root or tgt == root or src in owned_apis else 1
        return (order.get(rel, 9), incident, src, tgt)

    edge_hits.sort(key=edge_key)

    visible_edges = edge_hits[:80]
    grouped_edges = {
        name: [
            edge
            for edge in visible_edges
            if _classify_edge_for_root(edge, root, owned_apis) == name
        ]
        for name in ("upstream", "downstream", "runtime", "references")
    }

    # Chunks for nodes in neighborhood — prefer map sections for analyses
    by_id: dict[str, list[dict]] = defaultdict(list)
    for ch in index.get("chunks", []):
        if ch.get("id") in nodes:
            by_id[ch["id"]].append(ch)

    node_map = index_graph_nodes(_load_graph_nodes_raw())
    node_docs = []
    for nid in sorted(nodes):
        chs = by_id.get(nid) or []
        deploy = deploy_view(node_map.get(nid))
        if not chs:
            missing = {
                "id": nid,
                "path": None,
                "note": "nó no grafo sem chunk MD",
            }
            if deploy:
                missing["deploy"] = deploy
            node_docs.append(missing)
            continue
        # Pick best chunk: map section > body
        def pick_key(c: dict) -> tuple:
            sec = str(c.get("section") or "")
            mapish = 0 if re.search(r"mapa|flujo|flow", sec, re.I) else 1
            return (mapish, 0 if c.get("confidence") == "validated" else 1)

        chs_sorted = sorted(chs, key=pick_key)
        chosen = chs_sorted[0]
        doc = {
            "id": nid,
            "type": chosen.get("type"),
            "domain": chosen.get("domain"),
            "label": chosen.get("label"),
            "confidence": chosen.get("confidence"),
            "status": chosen.get("status"),
            "path": chosen.get("path"),
            "section": chosen.get("section"),
            "excerpt": (chosen.get("text") or "")[:600],
        }
        if deploy:
            doc["deploy"] = deploy
        node_docs.append(doc)

    return {
        "mode": "flow",
        "root": root,
        "hops": args.hops,
        "node_count": len(nodes),
        "edge_count": len(edge_hits),
        "edges": visible_edges,
        **grouped_edges,
        "nodes": node_docs,
        "deploy": deploy_view(node_map.get(root)),
        "hint": "Ler paths ranqueados; validar evidência no código/IaC se confidence!=validated. `deploy.deploy_namespace` é o namespace K8s do ego.",
        "index_stale": not index_fresh,
        "index_stale_reason": stale_reason,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AKP structured retrieval (ADR-004)")
    parser.add_argument(
        "--mode",
        choices=("flow", "search"),
        required=True,
        help="flow=ego-grafo; search=lexical no search-index",
    )
    parser.add_argument("--id", help="Node id para flow (svc:…, topic:…)")
    parser.add_argument("--query", help="Texto para search")
    parser.add_argument("--hops", type=int, default=1, help="Hops no modo flow (default 1)")
    parser.add_argument("--limit", type=int, default=10, help="Max hits search")
    parser.add_argument("--type", help="Filtro type CSV (service,topic,concept,…)")
    parser.add_argument("--domain", help="Filtro domain")
    parser.add_argument(
        "--include-inferred",
        action="store_true",
        help="Não demotar inferred/draft/deprecated com tanta força",
    )
    parser.add_argument(
        "--include-stubs",
        action="store_true",
        help="Incluir chunks stub",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Root do corpus (default: AKP_CONTEXT / registry)",
    )
    args = parser.parse_args()

    global INDEX, EDGES
    try:
        if args.context or INDEX is None:
            _, INDEX, EDGES = _paths(args.context)
        import build_search_index as bsi

        if args.context or bsi.ROOT is None:
            bsi._bind_paths(args.context)
    except ContextRootError as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.mode == "flow":
        payload = mode_flow(args)
    else:
        if not args.query:
            print("--query obrigatório no modo search", file=sys.stderr)
            return 2
        payload = mode_search(args)

    if payload.get("index_stale"):
        reason = payload.get("index_stale_reason") or "unknown reason"
        print(
            f"WARN search-index desatualizado: {reason}"
            " — execute: python3 skills/akp-knowledge/scripts/build_graph.py --context <context_root>",
            file=sys.stderr,
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
