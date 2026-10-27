from __future__ import annotations

from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2]


def test_report_template_has_k8s_namespace_slots() -> None:
    text = (SKILL_DIR / "report-template.md").read_text(encoding="utf-8")
    assert "deploy_namespace:" in text
    assert "Namespace K8s:" in text
    assert "README" in text


def test_analyse_saida_requires_deploy_line() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert "deploy: namespace=" in text
    assert "deploy_namespace" in text
    assert "4c." in text or "4c " in text


def test_analyse_requires_http_path_match_and_edges_in_saida() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert "2d." in text
    assert "PATH HTTP" in text
    assert "Arestas gravadas:" in text
    assert "hostname está no Consul" in text or "host vive no Consul" in text
    assert "from: api:<app>" in text
    assert "BFF-proxy" in text
