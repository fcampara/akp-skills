#!/usr/bin/env python3
"""Consulta, só leitura, dos modelos de IA que o local pode usar.

Uso com o profile do contexto (como consultar em tools_config.ai-models; decisões em models):
  models_query.py --profile <ctx>/.akp/profile.yml list [--all] [--yaml]
  models_query.py --profile <ctx>/.akp/profile.yml probe <modelo>
  models_query.py --profile <ctx>/.akp/profile.yml check [--probe]

Sem profile: --provider litellm|openai-compatible|anthropic --base-url-env NOME --auth-env NOME

Provedores:
  litellm            gateway LiteLLM: GET /v1/models (ids) + GET /model/info (provedor por trás)
  openai-compatible  qualquer API no formato OpenAI (OpenRouter, vLLM, Ollama, Azure via proxy): GET /v1/models
  anthropic          API da Anthropic: GET /v1/models paginado (after_id), cabeçalhos x-api-key e anthropic-version
  harness            a lista vem do harness (OpenBot: openbot.list_models); o script não consulta nada

probe faz uma chamada mínima (max_tokens 1) e custa alguns tokens; só ela prova que o modelo responde.

Exit: 0 ok | 1 divergência ou modelo recusado | 2 uso ou config | 3 rede ou auth.
Nunca imprime a chave nem o endereço com credencial.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

PROVIDERS = ("litellm", "openai-compatible", "anthropic", "harness")
DEFAULT_EXCLUDE = ["*embed*", "*rerank*", "*whisper*", "*tts*", "*moderation*", "*image*"]
DEFAULT_BASE = {"anthropic": "https://api.anthropic.com"}
TIMEOUT = 30


def die(msg: str):
    """Uso ou config inválida (exit 2)."""
    print(msg, file=sys.stderr)
    sys.exit(2)


class SourceError(Exception):
    """Rede, auth ou resposta inválida (exit 3)."""


class Rejected(Exception):
    """O provedor recusou o modelo (exit 1)."""


# --------------------------------------------------------------------------- config

def load_profile(path: str) -> dict:
    try:
        import yaml  # dependência do akp-knowledge
    except ImportError:
        die("--profile precisa de PyYAML (requirements do akp-knowledge)")
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def tool_config(profile: dict) -> dict:
    cfg = (profile.get("tools_config") or {}).get("ai-models") or {}
    if not cfg:
        die("profile sem tools_config.ai-models (ver {engine_root}/tools/ai-models/TOOL.md)")
    return cfg


def env_list(value) -> list[str]:
    if not value:
        return []
    return [value] if isinstance(value, str) else list(value)


def base_url(cfg: dict) -> str:
    for name in env_list(cfg.get("base_url_env")):
        v = os.environ.get(name, "").strip()
        if v:
            return v.rstrip("/")
    if cfg.get("base_url"):
        return str(cfg["base_url"]).rstrip("/")
    if cfg.get("provider") in DEFAULT_BASE:
        return DEFAULT_BASE[cfg["provider"]]
    raise SourceError(f"sem endereço: defina {' ou '.join(env_list(cfg.get('base_url_env'))) or 'base_url_env'}")


def api_key(cfg: dict) -> str:
    for name in env_list(cfg.get("auth_env")):
        v = os.environ.get(name, "").strip()
        if v:
            return v
    raise SourceError(f"sem chave: defina {' ou '.join(env_list(cfg.get('auth_env'))) or 'auth_env'}")


def headers(cfg: dict, key: str) -> dict:
    h = {"User-Agent": "akp-ai-models", "Accept": "application/json"}
    provider = cfg.get("provider")
    if provider == "anthropic":
        h["x-api-key"] = key
        h["anthropic-version"] = str(cfg.get("anthropic_version") or "2023-06-01")
    else:
        h["Authorization"] = f"Bearer {key}"
        if provider == "litellm":
            h["x-api-key"] = key  # o LiteLLM aceita os dois; ajuda quando o proxy só olha um
    return h


def safe(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "") + (f":{p.port}" if p.port else "")
    return urllib.parse.urlunsplit((p.scheme, host, p.path, "", ""))


# --------------------------------------------------------------------------- http

def request(url: str, h: dict, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    hh = {**h, **({"Content-Type": "application/json"} if data else {})}
    req = urllib.request.Request(url, data=data, headers=hh, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise SourceError(f"HTTP {exc.code} (chave sem acesso) em {safe(url)}") from None
        if body is not None and exc.code in (400, 404, 422):
            raise Rejected(f"HTTP {exc.code}") from None
        raise SourceError(f"HTTP {exc.code} em {safe(url)}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceError(f"rede: {getattr(exc, 'reason', exc)} em {safe(url)}") from None
    except ValueError:
        raise SourceError(f"resposta não é JSON em {safe(url)}") from None


def list_ids(cfg: dict) -> list[str]:
    provider = cfg.get("provider")
    url, key = base_url(cfg), api_key(cfg)
    h = headers(cfg, key)
    ids: list[str] = []
    after = None
    for _ in range(50):  # anthropic pagina; os outros devolvem tudo de uma vez
        q = f"?limit=1000&after_id={urllib.parse.quote(after)}" if after else ("?limit=1000" if provider == "anthropic" else "")
        page = request(f"{url}/v1/models{q}", h)
        ids += [m.get("id") for m in page.get("data") or [] if m.get("id")]
        if provider != "anthropic" or not page.get("has_more") or not page.get("last_id"):
            break
        after = page["last_id"]
    return list(dict.fromkeys(ids))


def model_info(cfg: dict) -> dict[str, str]:
    """LiteLLM: id -> provedor por trás (bedrock, oci, openai...). Só o rótulo, nunca chave nem endpoint."""
    if cfg.get("provider") != "litellm":
        return {}
    try:
        data = request(f"{base_url(cfg)}/model/info", headers(cfg, api_key(cfg)))
    except SourceError:
        return {}
    out = {}
    for m in data.get("data") or []:
        params = m.get("litellm_params") or {}
        prov = params.get("custom_llm_provider") or str(params.get("model") or "").split("/", 1)[0]
        if m.get("model_name"):
            out[m["model_name"]] = prov or "?"
    return out


def probe(cfg: dict, model: str) -> None:
    api = cfg.get("probe_api") or ("anthropic" if cfg.get("provider") in ("anthropic", "litellm") else "openai")
    h = headers(cfg, api_key(cfg))
    if api == "anthropic":
        h.setdefault("anthropic-version", str(cfg.get("anthropic_version") or "2023-06-01"))
        path, body = "/v1/messages", {"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ok"}]}
    else:
        path, body = "/v1/chat/completions", {"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ok"}]}
    request(base_url(cfg) + path, h, body)


# --------------------------------------------------------------------------- lógica pura

def is_chat(model_id: str, exclude: list[str] | None) -> bool:
    pats = DEFAULT_EXCLUDE if exclude is None else exclude
    return not any(fnmatch.fnmatchcase(model_id.lower(), p.lower()) for p in pats)


def tier_models(models: dict) -> list[tuple[str, str]]:
    """(onde, modelo) de cada nível, reserva e override de papel."""
    out = []
    for where, block in (("tiers", models.get("tiers") or {}), ("role_overrides", models.get("role_overrides") or {})):
        for name, t in block.items():
            t = t or {}
            if t.get("model"):
                out.append((f"{where}.{name}", t["model"]))
            for fb in t.get("fallback") or []:
                out.append((f"{where}.{name}.fallback", fb))
    return out


def compare(models: dict, live: list[str], exclude: list[str] | None, today: date) -> list[tuple[str, str, str]]:
    """(nível, item, mensagem). nível: ok | aviso | erro."""
    res: list[tuple[str, str, str]] = []
    live_set = set(live)
    for where, mid in tier_models(models):
        if mid not in live_set:
            res.append(("erro", where, f"{mid} não existe na fonte: trocar pela reserva (models.on_rejected)"))
    declared = {a.get("id") for a in models.get("available") or [] if isinstance(a, dict)}
    for mid in sorted(declared - live_set):
        res.append(("aviso", "models.available", f"{mid} saiu da fonte: remover do profile"))
    for mid in sorted(m for m in live_set - declared if is_chat(m, exclude)):
        res.append(("aviso", "models.available", f"{mid} é novo na fonte: avaliar e acrescentar"))
    checked = models.get("checked_at")
    max_age = int(models.get("max_age_days") or 30)
    if not checked:
        res.append(("aviso", "models.checked_at", "nunca conferido: gravar a data de hoje depois de acertar a lista"))
    else:
        try:
            age = (today - date.fromisoformat(str(checked))).days
            if age > max_age:
                res.append(("aviso", "models.checked_at", f"{age} dias (limite {max_age}): gravar a data de hoje"))
        except ValueError:
            res.append(("erro", "models.checked_at", f"data inválida: {checked}"))
    if not [r for r in res if r[0] != "ok"]:
        res.append(("ok", "models", f"{len(declared)} modelos do profile batem com a fonte"))
    return res


def yaml_available(live: list[str], info: dict[str, str], exclude: list[str] | None, today: date) -> str:
    lines = [f"  checked_at: \"{today.isoformat()}\"", "  available:"]
    skipped = []
    for mid in live:
        if not is_chat(mid, exclude):
            skipped.append(mid)
            continue
        note = f", note: \"{info[mid]}\"" if mid in info else ""
        lines.append(f"    - {{ id: {mid}{note} }}")
    if skipped:
        lines.append(f"    # não são de chat: {', '.join(skipped)}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- cli

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile")
    ap.add_argument("--provider", choices=PROVIDERS)
    ap.add_argument("--base-url-env")
    ap.add_argument("--auth-env")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list")
    s.add_argument("--all", action="store_true", help="inclui embedding, rerank e outros que não são de chat")
    s.add_argument("--yaml", action="store_true", help="imprime o trecho models.available para o profile")
    s = sub.add_parser("probe")
    s.add_argument("model")
    s = sub.add_parser("check")
    s.add_argument("--probe", action="store_true", help="também chama cada modelo dos níveis (custa tokens)")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    a = ap.parse_args(argv)

    profile = load_profile(a.profile) if a.profile else {}
    cfg = dict(tool_config(profile)) if a.profile else {}
    for k, v in (("provider", a.provider), ("base_url_env", a.base_url_env), ("auth_env", a.auth_env)):
        if v:
            cfg[k] = v
    if cfg.get("provider") not in PROVIDERS:
        die(f"provider inválido: {cfg.get('provider')} (use {', '.join(PROVIDERS)})")
    if cfg["provider"] == "harness":
        print("provider harness: a lista vem do harness (OpenBot: openbot.list_models); "
              "a lista do harness não prova que o modelo responde, só o uso real prova")
        return 2
    exclude = cfg.get("exclude")
    models = profile.get("models") or {}
    today = date.today()

    try:
        if a.cmd == "list":
            live = list_ids(cfg)
            info = model_info(cfg)
            if a.yaml:
                print(yaml_available(live, info, exclude, today))
                return 0
            shown = live if a.all else [m for m in live if is_chat(m, exclude)]
            if a.json:
                print(json.dumps([{"id": m, "provider": info.get(m)} for m in shown]))
            else:
                for m in shown:
                    print(f"{m}{'  (' + info[m] + ')' if m in info else ''}")
            return 0
        if a.cmd == "probe":
            try:
                probe(cfg, a.model)
            except Rejected as exc:
                print(f"RECUSADO {a.model}: {exc}")
                return 1
            print(f"OK {a.model}: respondeu")
            return 0
        # check
        if not models:
            die("profile sem bloco models")
        res = compare(models, list_ids(cfg), exclude, today)
        if a.probe:
            for mid in dict.fromkeys(m for _, m in tier_models(models)):
                try:
                    probe(cfg, mid)
                    res.append(("ok", "probe", f"{mid} respondeu"))
                except Rejected as exc:
                    res.append(("erro", "probe", f"{mid} recusado ({exc})"))
    except SourceError as exc:
        print(f"erro na fonte: {exc}", file=sys.stderr)
        return 3
    if a.json:
        print(json.dumps([{"level": l, "item": i, "message": m} for l, i, m in res]))
    else:
        for l, i, m in res:
            print(f"{l.upper():5} {i}: {m}")
    return 1 if any(l == "erro" for l, _, _ in res) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # erro inesperado: sem stack com dado sensível
        print(f"erro: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(3)
