"""Avisos `produto-*`, info `produto-sem-arquivo` e métricas `produto_*` do lint."""
from __future__ import annotations

import shutil
import sys
import uuid
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import lint_knowledge as lk  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
MINI = FIXTURES / "mini_docs"
INVALID = FIXTURES / "produto_invalido"
COMMIT = "0a1b2c3d4e5f"  # analyzed_commit de mini_docs/produto/alpha.md


def _context(tmp_path: Path, fixture: str | None = None, *, profile: bool = True) -> Path:
    root = tmp_path / "ctx"
    shutil.copytree(MINI, root / "docs")
    if profile:
        (root / ".akp").mkdir()
        shutil.copy(FIXTURES / "sample_profile.yml", root / ".akp" / "profile.yml")
    if fixture:
        shutil.copy(INVALID / fixture, root / "docs" / "produto" / "alpha.md")
    return root


def _analysis(root: Path, commit: str = COMMIT, body: str = "## Fluxos\n\nPedido sem itens: Inferido.\n") -> None:
    path = root / "docs" / "architecture" / "analyses" / "alpha.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nid: analysis:alpha\ntype: analysis\nanalyzed_commit: {commit}\n---\n\n{body}", encoding="utf-8")


def _product(root: Path, findings: list[lk.Finding], slug: str = "alpha") -> lk.Finding:
    path = root / "docs" / "produto" / f"{slug}.md"
    return next(f for f in findings if f.path == path)


def _lint(root: Path, **kw) -> list[lk.Finding]:
    return lk.lint(root, links=False, **kw)


def test_valid_product_has_no_warning_and_metrics(tmp_path: Path) -> None:
    root = _context(tmp_path)
    _analysis(root)
    found = _product(root, _lint(root))
    assert found.codes == []
    assert found.metrics == {
        "produto_validacao": "inferido", "produto_regras": 2, "produto_confirmadas": 0,
        "produto_duvidas": 1, "produto_divergencias": 0,
    }


def test_jargon_only_outside_evidence(tmp_path: Path) -> None:
    root = _context(tmp_path, "lint-jargao.md")
    found = _product(root, _lint(root))
    assert found.codes == ["produto-jargao"]
    assert "`endpoint`" in found.warns[0] and "BFF" not in found.warns[0]
    assert "endereço do serviço" in found.warns[0]  # equivalente do profile


def test_jargon_needs_profile_block(tmp_path: Path) -> None:
    root = _context(tmp_path, "lint-jargao.md", profile=False)
    assert _product(root, _lint(root)).codes == []


def test_outdated_against_analysis(tmp_path: Path) -> None:
    root = _context(tmp_path)
    _analysis(root, commit="ffffeeeedddd")
    found = _product(root, _lint(root))
    assert found.codes == ["produto-defasado"]
    _analysis(root, commit=COMMIT + "99887766")  # mesmo commit, sha mais longo
    assert _product(root, _lint(root)).codes == []


def test_pending_divergence(tmp_path: Path) -> None:
    root = _context(tmp_path, "lint-divergencia-pendente.md")
    found = _product(root, _lint(root))
    assert found.codes == ["produto-divergencia-pendente"]
    assert found.metrics["produto_divergencias"] == 1


def test_repeated_rule_in_same_domain(tmp_path: Path) -> None:
    root = _context(tmp_path)
    services = root / "docs" / "architecture" / "services"
    (services / "gamma.md").write_text("---\nid: svc:gamma\ntype: service\n---\n# Gamma\n", encoding="utf-8")
    shutil.copy(INVALID / "lint-regra-repetida-gamma.md", root / "docs" / "produto" / "gamma.md")
    findings = _lint(root)
    alpha, gamma = _product(root, findings), _product(root, findings, "gamma")
    # gamma copia as 2 regras de alpha: um aviso por regra, nos dois arquivos
    assert alpha.codes == ["produto-regra-repetida"] * 2 and "`RALPHA-01` repete texto de gamma" in alpha.warns[0]
    assert gamma.codes == ["produto-regra-repetida"] * 2 and "`RGAMMA-01` repete texto de alpha" in gamma.warns[0]
    other = (root / "docs" / "produto" / "gamma.md").read_text(encoding="utf-8").replace("domain: platform", "domain: outro")
    (root / "docs" / "produto" / "gamma.md").write_text(other, encoding="utf-8")
    assert _product(root, _lint(root)).codes == []


def test_confidence_cannot_rise_over_analysis(tmp_path: Path) -> None:
    root = _context(tmp_path, "lint-confianca-sobe.md")
    _analysis(root)  # seção "Fluxos" só com Inferido
    found = _product(root, _lint(root))
    assert found.codes == ["produto-confianca-sobe"] and "RALPHA-02" in found.warns[0]
    _analysis(root, body="## Fluxos\n\nPedido sem itens: Confirmado (`src/pedido.ts`).\n")
    assert _product(root, _lint(root)).codes == []


def test_service_with_analysis_without_product_is_info(tmp_path: Path) -> None:
    root = _context(tmp_path)
    _analysis(root)
    (root / "docs" / "produto" / "alpha.md").unlink()
    findings = _lint(root)
    analysis = root / "docs" / "architecture" / "analyses" / "alpha.md"
    infos = [i for f in findings if f.path == analysis for i in f.info]
    assert [i for i in infos if i.startswith("produto-sem-arquivo: serviço `alpha`")]
    assert not any(c.startswith("produto-") for f in findings for c in f.codes)


def test_report_aggregates_produto_metrics(tmp_path: Path) -> None:
    root = _context(tmp_path, "lint-divergencia-pendente.md")
    _analysis(root)
    services = root / "docs" / "architecture" / "services"
    (services / "beta.md").write_text("---\nid: svc:beta\ntype: service\n---\n# Beta\n", encoding="utf-8")
    beta = root / "docs" / "architecture" / "analyses" / "beta.md"
    beta.write_text("---\nid: analysis:beta\ntype: analysis\nanalyzed_commit: abc1234\n---\n", encoding="utf-8")
    report = lk.to_report(_lint(root), root)
    assert report["metrics"] == {
        "produto_total": 1, "produto_regras": 2, "produto_confirmadas": 0,
        "produto_duvidas": 1, "produto_sem_arquivo": 1,
    }
    entry = report["docs"]["docs/produto/alpha.md"]
    assert entry["kind"] == "doc" and entry["codes"] == ["produto-divergencia-pendente"]


def test_app_filter_keeps_only_that_product(tmp_path: Path) -> None:
    root = _context(tmp_path, "lint-jargao.md")
    assert not [f for f in _lint(root, app="outro") if f.path.parent.name == "produto"]
    assert _product(root, _lint(root, app="alpha")).codes == ["produto-jargao"]


def test_jargon_list_ceiling(tmp_path: Path) -> None:
    root = _context(tmp_path)
    _analysis(root)
    profile = root / ".akp" / "profile.yml"

    def write(n: int) -> None:
        terms = "".join(f"    - termo{i}\n" for i in range(n))
        profile.write_text(f"produto:\n  jargao:\n{terms}", encoding="utf-8")

    write(lk.MAX_JARGAO)
    assert not any(f.path == profile for f in _lint(root))
    write(lk.MAX_JARGAO + 1)
    found = next(f for f in _lint(root) if f.path == profile)
    assert found.codes == ["produto-jargao"]
    assert len(lk.jargon_terms({"produto": {"jargao": [f"t{i}" for i in range(lk.MAX_JARGAO + 50)]}})) == lk.MAX_JARGAO + 1


def test_secret_in_rule_id_never_printed(tmp_path: Path) -> None:
    """O ID da regra entra na mensagem do aviso: passa pelo mesmo redator do validate."""
    root = _context(tmp_path, "lint-confianca-sobe.md")
    _analysis(root)
    path = root / "docs" / "produto" / "alpha.md"
    gerado = uuid.uuid4().hex
    path.write_text(path.read_text(encoding="utf-8").replace("| RALPHA-02 |", "| RALPHA-02 tok" + f"en={gerado} |"), encoding="utf-8")
    found = _product(root, _lint(root))
    assert found.codes == ["produto-confianca-sobe"]
    assert gerado not in found.warns[0] and "***" in found.warns[0]


def test_fonte_analise_cannot_leave_the_corpus(tmp_path: Path) -> None:
    """`fonte_analise: analysis:../..` não lê `.md` fora de `analyses/` (nem expõe o commit dele)."""
    root = _context(tmp_path)
    outside = tmp_path / "fora.md"
    outside.write_text("---\nanalyzed_commit: ffffeeeedddd\n---\n", encoding="utf-8")
    path = root / "docs" / "produto" / "alpha.md"
    rel = "../../../../fora"
    path.write_text(path.read_text(encoding="utf-8").replace("fonte_analise: analysis:alpha", f"fonte_analise: analysis:{rel}"), encoding="utf-8")
    assert lk._app_of(lk.parse(path)) == ""
    assert _product(root, _lint(root)).codes == []


def test_ficha_analysis_field_cannot_leave_the_corpus(tmp_path: Path) -> None:
    root = _context(tmp_path)
    (root / "docs" / "produto" / "alpha.md").unlink()
    (tmp_path / "fora.md").write_text("---\nid: analysis:fora\n---\n", encoding="utf-8")
    ficha = root / "docs" / "architecture" / "services" / "alpha.md"
    text = ficha.read_text(encoding="utf-8").replace("---\n", "---\nanalysis: ../../../fora.md\n", 1)
    ficha.write_text(text, encoding="utf-8")
    infos = [i for f in _lint(root) for i in f.info if i.startswith("produto-sem-arquivo")]
    assert infos == []


def test_fonte_analise_with_valid_prefix_cannot_leave_the_corpus(tmp_path: Path) -> None:
    """Começa com slug válido e sobe depois (mutante P11: `match` em vez de `fullmatch`)."""
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    path.write_text(path.read_text(encoding="utf-8").replace("fonte_analise: analysis:alpha", "fonte_analise: analysis:alpha/../../fora"), encoding="utf-8")
    assert lk._app_of(lk.parse(path)) == ""


def test_analysis_not_utf8_does_not_break_lint(tmp_path: Path) -> None:
    """Análise em cp1252 (entrada externa): o lint segue e avisa, sem UnicodeDecodeError."""
    root = _context(tmp_path)
    path = root / "docs" / "architecture" / "analyses" / "alpha.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"---\nid: analysis:alpha\nanalyzed_commit: {COMMIT}\n---\n\n## Fluxos\n\nAção: Inferido.\n".encode("cp1252"))
    findings = _lint(root)
    found = _product(root, findings)
    assert found.codes == ["analise-ilegivel"]
    assert "ilegível" in found.warns[0]
    assert next(f for f in findings if f.path == path).codes == ["analise-ilegivel"]
