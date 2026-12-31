#!/usr/bin/env python3
"""Valida catálogo SDG + (opcional) ausência de related no MD."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from build_view import sem_backend_motivo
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


# `sem_backend` no topo do frontmatter (contrato etapa 3 §3). O build_graph só lê o
# literal `true`; o YAML aceita também `True`, `yes`, `on` e `true # comentário`:
# o validate recusa tudo o que não for `true`/`false` literal, para as duas camadas
# lerem igual.
_SEM_BACKEND_LINHA = re.compile(r"^sem_backend[ \t]*:(.*)$", re.MULTILINE)
# Indentado (dentro de um mapa ou de um bloco `|`): o YAML não vê a chave na raiz, mas
# o parser do build_graph tira o recuo e promove; recusado para as camadas lerem igual.
_SEM_BACKEND_INDENTADO = re.compile(r"^[ \t]+sem_backend[ \t]*:", re.MULTILINE)


def _frontmatter_text(path: Path) -> tuple[str, str]:
    """(frontmatter cru, corpo), com o mesmo corte do build_graph (`---` ... `\n---`)."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return "", text
    end = text.find("\n---", 3)
    if end == -1:
        return "", text
    return text[3:end], text[end + 4:].lstrip("\n")


def sem_backend_findings(md_paths: list[Path]) -> tuple[list[str], list[str]]:
    """(erros, avisos) de `sem_backend`: só boolean literal, só em `kind: frontend`."""
    errs: list[str] = []
    warns: list[str] = []
    for path in md_paths:
        fm = _frontmatter_or_none(path)  # ilegível: erro no `frontmatter_errors`
        if not fm:
            continue
        raw_fm, body = _frontmatter_text(path)
        nid = str(fm.get("id") or path.stem)
        where = f"{path.as_posix()} ({nid})"
        if _SEM_BACKEND_INDENTADO.search(raw_fm):
            errs.append(f"sem_backend só vale no nível raiz do frontmatter (sem recuo): {where}")
            continue
        if "sem_backend" not in fm:
            continue
        value = fm.get("sem_backend")
        found = _SEM_BACKEND_LINHA.findall(raw_fm)
        raw = found[-1].strip() if found else None
        if len(found) > 1:  # o YAML fica com a última; o build_graph não conta nenhuma
            errs.append(f"sem_backend repetido no frontmatter ({len(found)} linhas): {where}")
            continue
        if str(fm.get("kind") or "").strip().lower() != "frontend":
            errs.append(f"sem_backend só vale em kind: frontend: {where}")
            continue
        if not isinstance(value, bool) or raw not in ("true", "false"):
            errs.append(f"sem_backend não é boolean literal (use true, sem aspas nem comentário): {where}")
            continue
        if value is False:
            warns.append(f"sem_backend: false em {where} — omitir o campo quando falso")
        elif sem_backend_motivo(body) is None:
            warns.append(f"sem_backend: true sem linha \"Sem backend: <motivo>\" no corpo: {where}")
    return errs, warns


def contains_errors(edges: list) -> list[str]:
    """`contains` = composição de repo: `svc` hub → `svc`/`lib` filho (frontmatter.md, rel)."""
    errs: list[str] = []
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict) or edge.get("rel") != "contains":
            continue
        frm, to = str(edge.get("from") or ""), str(edge.get("to") or "")
        if not frm.startswith("svc:") or not to.startswith(("svc:", "lib:")):
            errs.append(f"edges[{i}]: contains exige svc → svc/lib: {frm} → {to}")
    return errs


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
    errs.extend(contains_errors(edges))
    sb_errs, sb_warns = sem_backend_findings(md_paths)
    errs.extend(sb_errs)
    for error in errs:
        print(f"ERROR: {error}", file=sys.stderr)
    warns = warn_missing_kind(arch) + warn_missing_deploy_namespace(arch) + sb_warns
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
