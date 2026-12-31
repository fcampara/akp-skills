#!/usr/bin/env python3
"""Baixa as fontes de terceiros do catálogo no commit fixado e confere as que já existem.

Cada fonte de skills/catalog.yml usada por uma skill externa vira
~/.akp/vendor/<org__repo>/: checkout destacado no `ref` de sources.<id>, só com as
pastas das skills daquela fonte (sparse checkout). Nada do upstream é executado.

Estado por fonte:
  ok         HEAD = pin
  baixar     pasta não existe (--apply clona)
  VERSÃO     HEAD diferente do pin (--apply volta para o pin)
  ALTERADO   arquivo mudado à mão na pasta: não mexe, revisar
  SEM GIT    pasta sem .git (cópia): não mexe, apagar e baixar de novo
Por skill:
  FALTA SKILL   o path não tem SKILL.md no pin
  FORA DO SPARSE  existe no pin mas a pasta não foi baixada (skill nova numa fonte
                já baixada); --apply atualiza o sparse checkout
  AVISO scripts a skill traz código executável; some com `scripts_reviewed: <ref>`
                na linha da skill no catálogo (vale só para aquele pin)
Fonte em sources sem skill externa nem fork que a use: aviso "fonte sem uso".

Uso:
  vendor_sync.py --engine E [--vendor ~/.akp/vendor] [--apply] [--json]
  --url-template 'https://github.com/{repo}.git'   (testes: file:///tmp/x/{repo})
Saída 1 se sobrar fonte fora do pin, skill faltando ou erro de git.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

SCRIPT_EXT = {".sh", ".bash", ".py", ".js", ".mjs", ".cjs", ".ts", ".ps1", ".cmd", ".bat", ".rb", ".pl"}
BAD = ("baixar", "VERSÃO", "ALTERADO", "SEM GIT", "ERRO")


def git(*args: str, cwd: Path | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        msg = (r.stderr or r.stdout).strip()
        raise RuntimeError(msg.splitlines()[-1] if msg else "git falhou")
    return r.stdout.strip()


def load(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else {}


def vendor_dir(vendor: Path, repo: str) -> Path:
    return vendor / repo.replace("/", "__")


def plan(engine: Path, vendor: Path) -> tuple[list[dict], list[str]]:
    """Fontes em uso (com as skills de cada uma) e chaves de sources sem uso."""
    cat = load(engine / "skills" / "catalog.yml")
    sources = cat.get("sources") or {}
    used: dict[str, dict] = {}
    forked = {str(s.get("forked_from", "")).partition("@")[0] for s in cat.get("skills", [])}
    for s in cat.get("skills", []):
        if s.get("kind") != "external" or s.get("status") == "planned":
            continue
        key = s["source"]
        src = sources[key]
        e = used.setdefault(key, {"key": key, "repo": src["repo"], "ref": str(src.get("ref", "")),
                                  "dir": vendor_dir(vendor, src["repo"]), "skills": []})
        e["skills"].append({"id": s["id"], "path": s.get("path") or f"skills/{s['id']}",
                            "scripts_reviewed": str(s.get("scripts_reviewed", ""))})
    unused = sorted(k for k, v in sources.items() if k not in used and v.get("repo") not in forked)
    return list(used.values()), unused


def pin_state(d: Path, ref: str) -> str:
    if not d.exists():
        return "baixar"
    if not (d / ".git").exists():
        return "SEM GIT"
    try:
        if git("status", "--porcelain", cwd=d):
            return "ALTERADO"
        head = git("rev-parse", "HEAD", cwd=d)
        try:
            want = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=d)
        except RuntimeError:
            return "VERSÃO"
        return "ok" if head == want else "VERSÃO"
    except RuntimeError:
        return "ERRO"


def fetch(e: dict, url_tpl: str) -> None:
    d: Path = e["dir"]
    if not d.exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        git("clone", "--filter=blob:none", "--no-checkout", "--quiet", url_tpl.format(repo=e["repo"]), str(d))
    elif not in_repo(d, e["ref"]):
        git("fetch", "--quiet", "origin", cwd=d)
    # sempre: a lista de pastas muda quando o catálogo ganha skill da mesma fonte
    git("sparse-checkout", "set", "--no-cone", *[f"/{s['path'].strip('/')}/" for s in e["skills"]], cwd=d)
    git("checkout", "--quiet", "--detach", e["ref"], cwd=d)


def in_repo(d: Path, ref: str) -> bool:
    try:
        git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=d)
        return True
    except RuntimeError:
        return False


def in_pin(d: Path, ref: str, path: str) -> bool:
    try:
        git("cat-file", "-e", f"{ref}:{path.strip('/')}/SKILL.md", cwd=d)
        return True
    except RuntimeError:
        return False


def scripts_in(folder: Path) -> list[str]:
    out = []
    for f in sorted(folder.rglob("*")):
        if not f.is_file() or ".git" in f.parts:
            continue
        if f.suffix.lower() in SCRIPT_EXT or (os.name != "nt" and os.access(f, os.X_OK)):
            out.append(f.relative_to(folder).as_posix())
    return out


def run(engine: Path, vendor: Path, apply: bool, url_tpl: str) -> dict:
    entries, unused = plan(engine, vendor)
    report = {"sources": [], "unused": unused}
    for e in entries:
        st = pin_state(e["dir"], e["ref"])
        item = {"key": e["key"], "repo": e["repo"], "ref": e["ref"], "dir": e["dir"].as_posix(),
                "state": st, "skills": []}
        if apply and st in ("baixar", "VERSÃO"):
            try:
                fetch(e, url_tpl)
                item["state"] = pin_state(e["dir"], e["ref"])
                item["done"] = "baixado" if st == "baixar" else "voltou ao pin"
            except RuntimeError as exc:
                item["state"], item["error"] = "ERRO", str(exc)
        elif apply and st == "ok" and any(not (e["dir"] / s["path"] / "SKILL.md").is_file() for s in e["skills"]):
            try:
                fetch(e, url_tpl)
                item["state"] = pin_state(e["dir"], e["ref"])
                item["done"] = "pastas atualizadas"
            except RuntimeError as exc:
                item["state"], item["error"] = "ERRO", str(exc)
        if item["state"] == "ok":
            for s in e["skills"]:
                folder = e["dir"] / s["path"]
                sk = {"id": s["id"], "path": s["path"], "ok": (folder / "SKILL.md").is_file()}
                if not sk["ok"]:
                    sk["in_pin"] = in_pin(e["dir"], e["ref"], s["path"])
                found = scripts_in(folder) if sk["ok"] else []
                if found and s["scripts_reviewed"] != e["ref"]:
                    sk["scripts"] = found
                item["skills"].append(sk)
        report["sources"].append(item)
    report["ok"] = all(s["state"] == "ok" and all(k["ok"] for k in s["skills"]) for s in report["sources"])
    return report


def to_text(rep: dict, apply: bool) -> str:
    lines = []
    for s in rep["sources"]:
        extra = f" ({s['done']})" if s.get("done") else ""
        err = f": {s['error']}" if s.get("error") else ""
        lines.append(f"{s['state']:<9} {s['key']:<12} {s['repo']}@{s['ref']} -> {s['dir']}{extra}{err}")
        for k in s["skills"]:
            if not k["ok"] and k.get("in_pin"):
                lines.append(f"  FORA DO SPARSE {k['id']}: {k['path']} existe no pin mas não foi baixada "
                             f"(--apply inclui)")
            elif not k["ok"]:
                lines.append(f"  FALTA SKILL {k['id']}: {k['path']}/SKILL.md não existe no pin")
            if k.get("scripts"):
                shown = ", ".join(k["scripts"][:5]) + (" ..." if len(k["scripts"]) > 5 else "")
                lines.append(f"  AVISO scripts {k['id']}: {len(k['scripts'])} arquivo(s) de código ({shown}); "
                             f"revisar e marcar scripts_reviewed: {s['ref']}")
    for k in rep["unused"]:
        lines.append(f"aviso     fonte sem uso: sources.{k} (nenhuma skill externa nem fork usa)")
    pend = any(s["state"] in ("baixar", "VERSÃO") or any(k.get("in_pin") for k in s["skills"])
               for s in rep["sources"])
    if not apply and pend:
        lines.append("\n(dry-run: nada mudou; rode com --apply)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--vendor", type=Path, default=Path.home() / ".akp" / "vendor")
    ap.add_argument("--url-template", default="https://github.com/{repo}.git")
    ap.add_argument("--apply", action="store_true", help="sem isto, só mostra o plano")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rep = run(a.engine.resolve(), a.vendor, a.apply, a.url_template)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if a.json else to_text(rep, a.apply))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
