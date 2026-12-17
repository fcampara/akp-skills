"""render_agent_md: "Do contexto" aponta padrões, autonomia, skills e modelo; --check pega buracos."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_agent_md as r  # noqa: E402


def _w(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _setup(tmp: Path, extra_skill="akp-git"):
    eng, ctx, hub = tmp / "engine", tmp / "ctx", tmp / "hub"
    _w(eng / "roles" / "qa" / "ROLE.md",
       "---\nid: qa\nname: QA\nmodel_tier: standard\nskills: [akp-knowledge]\n---\n# QA\n"
       "Roteiro em `{paths.shared}/qa/<KEY>/` e atividades em `{activities}/`.\n")
    _w(eng / "roles" / "team.yml", yaml.safe_dump({"roles": [{"id": "qa"}, {"id": "release"}]}))
    _w(eng / "flows" / "feature.md", "# Feature\n")
    _w(eng / "tools" / "gitlab" / "TOOL.md", "# gitlab\n")
    profile = {
        "context": "X", "paths": {"shared": "C:/Shared", "activities": "atividades"},
        "tools": ["gitlab"],
        "skills": {"extra": {"qa": [extra_skill]}},
        "team": {"model_map": {"standard": "sonnet", "subagent_read": "haiku"},
                 "board": {"key": "card", "columns": ["card", "etapa"]}},
        "policies": {"autonomous": ["qa: documentar falha sem ok", "release: merge na develop",
                                    "todos: mover status"],
                     "human_approval": ["produção"]},
        "tools_config": {"gitlab": {"host": "git.x", "token_env": "SEGREDO"}},
    }
    _w(ctx / ".akp" / "profile.yml", yaml.safe_dump(profile, allow_unicode=True))
    _w(ctx / ".akp" / "standards" / "team" / "qa-processo.md", "# QA: processo\n")
    _w(ctx / ".akp" / "standards" / "team" / "comum.md", "# Comum\n")
    _w(ctx / ".akp" / "team" / "parity.yml", yaml.safe_dump(
        {"agents": {"qa": {"rules": {"a1": {"text": "t", "to": "standards:team/comum.md#x"}}}}}))
    for s in ("akp-knowledge", "akp-git"):
        _w(hub / s / "SKILL.md", "---\nname: s\n---\n")
    return eng, ctx, hub


def test_do_contexto_aponta_tudo(tmp_path):
    eng, ctx, hub = _setup(tmp_path)
    text, _, errors = r.render(eng, ctx, "qa", {}, "", hub)
    assert errors == []
    assert "C:/Shared/qa/<KEY>/" in text and "{paths.shared}" not in text
    assert f"{ctx.as_posix()}/atividades/" in text
    assert "team/qa-processo.md` (QA: processo)" in text
    assert "team/comum.md" in text  # destino do ledger, mesmo sem prefixo do papel
    assert "documentar falha sem ok" in text and "mover status" in text
    assert "merge na develop" not in text  # autonomia de outro papel
    assert "akp-git →" in text and "akp-knowledge →" in text
    assert "nível `standard` → sonnet" in text and "→ haiku" in text
    assert "ON CONFLICT(card)" in text
    assert "host=`git.x`" in text and "SEGREDO" not in text
    assert "expectsReply: true" in text


def test_check_falha_em_buraco(tmp_path):
    eng, ctx, hub = _setup(tmp_path, extra_skill="payload")
    role = eng / "roles" / "qa" / "ROLE.md"
    role.write_text(role.read_text(encoding="utf-8") + "Ver {paths.inexistente}.\n", encoding="utf-8")
    _, _, errors = r.render(eng, ctx, "qa", {}, "", hub)
    assert any("skill fora do hub: payload" in e for e in errors)
    assert any("{paths.inexistente}" in e for e in errors)


def test_modelo_pelo_catalogo_models(tmp_path):
    p = {"models": {"tiers": {"standard": {"model": "m-std", "fallback": ["m-b"]},
                              "subagent_read": {"model": "m-read"}},
                    "role_overrides": {"orquestrador": {"model": "m-big", "fallback": ["m-std"]}}},
         "team": {"model_map": {"standard": "velho"}}}
    assert r.model_text(p, "qa", "standard") == (
        "- Modelo: nível `standard` → m-std (reservas: m-b); sub-agente de leitura/busca (`subagent_read`) → m-read")
    o = r.model_text(p, "orquestrador", "standard")
    assert o.startswith("- Modelo: m-big (reservas: m-std), ajuste do papel") and "m-read" in o
    assert "→ velho" in r.model_text({"team": {"model_map": {"standard": "velho"}}}, "qa", "standard")
