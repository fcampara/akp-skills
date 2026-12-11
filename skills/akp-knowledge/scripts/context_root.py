from __future__ import annotations

import os
from pathlib import Path

# None = resolver na chamada (testes fazem monkeypatch deste atributo).
REGISTRY_PATH: Path | None = None

_bound_root: Path | None = None


class ContextRootError(RuntimeError):
    pass


def default_registry_path() -> Path:
    # HOME explícito primeiro: no Windows Path.home() lê USERPROFILE e ignora HOME.
    raw = os.environ.get("HOME")
    return (Path(raw) if raw else Path.home()) / ".akp" / "config.yml"


def load_registry(path: Path | None = None) -> dict:
    p = path or REGISTRY_PATH or default_registry_path()
    if not p.is_file():
        return {}
    import yaml
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def resolve_context_root(cli: str | None = None) -> Path:
    if cli:
        p = Path(cli).expanduser().resolve()
        if not p.is_dir():
            raise ContextRootError(f"context_root inexistente: {p}")
        return p
    env = os.environ.get("AKP_CONTEXT")
    if env:
        p = Path(env).expanduser().resolve()
        if not p.is_dir():
            raise ContextRootError(f"AKP_CONTEXT inexistente: {p}")
        return p
    data = load_registry()
    default = data.get("default_context")
    contexts = data.get("contexts") or []
    chosen = None
    if default:
        chosen = next((c for c in contexts if c.get("name") == default), None)
    if chosen is None and len(contexts) == 1:
        chosen = contexts[0]
    if not chosen:
        raise ContextRootError(
            "context_root indefinido: passe --context, AKP_CONTEXT, ou ~/.akp/config.yml"
        )
    p = Path(str(chosen["context_root"])).expanduser().resolve()
    if not p.is_dir():
        raise ContextRootError(f"context_root inexistente: {p}")
    return p


def bind_context_root(cli: str | None = None) -> Path:
    global _bound_root
    _bound_root = resolve_context_root(cli)
    return _bound_root


def bound_context_root() -> Path:
    if _bound_root is not None:
        return _bound_root
    return resolve_context_root()


def load_profile(root: Path | None = None) -> dict:
    r = root if root is not None else bound_context_root()
    path = r / ".akp" / "profile.yml"
    if not path.is_file():
        return {}
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def repos_root(root: Path | None = None) -> Path | None:
    raw = (load_profile(root).get("paths") or {}).get("repos_root")
    if not raw:
        return None
    return Path(str(raw)).expanduser().resolve()


def architecture_dir(root: Path) -> Path:
    return root / "docs" / "architecture"


def graph_dir(root: Path) -> Path:
    return root / "graph"
