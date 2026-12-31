"""Checagens do akp-config. Cada função devolve list[Finding]."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from engine import (EngineError, bash_executable, context_root_module, engine_root, expand_user,
                    registry_path, schema_path)
from known_keys import unknown_paths


@dataclass(frozen=True)
class Finding:
    level: str  # ok | aviso | erro
    item: str
    message: str
    fix: str = ""


def load_registry_safe(path: Path) -> tuple[dict | None, list[Finding]]:
    if not path.is_file():
        return None, [Finding("erro", "registry", f"{path} ausente", "rode akp-init")]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        msg = " ".join(str(exc).split())
        return None, [Finding("erro", "registry", f"YAML inválido: {msg}", f"corrija {path}")]
    if data is None:
        return None, [Finding("erro", "registry", "registry vazio", "rode akp-init")]
    if not isinstance(data, dict):
        return None, [Finding("erro", "registry", "registry não é um mapa YAML", f"corrija {path}")]
    return data, [Finding("ok", "registry", str(path))]


def check_registry(path: Path) -> list[Finding]:
    data, findings = load_registry_safe(path)
    if data is None:
        return findings

    raw_engine = data.get("engine_root")
    if not raw_engine:
        findings.append(Finding("erro", "engine_root", "engine_root ausente", "rode akp-init"))
    else:
        p = expand_user(str(raw_engine))
        if p.is_dir():
            findings.append(Finding("ok", "engine_root", str(p)))
        else:
            findings.append(Finding("erro", "engine_root", f"{p} inexistente",
                                    "akp-config set engine_root <path>"))

    contexts = data.get("contexts") or []
    if not isinstance(contexts, list):
        findings.append(Finding("erro", "contexts", "contexts deve ser uma lista de {name, context_root}",
                                f"corrija {path}"))
        contexts = []
    names = []
    for ctx in contexts:
        if not isinstance(ctx, dict):
            findings.append(Finding("erro", "contexts", f"entrada inválida em contexts: {ctx!r}",
                                    f"corrija {path}"))
            continue
        name = str(ctx.get("name", "?"))
        names.append(name)
        root = expand_user(str(ctx.get("context_root", "")))
        if ctx.get("context_root") and root.is_dir():
            findings.append(Finding("ok", f"context:{name}", str(root)))
        else:
            findings.append(Finding("erro", f"context:{name}", f"context_root {root} inexistente",
                                    f"akp-config set context remove {name}"))

    default = data.get("default_context")
    if default:
        if default in names:
            findings.append(Finding("ok", "default_context", str(default)))
        else:
            findings.append(Finding("erro", "default_context",
                                    f"default_context '{default}' não está em contexts[]",
                                    "akp-config set default <nome>"))
    return findings


def resolve_context(registry: dict, cli: str | None, root: Path) -> tuple[Path | None, list[Finding]]:
    mod = context_root_module(root)
    try:
        ctx = mod.resolve_context_root(cli)
    except mod.ContextRootError as exc:
        msg = str(exc)
        if "indefinido" in msg:
            names = ", ".join(str(c.get("name")) for c in (registry.get("contexts") or []))
            return None, [Finding("aviso", "contexto",
                                  f"nenhum contexto resolvido (registrados: {names or 'nenhum'})",
                                  "akp-config set default <nome> | --context <path>")]
        return None, [Finding("erro", "contexto", msg, "akp-config check --all")]
    return ctx, [Finding("ok", "contexto", str(ctx))]


def load_profile_safe(context_root: Path) -> tuple[dict | None, list[Finding]]:
    path = context_root / ".akp" / "profile.yml"
    if not path.is_file():
        return None, [Finding("erro", "profile", f"{path} ausente",
                              "akp-config set context add <nome> <path> --skeleton")]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return None, [Finding("erro", "profile", "YAML inválido: " + " ".join(str(exc).split()),
                              f"corrija {path}")]
    if not isinstance(data, dict):
        return None, [Finding("erro", "profile", "profile não é um mapa YAML", f"corrija {path}")]
    return data, []


def load_schema(root: Path) -> dict:
    return json.loads(schema_path(root).read_text(encoding="utf-8"))


def schema_errors(profile: dict, schema: dict) -> list[str]:
    errors = sorted(Draft202012Validator(schema).iter_errors(profile), key=lambda e: list(e.path))
    return [f"{'.'.join(str(p) for p in e.path) or '<raiz>'}: {e.message}" for e in errors]


def check_profile(context_root: Path, root: Path) -> list[Finding]:
    profile, findings = load_profile_safe(context_root)
    if profile is None:
        return findings

    schema = load_schema(root)
    errs = schema_errors(profile, schema)
    for e in errs:
        findings.append(Finding("erro", "profile", f"schema: {e}", "akp-config set profile <chave> <valor>"))
    if not errs:
        findings.append(Finding("ok", "profile", "schema válido"))

    paths = profile.get("paths") if isinstance(profile.get("paths"), dict) else {}
    empty = [k for k in ("context", "label") if not profile.get(k)]
    if not paths.get("repos_root"):
        empty.append("paths.repos_root")
    if empty:
        findings.append(Finding("aviso", "profile", "não preenchido: " + ", ".join(empty),
                                "akp-config set profile <chave> <valor>"))

    for key, value in paths.items():
        if not value or not isinstance(value, str):
            continue
        p = expand_user(value)
        if key != "repos_root" and not p.is_absolute():
            p = context_root / p
        item = f"paths.{key}"
        if p.exists():
            findings.append(Finding("ok", item, str(p)))
        else:
            findings.append(Finding("erro", item, f"{p} inexistente",
                                    f"crie o diretório ou akp-config set profile {item} <path>"))

    for path in unknown_paths(profile, schema):
        findings.append(Finding("aviso", f"chave:{path}", "chave desconhecida (erro de digitação?)",
                                "confira o nome no profile.schema.json"))
    return findings


def _read_packs_yml(context_root: Path) -> list[str] | None:
    path = context_root / ".akp" / "packs" / "packs.yml"
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return []
    return [str(x) for x in (data.get("active") or data.get("packs") or [])]


def active_pack_source(context_root: Path) -> tuple[str, list[str]]:
    """Mesma regra de skills/akp-analyse/scripts/packs.py::_pack_ids."""
    profile, _ = load_profile_safe(context_root)
    ids = [str(x) for x in ((profile or {}).get("packs") or [])]
    if ids:
        return "profile", ids
    yml = _read_packs_yml(context_root)
    if yml is not None:
        return "packs.yml", yml
    return "profile", []


def check_packs(context_root: Path) -> list[Finding]:
    findings: list[Finding] = []
    try:
        source, ids = active_pack_source(context_root)
    except yaml.YAMLError as exc:
        return [Finding("erro", "packs", "packs.yml YAML inválido: " + " ".join(str(exc).split()),
                        "corrija .akp/packs/packs.yml")]
    for pid in ids:
        pack_yml = context_root / ".akp" / "packs" / pid / "pack.yml"
        if pack_yml.is_file():
            findings.append(Finding("ok", f"pack:{pid}", f"ativo via {source}"))
        else:
            findings.append(Finding("erro", f"pack:{pid}", f"{pack_yml} ausente (o loader ignora o pack)",
                                    f"akp-config set packs remove {pid}"))
    if source == "profile" and ids:
        yml = _read_packs_yml(context_root)
        if yml and sorted(yml) != sorted(ids):
            findings.append(Finding("aviso", "packs", "profile prevalece; packs.yml ignorado",
                                    "alinhe ou remova .akp/packs/packs.yml"))
    return findings


def check_capabilities(profile: dict) -> list[Finding]:
    findings: list[Finding] = []
    for name, cap in (profile.get("capabilities") or {}).items():
        cap = cap if isinstance(cap, dict) else {}
        clis = cap.get("cli") or []
        item = f"capability:{name}"
        if not clis:
            findings.append(Finding("ok", item, "MCP não verificado pelo script"))
            continue
        missing = [c for c in clis if shutil.which(c) is None]
        if not missing:
            findings.append(Finding("ok", item, "cli: " + ", ".join(clis)))
        else:
            level = "erro" if cap.get("level") == "required" else "aviso"
            findings.append(Finding(level, item, "cli ausente: " + ", ".join(missing),
                                    "instale: " + ", ".join(missing)))
    return findings


def parse_preflight(stdout: str) -> list[Finding]:
    out: list[Finding] = []
    for line in stdout.splitlines():
        parts = line.split("|", 3)
        if len(parts) < 3:
            continue
        out.append(Finding(parts[0], parts[1], parts[2], parts[3] if len(parts) > 3 else ""))
    return out


def run_preflight(root: Path | None) -> list[Finding]:
    script = Path(__file__).resolve().parent / "preflight.sh"
    bash = bash_executable()
    try:
        proc = subprocess.run([bash, str(script)], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [Finding("aviso", "preflight", f"não executou: {exc}")]
    findings = parse_preflight(proc.stdout)
    if not findings:
        # Sem nenhuma linha o bash não rodou o script (ex.: bash.exe do WSL): não esconder.
        err = " ".join(proc.stderr.split())[:200]
        return [Finding("aviso", "preflight", f"sem saída via {bash} (exit {proc.returncode}) {err}".strip())]
    return findings


def load_team_models(root: Path) -> tuple[list[str], dict]:
    """Níveis (model_tiers) e bloco models padrão do manifesto roles/team.yml."""
    path = root / "roles" / "team.yml"
    if not path.is_file():
        return [], {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    tiers = list((data.get("model_tiers") or {}).keys())
    return tiers, data.get("models") or {}


def merge_models(default: dict, local: dict) -> dict:
    """Profile vale sobre o manifesto; tiers juntam por nível."""
    merged = {**default, **local}
    tiers = {**(default.get("tiers") or {})}
    for name, value in (local.get("tiers") or {}).items():
        tiers[name] = {**(tiers.get(name) or {}), **(value or {})}
    merged["tiers"] = tiers
    return merged


def check_models(profile: dict, root: Path, today: date | None = None) -> list[Finding]:
    today = today or date.today()
    tier_names, default = load_team_models(root)
    local = profile.get("models")
    if not isinstance(local, dict) or not local:
        legacy = (profile.get("team") or {}).get("model_map") if isinstance(profile.get("team"), dict) else None
        if legacy:
            return [Finding("aviso", "models", "só team.model_map (formato antigo); sem fonte nem data de conferência",
                            "migre para models.tiers no profile (forma em roles/team.yml models)")]
        return [Finding("aviso", "models", "catálogo de modelos não configurado; o harness escolhe pelo nível",
                        "preencha models no profile (forma em roles/team.yml models)")]

    m = merge_models(default, local)
    findings: list[Finding] = []
    source = m.get("source") or {}
    if source.get("kind") in (None, "") or (source.get("kind") != "harness" and not source.get("ref")):
        findings.append(Finding("aviso", "models.source", "fonte da lista de modelos sem kind/ref",
                                "akp-config set profile models.source.ref <doc|comando|url>"))
    elif source.get("kind") == "tool" and source.get("ref") not in (profile.get("tools") or []):
        findings.append(Finding("aviso", "models.source", f"fonte é a ferramenta {source.get('ref')}, mas ela não está em tools",
                                f"acrescente {source.get('ref')} em tools e configure tools_config.{source.get('ref')}"))
    else:
        findings.append(Finding("ok", "models.source", f"{source.get('kind')}: {source.get('ref') or source.get('how', '')}".strip()))

    checked = m.get("checked_at")
    max_age = int(m.get("max_age_days") or 30)
    if not checked:
        findings.append(Finding("aviso", "models.checked_at", "lista nunca conferida contra a fonte",
                                "confira a fonte e grave models.checked_at"))
    else:
        try:
            age = (today - date.fromisoformat(str(checked))).days
        except ValueError:
            age = None
        if age is None:
            findings.append(Finding("erro", "models.checked_at", f"data inválida: {checked}", "use AAAA-MM-DD"))
        elif age > max_age:
            findings.append(Finding("aviso", "models.checked_at", f"conferida há {age} dias (limite {max_age})",
                                    "confira a fonte de novo e atualize models.available e checked_at"))
        else:
            findings.append(Finding("ok", "models.checked_at", f"{checked} ({age} dias)"))

    available = {str(a.get("id")) for a in (m.get("available") or []) if isinstance(a, dict) and a.get("id")}
    tiers = m.get("tiers") or {}
    for name in tiers:
        if tier_names and name not in tier_names:
            findings.append(Finding("aviso", f"models.tiers.{name}", "nível que não existe em roles/team.yml model_tiers",
                                    "use: " + ", ".join(tier_names)))
    for name in tier_names or list(tiers):
        tier = tiers.get(name) or {}
        item = f"models.tiers.{name}"
        model = str(tier.get("model") or "")
        fallback = [str(x) for x in (tier.get("fallback") or [])]
        if not model:
            findings.append(Finding("aviso", item, "sem modelo; o harness escolhe pela descrição do nível",
                                    f"akp-config set profile {item}.model <id>"))
            continue
        problems = []
        if available and model not in available:
            findings.append(Finding("erro", item, f"{model} não está em models.available",
                                    "confira a fonte; troque pelo primeiro fallback confirmado"))
            problems.append(model)
        if model in fallback:
            findings.append(Finding("erro", item, "fallback repete o próprio modelo", "tire o modelo da lista de reserva"))
            problems.append("fallback")
        missing_fb = [f for f in fallback if available and f not in available]
        if missing_fb:
            findings.append(Finding("aviso", item, "reserva não confirmada: " + ", ".join(missing_fb),
                                    "confira a fonte ou tire da reserva"))
        if not fallback:
            findings.append(Finding("aviso", item, f"{model} sem reserva", f"preencha {item}.fallback"))
        elif not problems:
            findings.append(Finding("ok", item, f"{model} → reserva {', '.join(fallback)}"))
    return findings


VENDOR_MSG = {"baixar": "não baixada", "VERSÃO": "fora do commit fixado",
              "ALTERADO": "com arquivo mudado à mão", "SEM GIT": "é cópia sem git"}


def check_vendor(root: Path, vendor: Path | None = None) -> list[Finding]:
    """Fontes de terceiros do catálogo no commit fixado (scripts/vendor_sync.py, sem rede)."""
    script = root / "scripts" / "vendor_sync.py"
    if not script.is_file():
        return []
    import importlib.util
    spec = importlib.util.spec_from_file_location("akp_vendor_sync", script)
    vs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vs)
    vendor = vendor or Path.home() / ".akp" / "vendor"
    fix = f"python3 {script.as_posix()} --engine {root.as_posix()} --apply"
    try:
        rep = vs.run(root, vendor, False, "")
    except Exception as exc:  # catálogo ilegível aparece nos outros checks
        return [Finding("aviso", "vendor", f"não deu para conferir as fontes: {exc}")]
    out: list[Finding] = []
    for s in rep["sources"]:
        if s["state"] != "ok":
            out.append(Finding("aviso", f"vendor.{s['key']}",
                               f"{s['repo']}@{s['ref']} {VENDOR_MSG.get(s['state'], s['state'])} ({s['dir']})",
                               fix if s["state"] in ("baixar", "VERSÃO") else "revisar a pasta e baixar de novo"))
        for k in s["skills"]:
            if not k["ok"]:
                out.append(Finding("aviso", f"vendor.{k['id']}", f"{k['path']}/SKILL.md não existe no pin {s['ref']}",
                                   "conferir o path no catálogo"))
            if k.get("scripts"):
                out.append(Finding("aviso", f"vendor.{k['id']}",
                                   f"traz {len(k['scripts'])} arquivo(s) de código sem revisão neste pin",
                                   f"revisar e marcar scripts_reviewed: {s['ref']} no catálogo"))
    for key in rep["unused"]:
        out.append(Finding("aviso", f"vendor.{key}", "fonte em sources sem skill que a use", "remover do catálogo"))
    return out or [Finding("ok", "vendor", f"{len(rep['sources'])} fonte(s) de terceiros no commit fixado")]


def _prefixed(name: str, findings: list[Finding]) -> list[Finding]:
    return [Finding(f.level, f"{name}/{f.item}", f.message, f.fix) for f in findings]


def _context_block(ctx: Path, root: Path) -> list[Finding]:
    findings = check_profile(ctx, root)
    profile, _ = load_profile_safe(ctx)
    if profile is None:
        return findings
    return findings + check_packs(ctx) + check_capabilities(profile) + check_models(profile, root)


def run_check(cli_context: str | None, all_contexts: bool) -> list[Finding]:
    findings = run_preflight(None)
    reg_path = registry_path()
    findings += check_registry(reg_path)
    registry, _ = load_registry_safe(reg_path)
    if registry is None:
        return findings
    try:
        root = engine_root(registry)
    except EngineError as exc:
        return findings + [Finding("erro", "engine", str(exc), "rode akp-init")]
    findings += check_vendor(root)

    if all_contexts:
        for c in registry.get("contexts") or []:
            ctx = expand_user(str(c.get("context_root", "")))
            if ctx.is_dir():
                findings += _prefixed(str(c.get("name")), _context_block(ctx.resolve(), root))
        return findings

    ctx, resolved = resolve_context(registry, cli_context, root)
    findings += resolved
    if ctx is None:
        return findings
    return findings + _context_block(ctx, root)
