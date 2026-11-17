#!/usr/bin/env python3
"""akp-config: conferir (check) e alterar (set) a configuração do AKP."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import checks  # noqa: E402


def _print_findings(findings: list[checks.Finding], as_json: bool) -> None:
    if as_json:
        payload = {
            "findings": [f.__dict__ for f in findings],
            "ok": not any(f.level == "erro" for f in findings),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    for f in findings:
        fix = f"  ({f.fix})" if f.fix and f.level != "ok" else ""
        print(f"{f.level:<5}  {f.item:<28}  {f.message}{fix}")


def _exit_code(findings: list[checks.Finding]) -> int:
    return 1 if any(f.level == "erro" for f in findings) else 0


def cmd_check(args: argparse.Namespace) -> int:
    findings = checks.run_check(args.context, args.all)
    _print_findings(findings, args.json)
    return _exit_code(findings)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="akp_config.py", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="conferir runtime, registry e profile")
    p_check.add_argument("--context", help="path do context_root")
    p_check.add_argument("--all", action="store_true", help="todos os contextos registrados")
    p_check.add_argument("--json", action="store_true")
    p_check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
