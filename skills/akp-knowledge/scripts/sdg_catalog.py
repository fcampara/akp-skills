from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import yaml

from context_root import architecture_dir, bound_context_root

MESSAGE_RELS = frozenset({"publishes", "consumes"})
TOPIC_LIKE = frozenset({"topic", "subscription", "queue"})


def schema_path(root: Path | None = None) -> Path:
    engine_schema = (
        Path(__file__).resolve().parent.parent / "contracts" / "sdg.schema.json"
    )
    if engine_schema.is_file():
        return engine_schema
    r = root if root is not None else bound_context_root()
    return architecture_dir(r) / "schema" / "sdg.schema.json"


def edges_yaml(root: Path | None = None) -> Path:
    r = root if root is not None else bound_context_root()
    return architecture_dir(r) / "graph" / "edges.yaml"


def load_schema() -> dict:
    return json.loads(schema_path().read_text(encoding="utf-8"))


def rel_types() -> frozenset[str]:
    return frozenset(load_schema()["$defs"]["rel"]["enum"])


class _LazyRelTypes:
    """Proxy lazy: `from sdg_catalog import REL_TYPES` não chama load_schema() no import."""

    def _data(self) -> frozenset[str]:
        return rel_types()

    def __contains__(self, item: object) -> bool:
        return item in self._data()

    def __iter__(self):
        return iter(self._data())

    def __len__(self) -> int:
        return len(self._data())

    def __eq__(self, other: object) -> bool:
        return self._data() == other


REL_TYPES = _LazyRelTypes()


def EDGE_ID(frm: str, to: str, rel: str) -> str:
    return f"e:{frm}->{to}:{rel}"


def node_id_prefix(node_id: str) -> str:
    return node_id.split(":", 1)[0] if ":" in node_id else ""


def _load_frontmatter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    data = yaml.safe_load(text[3:end])
    return data if isinstance(data, dict) else None


def iter_md_files(folder: Path, *, recursive: bool = False) -> list[Path]:
    """Lista .md; ignora `_index.md` e arquivos `_*.md`."""
    if not folder.is_dir():
        return []
    pattern = "**/*.md" if recursive else "*.md"
    return [p for p in sorted(folder.glob(pattern)) if not p.name.startswith("_")]


def collect_node_ids_with_errors(
    arch: Path | None = None,
    *,
    root: Path | None = None,
) -> tuple[set[str], list[str]]:
    if arch is None:
        arch = architecture_dir(root if root is not None else bound_context_root())
    ids: set[str] = set()
    errors: list[str] = []
    id_paths: dict[str, Path] = {}
    folders = [
        (arch / "glossary", True),
        (arch / "services", False),
        (arch / "databases", False),
        (arch / "libs", False),
        (arch / "topics", False),
        (arch / "apis", False),
        (arch / "layouts", False),
        (arch / "analyses", False),
        (arch / "activities", False),
        (arch / "decisions", False),
    ]
    for folder, recursive in folders:
        for path in iter_md_files(folder, recursive=recursive):
            frontmatter = _load_frontmatter(path)
            if not frontmatter or not frontmatter.get("id"):
                continue
            node_id = str(frontmatter["id"]).strip()
            if node_id in id_paths:
                errors.append(
                    f"id duplicado {node_id}: {id_paths[node_id]} e {path}"
                )
            else:
                id_paths[node_id] = path
            ids.add(node_id)
    for path in iter_md_files(arch, recursive=False):
        frontmatter = _load_frontmatter(path)
        if not frontmatter or not frontmatter.get("id"):
            continue
        node_id = str(frontmatter["id"]).strip()
        if node_id in id_paths:
            errors.append(
                f"id duplicado {node_id}: {id_paths[node_id]} e {path}"
            )
        else:
            id_paths[node_id] = path
        ids.add(node_id)
    domains = arch.parent / "domains"
    if domains.is_dir():
        for path in iter_md_files(domains, recursive=True):
            # Fichas com frontmatter id: concepts/ e how-to operacionais (build_graph.py)
            posix = str(path).replace("\\", "/")
            if "/concepts/" not in posix and not path.name.startswith("how-to-"):
                continue
            frontmatter = _load_frontmatter(path)
            if not frontmatter or not frontmatter.get("id"):
                continue
            node_id = str(frontmatter["id"]).strip()
            if node_id in id_paths:
                errors.append(
                    f"id duplicado {node_id}: {id_paths[node_id]} e {path}"
                )
            else:
                id_paths[node_id] = path
            ids.add(node_id)
        for domain in domains.iterdir():
            if (
                domain.is_dir()
                and not domain.name.startswith(".")
                and not domain.name.startswith("__pycache__")
            ):
                node_id = f"domain:{domain.name}"
                if node_id in id_paths:
                    errors.append(
                        f"id duplicado {node_id}: {id_paths[node_id]} e {domain}"
                    )
                else:
                    id_paths[node_id] = domain
                ids.add(node_id)
    return ids, errors


def collect_node_ids(
    arch: Path | None = None, *, root: Path | None = None
) -> set[str]:
    ids, _ = collect_node_ids_with_errors(arch, root=root)
    return ids


def _message_path_between(a: str, b: str, edges: list[object]) -> bool:
    """True se A publishes T e B consumes T (ou inverso) no catálogo."""
    pubs = {
        (e["from"], e["to"])
        for e in edges
        if isinstance(e, dict)
        and e.get("rel") == "publishes"
        and e.get("from")
        and e.get("to")
    }
    cons = {
        (e["from"], e["to"])
        for e in edges
        if isinstance(e, dict)
        and e.get("rel") == "consumes"
        and e.get("from")
        and e.get("to")
    }
    for frm, topic in pubs:
        if frm == a and (b, topic) in cons:
            return True
        if frm == b and (a, topic) in cons:
            return True
    return False


def validate_catalog(
    edges: list[object],
    node_ids: set[str],
    *,
    forbid_frontmatter_related: bool,
    md_paths: Iterable[Path],
) -> list[str]:
    errs: list[str] = []
    seen: set[str] = set()
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errs.append(f"edges[{i}]: aresta deve ser um objeto")
            continue
        frm, to, rel = edge.get("from"), edge.get("to"), edge.get("rel")
        confidence = edge.get("confidence")
        evidence = edge.get("evidence") or []
        if not frm or not to or not rel:
            errs.append(f"edges[{i}]: from/to/rel obrigatórios")
            continue
        if rel not in rel_types():
            errs.append(f"edges[{i}]: rel inválido: {rel}")
        if frm not in node_ids:
            errs.append(f"edges[{i}]: from órfão (não existe nó): {frm}")
        if to not in node_ids:
            errs.append(f"edges[{i}]: to órfão (não existe nó): {to}")
        edge_id = EDGE_ID(frm, to, rel)
        if edge_id in seen:
            errs.append(f"edges[{i}]: duplicata {edge_id}")
        seen.add(edge_id)
        if confidence == "validated" and not evidence:
            errs.append(
                f"edges[{i}]: confidence=validated exige evidence: {edge_id}"
            )
        from_prefix, to_prefix = node_id_prefix(frm), node_id_prefix(to)
        if rel in MESSAGE_RELS:
            if from_prefix not in TOPIC_LIKE and to_prefix not in TOPIC_LIKE:
                errs.append(
                    f"edges[{i}]: matriz tipos — {rel} exige "
                    f"topic/subscription numa ponta: {edge_id}"
                )
        if rel == "integrates_with" and from_prefix == "svc" and to_prefix == "svc":
            if not evidence:
                errs.append(
                    f"edges[{i}]: integrates_with svc↔svc exige evidência: {edge_id}"
                )
            if _message_path_between(frm, to, edges):
                errs.append(
                    "edges["
                    f"{i}]: dedup — integrates_with sobrescreve caminho de mensagem: "
                    f"{edge_id}"
                )
    if forbid_frontmatter_related:
        for path in md_paths:
            frontmatter = _load_frontmatter(path)
            if frontmatter and frontmatter.get("related"):
                errs.append(f"related residual no frontmatter: {path}")
    return errs


def load_edges_yaml(
    path: Path | None = None, *, root: Path | None = None
) -> list[dict]:
    p = path if path is not None else edges_yaml(root)
    if not p.is_file():
        return []
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return list(data.get("edges") or [])
