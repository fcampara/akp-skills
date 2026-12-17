#!/usr/bin/env python3
"""Gera o AGENTS.md de um papel do AKP para um contexto (akp-init, harness-openbot passo f).

Formato: harness-openbot.md, seção "AGENTS.md gerado".
  corpo do ROLE.md (sem frontmatter) + "Do contexto" + "Regras comuns" + "Ajustes locais".

O bloco "Ajustes locais" de um AGENTS.md existente (--existing) é preservado;
sem ele, usa o texto de --local-file (ex.: regras de modo teste).

"Do contexto" traz tudo o que o agente precisa abrir: padrões do papel
(standards/team/<papel>-*.md e os destinos do ledger de paridade), o que é liberado
sem ok (policies.autonomous do papel), skills com caminho no hub, modelo por nível
(team.model_map) e a configuração não secreta das ferramentas. Placeholders do ROLE
({engine_root}, {context_root}, {activities}, {paths.*}, {skills.dir}) são resolvidos.

--check: sai com 1 se sobrar placeholder, faltar standard apontado ou skill no hub.

Uso:
  render_agent_md.py --engine E --context C --role qa \
      [--agents papel=<id>:<Nome> ...] [--existing AGENTS.md] [--local-file F] [--out F]
      [--skills-dir ~/.akp/skills] [--check]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import yaml

LOCAL_HEAD = "## Ajustes locais"
LOCAL_NOTE = "<!-- preservado entre execuções; regras deste local que ainda não viraram profile/standards -->"


def load_yaml(p: Path) -> dict:
    if not p.exists():
        return {}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def split_frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, text[m.end():]


def engine_version(engine: Path) -> str:
    pj = engine / "package.json"
    if pj.exists():
        try:
            return json.loads(pj.read_text(encoding="utf-8")).get("version", "?")
        except ValueError:
            pass
    return "?"


def active_tools(profile: dict, engine: Path) -> tuple[list[str], list[str]]:
    """profile.tools; sem ele, as chaves de tools_config (com aviso)."""
    warns = []
    tools = profile.get("tools")
    if not tools:
        tools = list((profile.get("tools_config") or {}).keys())
        warns.append("profile.tools ausente: usei as chaves de tools_config (" + ", ".join(tools) + ")")
    known = [t for t in tools if (engine / "tools" / t / "TOOL.md").exists()]
    for t in tools:
        if t not in known:
            warns.append(f"ferramenta sem pacote no engine: {t}")
    return known, warns


def env_summary(envs: dict) -> str:
    out = []
    for name, e in (envs or {}).items():
        if not isinstance(e, dict):
            continue
        bits = [e.get("kind", "")]
        if e.get("branch"):
            bits.append(f"branch {e['branch']}")
        if "agents_may_deploy" in e:
            bits.append("agentes sobem" if e["agents_may_deploy"] else "agentes não sobem")
        out.append(f"{name} ({', '.join(b for b in bits if b)})")
    return "; ".join(out) or "—"


def bullets(items, indent="  ") -> str:
    if not items:
        return f"{indent}- —"
    return "\n".join(f"{indent}- {i}" for i in items)


SECRET_KEY = re.compile(r"(token|secret|senha|password|passwd|api_?key|credential)", re.I)
PLACEHOLDER = re.compile(r"\{([a-z_]+(?:\.[a-z_]+)*)\}")
ROLE_PREFIX = re.compile(r"^\s*([\w-]+(?:\s*(?:,|e)\s*[\w-]+)*)\s*:\s*")


def ctx_path(context: Path, value: str) -> str:
    """Caminho do profile: absoluto fica como está; relativo é do context_root."""
    v = str(value).replace("\\", "/")
    if re.match(r"^[A-Za-z]:/|^/|^~", v):
        return v
    return f"{context.as_posix()}/{v}"


def resolve_placeholders(text: str, engine: Path, context: Path, profile: dict,
                         skills_dir: Path) -> tuple[str, list[str]]:
    paths = profile.get("paths") or {}
    base = {
        "engine_root": engine.as_posix(),
        "context_root": context.as_posix(),
        "skills.dir": skills_dir.as_posix(),
    }
    if paths.get("activities"):
        base["activities"] = ctx_path(context, paths["activities"])
    for k, v in paths.items():
        if isinstance(v, str):
            base[f"paths.{k}"] = ctx_path(context, v)
    missing = []

    def sub(m):
        key = m.group(1)
        if key in base:
            return base[key]
        missing.append(key)
        return m.group(0)

    return PLACEHOLDER.sub(sub, text), sorted(set(missing))


def model_text(profile: dict, role: str, tier: str) -> str:
    """Linha de modelo: profile `models` (role_overrides > tiers); legado team.model_map."""
    models = profile.get("models") or {}
    tiers = models.get("tiers") or {}
    legacy = (profile.get("team") or {}).get("model_map") or {}

    def pick(level: str):
        t = tiers.get(level) or {}
        if isinstance(t, dict) and t.get("model"):
            return t["model"], list(t.get("fallback") or [])
        return legacy.get(level), []

    def fb(lst):
        return f" (reservas: {', '.join(lst)})" if lst else ""

    over = (models.get("role_overrides") or {}).get(role) or {}
    if over.get("model"):
        line = f"- Modelo: {over['model']}{fb(list(over.get('fallback') or []))}, ajuste do papel no profile (nível do papel: `{tier}`)"
    else:
        m, f = pick(tier)
        line = f"- Modelo: nível `{tier}`" + (f" → {m}{fb(f)}" if m else " (models.tiers sem valor)")
    sub, _ = pick("subagent_read")
    return line + (f"; sub-agente de leitura/busca (`subagent_read`) → {sub}" if sub else "")


def role_autonomous(items, role: str, role_ids: set[str]) -> list[str]:
    """Itens de policies.autonomous do papel ('qa: ...'), de 'todos: ...' ou sem prefixo."""
    out = []
    for it in items or []:
        m = ROLE_PREFIX.match(it)
        if not m:
            out.append(it)
            continue
        who = {w.strip() for w in re.split(r",|\be\b", m.group(1)) if w.strip()}
        if not who <= role_ids | {"todos", "*"}:
            out.append(it)  # prefixo não é papel: vale para todos
        elif who & {role, "todos", "*"}:
            out.append(it[m.end():])
    return out


def role_standards(context: Path, role: str) -> tuple[list[str], list[str]]:
    """standards/team/<papel>-*.md + destinos standards: do ledger de paridade do papel."""
    std = context / ".akp" / "standards"
    found = {f"team/{f.name}" for f in (std / "team").glob(f"{role}-*.md")}
    ledger = load_yaml(context / ".akp" / "team" / "parity.yml")
    rules = (((ledger.get("agents") or {}).get(role) or {}).get("rules") or {})
    for r in rules.values():
        to = str((r or {}).get("to", ""))
        if to.startswith("standards:"):
            found.add(to.split(":", 1)[1].split("#", 1)[0])
    missing = sorted(f for f in found if not (std / f).exists())
    return sorted(f for f in found if (std / f).exists()), missing


def md_title(p: Path) -> str:
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def tool_config_lines(profile: dict, tools: list[str]) -> list[str]:
    """Valores não secretos de tools_config das ferramentas ativas (chaves de dict só pelo nome)."""
    cfg = profile.get("tools_config") or {}
    out = []
    for t in tools:
        c = cfg.get(t)
        if not isinstance(c, dict):
            continue
        bits = []
        for k, v in c.items():
            if SECRET_KEY.search(k):
                continue
            if isinstance(v, (str, int, float, bool)):
                bits.append(f"{k}=`{v}`")
            elif isinstance(v, list) and v and all(isinstance(i, (str, int)) for i in v):
                bits.append(f"{k}=" + ", ".join(f"`{i}`" for i in v))
            elif isinstance(v, dict) and v:
                bits.append(f"{k}: " + ", ".join(f"`{i}`" for i in v) + " (detalhe no profile)")
        if bits:
            out.append(f"{t}: " + "; ".join(bits))
    return out


def parse_agents(vals: list[str]) -> dict:
    out = {}
    for v in vals or []:
        role, _, rest = v.partition("=")
        aid, _, name = rest.partition(":")
        out[role.strip()] = {"id": aid.strip(), "name": name.strip() or role.strip()}
    return out


def existing_local(path: Path | None) -> str | None:
    if not path or not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    i = text.find(LOCAL_HEAD)
    if i < 0:
        return None
    body = text[i + len(LOCAL_HEAD):].lstrip("\n")
    body = body.replace(LOCAL_NOTE, "").strip("\n")
    return body


def render(engine: Path, context: Path, role: str, agents: dict, local: str,
           skills_dir: Path | None = None) -> tuple[str, list[str], list[str]]:
    """Devolve (texto, avisos, erros do --check)."""
    skills_dir = skills_dir or (Path.home() / ".akp" / "skills")
    role_md = engine / "roles" / role / "ROLE.md"
    if not role_md.exists():
        raise SystemExit(f"papel sem ROLE.md: {role}")
    fm, body = split_frontmatter(role_md.read_text(encoding="utf-8"))
    profile = load_yaml(context / ".akp" / "profile.yml")
    team = load_yaml(engine / "roles" / "team.yml")
    tools, warns = active_tools(profile, engine)
    local_names = (profile.get("team") or {}).get("agent_names") or {}
    name = (agents.get(role) or {}).get("name") or local_names.get(role) or fm.get("name") or role
    pol = profile.get("policies") or {}
    ctx_name = profile.get("context") if isinstance(profile.get("context"), str) else context.name

    who = []
    for r in team.get("roles", []):
        rid = r["id"]
        a = agents.get(rid)
        if a:
            who.append(f"{rid} → {a['name']} ({a['id']})")
        elif local_names.get(rid):
            who.append(f"{rid} → {local_names[rid]} (sem id)")
        else:
            who.append(f"{rid} → (sem agente)")
    flows = []
    for f in sorted((engine / "flows").glob("*.md")):
        if f.name == "README.md":
            continue
        title = f.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        flows.append(f"- {title}: `{engine.as_posix()}/flows/{f.name}`")
    tcfg = profile.get("tools_config") or {}

    def tool_line(t: str) -> str:
        line = f"{t} → `{engine.as_posix()}/tools/{t}/TOOL.md`"
        c = tcfg.get(t) if isinstance(tcfg.get(t), dict) else {}
        if c.get("access") == "none":
            who = ", ".join(x for x in [
                f"dono no time: {c['owner']}" if c.get("owner") else "",
                f"acesso com: {c['holder']}" if c.get("holder") else "",
            ] if x)
            line += " (sem acesso" + (f"; {who}" if who else "") + "; não tentar entrar: montar o pedido)"
        return line

    tool_lines = [tool_line(t) for t in tools]
    ctx_tools = [f"{t} → `{context.as_posix()}/.akp/tools/{t}/`"
                 for t in tools if (context / ".akp" / "tools" / t).exists()]

    errors: list[str] = []
    body = body.strip("\n")
    body = re.sub(r"^# .*\n", "", body, count=1).strip("\n")
    body, unresolved = resolve_placeholders(body, engine, context, profile, skills_dir)
    errors += [f"placeholder sem valor no profile: {{{k}}}" for k in unresolved]

    role_ids = {r["id"] for r in team.get("roles", [])}
    stds, std_missing = role_standards(context, role)
    errors += [f"standard apontado no ledger não existe: standards/{f}" for f in std_missing]
    std_dir = (context / ".akp" / "standards").as_posix()
    std_lines = []
    for f in stds:
        t = md_title(context / ".akp" / "standards" / f)
        std_lines.append(f"`{std_dir}/{f}`" + (f" ({t})" if t else ""))

    skill_ids = list(fm.get("skills") or [])
    extra = ((profile.get("skills") or {}).get("extra") or {})
    for sid in list(extra.get("*") or []) + list(extra.get(role) or []):
        if sid not in skill_ids:
            skill_ids.append(sid)
    disabled = set((profile.get("skills") or {}).get("disabled") or [])
    skill_lines = []
    for sid in skill_ids:
        if sid in disabled:
            continue
        sp = skills_dir / sid / "SKILL.md"
        if not sp.exists():
            errors.append(f"skill fora do hub: {sid} ({sp.as_posix()})")
        skill_lines.append(f"{sid} → `{sp.as_posix()}`")

    tier = fm.get("model_tier")
    model_line = model_text(profile, role, tier) if tier else None
    auto = role_autonomous(pol.get("autonomous"), role, role_ids)
    cfg_lines = tool_config_lines(profile, tools)
    out = [
        f"<!-- gerado pelo akp-init {engine_version(engine)} em {dt.date.today().isoformat()}; "
        f"editar só o bloco \"Ajustes locais\" -->",
        f"# {name} (AKP)",
        "",
        f"Papel AKP: `{role}` ({engine.as_posix()}/roles/{role}/ROLE.md). Placeholders como "
        f"`{{engine_root}}` = `{engine.as_posix()}`, `{{context_root}}` = `{context.as_posix()}`.",
        "",
        body,
        "",
        f"## Do contexto {ctx_name}",
        f"- Contexto: `{context.as_posix()}`; profile: `{context.as_posix()}/.akp/profile.yml`",
        "- Ferramentas ativas:",
        bullets(tool_lines),
    ]
    if ctx_tools:
        out += ["- Configuração das ferramentas neste contexto:", bullets(ctx_tools)]
    if cfg_lines:
        out += ["- Valores das ferramentas (profile tools_config; não repetir nos comandos se o script já lê):",
                bullets(cfg_lines)]
    if std_lines:
        out += ["- Padrões do seu papel (ler antes de agir; valem como parte deste arquivo):", bullets(std_lines)]
    if skill_lines:
        out += ["- Skills (ler o SKILL.md ao usar):", bullets(skill_lines)]
    if model_line:
        out.append(model_line)
    paths = profile.get("paths") or {}
    team_cfg = profile.get("team") or {}
    if paths.get("knowledge"):
        out.append(
            f"- Corpus akp-knowledge (`apis/`, `services/`, `graph/` dos papéis): "
            f"`{context.as_posix()}/{paths['knowledge']}/`"
        )
    if paths.get("activities"):
        out.append(f"- Pastas de atividade: `{context.as_posix()}/{paths['activities']}/<KEY>/`")
    if team_cfg.get("board_table") or team_cfg.get("improvements_table"):
        out.append(
            f"- Tabelas: quadro de cards = `{team_cfg.get('board_table', '-')}`, "
            f"melhorias = `{team_cfg.get('improvements_table', '-')}`"
        )
    board = team_cfg.get("board") or {}
    if board:
        if board.get("key"):
            out.append(f"  - Quadro: uma linha por `{board['key']}`; gravar com upsert "
                       f"(`ON CONFLICT({board['key']})`)")
        if board.get("columns"):
            out.append("  - Colunas: " + ", ".join(f"`{c}`" for c in board["columns"]))
        if board.get("stage_values"):
            out.append("  - Valores de etapa: " + ", ".join(f"`{c}`" for c in board["stage_values"]))
    out += [
        f"- Padrões do contexto: `{context.as_posix()}/.akp/standards/` (team/, gitflow/, deploy/)",
        f"- Ambientes: {env_summary(profile.get('environments'))}",
        *([f"- Caminho para produção: `{(profile.get('gitflow') or {})['production_path']}` "
           f"(gitflow.production_path; a seção \"Produção\" do gitflow do repo vale sobre ele)"]
          if (profile.get("gitflow") or {}).get("production_path") else []),
        *([f"- Teste de aceite: `{(profile.get('testing') or {})['acceptance_env']}` (testing.acceptance_env)"]
          if (profile.get("testing") or {}).get("acceptance_env") else []),
        "- Liberado sem pedir ok (vale sobre as Travas do papel):",
        bullets(auto),
        "- Só com ok humano:",
        bullets(pol.get("human_approval")),
        "- Nunca:",
        bullets(pol.get("forbidden")),
        "- Quem é quem:",
        bullets(who),
        "",
        "## Regras comuns",
        *flows,
        "- Harness OpenBot: pedido a outro agente com `openbot.send_message` e `expectsReply: true` "
        "(termine o turno e espere a resposta); aviso ou resposta com `expectsReply: false`.",
        "",
        LOCAL_HEAD,
        LOCAL_NOTE,
        local.strip("\n") if local else "",
        "",
    ]
    return "\n".join(out), warns, errors


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--context", required=True, type=Path)
    ap.add_argument("--role", required=True)
    ap.add_argument("--agents", nargs="*", default=[])
    ap.add_argument("--existing", type=Path)
    ap.add_argument("--local-file", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--skills-dir", type=Path, help="hub das skills (padrão ~/.akp/skills)")
    ap.add_argument("--check", action="store_true", help="falha se sobrar placeholder, standard ou skill faltando")
    a = ap.parse_args(argv)
    local = existing_local(a.existing)
    if local is None and a.local_file:
        local = a.local_file.read_text(encoding="utf-8")
    text, warns, errors = render(a.engine.resolve(), a.context.resolve(), a.role, parse_agents(a.agents),
                                 local or "", a.skills_dir)
    for w in warns:
        print(f"AVISO: {w}", file=sys.stderr)
    for e in errors:
        print(f"{'ERRO' if a.check else 'AVISO'}: {e}", file=sys.stderr)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 1 if (a.check and errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
