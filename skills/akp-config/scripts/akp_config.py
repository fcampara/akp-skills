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


def _resolve_ctx(cli: str | None):
    from engine import engine_root, registry_path

    registry, _ = checks.load_registry_safe(registry_path())
    if cli:
        return Path(cli).expanduser().resolve(), (registry or {})
    if registry is None:
        print("erro: registry ausente — rode akp-init")
        return None, {}
    ctx, findings = checks.resolve_context(registry, None, engine_root(registry))
    if ctx is None:
        _print_findings(findings, False)
    return ctx, registry


def _apply(change, args) -> int:
    import edit

    return edit.apply_change(
        change,
        yes=args.yes and not args.dry_run,
        allow_unknown=args.allow_unknown,
        allow_comment_loss=args.allow_comment_loss,
        allow_delivery_comment=args.allow_delivery_comment,
    )


def cmd_set_profile(args: argparse.Namespace) -> int:
    import edit
    from engine import engine_root

    ctx, registry = _resolve_ctx(args.context)
    if ctx is None:
        return 1
    root = engine_root(registry)
    change = edit.plan_profile_set(ctx, args.key, args.value, checks.load_schema(root))
    code = _apply(change, args)
    if code == 0 and args.yes and not args.dry_run:
        _print_findings(checks.check_profile(ctx, root), False)
    return code


def _write_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--yes", action="store_true", help="gravar (depois de confirmar com o humano)")
    p.add_argument("--dry-run", action="store_true", help="só mostrar o diff")
    p.add_argument("--allow-unknown", action="store_true")
    p.add_argument("--allow-comment-loss", action="store_true")
    p.add_argument("--allow-delivery-comment", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="akp_config.py", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="conferir runtime, registry e profile")
    p_check.add_argument("--context", help="path do context_root")
    p_check.add_argument("--all", action="store_true", help="todos os contextos registrados")
    p_check.add_argument("--json", action="store_true")
    p_check.set_defaults(func=cmd_check)

    p_set = sub.add_parser("set", help="alterar registry, profile ou packs")
    set_sub = p_set.add_subparsers(dest="target", required=True)

    p_prof = set_sub.add_parser("profile", help="chave pontuada do profile.yml")
    p_prof.add_argument("key")
    p_prof.add_argument("value")
    p_prof.add_argument("--context", help="path do context_root")
    _write_flags(p_prof)
    p_prof.set_defaults(func=cmd_set_profile)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
