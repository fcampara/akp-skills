from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import render as rd  # noqa: E402


def test_render_includes_pack_report_section(tmp_path: Path, monkeypatch) -> None:
    akp = tmp_path / ".akp"
    pack = akp / "packs" / "http-proxy-routes"
    pack.mkdir(parents=True)
    (pack / "pack.yml").write_text("skill: akp-analyse\n", encoding="utf-8")
    (pack / "report-section.md").write_text(
        "### 5.5 Exposição HTTP / frontend\n\nCruzar routes.yaml.\n",
        encoding="utf-8",
    )
    (akp / "profile.yml").write_text(
        "schema_version: 1\ncontext: t\nlabel: T\npaths:\n  repos_root: /tmp\n"
        "packs: [http-proxy-routes]\n",
        encoding="utf-8",
    )
    fake_engine = tmp_path / "engine-template.md"
    fake_engine.write_text("# Template genérico\n\n## 1. Resumo\n", encoding="utf-8")
    monkeypatch.setitem(rd.SKILL_TEMPLATES, "analyse", fake_engine)
    monkeypatch.setitem(rd.SKILL_TEMPLATES, "akp-analyse", fake_engine)

    out = rd.render_template("analyse", tmp_path)
    assert "# Template genérico" in out
    assert "<!-- pack:http-proxy-routes -->" in out
    assert "### 5.5 Exposição HTTP / frontend" in out


def test_render_replaces_matching_heading_in_place(tmp_path: Path, monkeypatch) -> None:
    akp = tmp_path / ".akp"
    pack = akp / "packs" / "http-proxy-routes"
    pack.mkdir(parents=True)
    (pack / "pack.yml").write_text("skill: akp-analyse\n", encoding="utf-8")
    (pack / "report-section.md").write_text(
        "### 5.5 Exposição HTTP / frontend\n\nCruzar routes.yaml.\n",
        encoding="utf-8",
    )
    (akp / "profile.yml").write_text(
        "schema_version: 1\ncontext: t\nlabel: T\npaths:\n  repos_root: /tmp\n"
        "packs: [http-proxy-routes]\n",
        encoding="utf-8",
    )
    fake_engine = tmp_path / "engine-template.md"
    fake_engine.write_text(
        "# Template\n\n### 5.5 Exposição HTTP / frontend\n\nStub genérico.\n\n## 6. Depois\n",
        encoding="utf-8",
    )
    monkeypatch.setitem(rd.SKILL_TEMPLATES, "analyse", fake_engine)
    monkeypatch.setitem(rd.SKILL_TEMPLATES, "akp-analyse", fake_engine)

    out = rd.render_template("analyse", tmp_path)
    assert out.count("### 5.5 Exposição HTTP / frontend") == 1
    assert "Stub genérico" not in out
    assert "Cruzar routes.yaml." in out
    assert "<!-- pack:http-proxy-routes -->" in out
    assert out.index("<!-- pack:http-proxy-routes -->") < out.index("## 6. Depois")


def test_render_unknown_skill_exits() -> None:
    try:
        rd.render_template("nope", Path("/tmp"))
    except SystemExit as exc:
        assert "sem template" in str(exc)
    else:
        raise AssertionError("expected SystemExit")
