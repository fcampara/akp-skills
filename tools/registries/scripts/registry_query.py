#!/usr/bin/env python3
"""Consulta registries de pacotes (só leitura), públicos e privados, de vários ecossistemas.

Uso com o profile do contexto (lista em tools_config.registries):
  registry_query.py --profile <ctx>/.akp/profile.yml route    npm @scope/pkg
  registry_query.py --profile <ctx>/.akp/profile.yml versions maven br.com.x:artefato [--limit 20]
  registry_query.py --profile <ctx>/.akp/profile.yml latest   pypi requests
  registry_query.py --profile <ctx>/.akp/profile.yml exists   npm @scope/pkg 1.2.3
  registry_query.py --profile <ctx>/.akp/profile.yml check

Sem profile (um registry só): --url <base> --ecosystem npm [--provider npmjs] [--auth basic|bearer|gcloud --secret-env NOME | --secret-file CAMINHO]

Ecossistemas: npm (packument), maven/gradle (maven-metadata.xml), pypi (simple API, PEP 691/700),
go (protocolo GOPROXY; provider git = tags do repositório), nuget (v3 flat container).
Providers são só rótulo e auth: npmjs, nexus, artifactory, gcp (gcloud), github, git, etc.

Exit: 0 ok (exists: a versão existe) | 1 não encontrado | 2 uso ou rota | 3 rede, auth ou registry.
Nunca imprime credencial. Nada de publicar, despublicar ou mexer em dist-tag.
"""
from __future__ import annotations

import argparse
import base64
import fnmatch
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ECOSYSTEMS = ("npm", "maven", "gradle", "pypi", "go", "nuget")
TIMEOUT = 20


def die(msg: str):
    """Uso ou rota inválida (exit 2)."""
    print(msg, file=sys.stderr)
    sys.exit(2)


class RegistryError(Exception):
    """Rede, auth ou resposta inválida (exit 3)."""


class NotFound(Exception):
    """Pacote ou versão inexistente no registry (exit 1)."""


# --------------------------------------------------------------------------- rota

def eco_family(eco: str) -> str:
    return "maven" if eco == "gradle" else eco


def matches(entry: dict, package: str) -> bool:
    return any(fnmatch.fnmatchcase(package, p) for p in entry.get("match") or [])


def route(registries: list[dict], ecosystem: str, package: str) -> dict:
    """Privado que casa com o pacote vence; senão o default do ecossistema.
    Pacote que casa com um privado nunca cai num público."""
    fam = eco_family(ecosystem)
    same = [r for r in registries if eco_family(r.get("ecosystem", "")) == fam]
    if not same:
        die(f"rota: nenhum registry de {ecosystem} no profile")
    hit = [r for r in same if matches(r, package)]
    private_hit = [r for r in hit if r.get("visibility") == "private"]
    if private_hit:  # privado sempre vence, mesmo que um público também case
        return private_hit[0]
    if hit:
        return hit[0]
    defaults = [r for r in same if r.get("default")]
    if not defaults:
        die(f"rota: {package} não casa com nenhum 'match' e não há default de {ecosystem}")
    return defaults[0]


# --------------------------------------------------------------------------- http

def auth_header(entry: dict, secret_file: str | None = None) -> dict:
    auth = entry.get("auth") or {}
    kind = auth.get("type", "none")
    if kind in (None, "none"):
        return {}
    if kind == "gcloud":
        try:
            tok = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True,
                                 text=True, timeout=60, check=True).stdout.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            raise RegistryError(f"gcloud sem token ({type(exc).__name__})") from None
        return {"Authorization": f"Bearer {tok}"}
    value = None
    if secret_file:
        with open(secret_file, encoding="utf-8") as fh:
            value = fh.read().strip()
    elif auth.get("secret"):
        value = os.environ.get(auth["secret"], "").strip()
    if not value:
        raise RegistryError(f"sem credencial: defina a variável {auth.get('secret') or '<auth.secret>'} ou use --secret-file")
    if kind == "basic":
        # aceita "usuario:senha" ou o base64 pronto (formato _auth do .npmrc)
        b64 = base64.b64encode(value.encode()).decode() if ":" in value else value
        return {"Authorization": f"Basic {b64}"}
    if kind == "bearer":
        return {"Authorization": f"Bearer {value}"}
    raise RegistryError(f"auth.type desconhecido: {kind}")


def fetch(url: str, headers: dict, accept: str = "application/json") -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "akp-registries", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read().decode("utf-8", errors="replace"), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            raise NotFound(f"HTTP {exc.code}") from None
        raise RegistryError(f"HTTP {exc.code} em {safe(url)}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RegistryError(f"rede: {getattr(exc, 'reason', exc)} em {safe(url)}") from None


def safe(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.hostname + (f":{p.port}" if p.port else "") if p.hostname else "", p.path, "", ""))


def base(url: str) -> str:
    return url if url.endswith("/") else url + "/"


# --------------------------------------------------------------------------- ecossistemas

def vkey(v: str):
    """Ordem aproximada de versão: números como inteiros; pré-release antes do release."""
    core, _, pre = v.lstrip("v").partition("-")
    parts = [(0, int(x)) if x.isdigit() else (1, x) for x in re.split(r"[.+_]", core) if x]
    return parts, (1,) if not pre else (0, pre)


def npm_info(url, pkg, h):
    body, _ = fetch(base(url) + urllib.parse.quote(pkg, safe="@"), h)
    data = json.loads(body)
    versions = list((data.get("versions") or {}).keys())
    times = data.get("time") or {}
    if times:
        versions.sort(key=lambda v: times.get(v, ""))
    return versions, (data.get("dist-tags") or {}).get("latest")


def maven_info(url, pkg, h):
    if pkg.count(":") < 1:
        die("maven: use grupo:artefato")
    group, artifact = pkg.split(":")[:2]
    body, _ = fetch(f"{base(url)}{group.replace('.', '/')}/{artifact}/maven-metadata.xml", h, "application/xml")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise RegistryError("maven-metadata.xml inválido") from None
    versions = [e.text for e in root.iter("version") if e.text and e.text.strip()]
    rel = root.findtext("versioning/release") or root.findtext("versioning/latest")
    return versions, rel


def pep503(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pypi_info(url, pkg, h):
    norm = pep503(pkg)
    body, ctype = fetch(f"{base(url)}{norm}/", h, "application/vnd.pypi.simple.v1+json, text/html;q=0.1")
    if "json" in ctype:
        data = json.loads(body)
        versions = data.get("versions") or sorted({v for f in data.get("files", []) if (v := pypi_file_version(f.get("filename", ""), norm))}, key=vkey)
    else:
        names = re.findall(r">([^<>]+)</a>", body)
        versions = sorted({v for f in names if (v := pypi_file_version(f, norm))}, key=vkey)
    return list(versions), None


def pypi_file_version(filename: str, norm: str) -> str | None:
    stem = re.sub(r"(\.tar\.gz|\.tar\.bz2|\.zip|\.whl|\.egg)$", "", filename)
    if stem == filename:
        return None
    parts = stem.split("-")
    for k in range(1, len(parts)):
        if pep503("-".join(parts[:k])) == norm:
            return parts[k] or None
    return None


def go_escape(module: str) -> str:
    return "".join("!" + c.lower() if c.isupper() else c for c in module)


def go_info(url, pkg, h, provider=None):
    if provider == "git":
        try:
            out = subprocess.run(["git", "ls-remote", "--tags", "--refs", f"https://{pkg}"], capture_output=True,
                                 text=True, timeout=60, check=True,
                                 env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}).stdout
        except (OSError, subprocess.SubprocessError):
            raise RegistryError("git ls-remote falhou (acesso ao repositório)") from None
        versions = sorted({ln.rsplit("/", 1)[-1] for ln in out.splitlines() if re.search(r"/v\d", ln)}, key=vkey)
        if not versions:
            raise NotFound("sem tags vX.Y.Z; o Go usa pseudo-versão do commit")
        return versions, versions[-1] if versions else None
    body, _ = fetch(f"{base(url)}{go_escape(pkg)}/@v/list", h, "text/plain")
    versions = sorted({v for v in body.split() if v}, key=vkey)
    latest = None
    try:
        latest = json.loads(fetch(f"{base(url)}{go_escape(pkg)}/@latest", h)[0]).get("Version")
    except (NotFound, RegistryError, ValueError):
        latest = versions[-1] if versions else None
    return versions, latest


def nuget_info(url, pkg, h):
    body, _ = fetch(f"{base(url)}{pkg.lower()}/index.json", h)
    versions = json.loads(body).get("versions") or []
    return versions, None


def info(entry: dict, package: str, secret_file=None):
    eco = eco_family(entry.get("ecosystem", ""))
    h = auth_header(entry, secret_file)
    url = entry.get("url", "")
    if eco == "npm":
        versions, latest = npm_info(url, package, h)
    elif eco == "maven":
        versions, latest = maven_info(url, package, h)
    elif eco == "pypi":
        versions, latest = pypi_info(url, package, h)
    elif eco == "go":
        versions, latest = go_info(url, package, h, entry.get("provider"))
    elif eco == "nuget":
        versions, latest = nuget_info(url, package, h)
    else:
        die(f"ecossistema não suportado: {eco}")
    if not versions:
        raise NotFound("sem versões")
    stable = [v for v in versions if "-" not in v.lstrip("v") and "SNAPSHOT" not in v]
    return versions, latest or (max(stable, key=vkey) if stable else versions[-1])


# --------------------------------------------------------------------------- cli

def load_registries(a) -> list[dict]:
    if a.profile:
        try:
            import yaml  # dependência do akp-knowledge
        except ImportError:
            die("--profile precisa de PyYAML (requirements do akp-knowledge)")
        with open(a.profile, encoding="utf-8") as fh:
            prof = yaml.safe_load(fh) or {}
        cfg = (prof.get("tools_config") or {}).get("registries") or {}
        regs = cfg.get("entries") if isinstance(cfg, dict) else cfg
        if not regs:
            die("profile sem tools_config.registries.entries")
        return regs
    if not (a.url and a.ecosystem):
        die("use --profile ou --url + --ecosystem")
    auth = {"type": a.auth, "secret": a.secret_env} if a.auth else {}
    return [{"id": "cli", "ecosystem": a.ecosystem, "provider": a.provider, "url": a.url,
             "visibility": "unknown", "default": True, "auth": auth}]


def label(e: dict) -> str:
    return f"{e.get('id')} ({e.get('visibility', '?')}, {e.get('provider') or '-'}) {safe(e.get('url', '')) if e.get('url') else ''}".rstrip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile")
    ap.add_argument("--url")
    ap.add_argument("--ecosystem", choices=ECOSYSTEMS)
    ap.add_argument("--provider")
    ap.add_argument("--auth", choices=["none", "basic", "bearer", "gcloud"])
    ap.add_argument("--secret-env", help="nome da variável com a credencial")
    ap.add_argument("--secret-file", help="arquivo com a credencial (cofre)")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("route", "versions", "latest", "exists"):
        s = sub.add_parser(name)
        s.add_argument("ecosystem", choices=ECOSYSTEMS)
        s.add_argument("package")
        if name == "exists":
            s.add_argument("version")
        if name == "versions":
            s.add_argument("--limit", type=int, default=20)
    sub.add_parser("check")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    a = ap.parse_args(argv)
    regs = load_registries(a)

    if a.cmd == "check":
        worst = 0
        for e in regs:
            pkg = e.get("check_package")
            if not pkg:
                print(f"SKIP {label(e)}: sem check_package")
                continue
            try:
                _, latest = info(e, pkg, a.secret_file)
                print(f"OK   {label(e)}: {pkg} {latest}")
            except NotFound:
                print(f"FAIL {label(e)}: {pkg} não encontrado")
                worst = max(worst, 1)
            except RegistryError as exc:
                print(f"FAIL {label(e)}: {exc}")
                worst = 3
        return worst

    entry = route(regs, a.ecosystem, a.package)
    if a.cmd == "route":
        print(json.dumps({"registry": entry.get("id"), "visibility": entry.get("visibility")}) if a.json else label(entry))
        return 0
    try:
        versions, latest = info(entry, a.package, a.secret_file)
    except NotFound as exc:
        print(f"não encontrado em {entry.get('id')}: {a.package} ({exc})")
        return 1
    except RegistryError as exc:
        print(f"erro em {entry.get('id')}: {exc}", file=sys.stderr)
        return 3
    if a.cmd == "latest":
        out = {"registry": entry.get("id"), "package": a.package, "latest": latest}
        print(json.dumps(out) if a.json else f"{a.package} {latest} ({entry.get('id')})")
        return 0
    if a.cmd == "versions":
        tail = versions[-a.limit:] if a.limit > 0 else versions
        out = {"registry": entry.get("id"), "package": a.package, "latest": latest, "count": len(versions), "versions": tail}
        print(json.dumps(out) if a.json else f"{a.package} em {entry.get('id')}: {len(versions)} versões, latest {latest}\n" + " ".join(tail))
        return 0
    found = a.version in versions
    print(json.dumps({"registry": entry.get("id"), "package": a.package, "version": a.version, "exists": found}) if a.json
          else f"{a.package}@{a.version} {'existe' if found else 'NÃO existe'} em {entry.get('id')}")
    return 0 if found else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # erro inesperado: sem stack com dado sensível
        print(f"erro: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(3)
