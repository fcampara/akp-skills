"""Catálogo de skills coerente com roles/ e skills/."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CAT = yaml.safe_load((ROOT / "skills/catalog.yml").read_text(encoding="utf-8"))
TEAM = yaml.safe_load((ROOT / "roles/team.yml").read_text(encoding="utf-8"))
ROLES = {r["id"] for r in TEAM["roles"]}


def _frontmatter(p: Path) -> dict:
    t = p.read_text(encoding="utf-8")
    return yaml.safe_load(t.split("---")[1])


def test_ids_unicos_e_papeis_validos():
    ids = [s["id"] for s in CAT["skills"]]
    assert len(ids) == len(set(ids))
    for s in CAT["skills"]:
        for r in s["roles"]:
            assert r == "*" or r in ROLES, (s["id"], r)


def test_core_existe_e_external_tem_fonte():
    for s in CAT["skills"]:
        if s["kind"] == "core":
            assert (ROOT / "skills" / s["id"] / "SKILL.md").is_file(), s["id"]
        elif s["kind"] == "external":
            assert s["source"] in CAT["sources"] and s.get("path"), s["id"]
        else:
            assert s["kind"] == "process"
            if s.get("status") != "planned":
                assert (ROOT / "skills" / s["id"] / "SKILL.md").is_file(), s["id"]


def test_role_md_bate_com_catalogo():
    by_role = {r: set() for r in ROLES}
    for s in CAT["skills"]:
        for r in (ROLES if "*" in s["roles"] else s["roles"]):
            by_role[r].add(s["id"])
    for r in ROLES:
        fm = _frontmatter(ROOT / "roles" / r / "ROLE.md")
        falta = set(fm.get("skills") or []) - by_role[r]
        assert not falta, (r, falta)
