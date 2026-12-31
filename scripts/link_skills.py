#!/usr/bin/env python3
"""Liga as skills do AKP num lugar só e aponta cada ferramenta para ele.

Hub: ~/.akp/skills/<id>  →  link para a fonte
  core     {engine_root}/skills/<id>
  context  {context_root}/.akp/skills/<id>
  external ~/.akp/vendor/<source>/<path> (baixado à parte, com ok)

Ferramentas, cada entrada é link para o hub:
  claude   ~/.claude/skills/<id>
  cursor   ~/.cursor/skills/<id>
  agents   ~/.agents/skills/<id>          (Codex, Copilot, skills.sh)
  openbot  ~/OpenBot/Agents/<agente>/.claude/skills/<id>   (só as do papel)

Externa fora do commit fixado no catálogo (ou pasta sem git) sai como VERSÃO
e conta como falha: baixar ou corrigir com scripts/vendor_sync.py.
Padrão é --dry-run: mostra o plano. Pasta real (cópia) no lugar de um link
só é trocada com --replace-copies, e vai antes para ~/.akp/backup/<data>/.
No Windows usa symlink; sem permissão, cai para junction (mklink /J).
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vendor_sync  # noqa: E402

HOME = Path.home()
HUB = HOME / ".akp" / "skills"
HARNESS = {
    "claude": HOME / ".claude" / "skills",
    "cursor": HOME / ".cursor" / "skills",
    "agents": HOME / ".agents" / "skills",
}


def load(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else {}


def sources(engine: Path, context: Path | None) -> dict[str, Path]:
    cat = load(engine / "skills" / "catalog.yml")
    out: dict[str, Path] = {}
    for s in cat.get("skills", []):
        if s.get("status") == "planned":
            continue
        if s["kind"] in ("core", "process"):
            out[s["id"]] = engine / "skills" / s["id"]
        elif s["kind"] == "external":
            src = cat["sources"][s["source"]]["repo"].replace("/", "__")
            out[s["id"]] = HOME / ".akp" / "vendor" / src / s.get("path", f"skills/{s['id']}")
    if context:
        cdir = context / (load(context / ".akp" / "profile.yml").get("skills", {}).get("context_dir") or ".akp/skills")
        for d in sorted(cdir.glob("*/SKILL.md")) if cdir.is_dir() else []:
            out[d.parent.name] = d.parent
    return out


def pin_problems(engine: Path, vendor: Path) -> dict[str, str]:
    """id da skill externa -> linha VERSÃO quando a pasta da fonte não está no pin."""
    out: dict[str, str] = {}
    entries, _ = vendor_sync.plan(engine, vendor)
    for e in entries:
        st = vendor_sync.pin_state(e["dir"], e["ref"])
        if st in ("ok", "baixar"):  # baixar já aparece como FALTA FONTE
            continue
        for s in e["skills"]:
            out[s["id"]] = (f"VERSÃO       {s['id']}: {e['dir']} {st}, catálogo pede {e['repo']}@{e['ref']} "
                            f"(scripts/vendor_sync.py --apply)")
    return out


def role_skills(engine: Path, context: Path | None, role: str) -> set[str]:
    cat = load(engine / "skills" / "catalog.yml")
    prof = load(context / ".akp" / "profile.yml") if context else {}
    sk = prof.get("skills") or {}
    ids = {s["id"] for s in cat.get("skills", [])
           if s.get("status") != "planned" and ("*" in s["roles"] or role in s["roles"])}
    extra = sk.get("extra") or {}
    ids |= set(extra.get("*", [])) | set(extra.get(role, []))
    return ids - set(sk.get("disabled") or [])


def is_link(p: Path) -> bool:
    if p.is_symlink():
        return True
    try:  # junction no Windows
        return bool(os.readlink(p))
    except (OSError, ValueError):
        return False


def make_link(link: Path, target: Path) -> str:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(target, link, target_is_directory=True)
        return "symlink"
    except OSError:
        if os.name != "nt":
            raise
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       check=True, capture_output=True)
        return "junction"


def plan_entry(link: Path, target: Path, apply: bool, replace: bool, backup: Path,
               real: Path | None = None) -> str:
    if not (real or target).exists():
        return f"FALTA FONTE  {link.name}: {target}"
    if is_link(link):
        cur = Path(os.path.realpath(link))
        if cur == Path(os.path.realpath(target)):
            return f"ok           {link}"
        if apply:
            link.unlink() if link.is_symlink() else os.rmdir(link)
            return f"relinkado    {link} -> {target} ({make_link(link, target)})"
        return f"relinkar     {link} (hoje -> {cur})"
    if link.exists():
        if not replace:
            return f"CÓPIA        {link} (use --replace-copies; vai para backup)"
        if apply:
            backup.mkdir(parents=True, exist_ok=True)
            shutil.move(str(link), str(backup / f"{link.parent.parent.name}-{link.name}"))
            return f"trocado      {link} -> {target} ({make_link(link, target)}); backup em {backup}"
        return f"trocar cópia {link}"
    if apply:
        return f"criado       {link} -> {target} ({make_link(link, target)})"
    return f"criar        {link}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--engine", type=Path, required=True)
    ap.add_argument("--context", type=Path)
    ap.add_argument("--harness", default="claude,cursor,agents",
                    help="lista: claude,cursor,agents (openbot vem de --openbot-agent)")
    ap.add_argument("--openbot-agent", action="append", default=[], metavar="PAPEL=PASTA",
                    help="pasta do agente OpenBot e o papel dele; repetível")
    ap.add_argument("--apply", action="store_true", help="sem isto, só mostra o plano")
    ap.add_argument("--replace-copies", action="store_true")
    a = ap.parse_args()

    src = sources(a.engine.resolve(), a.context.resolve() if a.context else None)
    backup = HOME / ".akp" / "backup" / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    pins = pin_problems(a.engine.resolve(), HOME / ".akp" / "vendor")
    lines = ["# hub"]
    for sid, path in sorted(src.items()):
        if sid in pins:
            lines.append(pins[sid])
        lines.append(plan_entry(HUB / sid, path, a.apply, a.replace_copies, backup))
    for h in [x.strip() for x in a.harness.split(",") if x.strip()]:
        lines.append(f"# {h}")
        for sid in sorted(src):
            lines.append(plan_entry(HARNESS[h] / sid, HUB / sid, a.apply, a.replace_copies, backup, src[sid]))
    for spec in a.openbot_agent:
        role, folder = spec.split("=", 1)
        lines.append(f"# openbot {role}")
        wanted = role_skills(a.engine, a.context, role)
        for sid in sorted(wanted - set(src)):
            lines.append(f"FALTA FONTE  {sid}: pedida para {role} (skills.extra), sem entrada no catálogo "
                         f"nem pasta em skills.context_dir")
        for sid in sorted(wanted & set(src)):
            lines.append(plan_entry(Path(folder) / ".claude" / "skills" / sid, HUB / sid,
                                    a.apply, a.replace_copies, backup, src[sid]))
    print("\n".join(lines))
    if not a.apply:
        print("\n(dry-run: nada mudou; rode com --apply)")
    return 1 if any(x.startswith(("FALTA", "VERSÃO")) for x in lines) else 0


if __name__ == "__main__":
    sys.exit(main())
