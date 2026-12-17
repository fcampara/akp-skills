import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import harness_lint  # noqa: E402

ENGINE = Path(__file__).resolve().parents[2]


def test_existing_and_missing(tmp_path):
    md = tmp_path / "AGENTS.md"
    md.write_text(
        "- fluxo: `{engine_root}/flows/melhoria-continua.md`\n"
        "- morto: `{engine_root}/flows/nao-existe.md`\n"
        "- skill: `skills/akp-git/`\n"
        "- curinga ignorado: `{context_root}/atividades/<KEY>/`\n"
        "- local: `scripts/x.md`\n"
        "```\n`flows/dentro-de-bloco.md`\n```\n",
        encoding="utf-8",
    )
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "x.md").write_text("x", encoding="utf-8")
    problems = harness_lint.lint(md, ENGINE, None)
    assert [p["ref"] for p in problems] == ["{engine_root}/flows/nao-existe.md"]


def test_exit_code(tmp_path):
    md = tmp_path / "ROLE.md"
    md.write_text("`flows/bug.md`\n", encoding="utf-8")
    assert harness_lint.main([str(md), "--engine", str(ENGINE)]) == 0
    md.write_text("`C:/nao/existe/arquivo.md`\n", encoding="utf-8")
    assert harness_lint.main([str(md), "--engine", str(ENGINE)]) == 1
