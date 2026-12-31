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


def test_toda_fonte_tem_licenca_e_toda_externa_resolve_a_sua():
    for key, src in CAT["sources"].items():
        assert src.get("license"), f"sources.{key} sem license"
    for s in CAT["skills"]:
        if s["kind"] != "external":
            continue
        lic = s.get("license") or CAT["sources"][s["source"]]["license"]
        assert lic != "NOASSERTION" or s.get("license_note"), \
            f"{s['id']}: licença indefinida; anotar license da skill ou license_note com o uso permitido"


def test_toda_fonte_tem_uso():
    usadas = {s["source"] for s in CAT["skills"] if s["kind"] == "external"}
    forks = {str(s.get("forked_from", "")).partition("@")[0] for s in CAT["skills"]}
    sobra = {k for k, v in CAT["sources"].items() if k not in usadas and v["repo"] not in forks}
    assert not sobra, f"fontes sem skill que as use: {sorted(sobra)}"


def test_pin_e_commit_nunca_branch():
    for key, src in CAT["sources"].items():
        ref = str(src.get("ref", ""))
        assert len(ref) >= 7 and all(c in "0123456789abcdef" for c in ref.lower()), f"sources.{key}: ref {ref!r}"
