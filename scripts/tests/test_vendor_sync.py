import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vendor_sync as vs  # noqa: E402


def g(cwd: Path, *a: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd,
                          check=True, capture_output=True, text=True).stdout.strip()


def _upstream(tmp: Path) -> tuple[Path, str, str]:
    up = tmp / "remotes" / "org" / "repo"
    (up / "skills" / "a").mkdir(parents=True)
    g(up.parent, "init", "-q", "-b", "main", "repo")
    (up / "skills" / "a" / "SKILL.md").write_text("v1\n", encoding="utf-8")
    (up / "skills" / "b").mkdir()
    (up / "skills" / "b" / "SKILL.md").write_text("b\n", encoding="utf-8")
    (up / "skills" / "b" / "run.sh").write_text("echo\n", encoding="utf-8")
    (up / "fora").mkdir()
    (up / "fora" / "x.md").write_text("não baixa\n", encoding="utf-8")
    g(up, "add", "-A")
    g(up, "commit", "-q", "-m", "v1")
    pin = g(up, "rev-parse", "--short", "HEAD")
    (up / "skills" / "a" / "SKILL.md").write_text("v2\n", encoding="utf-8")
    g(up, "commit", "-qam", "v2")
    return up, pin, g(up, "rev-parse", "--short", "HEAD")


def _engine(tmp: Path, pin: str, extra: str = "", reviewed: str = "") -> Path:
    e = tmp / "engine" / "skills"
    e.mkdir(parents=True, exist_ok=True)
    rv = f", scripts_reviewed: {reviewed}" if reviewed else ""
    (e / "catalog.yml").write_text(f"""sources:
  org: {{ repo: org/repo, ref: {pin}, license: MIT }}
  parada: {{ repo: outra/coisa, ref: abc1234, license: MIT }}
skills:
  - {{ id: a, kind: external, path: skills/a, source: org, roles: [x] }}
  - {{ id: b, kind: external, path: skills/b, source: org, roles: [x]{rv} }}
{extra}""", encoding="utf-8")
    return e.parent


def _run(tmp: Path, engine: Path, apply: bool) -> dict:
    return vs.run(engine, tmp / "vendor", apply, f"file://{tmp}/remotes/{{repo}}")


def test_dry_run_nao_baixa_e_aponta_fonte_sem_uso(tmp_path):
    _, pin, _ = _upstream(tmp_path)
    rep = _run(tmp_path, _engine(tmp_path, pin), apply=False)
    assert [s["state"] for s in rep["sources"]] == ["baixar"]
    assert rep["unused"] == ["parada"]
    assert not rep["ok"]
    assert not (tmp_path / "vendor").exists()


def test_apply_baixa_no_pin_so_com_as_pastas_das_skills(tmp_path):
    _, pin, _ = _upstream(tmp_path)
    rep = _run(tmp_path, _engine(tmp_path, pin), apply=True)
    src = rep["sources"][0]
    assert src["state"] == "ok" and src["done"] == "baixado"
    d = tmp_path / "vendor" / "org__repo"
    assert (d / "skills" / "a" / "SKILL.md").read_text(encoding="utf-8") == "v1\n"
    assert not (d / "fora").exists()
    assert rep["ok"]


def test_scripts_geram_aviso_ate_revisar_no_pin(tmp_path):
    _, pin, _ = _upstream(tmp_path)
    rep = _run(tmp_path, _engine(tmp_path, pin), apply=True)
    b = next(k for k in rep["sources"][0]["skills"] if k["id"] == "b")
    assert b["scripts"] == ["run.sh"]
    rep = _run(tmp_path, _engine(tmp_path, pin, reviewed=pin), apply=False)
    b = next(k for k in rep["sources"][0]["skills"] if k["id"] == "b")
    assert "scripts" not in b


def test_versao_diferente_volta_ao_pin(tmp_path):
    _, pin, novo = _upstream(tmp_path)
    eng = _engine(tmp_path, pin)
    _run(tmp_path, eng, apply=True)
    d = tmp_path / "vendor" / "org__repo"
    g(d, "checkout", "-q", "--detach", novo)
    assert vs.pin_state(d, pin) == "VERSÃO"
    rep = _run(tmp_path, eng, apply=True)
    assert rep["sources"][0]["state"] == "ok" and rep["sources"][0]["done"] == "voltou ao pin"


def test_alterado_a_mao_e_copia_sem_git_nao_sao_tocados(tmp_path):
    _, pin, _ = _upstream(tmp_path)
    eng = _engine(tmp_path, pin)
    _run(tmp_path, eng, apply=True)
    d = tmp_path / "vendor" / "org__repo"
    (d / "skills" / "a" / "SKILL.md").write_text("mexido\n", encoding="utf-8")
    rep = _run(tmp_path, eng, apply=True)
    assert rep["sources"][0]["state"] == "ALTERADO"
    assert (d / "skills" / "a" / "SKILL.md").read_text(encoding="utf-8") == "mexido\n"
    copia = tmp_path / "copia"
    copia.mkdir()
    assert vs.pin_state(copia, pin) == "SEM GIT"


def test_link_skills_acusa_fonte_fora_do_pin(tmp_path):
    import link_skills
    _, pin, novo = _upstream(tmp_path)
    eng = _engine(tmp_path, pin)
    vendor = tmp_path / "vendor"
    assert link_skills.pin_problems(eng, vendor) == {}  # pasta ausente já sai como FALTA FONTE
    _run(tmp_path, eng, apply=True)
    assert link_skills.pin_problems(eng, vendor) == {}
    g(vendor / "org__repo", "checkout", "-q", "--detach", novo)
    probs = link_skills.pin_problems(eng, vendor)
    assert sorted(probs) == ["a", "b"]
    assert probs["a"].startswith("VERSÃO") and f"org/repo@{pin}" in probs["a"]


def test_skill_sem_skill_md_no_pin(tmp_path):
    _, pin, _ = _upstream(tmp_path)
    extra = "  - { id: c, kind: external, path: skills/a, source: org, roles: [x] }\n" \
            "  - { id: d, kind: external, path: fora, source: org, roles: [x] }\n"
    rep = _run(tmp_path, _engine(tmp_path, pin, extra=extra), apply=True)
    faltam = [k["id"] for k in rep["sources"][0]["skills"] if not k["ok"]]
    assert faltam == ["d"]
    assert not rep["ok"]


def test_skill_nova_em_fonte_ja_baixada_entra_no_apply(tmp_path):
    _, pin, _ = _upstream(tmp_path)
    so_a = _engine(tmp_path, pin).joinpath("skills", "catalog.yml")
    so_a.write_text(so_a.read_text(encoding="utf-8").replace(
        "  - { id: b, kind: external, path: skills/b, source: org, roles: [x] }\n", ""), encoding="utf-8")
    eng = so_a.parent.parent
    _run(tmp_path, eng, apply=True)
    d = tmp_path / "vendor" / "org__repo"
    assert not (d / "skills" / "b").exists()
    eng = _engine(tmp_path, pin)  # catálogo ganha b, da mesma fonte
    rep = _run(tmp_path, eng, apply=False)
    b = next(k for k in rep["sources"][0]["skills"] if k["id"] == "b")
    assert not b["ok"] and b["in_pin"]
    assert "FORA DO SPARSE" in vs.to_text(rep, apply=False)
    rep = _run(tmp_path, eng, apply=True)
    assert (d / "skills" / "b" / "SKILL.md").is_file()
    assert rep["ok"] and rep["sources"][0]["done"] == "pastas atualizadas"
