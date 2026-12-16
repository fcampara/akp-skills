#!/usr/bin/env python3
"""ai_reviews — lê a revisão das ferramentas de IA (categoria `review`) num PR. SÓ LEITURA.

  ai_reviews.py --repo O/R --pr N [--sha SHA] [--token-file F] --reviewers 'login[=regex],...'

Por revisor imprime: veredito (BLOQUEIA | OK | ESPERANDO | DESATUALIZADA), estado, commit,
link, resumo da revisão e comentários em linha (arquivo:linha — texto). Achado é insumo:
verificar no código antes de virar tarefa. Exit 0 se rodou; 3 = erro de uso/API.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import sys

_gh = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "github", "scripts", "github_ci.py")
_spec = importlib.util.spec_from_file_location("github_ci", _gh)
gci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gci)


def one(s: str, n: int = 300) -> str:
    return " ".join((s or "").split())[:n]


def verdict(reviews: list[dict], spec: str, sha: str) -> tuple[str, dict | None]:
    bot, _, block = spec.partition("=")
    mine = [r for r in reviews if ((r.get("user") or {}).get("login") or "").lower() == bot.lower()]
    if not mine:
        return "ESPERANDO", None
    last = mine[-1]
    if sha and last.get("commit_id") and last["commit_id"] != sha:
        return "DESATUALIZADA", last
    if last.get("state") == "CHANGES_REQUESTED" or (block and re.search(block, last.get("body") or "", re.I)):
        return "BLOQUEIA", last
    return "OK", last


def report(gh, repo: str, pr: int, sha: str, specs: list[str]) -> list[str]:
    if not sha:
        sha = gh.get(f"/repos/{repo}/pulls/{pr}")["head"]["sha"]
    reviews = gh.paged(f"/repos/{repo}/pulls/{pr}/reviews")
    inline = gh.paged(f"/repos/{repo}/pulls/{pr}/comments")
    out = []
    for spec in specs:
        bot = spec.partition("=")[0]
        v, last = verdict(reviews, spec, sha)
        out.append(f"{bot}: {v} (PR #{pr}, head {sha[:9]})")
        if last:
            out.append(f"  estado={last.get('state')} commit={(last.get('commit_id') or '')[:9]} {last.get('html_url') or ''}")
            out.append(f"  resumo: {one(last.get('body'), 600)}")
        mine = [c for c in inline if ((c.get("user") or {}).get("login") or "").lower() == bot.lower()
                and (not sha or c.get("commit_id") == sha or c.get("original_commit_id") == sha)]
        for c in mine:
            out.append(f"  - {c.get('path')}:{c.get('line') or c.get('original_line')} — {one(c.get('body'))}")
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token-file")
    p.add_argument("--api", default=os.environ.get("GITHUB_API", gci.API))
    p.add_argument("--repo", required=True)
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--sha", default="")
    p.add_argument("--reviewers", required=True)
    a = p.parse_args()
    gh = gci.GH(gci.token(a), a.api)
    specs = [x.strip() for x in a.reviewers.split(",") if x.strip()]
    print("\n".join(report(gh, a.repo, a.pr, a.sha, specs)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(3)
        raise
