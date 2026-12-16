#!/usr/bin/env python3
"""gitlab_ci — GitLab (qualquer instância), SÓ LEITURA.

Tira do agente o polling e a leitura de log: o script espera sozinho e imprime
um resumo curto no fim (repo, pipeline, status, jobs, cauda do log do job que falhou).

Host: --host <host ou URL> ou env GITLAB_HOST (ex.: gitlab.example.com; sem esquema = https).
Token: --token-file <caminho do GITLAB_TOKEN no cofre do agente> ou env GITLAB_TOKEN.

  wait     --project G/repo (--pipeline ID | --mr IID | --ref BRANCH [--sha SHA]) [--interval 45] [--max-min 90] [--log-lines 40]
  status   (mesmos alvos)            um retrato só, sem esperar
  branches --project G/repo --key PROJ-123 [--base develop]
           branches e MRs abertos com a chave e quantos commits cada branch tem fora da base

Saída de `wait`: código 0 = success, 1 = falhou/cancelado, 2 = estourou o tempo, 3 = erro de uso/API.
Rode em segundo plano (run_in_background): o fim do comando acorda o agente.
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

BASE = ""  # definido em main() a partir de --host / GITLAB_HOST
HOST = ""
FINAL = {"success", "failed", "canceled", "skipped"}
BAD = {"failed", "canceled"}


def token(a) -> str:
    if a.token_file:
        with open(a.token_file, encoding="utf-8") as fh:
            return fh.read().strip()
    t = os.environ.get("GITLAB_TOKEN", "").strip()
    if not t:
        sys.exit("Sem token: passe --token-file <cofre>/GITLAB_TOKEN ou defina GITLAB_TOKEN.")
    return t


class GL:
    def __init__(self, tok: str, project: str, timeout: int = 60):
        self.tok, self.timeout = tok, timeout
        self.pid = urllib.parse.quote(project, safe="")

    def get(self, path: str, params: dict | None = None, raw: bool = False):
        qs = ("?" + urllib.parse.urlencode(params)) if params else ""
        url = f"{BASE}{path.replace('{p}', self.pid)}{qs}"
        req = urllib.request.Request(url, headers={"PRIVATE-TOKEN": self.tok, "Accept": "application/json"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    body = r.read()
                    return body.decode("utf-8", "replace") if raw else json.loads(body or b"null")
            except urllib.error.HTTPError as e:
                if e.code in (502, 503, 504) and attempt < 2:
                    time.sleep(5)
                    continue
                sys.stderr.write(f"HTTP {e.code} em {path}: {e.read()[:200]!r}\n")
                raise SystemExit(3)
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < 2:
                    time.sleep(5)
                    continue
                sys.stderr.write(f"Sem conexão com {HOST} ({e}). VPN?\n")
                raise SystemExit(3)


def api_base(host: str | None) -> tuple[str, str]:
    h = (host or os.environ.get("GITLAB_HOST", "")).strip().rstrip("/")
    if not h:
        sys.exit("Sem host: passe --host <host do GitLab> ou defina GITLAB_HOST.")
    if not re.match(r"(?i)^https?://", h):
        h = "https://" + h
    if h.endswith("/api/v4"):
        h = h[: -len("/api/v4")]
    return h + "/api/v4", urllib.parse.urlparse(h).netloc


def mask(t: str) -> str:
    t = re.sub(r"://[^/@\s]+:[^@\s]+@", "://***@", t)
    t = re.sub(r"(?i)\b(basic|bearer)\s+[A-Za-z0-9+/=._-]{8,}", r"\1 ***", t)
    t = re.sub(r"(?i)((pass(word)?|secret|token|apikey|api_key)[\w.-]*\s*[:=]\s*)\S+", r"\1***", t)
    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]|section_(start|end):\d+:\S+", "", t)


def find_pipeline(gl: GL, a) -> dict | None:
    if a.pipeline:
        return gl.get(f"/projects/{{p}}/pipelines/{a.pipeline}")
    if a.mr:
        ps = gl.get(f"/projects/{{p}}/merge_requests/{a.mr}/pipelines", {"per_page": 1})
        return gl.get(f"/projects/{{p}}/pipelines/{ps[0]['id']}") if ps else None
    params = {"ref": a.ref, "per_page": 1, "order_by": "id", "sort": "desc"}
    if a.sha:
        params["sha"] = a.sha
    ps = gl.get("/projects/{p}/pipelines", params)
    return gl.get(f"/projects/{{p}}/pipelines/{ps[0]['id']}") if ps else None


def jobs(gl: GL, pid: int) -> list[dict]:
    out, page = [], 1
    while True:
        js = gl.get(f"/projects/{{p}}/pipelines/{pid}/jobs", {"per_page": 100, "page": page, "include_retried": "false"})
        out += js
        if len(js) < 100:
            return out
        page += 1


def summary(gl: GL, a, p: dict, waited: float | None = None) -> None:
    js = jobs(gl, p["id"])
    print(f"repo={a.project} pipeline={p['id']} ref={p.get('ref')} sha={str(p.get('sha'))[:8]} status={p['status'].upper()}"
          f" duracao={p.get('duration')}s" + (f" esperado={int(waited // 60)}min" if waited is not None else ""))
    print(f"url={p.get('web_url')}")
    stages: dict[str, list[dict]] = {}
    for j in sorted(js, key=lambda j: j["id"]):
        stages.setdefault(j["stage"], []).append(j)
    for st, items in stages.items():
        ok = sum(1 for j in items if j["status"] == "success")
        other = [f"{j['name']}:{j['status']}" for j in items if j["status"] != "success"]
        print(f"  [{st}] {ok}/{len(items)} success" + (" | " + ", ".join(other) if other else ""))
    for j in [j for j in js if j["status"] == "failed" and not j.get("allow_failure")]:
        print(f"-- job FALHOU: {j['name']} ({j['stage']}) {j.get('web_url')} motivo={j.get('failure_reason')}")
        if a.log_lines:
            trace = gl.get(f"/projects/{{p}}/jobs/{j['id']}/trace", raw=True) or ""
            lines = [l for l in mask(trace).splitlines() if l.strip()]
            for l in lines[-a.log_lines:]:
                print("   | " + l[:300])
    manual = [j["name"] for j in js if j["status"] == "manual"]
    if manual:
        print("  manuais pendentes: " + ", ".join(manual))


def cmd_status(a) -> int:
    gl = GL(token(a), a.project)
    p = find_pipeline(gl, a)
    if not p:
        print(f"repo={a.project} sem pipeline para o alvo")
        return 3
    summary(gl, a, p)
    return 0 if p["status"] == "success" else (1 if p["status"] in BAD else 4)


def cmd_wait(a) -> int:
    gl = GL(token(a), a.project)
    t0, p, last = time.time(), None, None
    while time.time() - t0 < a.max_min * 60:
        p = find_pipeline(gl, a)
        if p:
            if p["status"] != last:
                sys.stderr.write(f"{time.strftime('%H:%M:%S')} pipeline {p['id']} {p['status']}\n")
                last = p["status"]
            # pipeline que para em job manual (ex.: deploy manual) conta como fim
            if p["status"] in FINAL or p["status"] == "manual":
                summary(gl, a, p, time.time() - t0)
                return 0 if p["status"] in ("success", "manual") else 1
        time.sleep(a.interval)
    print(f"TIMEOUT {a.max_min}min repo={a.project} ultimo_status={last}")
    if p:
        summary(gl, a, p, time.time() - t0)
    return 2


def cmd_branches(a) -> int:
    gl = GL(token(a), a.project)
    key = a.key.lower()
    brs = [b for b in gl.get("/projects/{p}/repository/branches", {"search": a.key, "per_page": 100}) if key in b["name"].lower()]
    mrs = gl.get("/projects/{p}/merge_requests", {"state": "opened", "search": a.key, "per_page": 100})
    print(f"repo={a.project} chave={a.key} base={a.base} branches={len(brs)} mrs_abertos={len(mrs)}")
    for b in brs:
        cmp_ = gl.get("/projects/{p}/repository/compare", {"from": a.base, "to": b["name"], "straight": "false"})
        fora = len(cmp_.get("commits") or [])
        flag = "  <-- commits fora da base" if fora else ""
        print(f"  branch {b['name']} ultimo={b['commit']['short_id']} {b['commit']['committed_date'][:10]} fora_de_{a.base}={fora}{flag}")
    for m in mrs:
        print(f"  MR !{m['iid']} {m['source_branch']} -> {m['target_branch']} draft={m.get('draft')} {m['web_url']}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token-file")
    p.add_argument("--host", help="host ou URL do GitLab (padrão: env GITLAB_HOST)")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("wait", cmd_wait), ("status", cmd_status)):
        s = sub.add_parser(name)
        s.add_argument("--project", required=True, help="grupo/repo, ex. meu-grupo/meu-servico")
        g = s.add_mutually_exclusive_group(required=True)
        g.add_argument("--pipeline", type=int)
        g.add_argument("--mr", type=int)
        g.add_argument("--ref")
        s.add_argument("--sha")
        s.add_argument("--log-lines", type=int, default=40)
        s.add_argument("--interval", type=int, default=45)
        s.add_argument("--max-min", type=int, default=90)
        s.set_defaults(fn=fn)
    b = sub.add_parser("branches")
    b.add_argument("--project", required=True)
    b.add_argument("--key", required=True)
    b.add_argument("--base", default="develop")
    b.set_defaults(fn=cmd_branches)
    a = p.parse_args()
    global BASE, HOST
    BASE, HOST = api_base(a.host)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
