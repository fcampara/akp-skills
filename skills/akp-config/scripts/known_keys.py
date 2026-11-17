"""Chaves conhecidas do profile, derivadas do schema (que é permissivo).

Usado só para AVISAR sobre chave provavelmente digitada errada.
"""

from __future__ import annotations

# Chaves de raiz que o schema não declara mas os contextos usam.
EXTRA_ROOT = {"packs", "graph"}


def unknown_paths(profile: dict, schema: dict) -> list[str]:
    out: list[str] = []
    _walk(profile, schema, "", out)
    return out


def _walk(data: dict, node: dict, prefix: str, out: list[str]) -> None:
    props = node.get("properties") or {}
    for key, value in data.items():
        path = f"{prefix}{key}"
        if not prefix and key in EXTRA_ROOT:
            continue
        if key not in props:
            out.append(path)
            continue
        child = props[key]
        # Só desce em objetos com properties declaradas (capabilities é aberto).
        if isinstance(value, dict) and child.get("properties"):
            _walk(value, child, f"{path}.", out)


def schema_type_at(schema: dict, dotted: str) -> str | None:
    node = schema
    for part in dotted.split("."):
        props = node.get("properties") or {}
        if part not in props:
            return None
        node = props[part]
    t = node.get("type")
    return t if isinstance(t, str) else None
