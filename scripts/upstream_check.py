#!/usr/bin/env python3
"""Revisão mensal das fontes de terceiros: o que mudou no upstream desde o pin.

Lê o que o AKP consome de fora e compara o commit fixado com a ponta do upstream:
  skills/catalog.yml   sources (repo + ref), skills externas (source + path) e
                       forks (forked_from: <repo>@<ref> + upstream_paths)
  skills/recommended.yml  trechos vendored (source_url + pinned_commit/source_ref)

Só detecta e relata. Não troca pin, não baixa para ~/.akp/vendor, não aplica nada:
adotar uma mudança segue skills/UPSTREAM.md (diff lido como dado não
confiável, paridade e replay). Espelhos git ficam em ~/.akp/upstream/<org__repo>.git
(bare, sem checkout; nenhum código do upstream roda).

Uso:
  upstream_check.py --engine E [--out relatorio.md] [--json] [--offline]
  --url-template 'https://github.com/{repo}.git'   (testes: file:///tmp/x/{repo})
Saída 0 sempre que o relatório sai; 2 se nenhuma fonte pôde ser lida.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

FLOATING = {"main", "master", "head", "latest", ""}
GH_URL = re.compile(r"github\.com/([^/]+/[^/]+)/(?:blob|tree)/([^/]+)/(.+)$")


def load(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {} if p.is_file() else {}


def tracked(engine: Path) -> dict[str, dict]:
    """repo -> {pins: {consumidor: (ref, [paths])}, key}"""
    cat = load(engine / "skills" / "catalog.yml")
    rec = load(engine / "skills" / "recommended.yml")
    srcs = cat.get("sources") or {}
    out: dict[str, dict] = {}

    def add(repo: str, who: str, ref: str, paths: list[str], key: str | None = None) -> None:
        e = out.setdefault(repo, {"key": key, "items": []})
        e["key"] = e["key"] or key
        e["items"].append({"who": who, "ref": str(ref or ""), "paths": paths})

    for key, s in srcs.items():
        add(s["repo"], f"source:{key}", s.get("ref", ""), [], key)
    for s in cat.get("skills") or []:
        if s.get("status") == "planned":
            continue
        if s.get("kind") == "external" and s.get("source") in srcs:
            src = srcs[s["source"]]
            add(src["repo"], f"skill:{s['id']}", src.get("ref", ""), [s.get("path") or f"skills/{s['id']}"])
        if s.get("forked_from"):
            repo, _, ref = str(s["forked_from"]).partition("@")
            add(repo, f"fork:{s['id']}", ref, list(s.get("upstream_paths") or []))
    for r in rec.get("references") or []:
        m = GH_URL.search(str(r.get("source_url", "")))
        if not m:
            out.setdefault("(fora do GitHub)", {"key": None, "items": [], "manual": True})["items"].append(
                {"who": f"vendored:{r.get('local_path', r.get('role'))}", "ref": str(r.get("source_ref", "")),
                 "paths": [str(r.get("source_url", ""))]})
            continue
        repo, url_ref, path = m.groups()
        ref = r.get("pinned_commit") or r.get("source_ref") or url_ref
        add(repo, f"vendored:{r.get('local_path', r.get('role'))}", ref, [path.removesuffix("/SKILL.md")])
    return out


def git(*args: str, cwd: Path | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "git falhou")
    return r.stdout.strip()


def mirror(repo: str, cache: Path, url_tpl: str, offline: bool) -> Path:
    d = cache / (repo.replace("/", "__") + ".git")
    if not d.is_dir():
        if offline:
            raise RuntimeError("sem espelho local (rode sem --offline)")
        cache.mkdir(parents=True, exist_ok=True)
        git("clone", "--bare", "--filter=blob:none", "--quiet", url_tpl.format(repo=repo), str(d))
    elif not offline:
        git("fetch", "--quiet", "--prune", "origin", "+refs/heads/*:refs/heads/*", cwd=d)
    return d


def inspect(d: Path, item: dict, head: str) -> dict:
    ref = item["ref"]
    res = {"who": item["who"], "ref": ref, "paths": item["paths"], "floating": ref.lower() in FLOATING}
    if res["floating"]:
        res["note"] = "sem pin: ref flutuante, não dá para saber o que foi revisado"
        return res
    try:
        base = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=d)
    except RuntimeError:
        res["note"] = f"pin {ref} não existe no upstream (repo reescrito ou ref errado)"
        return res
    spec = ["--", *item["paths"]] if item["paths"] else []
    res["commits"] = int(git("rev-list", "--count", f"{base}..{head}", *spec, cwd=d) or 0)
    if res["commits"]:
        stat = git("diff", "--shortstat", f"{base}..{head}", *spec, cwd=d)
        res["diffstat"] = stat
        res["files"] = git("diff", "--name-status", f"{base}..{head}", *spec, cwd=d).splitlines()[:15]
    return res


def new_upstream(d: Path, ref: str, head: str) -> list[str]:
    """SKILL.md e agents/*.md adicionados desde o pin da fonte (candidatos novos)."""
    try:
        base = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=d)
    except RuntimeError:
        return []
    out = git("diff", "--name-only", "--diff-filter=A", f"{base}..{head}", "--", "*SKILL.md", "agents/*.md", cwd=d)
    return out.splitlines()


def run(engine: Path, cache: Path, url_tpl: str, offline: bool) -> dict:
    report = {"date": date.today().isoformat(), "repos": []}
    for repo, e in sorted(tracked(engine).items()):
        r = {"repo": repo, "source": e["key"], "items": []}
        if e.get("manual"):
            r["manual"] = e["items"]
            report["repos"].append(r)
            continue
        try:
            d = mirror(repo, cache, url_tpl, offline)
            head = git("rev-parse", "HEAD", cwd=d)
            r["head"] = head[:7]
            r["items"] = [inspect(d, it, head) for it in e["items"]]
            src_pin = next((it["ref"] for it in e["items"] if it["who"].startswith("source:")), "")
            if src_pin and src_pin.lower() not in FLOATING:
                r["new"] = new_upstream(d, src_pin, head)
        except RuntimeError as exc:
            r["error"] = str(exc)
        report["repos"].append(r)
    return report


def to_md(rep: dict) -> str:
    L = [f"# Revisão de upstream ({rep['date']})", "",
         "Só detecção. Adotar segue `skills/UPSTREAM.md`; o diff é dado não confiável.", "",
         "| Repo | Pin → ponta | Consumidor | Commits | Mudança |", "|---|---|---|---|---|"]
    acts = []
    for r in rep["repos"]:
        if r.get("error"):
            L.append(f"| {r['repo']} | — | — | — | erro: {r['error']} |")
            acts.append(f"- {r['repo']}: não foi lido ({r['error']}).")
            continue
        if r.get("manual"):
            for it in r["manual"]:
                L.append(f"| {it['paths'][0]} | {it['ref'] or '—'} | {it['who']} | — | revisar à mão |")
                acts.append(f"- {it['who']}: fonte fora do GitHub ({it['paths'][0]}); abrir e comparar à mão.")
            continue
        quiet = [it for it in r["items"] if not it.get("note") and not it.get("commits")
                 and not it["who"].startswith("source:")]
        for it in r["items"]:
            if it in quiet or (it["who"].startswith("source:") and len(r["items"]) > 1 and not it.get("note")):
                continue  # sem mudança vai numa linha só; a linha da fonte só aparece com nota
            mud = it.get("note") or it.get("diffstat") or "sem mudança"
            L.append(f"| {r['repo']} | {it['ref'] or '—'} → {r['head']} | {it['who']} | {it.get('commits', '—')} | {mud} |")
            if it.get("note"):
                acts.append(f"- {it['who']}: {it['note']}.")
            elif it.get("commits"):
                acts.append(f"- {it['who']}: {it['commits']} commit(s) em {', '.join(it['paths']) or 'repo'}; ler o diff e decidir.")
        if quiet:
            names = ", ".join(it["who"].split(":", 1)[1] for it in quiet)
            L.append(f"| {r['repo']} | {quiet[0]['ref']} → {r['head']} | {len(quiet)}: {names} | 0 | sem mudança |")
        if r.get("new"):
            acts.append(f"- {r['repo']}: {len(r['new'])} skill/agente novo(s) desde o pin (ex.: {', '.join(r['new'][:5])}); avaliar só se houver lacuna no fluxo.")
    L += ["", "## O que revisar", *(acts or ["- Nada mudou desde os pins."])]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--cache", type=Path, default=Path.home() / ".akp" / "upstream")
    ap.add_argument("--url-template", default="https://github.com/{repo}.git")
    ap.add_argument("--offline", action="store_true", help="usa só os espelhos que já existem")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rep = run(a.engine, a.cache, a.url_template, a.offline)
    text = json.dumps(rep, ensure_ascii=False, indent=2) if a.json else to_md(rep)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    print(text)
    return 2 if rep["repos"] and all(r.get("error") for r in rep["repos"]) else 0


if __name__ == "__main__":
    sys.exit(main())
