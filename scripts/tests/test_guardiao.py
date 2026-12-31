"""O mapa de conhecimento do guardião acompanha as skills reais do repo."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import harness_lint  # noqa: E402

ENGINE = Path(__file__).resolve().parents[2]
AGENT = ENGINE / "agents" / "guardiao" / "AGENT.md"


def _skills_no_mapa() -> set[str]:
    texto = AGENT.read_text(encoding="utf-8")
    secao = texto.split("## Mapa de conhecimento das skills", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"^\| `([^`]+)` \|", secao, re.M))


def _skills_reais() -> set[str]:
    return {p.parent.name for p in (ENGINE / "skills").glob("*/SKILL.md")}


def test_toda_skill_esta_no_mapa():
    faltam = _skills_reais() - _skills_no_mapa()
    assert not faltam, f"skills fora do mapa do guardião: {sorted(faltam)}"


def test_mapa_nao_cita_skill_inexistente():
    sobram = _skills_no_mapa() - _skills_reais()
    assert not sobram, f"mapa do guardião cita skill que não existe: {sorted(sobram)}"


def test_caminhos_citados_existem():
    assert harness_lint.lint(AGENT, ENGINE, None) == []
