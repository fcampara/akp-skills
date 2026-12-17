"""Modelos de rotina renderizam sem placeholder sobrando e sem valor de contexto real."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import render_routine as rr  # noqa: E402

AGENTS = ["orquestrador=agent-o1:Orq", "refinamento=agent-r1:Ref", "tech-lead=agent-t1:TL",
          "dev-backend=agent-b1:BE", "dev-frontend=agent-f1:FE", "qa=agent-q1:QA", "devops=agent-d1:Ops", "release=agent-l1:Rel"]


def _ctx(tmp: Path) -> Path:
    akp = tmp / ".akp"
    (akp / "tools" / "jira").mkdir(parents=True)
    (akp / "profile.yml").write_text(yaml.safe_dump({
        "schema_version": 1, "context": "EX", "label": "Exemplo", "language": "pt-BR",
        "paths": {"repos_root": "/r", "activities": "atividades"},
        "tracker": {"type": "jira"},
        "team": {"approver": "o dono", "board_table": "ex_cards", "improvements_table": "ex_melhorias"},
    }), encoding="utf-8")
    st = {m: {"status": m.upper(), "by": "*"} for m in
          ["dev_started", "awaiting_qa", "in_validation", "ready_for_prod", "blocked"]}
    (akp / "tools" / "jira" / "workflow.yml").write_text(yaml.safe_dump({
        "schema_version": 1, "moments": st,
        "tracker": {"name": "Jira", "board_name": "EX", "access": "MCP x", "load_hint": "",
                    "issue_url": "https://x/<ID>", "mcp": "x",
                    "queries": {"sweep": "project = EX", "intake": "status = Novo", "intake_note": ""}},
        "board": {"columns": [{"status": "A Fazer", "owner": "tech-lead", "stale_after_h": 2, "action": "distribuir"}],
                  "in_progress": ["Em andamento"], "blocked_fallback": "devops ou tech-lead",
                  "sweep": {"cron": "0 9-19 * * 1-5", "repeat_after_h": 4, "blocked_recheck_h": 4,
                            "blocked_external_max_per_day": 2, "overrides": {"Deploy": 24}}},
    }), encoding="utf-8")
    return tmp


def _run(tmp, routine, capsys):
    rc = rr.main(["--engine", str(ROOT), "--context", str(_ctx(tmp)), "--routine", routine,
                  "--agents-dir", "/ag", "--skills-dir", str(tmp), "--json", *sum((["--agents", a] for a in AGENTS), [])])
    out = capsys.readouterr()
    assert rc == 0, out.err
    return json.loads(out.out)


def test_all_routines_render(tmp_path, capsys):
    team = yaml.safe_load((ROOT / "roles" / "team.yml").read_text(encoding="utf-8"))
    for rid in team["routines"]:
        d = tmp_path / rid
        d.mkdir()
        r = _run(d, rid, capsys)
        assert "{{" not in r["instruction"] and "{{" not in r["name"], rid
        assert r["limitPolicy"] in ("skip", "wait")


def test_sweep_values(tmp_path, capsys):
    r = _run(tmp_path, "varredura-tracker", capsys)
    i = r["instruction"]
    assert "- A Fazer -> TL (agent-t1): distribuir" in i
    assert "Deploy: menos de 24 horas" in i
    assert "/ag/agent-o1/scripts/quadro-estado.json" in i
    assert r["schedule"]["expression"] == "0 9-19 * * 1-5"


def test_missing_value_fails(tmp_path, capsys):
    ctx = _ctx(tmp_path)
    (ctx / ".akp" / "tools" / "jira" / "workflow.yml").write_text("schema_version: 1\nmoments: {}\n", encoding="utf-8")
    rc = rr.main(["--engine", str(ROOT), "--context", str(ctx), "--routine", "varredura-tracker"])
    assert rc == 1 and "FALTA" in capsys.readouterr().err


def test_templates_have_no_context_values():
    """Rotina não aponta para um contexto concreto. Placeholder ~/projects/context/<nome> passa."""
    for p in (ROOT / "roles").glob("*/routines/*.md"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if "~/projects/context/" not in line:
                continue
            assert "~/projects/context/<" in line, f"{p.name}: {line.strip()}"
