import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import upstream_check as uc  # noqa: E402


def g(cwd: Path, *a: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd,
                          check=True, capture_output=True, text=True).stdout.strip()


def _upstream(tmp: Path) -> tuple[Path, str]:
    up = tmp / "remotes" / "org" / "repo"
    (up / "skills" / "a").mkdir(parents=True)
    g(up.parent, "init", "-q", "-b", "main", "repo")
    (up / "skills" / "a" / "SKILL.md").write_text("v1\n", encoding="utf-8")
    (up / "agents").mkdir()
    (up / "agents" / "rev.md").write_text("r1\n", encoding="utf-8")
    g(up, "add", "-A")
    g(up, "commit", "-q", "-m", "v1")
    pin = g(up, "rev-parse", "--short", "HEAD")
    (up / "skills" / "a" / "SKILL.md").write_text("v2\n", encoding="utf-8")
    (up / "skills" / "b").mkdir()
    (up / "skills" / "b" / "SKILL.md").write_text("novo\n", encoding="utf-8")
    g(up, "add", "-A")
    g(up, "commit", "-q", "-m", "v2")
    return up, pin


def _engine(tmp: Path, pin: str) -> Path:
    e = tmp / "engine" / "skills"
    e.mkdir(parents=True)
    (e / "catalog.yml").write_text(f"""sources:
  org: {{ repo: org/repo, ref: {pin} }}
  solta: {{ repo: org/repo, ref: main }}
skills:
  - {{ id: a, kind: external, path: skills/a, source: org, roles: [x] }}
  - {{ id: meu, kind: core, forked_from: org/repo@{pin}, upstream_paths: [agents/rev.md], roles: [x] }}
""", encoding="utf-8")
    return tmp / "engine"


def test_detects_change_floating_pin_and_new(tmp_path: Path):
    up, pin = _upstream(tmp_path)
    engine = _engine(tmp_path, pin)
    tpl = (tmp_path / "remotes").as_uri() + "/{repo}"
    rep = uc.run(engine, tmp_path / "cache", tpl, offline=False)
    items = {it["who"]: it for it in rep["repos"][0]["items"]}
    assert items["skill:a"]["commits"] == 1
    assert "skills/a/SKILL.md" in " ".join(items["skill:a"]["files"])
    assert items["fork:meu"]["commits"] == 0
    assert items["source:solta"]["floating"]
    assert rep["repos"][0]["new"] == ["skills/b/SKILL.md"]
    md = uc.to_md(rep)
    assert "sem pin" in md and "skill:a" in md
    revisar = md.split("## O que revisar", 1)[1]
    assert "skill:a: 1 commit" in revisar and "source:solta" in revisar and "skills/b/SKILL.md" in revisar
    assert "fork:meu" not in revisar  # sem mudança fica só na tabela
    # offline reutiliza o espelho; sem espelho vira erro legível, não exceção
    assert uc.run(engine, tmp_path / "cache", tpl, offline=True)["repos"][0]["head"]
    assert "sem espelho" in uc.run(engine, tmp_path / "vazio", tpl, offline=True)["repos"][0]["error"]
