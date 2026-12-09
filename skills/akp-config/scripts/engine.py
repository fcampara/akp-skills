"""Localiza o engine AKP (clone) e os artefatos compartilhados.

A fonte única é o clone em `engine_root` (registry) — skills podem ser
instaladas soltas via `npx skills`, então não usamos caminho de pasta irmã.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
from pathlib import Path
from types import ModuleType

_CONTEXT_ROOT_REL = Path("skills/akp-knowledge/scripts/context_root.py")

# Git for Windows: `bash` no PATH do Python pode resolver para o bash.exe do WSL
# (System32), que não roda scripts do engine. Preferir o bash do Git.
_GIT_BASH_CANDIDATES = (
    r"C:\Program Files\Git\usr\bin\bash.exe",
    r"C:\Program Files\Git\bin\bash.exe",
    r"C:\Program Files (x86)\Git\bin\bash.exe",
)


class EngineError(RuntimeError):
    pass


def home_dir() -> Path:
    """HOME explícito primeiro: no Windows `Path.home()` lê USERPROFILE e ignora
    HOME, o que fazia os testes gravarem no registry real do usuário."""
    raw = os.environ.get("HOME")
    return Path(raw) if raw else Path.home()


def registry_path() -> Path:
    return home_dir() / ".akp" / "config.yml"


def expand_user(raw: str | Path) -> Path:
    """`~` pelo mesmo HOME de registry_path() (Path.expanduser ignora HOME no Windows)."""
    text = str(raw)
    if text == "~" or text.startswith(("~/", "~\\")):
        return home_dir() / text[2:]
    return Path(text).expanduser()


def bash_executable() -> str:
    """Caminho do bash para rodar scripts do engine (preflight.sh, hooks)."""
    found = shutil.which("bash")
    if found and "system32" not in found.lower():
        return found
    if os.name == "nt":
        for candidate in _GIT_BASH_CANDIDATES:
            if Path(candidate).is_file():
                return candidate
    return found or "bash"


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
