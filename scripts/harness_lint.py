#!/usr/bin/env python3
"""Valida um arquivo de regras de agente (AGENTS.md, ROLE.md, standard): todo caminho citado existe.

Inspirado na validação do Harness² (google-research/harness2): componente citado que não existe
é regra morta; o agente tenta abrir e perde turno. flows/melhoria-continua.md, item 9.

Confere caminhos entre crases que parecem arquivo ou pasta do AKP:
  - absolutos com unidade (C:/..., /c/...); caminho de URL (/api/...) fica de fora
  - com placeholder: {engine_root}/..., {context_root}/...
  - relativos ao engine: roles/, tools/, flows/, skills/, scripts/, hooks/, templates/
Ignora o que tem curinga ou placeholder sem valor (<KEY>, <repo>, *, ...).

Uso:
  harness_lint.py ARQUIVO.md [...] [--engine E] [--context C] [--json]
Saída 1 se algum caminho não existe.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CODE = re.compile(r"`([^`\n]+)`")
ENGINE_DIRS = ("roles/", "tools/", "flows/", "skills/", "scripts/", "hooks/", "templates/")
# .json fica de fora: costuma ser estado gerado em execução (ex.: scripts/quadro-estado.json)
FILE_EXT = re.compile(r"\.(md|py|sh|ya?ml|cmd|ts|js)$", re.I)
WILDCARD = re.compile(r"[<>*?|]|\{(?!engine_root\}|context_root\})[^}]*\}")


def candidates(text: str):
    in_fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for m in CODE.finditer(line):
            raw = m.group(1).strip()
            if " " in raw or WILDCARD.search(raw):
                continue
            yield n, raw


def resolve(raw: str, engine: Path, context: Path | None) -> Path | None:
    p = raw.replace("\\", "/").rstrip("/")
    if "{context_root}" in p and context is None:
        return None
    if p.startswith(("{engine_root}", "{context_root}")):
        # o placeholder vira caminho absoluto do SO (POSIX no Linux/WSL, C:/ no Windows)
        p = p.replace("{engine_root}", engine.as_posix())
        return Path(p.replace("{context_root}", context.as_posix() if context else ""))
    p = p.replace("{engine_root}", engine.as_posix())
    if "{context_root}" in p:
        p = p.replace("{context_root}", context.as_posix())
    p = re.sub(r"^/([a-zA-Z])/", lambda m: f"{m.group(1).upper()}:/", p)
    if re.match(r"^[A-Za-z]:/", p):
        return Path(p)
    if p.startswith(ENGINE_DIRS) and (FILE_EXT.search(p) or raw.endswith("/")):
        return engine / p
    return None


def lint(path: Path, engine: Path, context: Path | None) -> list[dict]:
    problems = []
    seen = set()
    for line, raw in candidates(path.read_text(encoding="utf-8", errors="replace")):
        target = resolve(raw, engine, context)
        if target is None or (raw, line) in seen:
            continue
        seen.add((raw, line))
        local = path.parent / raw
        if not target.exists() and not local.exists():
            problems.append({"file": str(path), "line": line, "ref": raw, "resolved": target.as_posix()})
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--engine", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--context", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    problems = []
    for f in a.files:
        problems += lint(f, a.engine, a.context)
    if a.json:
        print(json.dumps({"ok": not problems, "missing": problems}, ensure_ascii=False, indent=2))
    else:
        for p in problems:
            print(f"{p['file']}:{p['line']}: caminho não existe: {p['ref']}")
        print("ok" if not problems else f"{len(problems)} caminho(s) sem destino")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
