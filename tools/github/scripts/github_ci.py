#!/usr/bin/env python3
"""github_ci — GitHub (github.com ou Enterprise), SÓ LEITURA.

Token: --token-file <caminho do GH_TOKEN no cofre> ou env GH_TOKEN.
API: --api <url> ou env GITHUB_API (padrão https://api.github.com).

  status   --repo O/R (--pr N | --ref BRANCH [--sha SHA])
  wait     --repo O/R (--pr N | --ref BRANCH [--sha SHA]) [--interval 45] [--max-min 90]
  branches --repo O/R --key CHAVE [--base develop]
  comments --repo O/R --pr N [--grep TEXTO] [--user LOGIN] [--last N]

Saída de status/wait: 0 = success, 1 = falhou, 4 = pendente/outro, 2 = tempo esgotado (wait), 3 = erro.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
BAD = {"failure", "cancelled", "timed_out", "action_required", "startup_failure", "error"}
OK = {"success", "neutral", "skipped"}


def token(a) -> str:
    if a.token_file:
        with open(a.token_file, encoding="utf-8") as fh:
            return fh.read().strip()
    t = os.environ.get("GH_TOKEN", "").strip()
    if not t:
        sys.exit("Sem token: passe --token-file <cofre>/GH_TOKEN ou defina GH_TOKEN.")
    return t


class GH:
    def __init__(self, tok: str, api: str = API, timeout: int = 60):
        self.tok, self.api, self.timeout = tok, api.rstrip("/"), timeout

    def get(self, path: str, params: dict | None = None):
        qs = ("?" + urllib.parse.urlencode(params)) if params else ""
        req = urllib.request.Request(
            f"{self.api}{path}{qs}",
            headers={"Authorization": f"Bearer {self.tok}", "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "akp-github-ci"},
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read() or b"null")
            except urllib.error.HTTPError as e:
                if e.code in (500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                if e.code in (401, 403, 404):
                    sys.exit(f"Erro de API {e.code} em {path} (token sem acesso, expirado ou recurso inexistente).")
                sys.exit(f"Erro de API {e.code} em {path}")
            except urllib.error.URLError as e:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                sys.exit(f"Erro de rede: {e.reason}")

    def paged(self, path: str, params: dict | None = None, key: str | None = None, max_pages: int = 5):
        out: list = []
        for page in range(1, max_pages + 1):
            d = self.get(path, dict(params or {}, per_page=100, page=page))
            items = d.get(key, []) if key else d
            out += items
            if len(items) < 100:
                break
        return out


def resolve_sha(gh: GH, a) -> tuple[str, str]:
    if a.pr:
        pr = gh.get(f"/repos/{a.repo}/pulls/{a.pr}")
        return pr["head"]["sha"], f"PR #{a.pr} ({pr['head']['ref']} -> {pr['base']['ref']}, {pr['state']})"
    if a.sha:
        return a.sha, f"{a.ref or ''}@{a.sha[:8]}"
    if not a.ref:
        sys.exit("Informe --pr, --ref ou --sha.")
    c = gh.get(f"/repos/{a.repo}/commits/{urllib.parse.quote(a.ref, safe='')}")
    return c["sha"], f"{a.ref}@{c['sha'][:8]}"


def snapshot(gh: GH, repo: str, sha: str) -> dict:
    runs = gh.get(f"/repos/{repo}/commits/{sha}/check-runs", {"per_page": 100}).get("check_runs", [])
    statuses = gh.get(f"/repos/{repo}/commits/{sha}/status").get("statuses", [])
    checks = [{"name": r["name"], "state": r["conclusion"] or r["status"], "url": r.get("html_url"),
               "summary": ((r.get("output") or {}).get("title") or "")} for r in runs]
    checks += [{"name": s["context"], "state": s["state"], "url": s.get("target_url"),
                "summary": s.get("description") or ""} for s in statuses]
    bad = [c for c in checks if c["state"] in BAD]
    pend = [c for c in checks if c["state"] not in OK and c["state"] not in BAD]
    overall = "failed" if bad else "pending" if pend or not checks else "success"
    return {"sha": sha, "overall": overall, "checks": checks, "failed": bad, "pending": pend}


def print_status(label: str, snap: dict) -> int:
    print(f"{label} | {snap['overall']} | {len(snap['checks'])} checks")
    for c in snap["checks"]:
        extra = f" {c['url']}" if c["state"] in BAD and c["url"] else ""
        print(f"  - {c['name']}: {c['state']}{extra}")
    return {"success": 0, "failed": 1}.get(snap["overall"], 4)


def cmd_status(a, gh):
    sha, label = resolve_sha(gh, a)
    return print_status(label, snapshot(gh, a.repo, sha))


def cmd_wait(a, gh):
    deadline = time.time() + a.max_min * 60
    while True:
        sha, label = resolve_sha(gh, a)  # re-resolve: push novo muda o SHA
        snap = snapshot(gh, a.repo, sha)
        if snap["overall"] != "pending":
            return print_status(label, snap)
        if time.time() > deadline:
            print_status(label, snap)
            print("Tempo esgotado.")
            return 2
        time.sleep(a.interval)


def cmd_branches(a, gh):
    base = a.base or gh.get(f"/repos/{a.repo}")["default_branch"]
    key = a.key.lower()
    brs = [b for b in gh.paged(f"/repos/{a.repo}/branches") if key in b["name"].lower()]
    prs = [p for p in gh.paged(f"/repos/{a.repo}/pulls", {"state": "open"})
           if key in (p["title"] + p["head"]["ref"]).lower()]
    print(f"base: {base}")
    for b in brs:
        cmp = gh.get(f"/repos/{a.repo}/compare/{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(b['name'], safe='')}")
        print(f"  branch {b['name']}: {cmp['ahead_by']} commits fora de {base}")
    for p in prs:
        print(f"  PR #{p['number']} {p['title']} ({p['head']['ref']} -> {p['base']['ref']})")
    if not brs and not prs:
        print("  nada com essa chave")
    return 0


def cmd_comments(a, gh):
    items = gh.paged(f"/repos/{a.repo}/issues/{a.pr}/comments")
    if a.user:
        items = [c for c in items if c["user"]["login"].lower() == a.user.lower()]
    if a.grep:
        items = [c for c in items if re.search(a.grep, c["body"], re.I)]
    for c in items[-a.last:]:
        print(f"--- {c['user']['login']} {c['created_at']} {c['html_url']}\n{c['body']}")
    return 0 if items else 4


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token-file")
    p.add_argument("--api", default=os.environ.get("GITHUB_API", API))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("status", "wait"):
        s = sub.add_parser(name)
        s.add_argument("--repo", required=True)
        s.add_argument("--pr", type=int)
        s.add_argument("--ref")
        s.add_argument("--sha")
        if name == "wait":
            s.add_argument("--interval", type=int, default=45)
            s.add_argument("--max-min", type=int, default=90)
    s = sub.add_parser("branches")
    s.add_argument("--repo", required=True)
    s.add_argument("--key", required=True)
    s.add_argument("--base")
    s = sub.add_parser("comments")
    s.add_argument("--repo", required=True)
    s.add_argument("--pr", type=int, required=True)
    s.add_argument("--grep")
    s.add_argument("--user")
    s.add_argument("--last", type=int, default=5)
    a = p.parse_args()
    gh = GH(token(a), a.api)
    return {"status": cmd_status, "wait": cmd_wait, "branches": cmd_branches, "comments": cmd_comments}[a.cmd](a, gh)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(3)
        raise
