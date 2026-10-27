#!/usr/bin/env python3
"""Valida catálogo SDG + (opcional) ausência de related no MD."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from context_root import ContextRootError, architecture_dir, bind_context_root
from sdg_catalog import (
    collect_node_ids_with_errors,
    edges_yaml,
    iter_md_files,
    load_schema,
    validate_catalog,
)


def iter_entity_mds(arch: Path) -> list[Path]:
    out: list[Path] = []
    for name, recursive in (
        ("glossary", True),
        ("services", False),
        ("databases", False),
        ("libs", False),
        ("topics", False),
        ("apis", False),
        ("layouts", False),
        ("analyses", False),
        ("activities", False),
        ("decisions", False),
        ("security", False),
    ):
        out.extend(iter_md_files(arch / name, recursive=recursive))
    # ADR-005: conceitos de negócio sob domains/**/concepts/
    domains = arch.parent / "domains"
    if domains.is_dir():
        for path in iter_md_files(domains, recursive=True):
            posix = str(path).replace("\\", "/")
            if "/concepts/" in posix or path.name.startswith("how-to-"):
                out.append(path)
    # document:capability-map etc. na raiz de architecture/
    for path in arch.glob("*.md"):
        if path.name.startswith("_"):
            continue
        out.append(path)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--forbid-related",
        action="store_true",
        help="Erro se frontmatter ainda tiver related:",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Root do corpus (default: AKP_CONTEXT / registry)",
    )
    args = parser.parse_args()
    try:
        root = bind_context_root(args.context)
    except ContextRootError as exc:
        print(exc, file=sys.stderr)
        return 2
    arch = architecture_dir(root)
    catalog_path = edges_yaml(root)
    errs: list[str] = []
    if catalog_path.is_file():
        import yaml

        raw = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
        validator = Draft202012Validator(load_schema())
        for error in sorted(validator.iter_errors(raw), key=lambda x: list(x.path)):
            errs.append(f"schema: {error.message}")
        edges = list(raw.get("edges") or [])
    else:
        edges = []
        errs.append(f"catálogo ausente: {catalog_path} (rode extract ou crie vazio)")
    nodes, node_errors = collect_node_ids_with_errors(arch, root=root)
    errs.extend(node_errors)
    errs.extend(
        validate_catalog(
            edges,
            nodes,
            forbid_frontmatter_related=args.forbid_related,
            md_paths=iter_entity_mds(arch),
        )
    )
    for error in errs:
        print(f"ERROR: {error}", file=sys.stderr)
    if errs:
        print(f"{len(errs)} erro(s)", file=sys.stderr)
        return 1
    print(f"OK — {len(edges)} arestas, {len(nodes)} nós indexados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
