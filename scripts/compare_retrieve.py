#!/usr/bin/env python3
"""Compara payloads de retrieve e grafo com o golden (ids; ignora excerpt/metadata)."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def ids_payload(flow: dict) -> dict:
    return {
        "root": flow["root"],
        "nodes": sorted(n["id"] for n in flow.get("nodes") or [] if n.get("id")),
        "edges": sorted(
            (e["from"], e["to"], e.get("type") or e.get("rel"))
            for e in flow.get("edges") or []
        ),
    }


def search_ids(payload: dict) -> list:
    return [r["id"] for r in payload.get("results") or [] if r.get("id")]


def _load(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=list)


def canonicalize_obj(value):
    if isinstance(value, dict):
        out: dict = {}
        for key in sorted(value.keys()):
            val = value[key]
            if key == "tags" and isinstance(val, list):
                out[key] = sorted(val)
            else:
                out[key] = canonicalize_obj(val)
        return out
    if isinstance(value, list):
        return [canonicalize_obj(item) for item in value]
    return value


def canonicalize_graph_list(data) -> list[dict]:
    if not isinstance(data, list):
        raise TypeError("expected list")
    canon = [canonicalize_obj(item) for item in data]
    return sorted(canon, key=lambda item: str(item.get("id", "")))


def write_canonical(path: Path) -> None:
    path.write_text(
        json.dumps(
            canonicalize_graph_list(_load(path)),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def node_ids(path: Path) -> list[str]:
    nodes = _load(path)
    if not isinstance(nodes, list):
        raise TypeError(f"expected list in {path}")
    return sorted(n["id"] for n in nodes if n.get("id"))


def canonical_nodes(path: Path) -> list[dict]:
    return canonicalize_graph_list(_load(path))


def canonical_edges(path: Path) -> list[dict]:
    return canonicalize_graph_list(_load(path))


def compare_graph_nodes(actual_path: Path, golden_path: Path) -> bool:
    """PASS se ids batem e JSON canônico (chaves/tags ordenadas) é igual."""
    got_ids, expected_ids = node_ids(actual_path), node_ids(golden_path)
    if got_ids != expected_ids:
        print("node ids differ", file=sys.stderr)
        print("expected:", _dump(expected_ids), file=sys.stderr)
        print("actual:", _dump(got_ids), file=sys.stderr)
        return False
    got, expected = canonical_nodes(actual_path), canonical_nodes(golden_path)
    if got == expected:
        return True
    print("canonical nodes differ (same ids)", file=sys.stderr)
    return False


def compare_graph_edges(actual_path: Path, other_path: Path) -> bool:
    """PASS se JSON canônico das arestas (chaves ordenadas) é igual."""
    got, expected = canonical_edges(actual_path), canonical_edges(other_path)
    if got == expected:
        return True
    print("canonical edges differ", file=sys.stderr)
    return False


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 2 and args[0] == "canonicalize":
        write_canonical(Path(args[1]))
        return 0

    if len(args) == 3 and args[0] in {"flow", "search"}:
        kind, actual_path, golden_path = args
        actual = _load(Path(actual_path))
        golden = _load(Path(golden_path))
        if kind == "flow":
            got, expected = ids_payload(actual), ids_payload(golden)
        else:
            got, expected = search_ids(actual), search_ids(golden)
        if got == expected:
            return 0
        print("expected:", _dump(expected), file=sys.stderr)
        print("actual:", _dump(got), file=sys.stderr)
        return 1

    if len(args) == 3 and args[0] == "graph-nodes":
        return 0 if compare_graph_nodes(Path(args[1]), Path(args[2])) else 1

    if len(args) == 3 and args[0] == "graph-edges":
        return 0 if compare_graph_edges(Path(args[1]), Path(args[2])) else 1

    print(
        "usage: compare_retrieve.py flow|search ACTUAL.json GOLDEN.json\n"
        "       compare_retrieve.py graph-nodes ACTUAL.json OTHER.json\n"
        "       compare_retrieve.py graph-edges ACTUAL.json OTHER.json\n"
        "       compare_retrieve.py canonicalize GRAPH.json",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
