#!/usr/bin/env python3
"""Paridade do time: nenhuma regra dos AGENTS.md atuais pode se perder no modelo AKP.

Cada regra (bullet, item numerado, linha de tabela ou parágrafo) de cada AGENTS.md
de origem precisa de um destino no ledger ({context_root}/.akp/team/parity.yml):

  role[:secao]          coberta pelo ROLE.md do papel
  flow:<arquivo>        coberta por {engine_root}/flows/<arquivo>
  tool:<id>             coberta por {engine_root}/tools/<id>/
  profile:<chave.a.b>   valor/regra no profile.yml do contexto
  standards:<relpath>   arquivo em {context_root}/.akp/standards/
  local                 continua no bloco "Ajustes locais", sem mudança
  dropped               descartada; exige approved_by

Uso:
  team_parity.py init  --ledger L --map papel=AGENTS.md ...   # cria/atualiza o ledger (novas regras: to: null)
  team_parity.py check --ledger L --engine E --context C      # exit 1 se alguma regra ficou sem destino válido
  team_parity.py check ... --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

HEADING = re.compile(r"^#{1,6}\s+(.*)")
ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}")


def normalize(text: str) -> str:
    text = re.sub(r"[`*_]", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def rule_id(text: str) -> str:
    return hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()[:12]


def extract_rules(md: str) -> list[dict]:
    """Uma regra por bullet/item/linha de tabela/parágrafo. Blocos de código viram uma regra."""
    rules: list[dict] = []
    section = ""
    in_code = False
    code: list[str] = []
    table_header_seen = False
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.strip().startswith("```"):
            if in_code:
                code.append(line)
                rules.append({"section": section, "text": "\n".join(code)})
                code = []
            else:
                code = [line]
            in_code = not in_code
            continue
        if in_code:
            code.append(line)
            continue
        if not line.strip():
            table_header_seen = False
            continue
        m = HEADING.match(line)
        if m:
            section = m.group(1).strip()
            continue
        if line.lstrip().startswith("|"):
            if TABLE_SEP.match(line):
                table_header_seen = True
                continue
            if not table_header_seen:
                continue  # cabeçalho da tabela
            rules.append({"section": section, "text": line.strip()})
            continue
        m = ITEM.match(line)
        if m:
            rules.append({"section": section, "text": m.group(1).strip()})
            continue
        if raw.startswith(("  ", "\t")) and rules:
            rules[-1]["text"] += " " + line.strip()  # continuação do item anterior
            continue
        rules.append({"section": section, "text": line.strip()})
    for r in rules:
        r["id"] = rule_id(r["text"])
    return rules


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def cmd_init(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    ledger = load_yaml(ledger_path)
    agents = ledger.setdefault("agents", {})
    added = 0
    for pair in args.map:
        role, _, src = pair.partition("=")
        src_path = Path(src)
        entry = agents.setdefault(role, {"source": str(src_path).replace("\\", "/"), "rules": {}})
        entry["source"] = str(src_path).replace("\\", "/")
        known = entry.setdefault("rules", {})
        for r in extract_rules(src_path.read_text(encoding="utf-8")):
            if r["id"] not in known:
                known[r["id"]] = {"section": r["section"], "text": r["text"], "to": None}
                added += 1
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(yaml.safe_dump(ledger, allow_unicode=True, sort_keys=False, width=120),
                           encoding="utf-8")
    print(f"ledger: {ledger_path} (+{added} regras novas sem destino)")
    return 0


def profile_has(profile: dict, dotted: str) -> bool:
    node: object = profile
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def destination_error(to: str, role: str, item: dict, engine: Path, context: Path, profile: dict) -> str | None:
    kind, _, ref = to.partition(":")
    if kind == "role":
        p = engine / "roles" / role / "ROLE.md"
        return None if p.is_file() else f"{p} inexistente"
    if kind == "flow":
        p = engine / "flows" / ref
        return None if ref and p.is_file() else f"flow {ref!r} inexistente"
    if kind == "tool":
        p = engine / "tools" / ref / "TOOL.md"
        return None if ref and p.is_file() else f"tool {ref!r} inexistente"
    if kind == "profile":
        return None if ref and profile_has(profile, ref) else f"chave {ref!r} ausente no profile"
    if kind == "standards":
        p = context / ".akp" / "standards" / ref
        return None if ref and p.exists() else f"standards {ref!r} inexistente"
    if kind == "ctxtool":  # ctxtool:<id>/<arquivo>[#chave.pontilhada]
        rel, _, key = ref.partition("#")
        p = context / ".akp" / "tools" / rel
        if not (rel and p.is_file()):
            return f"arquivo de ferramenta {rel!r} inexistente no contexto"
        return None if not key or profile_has(load_yaml(p), key) else f"chave {key!r} ausente em {rel}"
    if kind == "local":
        return None
    if kind == "dropped":
        return None if item.get("approved_by") else "dropped sem approved_by"
    return f"destino desconhecido {to!r}"


def cmd_check(args: argparse.Namespace) -> int:
    ledger = load_yaml(Path(args.ledger))
    engine, context = Path(args.engine), Path(args.context)
    profile = load_yaml(context / ".akp" / "profile.yml")
    report: dict[str, dict] = {}
    failed = False
    for role, entry in (ledger.get("agents") or {}).items():
        src = Path(entry["source"])
        rules = entry.get("rules") or {}
        current = {r["id"]: r for r in extract_rules(src.read_text(encoding="utf-8"))} if src.is_file() else {}
        r = report[role] = {"total": len(current), "by_kind": {}, "unmapped": [], "invalid": [], "new": [], "stale": 0}
        for rid, cur in current.items():
            item = rules.get(rid)
            if item is None:
                r["new"].append(cur["text"][:100])
                continue
            to = item.get("to")
            if not to:
                r["unmapped"].append(cur["text"][:100])
                continue
            kind = to.partition(":")[0]
            r["by_kind"][kind] = r["by_kind"].get(kind, 0) + 1
            err = destination_error(to, role, item, engine, context, profile)
            if err:
                r["invalid"].append(f"{cur['text'][:60]} -> {err}")
        r["stale"] = len(set(rules) - set(current))
        if r["unmapped"] or r["invalid"] or r["new"] or not current:
            failed = True
    if args.json:
        print(json.dumps({"ok": not failed, "agents": report}, ensure_ascii=False, indent=2))
    else:
        for role, r in report.items():
            status = "OK" if not (r["unmapped"] or r["invalid"] or r["new"]) and r["total"] else "FALHA"
            kinds = ", ".join(f"{k}={v}" for k, v in sorted(r["by_kind"].items()))
            print(f"[{status}] {role}: {r['total']} regras ({kinds}); sem destino={len(r['unmapped'])} "
                  f"inválidas={len(r['invalid'])} novas={len(r['new'])} antigas={r['stale']}")
            for label in ("new", "unmapped", "invalid"):
                for t in r[label][:5]:
                    print(f"    {label}: {t}")
        print("PARIDADE OK" if not failed else "PARIDADE FALHOU: há regra sem destino; nada pode ser trocado")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--ledger", required=True)
    i.add_argument("--map", nargs="+", required=True, help="papel=caminho/AGENTS.md")
    c = sub.add_parser("check")
    c.add_argument("--ledger", required=True)
    c.add_argument("--engine", required=True)
    c.add_argument("--context", required=True)
    c.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    return cmd_init(args) if args.cmd == "init" else cmd_check(args)


if __name__ == "__main__":
    sys.exit(main())
