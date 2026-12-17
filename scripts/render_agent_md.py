#!/usr/bin/env python3
"""Gera o AGENTS.md de um papel do AKP para um contexto (akp-init, harness-openbot passo f).

Formato: harness-openbot.md, seção "AGENTS.md gerado".
  corpo do ROLE.md (sem frontmatter) + "Do contexto" + "Regras comuns" + "Ajustes locais".

O bloco "Ajustes locais" de um AGENTS.md existente (--existing) é preservado;
sem ele, usa o texto de --local-file (ex.: regras de modo teste).

Uso:
  render_agent_md.py --engine E --context C --role qa \
      [--agents papel=<id>:<Nome> ...] [--existing AGENTS.md] [--local-file F] [--out F]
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


def render(engine: Path, context: Path, role: str, agents: dict, local: str) -> tuple[str, list[str]]:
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

    body = body.strip("\n")
    body = re.sub(r"^# .*\n", "", body, count=1).strip("\n")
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
    out += [
        f"- Padrões do contexto: `{context.as_posix()}/.akp/standards/` (team/, gitflow/, deploy/)",
        f"- Ambientes: {env_summary(profile.get('environments'))}",
        "- Só com ok humano:",
        bullets(pol.get("human_approval")),
        "- Nunca:",
        bullets(pol.get("forbidden")),
        "- Quem é quem:",
        bullets(who),
        "",
        "## Regras comuns",
        *flows,
        "",
        LOCAL_HEAD,
        LOCAL_NOTE,
        local.strip("\n") if local else "",
        "",
    ]
    return "\n".join(out), warns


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
    a = ap.parse_args(argv)
    local = existing_local(a.existing)
    if local is None and a.local_file:
        local = a.local_file.read_text(encoding="utf-8")
    text, warns = render(a.engine.resolve(), a.context.resolve(), a.role, parse_agents(a.agents), local or "")
    for w in warns:
        print(f"AVISO: {w}", file=sys.stderr)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
