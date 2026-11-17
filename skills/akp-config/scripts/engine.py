"""Localiza o engine AKP (clone) e os artefatos compartilhados.

A fonte única é o clone em `engine_root` (registry) — skills podem ser
instaladas soltas via `npx skills`, então não usamos caminho de pasta irmã.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

_CONTEXT_ROOT_REL = Path("skills/akp-knowledge/scripts/context_root.py")


class EngineError(RuntimeError):
    pass


def registry_path() -> Path:
    return Path.home() / ".akp" / "config.yml"


def _is_engine(path: Path) -> bool:
    return (path / _CONTEXT_ROOT_REL).is_file()


def engine_root(registry: dict | None = None) -> Path:
    raw = (registry or {}).get("engine_root")
    if raw:
        p = Path(str(raw)).expanduser().resolve()
        if _is_engine(p):
            return p
    fallback = Path(__file__).resolve().parents[3]
    if _is_engine(fallback):
        return fallback
    raise EngineError("engine_root indefinido ou incompleto: rode akp-init")


def context_root_module(root: Path) -> ModuleType:
    path = root / _CONTEXT_ROOT_REL
    spec = importlib.util.spec_from_file_location("akp_context_root", path)
    if spec is None or spec.loader is None:
        raise EngineError(f"não foi possível carregar {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def schema_path(root: Path) -> Path:
    return root / "skills" / "akp-knowledge" / "contracts" / "profile.schema.json"


def template_dir(root: Path) -> Path:
    return root / "skills" / "akp-init" / "templates" / "context"
