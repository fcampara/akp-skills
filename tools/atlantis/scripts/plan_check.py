#!/usr/bin/env python3
"""plan_check — confere o resultado de um `atlantis plan` (ou terraform plan) contra o esperado. SÓ LEITURA.

Lê o texto do plan de --file ou stdin (ex.: saída de `github_ci.py comments --grep Plan`).
Nunca executa plan nem apply.

  plan_check.py [--file F] [--expect "1 to add, 0 to change, 0 to destroy"]
                [--allow-destroy] [--allow-change] [--forbid-env INT,PRD]

Regras:
  - qualquer "to destroy" > 0 (ou recurso "will be destroyed"/"must be replaced") → PARAR (sem --allow-destroy)
  - --expect: o resumo "Plan: A to add, B to change, C to destroy" tem de bater exatamente
  - "No changes" é aceito só se --expect "no changes"
  - --forbid-env: projetos/workspaces citados que não podem aparecer com mudança (ex.: INT,PRD)

Saída: OK | PARAR <motivos>, com os recursos afetados. Exit 0 = OK, 1 = PARAR, 3 = erro de uso.
O apply NUNCA é decidido aqui: só com ok explícito do humano, por PR e ambiente.
"""
from __future__ import annotations

import argparse
import re
import sys

SUMMARY = re.compile(r"Plan:\s*(\d+)\s+to add,\s*(\d+)\s+to change,\s*(\d+)\s+to destroy", re.I)
NOCHANGE = re.compile(r"No changes\.|infrastructure matches the configuration", re.I)
DESTROY = re.compile(r"#\s*(\S+)\s+(?:will be destroyed|must be replaced)", re.I)


def analyze(text: str, expect: str | None, allow_destroy: bool, allow_change: bool, forbid_env: list[str]) -> list[str]:
    problems: list[str] = []
    sums = SUMMARY.findall(text)
    if sums:
        add, chg, des = (sum(int(s[i]) for s in sums) for i in range(3))
        got = f"{add} to add, {chg} to change, {des} to destroy"
        if des and not allow_destroy:
            problems.append(f"plan com destroy ({des}): {', '.join(sorted(set(DESTROY.findall(text)))) or 'ver plan'}")
        if chg and not allow_change and expect is None:
            problems.append(f"plan com mudança em recurso existente ({chg})")
        if expect and expect.lower() != "no changes" and _norm(expect) != _norm(got):
            problems.append(f"esperado '{expect}', veio '{got}'")
        if expect and expect.lower() == "no changes":
            problems.append(f"esperado sem mudanças, veio '{got}'")
    elif NOCHANGE.search(text):
        if expect and expect.lower() != "no changes":
            problems.append(f"esperado '{expect}', veio sem mudanças")
    else:
        problems.append("não achei o resumo do plan (texto incompleto, erro de plan ou plan ainda rodando)")
    if re.search(r"\bError:", text):
        problems.append("o plan contém 'Error:'")
    for env in forbid_env:
        for block in re.split(r"(?m)^(?=Ran Plan for)", text):
            if re.search(rf"\b{re.escape(env)}\b", block, re.I) and SUMMARY.search(block):
                s = SUMMARY.search(block)
                if any(int(x) for x in s.groups()):
                    problems.append(f"mudança em ambiente proibido {env}: {s.group(0)}")
    return problems


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower()).replace("plan:", "").strip()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file")
    p.add_argument("--expect")
    p.add_argument("--allow-destroy", action="store_true")
    p.add_argument("--allow-change", action="store_true")
    p.add_argument("--forbid-env", default="")
    a = p.parse_args()
    text = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    if not text.strip():
        print("texto do plan vazio", file=sys.stderr)
        return 3
    problems = analyze(text, a.expect, a.allow_destroy, a.allow_change, [e for e in a.forbid_env.split(",") if e])
    if problems:
        print("PARAR\n" + "\n".join(f"  - {x}" for x in problems))
        print("Levar ao humano responsável; nenhum apply sem ok explícito.")
        return 1
    print("OK: resultado do plan igual ao esperado. Apply continua dependendo de ok humano por PR e ambiente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
