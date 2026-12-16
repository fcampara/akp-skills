"""Veracode REST (HMAC) para agentes: leitura de achados e Pipeline Scan.

Credenciais: arquivos do cofre do agente (VERACODE_API_KEY_ID / VERACODE_API_KEY_SECRET),
passados por caminho. Nunca imprime nem grava as chaves.

Ambiente (opcional):
  VERACODE_API_HOST        host da API (padrão api.veracode.com; região EU: api.veracode.eu)
  VERACODE_MIN_SEVERITY    severidade mínima que reprova no Pipeline Scan, escala 0-5 (padrão 3 = Medium)
  VERACODE_SCAN_EXCLUDES   pathspecs extras a excluir do zip, separados por vírgula

Comandos (sempre com `python -I`):
  get <id_file> <key_file> <path>
      GET bruto na API (ex.: /appsec/v1/applications?name=<app>)
  findings <id_file> <key_file> <app_name>
      Achados do último scan de policy (STATIC) que violam a policy, com status/resolução.
  pipeline <id_file> <key_file> <repo_dir> <git_ref> <app_name> [--out <json>]
      Scan rápido (Pipeline Scan) do código em <git_ref>, empacotado como o job
      `veracode scan` (repo inteiro sem node_modules, testes incluídos). Ignora o que
      já está mitigado/aprovado no app <app_name> (mesmo CWE + arquivo). Exit 0 = nenhum
      Medium+ novo; 2 = há Medium+ novo; 1 = erro.
  wait <id_file> <key_file> <scan_id> <app_name> [--out <json>]
      Retoma um Pipeline Scan já iniciado (mesmo relatório do `pipeline`).
"""
import hashlib
import hmac
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HOST = os.environ.get("VERACODE_API_HOST", "").strip() or "api.veracode.com"
# escala Veracode 0-5: 3 = Medium. Ajuste para casar com a policy do local.
MEDIUM = int(os.environ.get("VERACODE_MIN_SEVERITY", "").strip() or 3)


def _strip(value: str) -> str:
    value = value.strip()
    return value.split("-", 1)[1] if value.startswith("vera01") and "-" in value else value


def _h(key: bytes, msg: bytes) -> bytes:
    return hmac.new(key, msg, hashlib.sha256).digest()


class Client:
    def __init__(self, id_file: str, key_file: str):
        with open(id_file, encoding="utf-8") as f:
            self._id = _strip(f.read())
        with open(key_file, encoding="utf-8") as f:
            self._key = _strip(f.read())

    def _auth(self, url: str, method: str) -> str:
        nonce = os.urandom(16).hex()
        ts = str(int(time.time() * 1000))
        data = f"id={self._id}&host={HOST}&url={url}&method={method}"
        k = _h(bytes.fromhex(self._key), bytes.fromhex(nonce))
        k = _h(k, ts.encode())
        k = _h(k, b"vcode_request_version_1")
        sig = hmac.new(k, data.encode(), hashlib.sha256).hexdigest()
        return f"VERACODE-HMAC-SHA-256 id={self._id},ts={ts},nonce={nonce},sig={sig}"

    def call(self, method: str, url: str, body: bytes | None = None, ctype: str | None = None):
        headers = {"Authorization": self._auth(url, method), "Accept": "application/json"}
        if ctype:
            headers["Content-Type"] = ctype
        req = urllib.request.Request(f"https://{HOST}{url}", data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                raw = resp.read().decode("utf-8", "replace")
                return resp.status, (json.loads(raw) if raw.strip() else None)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")[:800]

    def json(self, method: str, url: str, payload: dict | None = None):
        body = json.dumps(payload).encode() if payload is not None else None
        return self.call(method, url, body, "application/json" if body else None)


def app_guid(c: Client, name: str) -> str:
    status, data = c.json("GET", "/appsec/v1/applications?name=" + urllib.parse.quote(name))
    if status != 200:
        raise SystemExit(f"erro ao buscar app {name}: {status} {data}")
    apps = [a for a in data.get("_embedded", {}).get("applications", []) if a["profile"]["name"] == name]
    if not apps:
        raise SystemExit(f"app {name} não encontrado no Veracode")
    return apps[0]["guid"]


def policy_findings(c: Client, guid: str) -> list[dict]:
    out, page = [], 0
    while True:
        status, data = c.json("GET", f"/appsec/v2/applications/{guid}/findings?scan_type=STATIC&size=500&page={page}")
        if status != 200:
            raise SystemExit(f"erro ao ler achados: {status} {data}")
        out += data.get("_embedded", {}).get("findings", [])
        if page + 1 >= data.get("page", {}).get("total_pages", 1):
            return out
        page += 1


def _norm(path: str) -> str:
    # O portal troca [ ] e ... por _ (ex.: [...path] -> _...path_); comparar pelo nome normalizado.
    p = path.replace("\\", "/").lstrip("/")
    for ch in "[]":
        p = p.replace(ch, "_")
    return p.lower()


def cmd_findings(c: Client, app: str) -> int:
    guid = app_guid(c, app)
    rows = []
    for f in policy_findings(c, guid):
        d, s = f["finding_details"], f["finding_status"]
        if not f.get("violates_policy") and s.get("resolution") == "UNRESOLVED":
            continue
        rows.append({
            "flaw": f.get("issue_id"), "cwe": d.get("cwe", {}).get("id"), "severity": d.get("severity"),
            "file": d.get("file_path"), "line": d.get("file_line_number"),
            "status": s.get("status"), "resolution": s.get("resolution"),
            "violates_policy": f.get("violates_policy"),
        })
    print(json.dumps({"app": app, "guid": guid, "findings": rows}, ensure_ascii=False, indent=1))
    return 0


def package(repo: str, ref: str, dest: str) -> str:
    """Zip do código em <ref> (git archive: só arquivos versionados, sem node_modules)."""
    path = os.path.join(dest, "pipeline-scan.zip")
    # `.claude/` e `.agents/` são ferramental de agente, não código da app: o Pipeline Scan
    # pode apontar achados em scripts de skill que o scan oficial não vê. Excluir evita REPROVA falso.
    extra = [p.strip() for p in os.environ.get("VERACODE_SCAN_EXCLUDES", "").split(",") if p.strip()]
    subprocess.run(["git", "-C", repo, "archive", "--format=zip", "-o", path, ref, "--", ".",
                    ":(exclude).claude", ":(exclude).agents", *[f":(exclude){p}" for p in extra]], check=True)
    return path


def cmd_pipeline(c: Client, repo: str, ref: str, app: str, out: str | None) -> int:
    guid = app_guid(c, app)
    accepted = set()
    for f in policy_findings(c, guid):
        s = f["finding_status"]
        if s.get("resolution") in ("POTENTIAL_FALSE_POSITIVE", "MITIGATED", "APPROVED") or s.get("resolution_status") == "APPROVED":
            d = f["finding_details"]
            accepted.add((d.get("cwe", {}).get("id"), _norm(d.get("file_path", ""))))

    with tempfile.TemporaryDirectory() as tmp:
        zpath = package(repo, ref, tmp)
        data = open(zpath, "rb").read()
        sha = hashlib.sha256(data).hexdigest()
        commit = subprocess.run(["git", "-C", repo, "rev-parse", ref], capture_output=True, text=True).stdout.strip()
        status, scan = c.json("POST", "/pipeline_scan/v1/scans", {
            "binary_name": os.path.basename(zpath), "binary_size": len(data), "binary_hash": sha,
            "project_name": app, "project_ref": ref, "commit_hash": commit, "dev_stage": "DEVELOPMENT",
        })
        if status not in (200, 201, 202):
            print(json.dumps({"erro": "criar scan", "status": status, "body": scan}, ensure_ascii=False))
            return 1
        sid, n = scan["scan_id"], max(1, int(scan["binary_segments_expected"]))
        size = len(data) // n
        for i in range(n):
            chunk = data[i * size:] if i == n - 1 else data[i * size:(i + 1) * size]
            boundary = uuid.uuid4().hex
            body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"x{i}\"\r\n"
                    f"Content-Type: application/octet-stream\r\n\r\n").encode() + chunk + f"\r\n--{boundary}--\r\n".encode()
            status, resp = c.call("PUT", f"/pipeline_scan/v1/scans/{sid}/segments/{i}", body, f"multipart/form-data; boundary={boundary}")
            if status not in (200, 201, 202):
                print(json.dumps({"erro": f"upload segmento {i}", "status": status, "body": resp}, ensure_ascii=False))
                return 1
    status, resp = c.json("PUT", f"/pipeline_scan/v1/scans/{sid}", {"scan_status": "STARTED"})
    if status not in (200, 201, 202):
        print(json.dumps({"erro": "iniciar scan", "status": status, "body": resp}, ensure_ascii=False))
        return 1
    print(json.dumps({"scan_id": sid, "status": "STARTED"}), flush=True)
    return finish(c, sid, app, ref, commit, accepted, out)


def accepted_set(c: Client, app: str) -> set:
    accepted = set()
    for f in policy_findings(c, app_guid(c, app)):
        s = f["finding_status"]
        if s.get("resolution") in ("POTENTIAL_FALSE_POSITIVE", "MITIGATED", "APPROVED") or s.get("resolution_status") == "APPROVED":
            d = f["finding_details"]
            accepted.add((d.get("cwe", {}).get("id"), _norm(d.get("file_path", ""))))
    return accepted


def finish(c: Client, sid: str, app: str, ref: str, commit: str, accepted: set, out: str | None) -> int:
    started = time.time()
    while True:
        time.sleep(15)
        status, det = c.json("GET", f"/pipeline_scan/v1/scans/{sid}")
        st = det.get("scan_status") if isinstance(det, dict) else None
        if st == "SUCCESS":
            break
        if st in ("FAILURE", "CANCELLED", "TIMEOUT", "USER_TIMEOUT") or time.time() - started > 1800:
            print(json.dumps({"erro": "scan não concluiu", "scan_id": sid, "status": st, "detalhe": det}, ensure_ascii=False, default=str))
            return 1

    status, res = c.json("GET", f"/pipeline_scan/v1/scans/{sid}/findings")
    if status != 200:
        print(json.dumps({"erro": "ler achados", "status": status, "body": res}, ensure_ascii=False))
        return 1
    novos, aceitos, baixos = [], [], []
    for f in res.get("findings", []):
        src = f.get("files", {}).get("source_file", {})
        row = {"cwe": int(f.get("cwe_id", 0) or 0), "severity": f.get("severity"), "issue": f.get("issue_type"),
               "file": src.get("file"), "line": src.get("line"), "function": src.get("function_name")}
        if (row["severity"] or 0) < MEDIUM:
            baixos.append(row)
        elif (row["cwe"], _norm(row["file"] or "")) in accepted:
            aceitos.append(row)
        else:
            novos.append(row)
    report = {"app": app, "ref": ref, "commit": commit, "scan_id": sid,
              "duracao_s": int(time.time() - started), "resultado": "REPROVA" if novos else "PASSA",
              "medium_ou_mais_novos": novos, "ja_aprovados_no_portal": aceitos, "low_ignorados": len(baixos)}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 2 if novos else 0


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    cmd, id_file, key_file = sys.argv[1:4]
    c = Client(id_file, key_file)
    if cmd == "get":
        status, data = c.json("GET", sys.argv[4])
        print(json.dumps({"status": status}))
        print(json.dumps(data, ensure_ascii=False, indent=1) if not isinstance(data, str) else data)
        return 0 if status == 200 else 1
    if cmd == "findings":
        return cmd_findings(c, sys.argv[4])
    if cmd == "wait":  # wait <id_file> <key_file> <scan_id> <app_name> [--out <json>]
        out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
        sid, app = sys.argv[4], sys.argv[5]
        _, det = c.json("GET", f"/pipeline_scan/v1/scans/{sid}")
        det = det if isinstance(det, dict) else {}
        return finish(c, sid, app, det.get("project_ref") or "", det.get("commit_hash") or "", accepted_set(c, app), out)
    if cmd == "pipeline":
        out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
        return cmd_pipeline(c, sys.argv[4], sys.argv[5], sys.argv[6], out)
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
