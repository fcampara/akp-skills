#!/usr/bin/env python3
"""sonar_pr — SonarQube/SonarCloud, SÓ LEITURA: gate e issues de um PR/branch num resumo curto.

Token: --token-file <cofre>/SONAR_TOKEN ou env SONAR_TOKEN (usado como usuário, senha vazia).
Host: --host (padrão https://sonarcloud.io) ou env SONAR_HOST.

  sonar_pr.py --project KEY (--pr N | --branch B) [--organization ORG] [--max-issues 30]

Saída: status do quality gate, condições em ERROR, issues abertas (regra, severidade, arquivo:linha, mensagem).
Exit: 0 = gate OK, 1 = gate reprovado (ERROR), 4 = outro status/sem análise, 3 = erro de uso/API.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def get(host: str, tok: str, path: str, params: dict) -> dict:
    url = f"{host.rstrip('/')}{path}?{urllib.parse.urlencode(params)}"
    auth = base64.b64encode(f"{tok}:".encode()).decode()
    req = urllib.request.Request(url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"Erro de API {e.code} em {path} (token inválido, projeto privado sem acesso ou chave errada).")
    except urllib.error.URLError as e:
        sys.exit(f"Erro de rede: {e.reason}")


def summarize(gate: dict, issues: dict, max_issues: int) -> tuple[int, list[str]]:
    ps = gate.get("projectStatus", {})
    status = ps.get("status", "NONE")
    lines = [f"quality gate: {status}"]
    for c in ps.get("conditions", []):
        if c.get("status") == "ERROR":
            lines.append(f"  - {c['metricKey']}: valor {c.get('actualValue')} (limite {c.get('errorThreshold')})")
    items = issues.get("issues", [])
    total = issues.get("total", len(items))
    lines.append(f"issues abertas: {total}")
    for i in items[:max_issues]:
        comp = i["component"].split(":", 1)[-1]
        lines.append(f"  - [{i['severity']}] {i['rule']} {comp}:{i.get('line', '?')} {i['message']}")
    if total > max_issues:
        lines.append(f"  (+{total - max_issues} omitidas)")
    return {"OK": 0, "ERROR": 1}.get(status, 4), lines


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token-file")
    p.add_argument("--host", default=os.environ.get("SONAR_HOST", "https://sonarcloud.io"))
    p.add_argument("--project", required=True)
    p.add_argument("--pr")
    p.add_argument("--branch")
    p.add_argument("--organization")
    p.add_argument("--max-issues", type=int, default=30)
    a = p.parse_args()
    if bool(a.pr) == bool(a.branch):
        sys.exit("Informe exatamente um entre --pr e --branch.")
    if a.token_file:
        with open(a.token_file, encoding="utf-8") as fh:
            tok = fh.read().strip()
    else:
        tok = os.environ.get("SONAR_TOKEN", "").strip()
    if not tok:
        sys.exit("Sem token: passe --token-file <cofre>/SONAR_TOKEN ou defina SONAR_TOKEN.")
    scope = {"pullRequest": a.pr} if a.pr else {"branch": a.branch}
    gate = get(a.host, tok, "/api/qualitygates/project_status", {"projectKey": a.project, **scope})
    iparams = {"componentKeys": a.project, "resolved": "false", "ps": a.max_issues, **scope}
    if a.organization:
        iparams["organization"] = a.organization
    issues = get(a.host, tok, "/api/issues/search", iparams)
    code, lines = summarize(gate, issues, a.max_issues)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(3)
        raise
