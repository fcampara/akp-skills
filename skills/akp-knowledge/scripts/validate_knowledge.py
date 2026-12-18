#!/usr/bin/env python3
"""Valida catálogo SDG + (opcional) ausência de related no MD."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from context_root import ContextRootError, architecture_dir, bind_context_root
from produto_doc import iter_products, validate_products
from sdg_catalog import (
    collect_node_ids_with_errors,
    edges_yaml,
    iter_md_files,
    load_schema,
    validate_catalog,
)
from sdg_catalog import _frontmatter_or_none, _load_frontmatter  # noqa: SLF001 — mesmo parser das fichas


K8S_RUNTIMES = frozenset(
    {"k8s", "kubernetes", "gke", "eks", "aks", "openshift"}
)


def _is_service_frontmatter(fm: dict) -> bool:
    ntype = str(fm.get("type") or "")
    nid = str(fm.get("id") or "")
    return ntype == "service" or nid.startswith("svc:")


def _looks_like_k8s(fm: dict) -> bool:
    runtime = str(fm.get("runtime") or "").strip().lower()
    if runtime in K8S_RUNTIMES:
        return True
    if any(token in runtime for token in ("k8s", "kubernetes", "gke", "eks")):
        return True
    charts = fm.get("charts_path")
    if charts not in (None, "", []):
        return True
    platform = fm.get("deploy_platform")
    if platform not in (None, "", []):
        return True
    return False


def warn_missing_kind(arch: Path) -> list[str]:
    """Aviso (não erro): ficha `services/` sem `kind`. Legado continua válido."""
    warns: list[str] = []
    folder = arch / "services"
    for path in iter_md_files(folder, recursive=False):
        fm = _frontmatter_or_none(path)  # ilegível: erro no `frontmatter_errors`
        if not fm or not _is_service_frontmatter(fm):
            continue
        kind = fm.get("kind")
        if kind in (None, "", []):
            nid = str(fm.get("id") or "")
            warns.append(
                f"kind ausente em {path.as_posix()} ({nid or path.stem}) "
                "— analyse novo/reanálise deve preencher "
                "frontend|bff|api|backend|worker|proxy|tool|lib"
            )
    return warns


def warn_missing_deploy_namespace(arch: Path) -> list[str]:
    """Aviso (não erro): serviço K8s sem `deploy_namespace`."""
    warns: list[str] = []
    folder = arch / "services"
    for path in iter_md_files(folder, recursive=False):
        fm = _frontmatter_or_none(path)  # ilegível: erro no `frontmatter_errors`
        if not fm or not _is_service_frontmatter(fm):
            continue
        if str(fm.get("kind") or "").strip().lower() == "lib":
            continue
        if not _looks_like_k8s(fm):
            continue
        ns = fm.get("deploy_namespace")
        if ns not in (None, "", []):
            continue
        nid = str(fm.get("id") or "")
        warns.append(
            f"deploy_namespace ausente em {path.as_posix()} ({nid or path.stem}) "
            "— analyse novo/reanálise de deploy K8s deve gravar o namespace "
            "(Datadog/kubectl/Kibana)"
        )
    return warns


def frontmatter_errors(md_paths: list[Path], arch: Path) -> list[str]:
    """Um erro por ficha cujo frontmatter o YAML recusa (sem o valor); produto sai no `validate_products`."""
    errs: list[str] = []
    for path in md_paths:
        if path.parent == arch.parent / "produto":  # `produto-frontmatter-invalido` (1 erro, com a linha)
            continue
        try:
            _load_frontmatter(path)
        except (yaml.YAMLError, ValueError) as exc:  # ValueError: FrontmatterInvalido, data impossível
            errs.append(f"frontmatter inválido: {path} ({type(exc).__name__})")
    return errs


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
    # arquivos de produto (type: product) em docs/produto/, irmã de architecture/
    out.extend(iter_products(arch))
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
        raw = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
        validator = Draft202012Validator(load_schema())
        for error in sorted(validator.iter_errors(raw), key=lambda x: list(x.path)):
            errs.append(f"schema: {error.message}")
        edges = list(raw.get("edges") or [])
    else:
        edges = []
        errs.append(f"catálogo ausente: {catalog_path} (rode extract ou crie vazio)")
    md_paths = iter_entity_mds(arch)
    errs.extend(frontmatter_errors(md_paths, arch))
    nodes, node_errors = collect_node_ids_with_errors(arch, root=root)
    errs.extend(node_errors)
    errs.extend(
        validate_catalog(
            edges,
            nodes,
            forbid_frontmatter_related=args.forbid_related,
            md_paths=md_paths,
        )
    )
    errs.extend(validate_products(arch, root))
    for error in errs:
        print(f"ERROR: {error}", file=sys.stderr)
    warns = warn_missing_kind(arch) + warn_missing_deploy_namespace(arch)
    for warning in warns:
        print(f"WARN: {warning}", file=sys.stderr)
    if errs:
        print(f"{len(errs)} erro(s)", file=sys.stderr)
        return 1
    suffix = f", {len(warns)} aviso(s) kind/deploy" if warns else ""
    print(f"OK — {len(edges)} arestas, {len(nodes)} nós indexados{suffix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
