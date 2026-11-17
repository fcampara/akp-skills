"""Checagens do akp-config. Cada função devolve list[Finding]."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Finding:
    level: str  # ok | aviso | erro
    item: str
    message: str
    fix: str = ""


def load_registry_safe(path: Path) -> tuple[dict | None, list[Finding]]:
    if not path.is_file():
        return None, [Finding("erro", "registry", f"{path} ausente", "rode akp-init")]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        msg = " ".join(str(exc).split())
        return None, [Finding("erro", "registry", f"YAML inválido: {msg}", f"corrija {path}")]
    if data is None:
        return None, [Finding("erro", "registry", "registry vazio", "rode akp-init")]
    if not isinstance(data, dict):
        return None, [Finding("erro", "registry", "registry não é um mapa YAML", f"corrija {path}")]
    return data, [Finding("ok", "registry", str(path))]


def check_registry(path: Path) -> list[Finding]:
    data, findings = load_registry_safe(path)
    if data is None:
        return findings

    raw_engine = data.get("engine_root")
    if not raw_engine:
        findings.append(Finding("erro", "engine_root", "engine_root ausente", "rode akp-init"))
    else:
        p = Path(str(raw_engine)).expanduser()
        if p.is_dir():
            findings.append(Finding("ok", "engine_root", str(p)))
        else:
            findings.append(Finding("erro", "engine_root", f"{p} inexistente",
                                    "akp-config set engine_root <path>"))

    contexts = data.get("contexts") or []
    names = []
    for ctx in contexts:
        name = str(ctx.get("name", "?"))
        names.append(name)
        root = Path(str(ctx.get("context_root", ""))).expanduser()
        if ctx.get("context_root") and root.is_dir():
            findings.append(Finding("ok", f"context:{name}", str(root)))
        else:
            findings.append(Finding("erro", f"context:{name}", f"context_root {root} inexistente",
                                    f"akp-config set context remove {name}"))

    default = data.get("default_context")
    if default:
        if default in names:
            findings.append(Finding("ok", "default_context", str(default)))
        else:
            findings.append(Finding("erro", "default_context",
                                    f"default_context '{default}' não está em contexts[]",
                                    "akp-config set default <nome>"))
    return findings
