#!/usr/bin/env python3
"""Compara payloads de retrieve com o golden (ids; ignora excerpt/metadata)."""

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


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=list)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3 or args[0] not in {"flow", "search"}:
        print(
            "usage: compare_retrieve.py flow|search ACTUAL.json GOLDEN.json",
            file=sys.stderr,
        )
        return 2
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


if __name__ == "__main__":
    raise SystemExit(main())
