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


def _passo(text: str, inicio: str, fim: str) -> str:
    return text[text.index(inicio):text.index(fim)]


def test_analyse_produto_step_9b() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    passo = _passo(text, "- [ ] 9b. PRODUTO", "- [ ] 10.")
    assert text.index("- [ ] 9. ") < text.index("- [ ] 9b. PRODUTO")
    assert "produto/<slug>.md" in passo and "`Inferido`" in passo
    assert "validate_knowledge.py" in passo and "--app <app>" in passo
    assert "da ficha" in passo  # domain do produto = o da ficha
    assert "- produto/<slug>.md: <criado|atualizado|n/a>" in text
    assert "--skill produto" in text and "produto.md" in text


def test_analyse_reanalise_never_rewrites_validated_produto() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    passo = _passo(text, "- [ ] 8d.", "- [ ] 9. ")
    assert "`Confirmado`/`Corrigido` nunca" in passo
    assert "`pendente`" in passo and "## Divergências da reanálise" in passo
    assert "`Obsoleta`" in passo and "Nunca apagar" in passo


def test_analyse_produto_anti_patterns_and_queue() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    anti = text[text.index("## Anti-padrões"):]
    for trecho in ("sem traduzir", "Regra de produto sem evidência", "intenção", "validado_por"):
        assert trecho in anti
    mapa = _passo(text, "## Mapa sob demanda", "## Relatório (template)")
    assert "`produto`" in mapa and "produto-sem-arquivo" in mapa


def test_report_template_bff_proxy_matches_skill() -> None:
    text = (SKILL_DIR / "report-template.md").read_text(encoding="utf-8")
    secao = _passo(text, "### 5.5 Exposição HTTP", "## 6.")
    assert "BFF-proxy" in secao and "`owns` `api:<app>`" in secao
    assert "Só SSR ou health" in secao
