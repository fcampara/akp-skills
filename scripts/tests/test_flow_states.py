"""Blocos de estado de flows/ coerentes com roles/, skills/catalog.yml e flows/moments.yml."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FLOWS = ["feature.md", "bug.md", "qa-fail.md"]
CHAVES = {"estado", "dono", "skill", "momento_entra", "momento_sai", "entra", "sai", "próximo"}
TEAM = yaml.safe_load((ROOT / "roles/team.yml").read_text(encoding="utf-8"))
ROLES = {r["id"] for r in TEAM["roles"]}
CAT = yaml.safe_load((ROOT / "skills/catalog.yml").read_text(encoding="utf-8"))
MOMENTS = set(yaml.safe_load((ROOT / "flows/moments.yml").read_text(encoding="utf-8"))["moments"])
FENCE = re.compile(r"^[ ]*```yaml\n(.*?)^[ ]*```", re.S | re.M)


def _blocos(nome):
    texto = (ROOT / "flows" / nome).read_text(encoding="utf-8")
    out = []
    for m in FENCE.finditer(texto):
        bloco = "\n".join(l.strip() for l in m.group(1).splitlines())
        if "estado:" in bloco:
            out.append(yaml.safe_load(bloco))
    return texto, out


def _todos():
    return {n: _blocos(n) for n in FLOWS}


def _skills_do_papel(papel):
    return {
        s["id"] for s in CAT["skills"]
        if s["kind"] == "core" and ("*" in s["roles"] or papel in s["roles"])
    }


def _tokens(v):
    return [t.strip() for t in str(v).split("|")]


def test_oito_chaves_em_cada_bloco():
    for nome, (_, blocos) in _todos().items():
        assert blocos, nome
        for b in blocos:
            assert set(b) == CHAVES, (nome, b.get("estado"), set(b) ^ CHAVES)


def test_dono_e_skill():
    for nome, (_, blocos) in _todos().items():
        for b in blocos:
            if b["dono"] == "humano":
                assert b["estado"] == "feature.prod", b["estado"]
            else:
                assert b["dono"] in ROLES, (b["estado"], b["dono"])
            if b["skill"] != "nenhuma":
                assert b["skill"] in _skills_do_papel(b["dono"]), (b["estado"], b["skill"])


def test_momentos_existem():
    for nome, (_, blocos) in _todos().items():
        for b in blocos:
            for chave in ("momento_entra", "momento_sai"):
                for t in _tokens(b[chave]):
                    assert t == "não move" or t in MOMENTS, (b["estado"], chave, t)


def test_proximo_existe():
    ids = {b["estado"] for _, (_, blocos) in _todos().items() for b in blocos}
    assert len(ids) == sum(len(bl) for _, (_, bl) in _todos().items())
    for nome, (_, blocos) in _todos().items():
        for b in blocos:
            for t in _tokens(b["próximo"]):
                assert t == "fim" or t in ids, (b["estado"], t)


def test_mermaid_cita_cada_estado_do_arquivo():
    for nome, (texto, blocos) in _todos().items():
        mer = "".join(re.findall(r"```mermaid\n(.*?)```", texto, re.S))
        for b in blocos:
            assert b["estado"] in mer, (nome, b["estado"])
