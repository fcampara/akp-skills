#!/usr/bin/env python3
"""Gera graph/search-index.json a partir das fichas MD (chunks para retrieval).

Chamado no fim de build_graph.py. Ver schema/retrieval-policy.md e ADR-004.

Fora do índice, de propósito:
- documento sem `id` no frontmatter fora de `docs/domains/` (ex.: post-mortems sem frontmatter);
- `README.md`, `_index.md` e arquivos que começam com `_`;
- frontmatter YAML inválido (o lint marca `invalid_frontmatter`);
- pastas fora de `_iter_targets()`, de `docs/produto/` e dos padrões de `docs/domains/`.

`docs/produto/<slug>.md` entra com `type: product` (filtro `--type product` do retrieve),
menos o que o validate barra sem ler valor: arquivo não UTF-8, acima do teto ou com segredo.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from context_root import (
    ContextRootError,
    architecture_dir,
    bind_context_root,
    graph_dir,
)
from produto_doc import NOT_UTF8, iter_products, parse, secret_lines
from retrieval_common import (
    coerce_string_list,
    fingerprint_files,
    normalize_search_text,
)

ROOT = DOCS = ARCH = GRAPH = DOMAINS = None


def _bind_paths(context: str | None = None) -> Path:
    global ROOT, DOCS, ARCH, GRAPH, DOMAINS
    ROOT = bind_context_root(context)
    DOCS = ROOT / "docs"
    ARCH = architecture_dir(ROOT)
    GRAPH = graph_dir(ROOT)
    DOMAINS = DOCS / "domains"
    return ROOT


try:
    _bind_paths()
except ContextRootError:
    pass

SECTION_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$", re.M)
SKIP_NAMES = {"_index.md", "README.md"}
SCHEMA_VERSION = 2
SHORT_DOCUMENT_LIMIT = 4000
DEFAULT_CHUNK_LIMIT = 2500
FLOW_CHUNK_LIMIT = 5000


def _parse_fm(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    body = text[end + 4 :].lstrip("\n")
    try:
        data = yaml.safe_load(text[3:end]) or {}
    except yaml.YAMLError:
        # Frontmatter inválido: o documento fica sem id e sai do índice
        # (o lint acusa com `invalid_frontmatter`).
        return {}, body
    return data if isinstance(data, dict) else {}, body


def _slug_section(title: str) -> str:
    s = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE)
    s = re.sub(r"\s+", "-", s.strip().lower())
    return s[:80] or "section"


def _iter_targets() -> list[tuple[Path, bool]]:
    """(path_or_dir, recursive)."""
    out: list[tuple[Path, bool]] = [
        (ARCH / "services", False),
        (ARCH / "topics", False),
        (ARCH / "databases", False),
        (ARCH / "libs", False),
        # libraries/ e guides/: fichas com `id` que ficavam fora do índice
        (ARCH / "libraries", False),
        (ARCH / "guides", False),
        (ARCH / "layouts", False),
        (ARCH / "apis", False),
        (ARCH / "analyses", False),
        (ARCH / "activities", False),
        (ARCH / "glossary", True),
        (ARCH / "decisions", False),
        # security/: um documento por CWE (o que é, o que fecha, o que não fecha)
        (ARCH / "security", False),
    ]
    return [(p, r) for p, r in out if p.is_dir()]


def _md_files(folder: Path, recursive: bool) -> list[Path]:
    pattern = "**/*.md" if recursive else "*.md"
    files = []
    for p in sorted(folder.glob(pattern)):
        if p.name.startswith("_") or p.name in SKIP_NAMES:
            continue
        files.append(p)
    return files


def _indexable_products() -> list[Path]:
    """`docs/produto/<slug>.md` com o mesmo teto do validate; ilegível ou com segredo fica fora."""
    out = []
    for path in iter_products(ARCH):
        doc = parse(path)
        if doc.too_big or doc.fm_error == NOT_UTF8 or secret_lines(doc):
            continue  # o validate reporta (produto-bloco-faltando / produto-segredo)
        out.append(path)
    return out


def iter_source_files() -> list[Path]:
    files: set[Path] = set()
    for folder, recursive in _iter_targets():
        files.update(_md_files(folder, recursive))
    for path in ARCH.glob("*.md"):
        if not path.name.startswith("_"):
            files.add(path)
    files.update(_indexable_products())
    if DOMAINS.is_dir():
        files.update(DOMAINS.glob("**/README.md"))
        files.update(DOMAINS.glob("**/concepts/**/*.md"))
        files.update(DOMAINS.glob("**/how-to-*.md"))
        files.update(DOMAINS.glob("**/*flujo*.md"))
        files.update(DOMAINS.glob("**/*flow*.md"))
        files.update(DOMAINS.glob("**/*lifecycle*.md"))
        files.update(DOMAINS.glob("**/asset-types.md"))
        files.update(DOMAINS.glob("**/nota-comercial.md"))
        files.update(DOMAINS.glob("**/titulo-bancario.md"))
        files.update(DOMAINS.glob("**/api-issues-http.md"))
    return sorted(path for path in files if path.is_file())


def current_corpus_fingerprint() -> str:
    return fingerprint_files(iter_source_files(), ROOT)


def _split_segment(
    node_id: str,
    suffix: str,
    section: str | None,
    text: str,
    limit: int,
) -> list[tuple[str, str | None, str]]:
    if len(text) <= limit:
        return [(f"{node_id}#{suffix}", section, text)]
    return [
        (f"{node_id}#{suffix}-part-{index}", section, text[offset : offset + limit])
        for index, offset in enumerate(range(0, len(text), limit), start=1)
    ]


def _chunk_body(node_id: str, body: str) -> list[tuple[str, str | None, str]]:
    """Returns list of (chunk_suffix, section_title, text)."""
    if body == "":
        return [(f"{node_id}#body", None, "")]

    if len(body) <= SHORT_DOCUMENT_LIMIT:
        return [(f"{node_id}#body", None, body)]

    matches = list(SECTION_RE.finditer(body))
    if not matches:
        return _split_segment(
            node_id,
            "body",
            None,
            body,
            DEFAULT_CHUNK_LIMIT,
        )

    chunks: list[tuple[str, str | None, str]] = []
    preamble = body[: matches[0].start()]
    if preamble:
        chunks.extend(
            _split_segment(
                node_id,
                "preamble",
                None,
                preamble,
                DEFAULT_CHUNK_LIMIT,
            )
        )

    for index, match in enumerate(matches, start=1):
        title = match.group(2).strip()
        end = matches[index].start() if index < len(matches) else len(body)
        text = body[match.start() : end]
        limit = (
            FLOW_CHUNK_LIMIT
            if re.search(r"mapa|fluxo|flow|entrada|saída|pubsub", title, re.I)
            else DEFAULT_CHUNK_LIMIT
        )
        chunks.extend(
            _split_segment(
                node_id,
                f"section-{index}-{_slug_section(title)}",
                title,
                text,
                limit,
            )
        )
    return chunks


def build_index() -> dict:
    chunks: list[dict] = []
    for path in iter_source_files():
        raw = path.read_text(encoding="utf-8")
        fm, body = _parse_fm(raw)
        is_domain_doc = path.is_relative_to(DOMAINS)
        if is_domain_doc:
            domain = path.relative_to(DOMAINS).parts[0]
            node_id = str(fm.get("id") or f"domain-doc:{domain}/{path.stem}").strip()
            tags = coerce_string_list(fm.get("tags")) or ["domain"]
        else:
            domain = None
            node_id = str(fm.get("id") or "").strip()
            tags = coerce_string_list(fm.get("tags"))
        if not node_id:
            continue
        rel = str(path.relative_to(ROOT))
        aliases = coerce_string_list(fm.get("aliases"))
        base = {
            "id": node_id,
            "type": fm.get("type")
            or ("document" if is_domain_doc else node_id.split(":", 1)[0]),
            "domain": fm.get("domain") or domain,
            "label": fm.get("label") or (path.stem if is_domain_doc else node_id),
            "confidence": fm.get("confidence") or "inferred",
            "status": fm.get("status") or "active",
            "path": rel,
            "tags": tags,
            "aliases": aliases,
            "stub": False
            if is_domain_doc
            else (
                "stub" in {tag.lower() for tag in tags}
                or (fm.get("status") == "draft" and len(body.strip()) < 400)
            ),
        }
        for chunk_id, section, text in _chunk_body(node_id, body):
            search_text = normalize_search_text(
                " ".join(
                    [
                        node_id,
                        str(base["label"]),
                        *aliases,
                        *tags,
                        str(section or ""),
                        text,
                    ]
                )
            )
            chunks.append(
                {
                    **base,
                    "chunk_id": chunk_id,
                    "section": section,
                    "text": text,
                    "search_text": search_text,
                }
            )

    return {
        "schema_version": SCHEMA_VERSION,
        "corpus_fingerprint": current_corpus_fingerprint(),
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "generator": "docs/tools/build_search_index.py",
        "policy": "docs/architecture/schema/retrieval-policy.md",
        "counts": {"chunks": len(chunks)},
        "chunks": chunks,
    }


def write_index(payload: dict | None = None) -> Path:
    payload = payload or build_index()
    GRAPH.mkdir(parents=True, exist_ok=True)
    out = GRAPH / "search-index.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera graph/search-index.json")
    parser.add_argument(
        "--context",
        default=None,
        help="Root do corpus (default: AKP_CONTEXT / registry)",
    )
    args = parser.parse_args()
    try:
        _bind_paths(args.context)
    except ContextRootError as exc:
        print(exc, file=sys.stderr)
        return 2
    path = write_index()
    data = json.loads(path.read_text(encoding="utf-8"))
    print(f"search-index → {path}")
    print(f"chunks={data['counts']['chunks']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
