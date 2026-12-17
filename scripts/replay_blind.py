#!/usr/bin/env python3
"""Comparação às cegas para o replay (flows/replay.md, passo 3).

pack:   copia as saídas para <dir>/cego/<id>.md com ids anônimos e embaralhados e grava o mapa
        em <dir>/.mapa.json (o juiz recebe só cego/ e o CASO.md, nunca o mapa).
reveal: lê o mapa e diz de qual versão veio o id escolhido.

Uso:
  replay_blind.py pack   --dir D base=saida-base.md inv=saida-inv.md dom=saida-dom.md [--seed N]
  replay_blind.py reveal --dir D --choice <id>
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from pathlib import Path

IDS = ["c-azul", "c-verde", "c-ambar", "c-cinza", "c-roxo", "c-coral"]


def pack(d: Path, pairs: list[str], seed: int | None) -> dict:
    versions = []
    for item in pairs:
        label, sep, path = item.partition("=")
        if not sep or not Path(path).is_file():
            raise SystemExit(f"argumento inválido ou arquivo ausente: {item}")
        versions.append((label, Path(path)))
    if len(versions) > len(IDS):
        raise SystemExit(f"no máximo {len(IDS)} versões")
    rng = random.Random(seed)
    ids = IDS[: len(versions)]
    rng.shuffle(ids)
    blind = d / "cego"
    if blind.exists():
        shutil.rmtree(blind)
    blind.mkdir(parents=True)
    mapa = {}
    for (label, path), anon in zip(versions, ids):
        shutil.copyfile(path, blind / f"{anon}.md")
        mapa[anon] = label
    (d / ".mapa.json").write_text(json.dumps(mapa, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"cego": sorted(p.name for p in blind.iterdir())}


def reveal(d: Path, choice: str) -> dict:
    mapa = json.loads((d / ".mapa.json").read_text(encoding="utf-8"))
    if choice not in mapa:
        raise SystemExit(f"id desconhecido: {choice}")
    return {"escolhido": choice, "versao": mapa[choice], "mapa": mapa}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("versions", nargs="+")
    r = sub.add_parser("reveal")
    r.add_argument("--dir", type=Path, required=True)
    r.add_argument("--choice", required=True)
    a = ap.parse_args(argv)
    out = pack(a.dir, a.versions, a.seed) if a.cmd == "pack" else reveal(a.dir, a.choice)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
