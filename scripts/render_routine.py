#!/usr/bin/env python3
"""Renderiza um modelo de rotina (roles/<papel>/routines/<id>.md) para um contexto.

Placeholders: {{caminho.pontilhado}} ou {{caminho|padrão}}. Sem jinja2.
Fontes (nesta ordem de leitura):
  profile.yml                         -> profile.*, team.*, paths.*, context.*
  .akp/tools/<tracker>/workflow.yml   -> moments.*, board.*, sweep.*, tracker.*, routines.*
  ~/.akp/team-state.json ou --agents  -> roles.<papel>.{id,name}, agent.dir, harness.agents_dir

Placeholder sem valor e sem padrão = erro (lista todos), nunca texto vazio.

Uso:
  render_routine.py --engine E --context C --routine varredura-tracker \
      [--agents orquestrador=<id>:<Nome> ...] [--agents-dir D] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

PH = re.compile(r"\{\{\s*([a-zA-Z0-9_.\-]+)\s*(?:\|([^}]*))?\}\}")


def load_yaml(p: Path) -> dict:
    if not p.exists():
        return {}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def get(d, dotted: str):
    cur = d
    for k in dotted.split("."):
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return None
    return cur


def split_front(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        return yaml.safe_load(fm) or {}, body.lstrip("\n")
    return {}, text


def abs_paths(paths: dict, context: Path) -> dict:
    out = {}
    for k, val in paths.items():
        if isinstance(val, str) and val and not re.match(r"^([A-Za-z]:|/|~)", val):
            val = f"{str(context).replace(chr(92), '/')}/{val}"
        out[k] = val
    return out


def build_vars(engine: Path, context: Path, agents: dict, agents_dir: str | None, owner: str,
               skills_dir: str | None = None) -> dict:
    hub = Path(skills_dir) if skills_dir else Path.home() / ".akp" / "skills"
    skills_dir = str(hub).replace("\\", "/") if hub.exists() else None
    akp = context / ".akp"
    profile = load_yaml(akp / "profile.yml")
    tracker_type = get(profile, "tracker.type") or "jira"
    wf = load_yaml(akp / "tools" / tracker_type / "workflow.yml")

    team_state = {}
    ts = Path.home() / ".akp" / "team-state.json"
    if ts.exists():
        team_state = json.loads(ts.read_text(encoding="utf-8"))
    roles = {}
    for rid, info in (team_state.get("roles") or {}).items():
        roles[rid] = dict(info)
    for rid, info in agents.items():
        roles.setdefault(rid, {}).update(info)
    for rid, info in roles.items():
        info.setdefault("name", rid)

    adir = agents_dir or team_state.get("agents_dir") or str(Path.home() / "OpenBot" / "Agents")
    board = wf.get("board") or {}
    sweep = dict(board.get("sweep") or {})
    cols = board.get("columns") or []
    sweep.setdefault("stale_after_h", next((c.get("stale_after_h") for c in cols if c.get("stale_after_h")), None))

    def role_label(r: str) -> str:
        info = roles.get(r) or {}
        return f"{info.get('name', r)} ({info['id']})" if info.get("id") else info.get("name", r)

    lines = []
    for c in cols:
        if c.get("sweep", True) is False:
            continue
        act = f": {c['action']}" if c.get("action") else ""
        lines.append(f"- {c['status']} -> {role_label(c['owner'])}{act}")
    ov = sweep.get("overrides") or {}
    ov_text = "".join(f"; {st}: menos de {h} horas" for st, h in ov.items())

    owner_info = roles.get(owner) or {}
    v = {
        "profile": profile,
        "team": profile.get("team") or {},
        "paths": abs_paths(profile.get("paths") or {}, context),
        "refine": profile.get("refine") or {},
        "gitflow": profile.get("gitflow") or {},
        "context": {"label": profile.get("context") if isinstance(profile.get("context"), str) else context.name,
                    "root": str(context).replace("\\", "/")},
        "moments": wf.get("moments") or {},
        "tracker": wf.get("tracker") or {},
        "routines": wf.get("routines") or {},
        "board": {**board, "owners_block": "\n".join(lines),
                  "in_progress_statuses": ", ".join(board.get("in_progress") or []) or None},
        "sweep": {**sweep, "overrides_text": ov_text},
        "roles": roles,
        "harness": {"agents_dir": adir.replace("\\", "/")},
        "agent": {"dir": (owner_info.get("dir") or (f"{adir}/{owner_info['id']}" if owner_info.get("id") else None))},
        # o hub (~/.akp/skills) só existe depois de link_skills --apply; sem ele a rotina
        # apontaria para skill inexistente, então vira FALTA (pode forçar com --skills-dir)
        "skills": {"dir": skills_dir},
    }
    if v["agent"]["dir"]:
        v["agent"]["dir"] = v["agent"]["dir"].replace("\\", "/")
    return v


def render(text: str, v: dict) -> tuple[str, list[str]]:
    missing: list[str] = []

    def sub(m):
        key, default = m.group(1), m.group(2)
        val = get(v, key)
        if val is None or val == "":
            if default is not None:
                return default
            missing.append(key)
            return m.group(0)
        if isinstance(val, (list, tuple)):
            return ", ".join(map(str, val))
        return str(val)

    out = PH.sub(sub, text)
    # segunda passada: valores que trazem placeholders (ex.: texto do tracker)
    out = PH.sub(sub, out)
    return out, sorted(set(missing))


def parse_agents(items: list[str]) -> dict:
    res = {}
    for it in items or []:
        role, _, rest = it.partition("=")
        aid, _, name = rest.partition(":")
        res[role] = {"id": aid} | ({"name": name} if name else {})
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--context", required=True)
    ap.add_argument("--routine", required=True)
    ap.add_argument("--agents", action="append", default=[])
    ap.add_argument("--agents-dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--skills-dir", help="pasta das skills (padrão: hub ~/.akp/skills)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows: console cp1252 quebra com → e acentos

    engine = Path(a.engine)
    team = load_yaml(engine / "roles" / "team.yml")
    spec = (team.get("routines") or {}).get(a.routine)
    if not spec:
        print(f"rotina desconhecida: {a.routine}", file=sys.stderr)
        return 2
    fm, body = split_front((engine / spec["template"]).read_text(encoding="utf-8"))
    v = build_vars(engine, Path(a.context), parse_agents(a.agents), a.agents_dir, spec["owner"], a.skills_dir)
    instr, miss1 = render(body, v)
    name, miss2 = render(str(fm.get("name", a.routine)), v)
    sched = json.loads(render(json.dumps(fm.get("schedule", {}), ensure_ascii=False), v)[0])
    missing = sorted(set(miss1 + miss2))
    if missing:
        print("FALTA no contexto: " + ", ".join(missing), file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"name": name, "owner": spec["owner"], "schedule": sched,
                          "limitPolicy": fm.get("limitPolicy"), "missedPolicy": fm.get("missedPolicy"),
                          "instruction": instr.strip()}, ensure_ascii=False, indent=2))
    else:
        print(instr.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
