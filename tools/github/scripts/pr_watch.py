#!/usr/bin/env python3
"""pr_watch — vigia de PR (GitHub), SÓ LEITURA. Uma passada por execução; o agendamento é da rotina.

Para cada PR aberto do fluxo (chave no título ou na branch), espera pipeline + robôs e
imprime UM lote por PR com o que falhou (para mandar de uma vez ao dev). Anti-repetição:
guarda em --state a última impressão de cada PR; sem mudança → nada.

  pr_watch.py --repo O/R --state arq.json [--token-file F] [--keys DIR-,DEP-]
              [--robots sonar,wiz] [--review-bots 'login[=regex],...'] [--base develop]

--robots     robôs que aparecem como CHECK do PR (esperados pelo nome).
--review-bots revisores de IA que aparecem como REVISOR do PR (ex.: SHIFT, Copilot).
              Formato `login` ou `login=regex`. O veredito vem da última revisão do
              commit atual: CHANGES_REQUESTED, ou texto que casa com a regex = falhou;
              sem revisão ainda = esperando.

Saída (stdout):
  NADA                          nada novo (rotina não notifica)
  FALHOU PR #N <título>         lista de checks falhos (lote)
  PRONTO PR #N <título>         pipeline e robôs verdes: vai à aprovação humana
Exit 0 sempre que a passada rodou; 3 = erro de uso/API.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("github_ci", os.path.join(_here, "github_ci.py"))
gci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gci)


def review_results(reviews: list[dict], bots: list[str], sha: str) -> tuple[list[str], list[dict]]:
    """(revisores sem revisão do commit atual, revisões com pedido de mudança).
    Cada item de `bots` é `login` ou `login=regex` (texto que significa "pedir mudança")."""
    waiting, bad = [], []
    for spec in bots:
        bot, _, block = spec.partition("=")
        mine = [r for r in reviews if ((r.get("user") or {}).get("login") or "").lower() == bot.lower()]
        if not mine:
            waiting.append(bot)
            continue
        last = mine[-1]
        if last.get("commit_id") and last["commit_id"] != sha:
            waiting.append(bot)  # revisão de commit antigo: espera a nova
            continue
        body = last.get("body") or ""
        if last.get("state") == "CHANGES_REQUESTED" or (block and re.search(block, body, re.I)):
            bad.append({"name": f"{bot} review", "state": "failure",
                        "summary": " ".join(body.split())[:200], "url": last.get("html_url")})
    return waiting, bad


def classify(snap: dict, robots: list[str], reviews: list[dict] | None = None,
             review_bots: list[str] | None = None, sha: str = "") -> tuple[str, list[dict]]:
    """Devolve (estado, itens_relevantes): 'falhou' | 'pronto' | 'esperando'."""
    waiting, bad = review_results(reviews or [], review_bots or [], sha)
    if snap["failed"] or bad:
        return "falhou", snap["failed"] + bad
    missing = [r for r in robots if not any(r.lower() in c["name"].lower() for c in snap["checks"])]
    if snap["pending"] or not snap["checks"] or missing or waiting:
        return "esperando", snap["pending"]
    return "pronto", []


def fingerprint(estado: str, sha: str, checks: list[dict]) -> str:
    raw = estado + sha + "|".join(sorted(c["name"] + c["state"] for c in checks))
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


def in_flow(pr: dict, keys: list[str]) -> bool:
    if not keys:
        return True
    txt = f"{pr['title']} {pr['head']['ref']}"
    return any(re.search(re.escape(k), txt, re.I) for k in keys)


def run(gh, repo: str, state_path: str, keys: list[str], robots: list[str], base: str | None,
        review_bots: list[str] | None = None) -> list[str]:
    state: dict = {}
    if os.path.exists(state_path):
        with open(state_path, encoding="utf-8") as fh:
            state = json.load(fh)
    params = {"state": "open"}
    if base:
        params["base"] = base
    prs = [p for p in gh.paged(f"/repos/{repo}/pulls", params) if in_flow(p, keys) and not p.get("draft")]
    out: list[str] = []
    seen = set()
    for pr in prs:
        n = str(pr["number"])
        seen.add(n)
        snap = gci.snapshot(gh, repo, pr["head"]["sha"])
        reviews = gh.paged(f"/repos/{repo}/pulls/{n}/reviews") if review_bots else []
        estado, rel = classify(snap, robots, reviews, review_bots, pr["head"]["sha"])
        if estado == "esperando":
            continue
        fp = fingerprint(estado, pr["head"]["sha"], rel)
        if state.get(n) == fp:
            continue
        state[n] = fp
        head = f"{estado.upper()} PR #{n} {pr['title']} ({pr['html_url']})"
        if estado == "falhou":
            lines = [f"  - {c['name']}: {c['state']} {c.get('summary') or ''} {c.get('url') or ''}".rstrip() for c in rel]
            out.append(head + "\n" + "\n".join(lines))
        else:
            out.append(head)
    state = {k: v for k, v in state.items() if k in seen}  # PR fechado sai do estado
    with open(state_path, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token-file")
    p.add_argument("--api", default=os.environ.get("GITHUB_API", gci.API))
    p.add_argument("--repo", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--keys", default="")
    p.add_argument("--robots", default="")
    p.add_argument("--review-bots", default="")
    p.add_argument("--base")
    a = p.parse_args()
    gh = gci.GH(gci.token(a), a.api)
    split = lambda s: [x.strip() for x in s.split(",") if x.strip()]
    lines = run(gh, a.repo, a.state, split(a.keys), split(a.robots), a.base, split(a.review_bots))
    print("\n".join(lines) if lines else "NADA")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(3)
        raise
