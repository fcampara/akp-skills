from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import packs as pk  # noqa: E402


def test_load_active_packs_from_profile(tmp_path: Path) -> None:
    akp = tmp_path / ".akp"
    folder = akp / "packs" / "alpha"
    folder.mkdir(parents=True)
    (folder / "pack.yml").write_text("skill: akp-analyse\nrequires: {}\n", encoding="utf-8")
    (akp / "profile.yml").write_text(
        "schema_version: 1\ncontext: t\nlabel: T\npaths:\n  repos_root: /tmp\npacks: [alpha, missing]\n",
        encoding="utf-8",
    )
    loaded = pk.load_active_packs(tmp_path)
    assert [p["id"] for p in loaded] == ["alpha"]
    assert loaded[0]["path"] == folder


def test_load_active_packs_from_packs_yml_when_profile_omits(tmp_path: Path) -> None:
    akp = tmp_path / ".akp"
    folder = akp / "packs" / "beta"
    folder.mkdir(parents=True)
    (folder / "pack.yml").write_text("skill: akp-analyse\n", encoding="utf-8")
    (akp / "packs" / "packs.yml").write_text("active: [beta]\n", encoding="utf-8")
    (akp / "profile.yml").write_text(
        "schema_version: 1\ncontext: t\nlabel: T\npaths:\n  repos_root: /tmp\n",
        encoding="utf-8",
    )
    loaded = pk.load_active_packs(tmp_path)
    assert [p["id"] for p in loaded] == ["beta"]


def test_load_active_packs_empty_without_akp(tmp_path: Path) -> None:
    assert pk.load_active_packs(tmp_path) == []
