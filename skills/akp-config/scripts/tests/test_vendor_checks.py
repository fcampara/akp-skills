from __future__ import annotations

import shutil
from pathlib import Path

import checks

ENGINE_ROOT = Path(__file__).resolve().parents[4]


def _engine(tmp: Path, catalog: str) -> Path:
    e = tmp / "engine"
    (e / "skills").mkdir(parents=True)
    (e / "scripts").mkdir()
    shutil.copy(ENGINE_ROOT / "scripts" / "vendor_sync.py", e / "scripts" / "vendor_sync.py")
    (e / "skills" / "catalog.yml").write_text(catalog, encoding="utf-8")
    return e


CAT = """sources:
  org: { repo: org/repo, ref: abc1234, license: MIT }
  sobra: { repo: x/y, ref: def5678, license: MIT }
skills:
  - { id: a, kind: external, path: skills/a, source: org, roles: [x] }
"""


def test_fonte_nao_baixada_e_fonte_sem_uso_viram_aviso(tmp_path):
    fs = checks.check_vendor(_engine(tmp_path, CAT), tmp_path / "vendor")
    got = {(f.level, f.item) for f in fs}
    assert got == {("aviso", "vendor.org"), ("aviso", "vendor.sobra")}
    org = next(f for f in fs if f.item == "vendor.org")
    assert "não baixada" in org.message and "--apply" in org.fix


def test_copia_sem_git_pede_revisao(tmp_path):
    (tmp_path / "vendor" / "org__repo").mkdir(parents=True)
    fs = checks.check_vendor(_engine(tmp_path, CAT), tmp_path / "vendor")
    org = next(f for f in fs if f.item == "vendor.org")
    assert "cópia sem git" in org.message


def test_sem_externas_fica_ok(tmp_path):
    fs = checks.check_vendor(_engine(tmp_path, "sources: {}\nskills: []\n"), tmp_path / "vendor")
    assert [(f.level, f.item) for f in fs] == [("ok", "vendor")]


def test_engine_sem_script_nao_checa(tmp_path):
    assert checks.check_vendor(tmp_path, tmp_path / "vendor") == []
