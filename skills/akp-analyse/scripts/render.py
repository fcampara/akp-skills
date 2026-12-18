#!/usr/bin/env python3
"""Compõe o texto efetivo do template de uma skill + report-sections dos packs.

Mora nesta skill para viajar no `npx skills add` (não depende de engine_root).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from packs import load_active_packs

SKILL_DIR = Path(__file__).resolve().parent.parent

SKILL_TEMPLATES = {
    "analyse": SKILL_DIR / "report-template.md",
    "akp-analyse": SKILL_DIR / "report-template.md",
    "produto": SKILL_DIR / "produto-template.md",
}
# report-section.md dos packs só entra no relatório da análise.
PACK_SKILLS = frozenset({"analyse", "akp-analyse"})

_HEADING_RE = re.compile(r"^(#{1,6})\s+")


def _heading_level(line: str) -> int | None:
    m = _HEADING_RE.match(line)
    return len(m.group(1)) if m else None


def _first_heading_line(text: str) -> str | None:
    for raw in text.splitlines():
        line = raw.rstrip()
        if _heading_level(line):
            return line
    return None


def _replace_section(base: str, heading_line: str, replacement: str) -> str | None:
    lines = base.splitlines(keepends=True)
    start = None
    start_level = _heading_level(heading_line)
    if start_level is None:
        return None
    for i, raw in enumerate(lines):
        if raw.rstrip() == heading_line:
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        lvl = _heading_level(lines[j].rstrip())
        if lvl is not None and lvl <= start_level:
            end = j
            break
    return "".join(lines[:start]) + replacement.rstrip() + "\n" + "".join(lines[end:])


def _wrap_pack(pack_id: str, body: str) -> str:
    return f"<!-- pack:{pack_id} -->\n\n{body.rstrip()}\n"


def render_template(skill: str, context_root: Path | str) -> str:
    key = skill.strip().lower()
    template_path = SKILL_TEMPLATES.get(key)
    if template_path is None or not template_path.is_file():
        raise SystemExit(f"skill sem template de composição: {skill}")
    text = template_path.read_text(encoding="utf-8").rstrip() + "\n"
    extras: list[str] = []
    packs = load_active_packs(context_root) if key in PACK_SKILLS else []
    for pack in packs:
        section = Path(pack["path"]) / "report-section.md"
        if not section.is_file():
            continue
        body = section.read_text(encoding="utf-8").rstrip()
        wrapped = _wrap_pack(pack["id"], body)
        heading = _first_heading_line(body)
        replaced = _replace_section(text, heading, wrapped) if heading else None
        if replaced is not None:
            text = replaced
        else:
            extras.append(wrapped)
    if extras:
        text = text.rstrip() + "\n\n" + "\n".join(extras)
    return text if text.endswith("\n") else text + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skill", required=True)
    parser.add_argument("--context", required=True)
    args = parser.parse_args(argv)
    sys.stdout.write(render_template(args.skill, args.context))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
