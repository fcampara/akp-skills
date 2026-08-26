#!/usr/bin/env python3
"""Audita Helm SPANNER_* vs arestas `uses` → `db:*` no AKP.

Uso:
  python3 docs/tools/audit_spanner_uses.py
  python3 docs/tools/audit_spanner_uses.py --emit-yaml >> /tmp/missing-uses.yaml

Resolve charts via frontmatter `repo` + `charts_path` (incl. monorepos TIO).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from context_root import ContextRootError, architecture_dir, graph_dir, resolve_context_root

REPOS = Path.home() / "projects" / "cerc"


def _bind_paths(context: str | None = None) -> None:
    global CERC, EDGES_YAML, NODES_JSON
    CERC = resolve_context_root(context)
    EDGES_YAML = architecture_dir(CERC) / "graph" / "edges.yaml"
    NODES_JSON = graph_dir(CERC) / "nodes.json"


try:
    _bind_paths()
except ContextRootError:
    CERC = Path(".")
    EDGES_YAML = CERC / "docs" / "architecture" / "graph" / "edges.yaml"
    NODES_JSON = CERC / "graph" / "nodes.json"

KEY_RE = re.compile(
    r"(?P<key>"
    r"SPANNER_DATABASE|"
    r"GCP_SPANNER_DATABASE|"
    r"SPRING_CLOUD_GCP_SPANNER_DATABASE|"
    r"COORDINATOR_DATABASE|"
    r"ADAPTER_DATABASE|"
    r"MONITOR_DATABASE|"
    r"[A-Z0-9_]*SPANNER[A-Z0-9_]*(?:ADAPTER_|COORDINATOR_|MONITOR_|PLATFORM_|TIO_|GATEKEEPER_)?DATABASE|"
    r"[A-Z0-9_]*GCP_SPANNER[A-Z0-9_]*DATABASE"
    r'):\s*"?(?P<val>[^"\n#]+)"?',
    re.I,
)
JDBC_RE = re.compile(
    r"jdbc:cloudspanner:/projects/([^/]+)/instances/([^/]+)/databases/([^\s?;\"]+)"
)
EXCLUDE_KEY_SUB = re.compile(r"CACHE|TTL|REDIS|PASSWORD|USERNAME|EMULATOR", re.I)
SKIP_DB_NAMES = {"cerc-cad-channel-config"}

KNOWN = {
    "tio-depositaria-database": "db:tio-depositaria-database",
    "bk-depositaria-database": "db:bk-depositaria-database",
    "tio-platform-coordinator": "db:tio-platform-coordinator",
    "tio-platform-adapter": "db:tio-platform-adapter",
    "tio-platform-monitor": "db:tio-platform-monitor",
    "tio-platform-gate": "db:tio-platform-gate",
    "depositaria-batch-manager": "db:depositaria-batch-manager",
    "cerc-cadastro-v2": "db:cerc-cadastro-v2",
    "cerc-tio-db-dev": "db:cerc-tio-db-dev",
}


def load_uses() -> set[tuple[str, str]]:
    text = EDGES_YAML.read_text(encoding="utf-8")
    return set(re.findall(r"from: (svc:[^\n]+)\n  to: (db:[^\n]+)\n  rel: uses", text))


def resolve_charts(sid: str, attrs: dict) -> list[Path]:
    repo = attrs.get("repo") or sid.replace("svc:", "")
    charts = attrs.get("charts_path")
    bases = [REPOS / repo, REPOS / sid.replace("svc:", "")]
    paths: list[Path] = []
    slug = sid.replace("svc:", "")
    for base in bases:
        if not base.is_dir():
            continue
        if charts and "*" not in str(charts) and "N charts" not in str(charts):
            candidate = base / charts
            if candidate.is_file():
                paths.append(candidate)
        paths.extend(base.glob(f"**/charts/{slug}/charts/environments/stg/values.yaml"))
        paths.extend(base.glob(f"**/{slug}/charts/environments/stg/values.yaml"))
        paths.extend(base.glob("charts/environments/stg/values.yaml"))
        if "file-copier" in slug or "file-copier" in str(repo):
            paths.extend(base.glob("**/tio-file-copier-*/charts/environments/stg/values.yaml"))
        if "response-receiver" in slug:
            paths.extend(
                base.glob("**/tio-csd-response-receiver-tb001/charts/environments/stg/values.yaml")
            )
            paths.extend(base.glob("**/tio-response-receiver-*/charts/environments/stg/values.yaml"))
    out: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        resolved = path.resolve()
        if resolved not in seen and path.is_file():
            seen.add(resolved)
            out.append(path)
    return out


def extract_dbs(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for match in KEY_RE.finditer(text):
        key, val = match.group("key"), match.group("val").strip().strip('"')
        if EXCLUDE_KEY_SUB.search(key):
            continue
        if not val or val.lower() in {"true", "false", "null"}:
            continue
        if val in SKIP_DB_NAMES:
            continue
        db_id = KNOWN.get(val, f"db:{val}")
        found.setdefault(db_id, []).append(key)
    for match in JDBC_RE.finditer(text):
        dbn = match.group(3)
        if dbn in SKIP_DB_NAMES:
            continue
        db_id = KNOWN.get(dbn, f"db:{dbn}")
        found.setdefault(db_id, []).append("jdbc")
    return found


def audit() -> list[dict]:
    nodes = json.loads(NODES_JSON.read_text(encoding="utf-8"))
    svc_nodes = {n["id"]: n for n in nodes if n.get("type") == "service"}
    uses = load_uses()
    missing: list[dict] = []
    for sid, node in sorted(svc_nodes.items()):
        attrs = node.get("attrs") or {}
        charts = resolve_charts(sid, attrs)
        if not charts:
            continue
        all_found: dict[str, list[str]] = {}
        chart_used = charts[0]
        for chart in charts[:8]:
            for db_id, keys in extract_dbs(chart.read_text(errors="ignore")).items():
                all_found.setdefault(db_id, []).extend(keys)
                chart_used = chart
        existing = {db for svc, db in uses if svc == sid}
        for db_id, keys in sorted(all_found.items()):
            if db_id in existing:
                continue
            try:
                rel = str(chart_used.relative_to(REPOS))
            except ValueError:
                rel = str(chart_used)
            missing.append(
                {
                    "from": sid,
                    "to": db_id,
                    "keys": sorted(set(keys)),
                    "chart": rel,
                }
            )
    return missing


def emit_yaml(rows: list[dict]) -> str:
    blocks = [
        "# --- audit_spanner_uses.py (auto) — revisar e merge em edges.yaml ---"
    ]
    for row in rows:
        keys = ", ".join(row["keys"])
        blocks.append(
            "\n".join(
                [
                    f"- from: {row['from']}",
                    f"  to: {row['to']}",
                    "  rel: uses",
                    "  confidence: validated",
                    "  evidence:",
                    f"  - Helm {row['chart']} ({keys})",
                    "  sources:",
                    f"  - docs/architecture/services/{row['from'].replace('svc:', '')}.md",
                    f"  - docs/architecture/databases/{row['to'].replace('db:', '')}.md",
                ]
            )
        )
    return "\n".join(blocks) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--emit-yaml",
        action="store_true",
        help="Emite blocos YAML de arestas missing (stdout)",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Root do corpus (default: AKP_CONTEXT / registry)",
    )
    args = parser.parse_args()
    if args.context:
        _bind_paths(args.context)
    if not NODES_JSON.is_file():
        print(f"missing {NODES_JSON} — run build_graph.py first", file=sys.stderr)
        return 2
    rows = audit()
    if args.emit_yaml:
        sys.stdout.write(emit_yaml(rows))
        return 0 if not rows else 1
    if not rows:
        print("OK — todos os svc com SPANNER no Helm têm uses→db")
        return 0
    print(f"MISSING {len(rows)} uses edge(s):\n")
    for row in rows:
        print(f"  {row['from']} → {row['to']}")
        print(f"    keys={row['keys']}")
        print(f"    chart={row['chart']}")
    print(
        "\nDica: python3 docs/tools/audit_spanner_uses.py --emit-yaml",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
