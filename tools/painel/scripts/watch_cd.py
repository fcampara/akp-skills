#!/usr/bin/env python3
"""watch_cd — vigia SOMENTE LEITURA do CD da develop (GitHub Actions) e da saúde dos pods em STG.

Grava em akp_watch linhas 'cd-*' e 'pod-*' (atualizado_por='watch-cd'). Não toca em akp_prs nem nas linhas 'pipe-*'/'vigia-*'.
Anti-repetição: o estado anterior (estado + chave do run/evento) fica na própria linha; só avisa quando muda.
Saída (para checkScript da rotina): texto do aviso (se houver) e, na última linha, {"wakeAgent": true|false}.
Token do GitHub só por GH_TOKEN (nunca impresso). Cloud Logging via gcloud no WSL (somente leitura).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=-3))
REPO = "cerccom/direct"
# workflow do CD -> (app, container no GKE ou None, prefixo de pod ou None)
CDS = {
    "consumer-cd.yaml": ("consumer", "consumer", "consumer"),
    "liquidacao-l2e-cd.yaml": ("liquidacao-l2e", "liquidacao-l2e", "liquidacao-l2e"),
    "liquidacao-l2e-repasse-cd.yaml": ("liquidacao-l2e-repasse", "liquidacao-l2e-repasse", "liquidacao-l2e-repasse"),
    "jpm-integration-svc-cd.yaml": ("jpm-integration-svc", "jpm-integration-svc", "jpm-integration-svc"),
    "association-engine-cd.yaml": ("association-engine", "association-engine", "association-engine"),
    "cnab-parser-transfer-cd.yaml": ("cnab-parser-transfer", "cnab-parser-transfer", "cnab-parser-transfer"),
    "liquidacao-l2e-file-transfer-cd.yaml": ("liquidacao-l2e-file-transfer", None, None),
}
GCP_PROJECT = "cerc2-receivables-stg-01"
NS = "directplus-stg"
SEM_LOGS_MIN = int(os.environ.get("WATCH_SEM_LOGS_MIN", "180"))
RESTART_EVENTS = int(os.environ.get("WATCH_RESTART_EVENTS", "3"))  # BackOff/Unhealthy em 30 min
UPGRADE_STEP = re.compile(r"helm\s*upgrade|deploy", re.I)


def now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%dT%H:%M-03:00")


def connect(path: str) -> sqlite3.Connection:
    c = sqlite3.connect(Path(path).resolve().as_uri(), uri=True, timeout=10, isolation_level=None)
    c.execute("PRAGMA busy_timeout=10000")
    return c


def gh(path: str, tok: str):
    req = urllib.request.Request("https://api.github.com" + path,
                                 headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def wsl(cmd: str, timeout: int = 60) -> str:
    # sem "bash -c": o wsl.exe expande $PATH do Windows na linha e quebra; o .sh define o próprio PATH
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "--"] + cmd.split(), capture_output=True, timeout=timeout)
    return p.stdout.decode("utf-8", "replace").replace("\x00", "")


def check_cd(tok: str) -> list[dict]:
    out = []
    for wf, (app, _, _) in CDS.items():
        try:
            runs = gh(f"/repos/{REPO}/actions/workflows/{wf}/runs?per_page=10", tok)["workflow_runs"]
        except Exception as e:  # noqa: BLE001
            out.append({"id": f"cd-{app}", "tipo": "cd", "alvo": f"CD develop · {app}", "estado": "desconhecido",
                        "chave": "erro", "detalhe": f"erro ao ler runs: {type(e).__name__}", "link": None})
            continue
        # CD automático da develop: workflow_run, nome com "develop" (deploys manuais ficam de fora)
        cand = [r for r in runs if r["status"] == "completed" and "develop" in (r.get("name") or "").lower()]
        if not cand:
            continue
        r = cand[0]
        estado = "ok" if r["conclusion"] == "success" else ("falhou" if r["conclusion"] in ("failure", "timed_out") else r["conclusion"] or "?")
        det = f"run {r['id']} · {r['created_at'][5:16].replace('T', ' ')}Z · {r['head_sha'][:8]}"
        if estado == "falhou":
            try:
                jobs = gh(f"/repos/{REPO}/actions/runs/{r['id']}/jobs", tok)["jobs"]
                steps = [s["name"] for j in jobs for s in j.get("steps", []) if s.get("conclusion") == "failure"]
                if steps:
                    det += " · passo: " + "; ".join(steps)[:120]
                    if any(re.search(r"upgrade", s, re.I) for s in steps):
                        estado = "rollback"
                        det += " (Helm atomic: rollback automático, roda a versão anterior)"
            except Exception:  # noqa: BLE001
                pass
        out.append({"id": f"cd-{app}", "tipo": "cd", "alvo": f"CD develop · {app}", "estado": estado,
                    "chave": str(r["id"]), "detalhe": det, "link": r["html_url"]})
    return out


def check_pods() -> list[dict]:
    out = []
    pods = {v[1]: v for v in CDS.values() if v[1]}
    for container, (app, _, prefix) in pods.items():
        script = "/home/felip/projects/akp/tools/painel/scripts/watch_pod.sh"
        res = wsl(f"bash {script} {container} {prefix}", 120)
        txt = (re.search(r"LAST=(\S*)", res) or [None, ""])[1]
        n_ev = int((re.search(r"EVENTS=(\d+)", res) or [None, "0"])[1])
        estado, det, chave = "ok", "", "ok"
        m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", txt)
        if not m:
            estado, det, chave = "sem-logs", "nenhum log em 7 dias (ou erro de leitura)", "7d"
        else:
            last = datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            idle = (datetime.now(timezone.utc) - last).total_seconds() / 60
            det = f"último log {last.strftime('%d/%m %H:%MZ')}"
            if idle > SEM_LOGS_MIN:
                estado, chave = "sem-logs", last.strftime("%Y%m%d")  # 1 aviso por dia de último log
                det += f" · sem logs há {int(idle // 60)}h (limite {SEM_LOGS_MIN // 60}h); pode ser parado ou sem tráfego"
        # eventos do K8s: BackOff/Unhealthy/OOM em 30 min (reinício em loop)
        if n_ev >= RESTART_EVENTS:
            estado, chave = "crash", datetime.now(timezone.utc).strftime("%Y%m%d%H")
            det = f"{n_ev} eventos BackOff/Unhealthy/OOM em 30 min · " + det
        out.append({"id": f"pod-{app}", "tipo": "pod", "alvo": f"Pods STG · {app}", "estado": estado, "chave": chave,
                    "detalhe": det, "link": None})
    return out


def apply(db: str, items: list[dict]) -> list[str]:
    alerts = []
    c = connect(db)
    try:
        c.execute("BEGIN IMMEDIATE")
        for w in items:
            old = c.execute("SELECT estado, detalhe FROM akp_watch WHERE id=?", (w["id"],)).fetchone()
            prev_estado, prev_chave = None, None
            if old:
                prev_estado = old[0]
                mm = re.match(r"\[(.*?)\]", old[1] or "")
                prev_chave = mm.group(1) if mm else None
            bad = w["estado"] not in ("ok", "desconhecido")
            if bad and (prev_estado != w["estado"] or prev_chave != w["chave"]):
                alerts.append(f"{w['alvo']}: {w['estado'].upper()} — {w['detalhe']}" + (f" — {w['link']}" if w["link"] else ""))
            elif w["estado"] == "ok" and old and prev_estado not in ("ok", "desconhecido"):
                alerts.append(f"{w['alvo']}: voltou ao normal — {w['detalhe']}")
            c.execute(
                """INSERT INTO akp_watch(id,tipo,alvo,card,dono,estado,detalhe,link,atualizado_em,atualizado_por)
                   VALUES(?,?,?,NULL,NULL,?,?,?,?, 'watch-cd')
                   ON CONFLICT(id) DO UPDATE SET estado=excluded.estado, detalhe=excluded.detalhe, link=excluded.link,
                     atualizado_em=excluded.atualizado_em, atualizado_por='watch-cd'""",
                (w["id"], w["tipo"], w["alvo"], w["estado"], f"[{w['chave']}] {w['detalhe']}", w["link"], now()))
        c.execute("COMMIT")
    except Exception:
        try:
            c.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        c.close()
    return alerts


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=os.environ.get("PAINEL_DB"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tok = os.environ.get("GH_TOKEN", "").strip()
    if not a.db or not os.path.exists(a.db) or not tok:
        print("watch_cd: falta --db ou GH_TOKEN", file=sys.stderr)
        print(json.dumps({"wakeAgent": False}))
        return 1
    try:
        items = check_cd(tok) + check_pods()
        if a.dry_run:
            for w in items:
                print(w["id"], w["estado"], w["detalhe"])
            print(json.dumps({"wakeAgent": False}))
            return 0
        alerts = apply(a.db, items)
    except Exception as e:  # noqa: BLE001  (falha do vigia não acorda o agente; fica no stderr)
        print(f"watch_cd erro: {type(e).__name__}: {e}"[:300], file=sys.stderr)
        print(json.dumps({"wakeAgent": False}))
        return 2
    if alerts:
        print("ALERTA CD/pods STG (somente leitura):")
        for x in alerts:
            print("- " + x)
    print(json.dumps({"wakeAgent": bool(alerts)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
