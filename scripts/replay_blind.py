#!/usr/bin/env python3
"""Comparação às cegas para o replay (flows/replay.md, passo 3).

pack:   copia as saídas para <dir>/cego/<id>.md com ids anônimos e embaralhados e grava o mapa
        em <dir>/.mapa.json (o juiz recebe só cego/ e o CASO.md, nunca o mapa).
reveal: lê o mapa e diz de qual versão veio o id escolhido.
pedido: grava <dir>/PEDIDO.md só com o que o probe pode ver (papel e card, "Pedido original",
        "O probe não pode", "Entrada"). "Contraste observado" e "Conta como melhor quando" são a
        resposta: ficam só no CASO.md, que vai ao juiz e nunca ao probe. O probe recebe uma cópia
        de PEDIDO.md + entrada/ numa pasta de nome neutro (a chave do caso também diz a resposta).

Uso:
  replay_blind.py pedido --dir D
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


PROBE_SECTIONS = ("pedido original", "o probe não pode", "entrada")


def pedido(d: Path) -> dict:
    text = (d / "CASO.md").read_text(encoding="utf-8")
    head, *blocks = text.split("\n## ")
    # O título traz a chave do caso e a linha da lição diz o que se espera: ficam fora.
    meta = [ln for ln in head.splitlines() if ln.startswith("- ") and not ln.lower().startswith("- lição")]
    keep = ["# Pedido de replay\n\n" + "\n".join(meta)]
    dropped = []
    for block in blocks:
        title = block.splitlines()[0].strip()
        if title.lower() in PROBE_SECTIONS:
            keep.append("## " + block.rstrip())
        else:
            dropped.append(title)
    if not any(k.splitlines()[0][3:].strip().lower() == "pedido original" for k in keep[1:]):
        raise SystemExit("CASO.md sem a seção 'Pedido original'")
    (d / "PEDIDO.md").write_text("\n\n".join(keep) + "\n", encoding="utf-8")
    return {"pedido": str(d / "PEDIDO.md"), "fora": dropped}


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
    q = sub.add_parser("pedido")
    q.add_argument("--dir", type=Path, required=True)
    r = sub.add_parser("reveal")
    r.add_argument("--dir", type=Path, required=True)
    r.add_argument("--choice", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "pack":
        out = pack(a.dir, a.versions, a.seed)
    elif a.cmd == "pedido":
        out = pedido(a.dir)
    else:
        out = reveal(a.dir, a.choice)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
