"""Edição validada do registry e do profile (akp-config set)."""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

FLAG_UNKNOWN = "allow_unknown"
FLAG_COMMENTS = "allow_comment_loss"
FLAG_DELIVERY = "allow_delivery_comment"

_FLAG_HELP = {
    FLAG_UNKNOWN: "--allow-unknown (chave desconhecida)",
    FLAG_COMMENTS: "--allow-comment-loss (o arquivo tem comentários; PyYAML os descarta)",
    FLAG_DELIVERY: "--allow-delivery-comment (liga comentário de entrega no tracker)",
}


@dataclass
class Change:
    path: Path
    before: str
    after: str
    warnings: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    needs: set[str] = field(default_factory=set)
    copy_skeleton: bool = False


def dump(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def has_comments(text: str) -> bool:
    for line in text.splitlines():
        single = double = False
        for i, ch in enumerate(line):
            if ch == "'" and not double:
                single = not single
            elif ch == '"' and not single:
                double = not double
            elif ch == "#" and not single and not double and (i == 0 or line[i - 1].isspace()):
                return True
    return False


def _set_dotted(data: dict, dotted: str, value) -> None:
    parts = dotted.split(".")
    node = data
    for part in parts[:-1]:
        nxt = node.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            node[part] = nxt
        node = nxt
    node[parts[-1]] = value


def _finish(change: Change) -> Change:
    if has_comments(change.before):
        change.needs.add(FLAG_COMMENTS)
    return change


def plan_profile_set(context_root: Path, key: str, raw_value: str, schema: dict) -> Change:
    from checks import schema_errors
    from known_keys import schema_type_at, unknown_paths

    path = context_root / ".akp" / "profile.yml"
    before = path.read_text(encoding="utf-8") if path.is_file() else ""
    data = yaml.safe_load(before) if before else {}
    data = data if isinstance(data, dict) else {}

    value = raw_value if schema_type_at(schema, key) == "string" else yaml.safe_load(raw_value)
    _set_dotted(data, key, value)

    change = Change(path, before, dump(data))
    change.blockers = [f"schema: {e}" for e in schema_errors(data, schema)]
    if key in unknown_paths(data, schema):
        change.needs.add(FLAG_UNKNOWN)
        change.warnings.append(f"chave desconhecida: {key}")
    if key == "git.delivery_comment.enabled" and value is True:
        change.needs.add(FLAG_DELIVERY)
    return _finish(change)


def apply_change(change: Change, *, yes: bool, allow_unknown: bool,
                 allow_comment_loss: bool, allow_delivery_comment: bool) -> int:
    diff = difflib.unified_diff(
        change.before.splitlines(), change.after.splitlines(),
        fromfile=f"{change.path} (antes)", tofile=f"{change.path} (depois)", lineterm="",
    )
    text = "\n".join(diff)
    print(text if text else "(sem mudança)")
    for w in change.warnings:
        print(f"aviso: {w}")
    if change.blockers:
        for b in change.blockers:
            print(f"bloqueado: {b}")
        return 1

    granted = {FLAG_UNKNOWN: allow_unknown, FLAG_COMMENTS: allow_comment_loss,
               FLAG_DELIVERY: allow_delivery_comment}
    missing = sorted(f for f in change.needs if not granted[f])
    for f in missing:
        print(f"requer {_FLAG_HELP[f]}")
    if not yes:
        print("dry-run: nada gravado. Confirme com o humano e rode de novo com --yes.")
        return 0
    if missing:
        return 1
    change.path.parent.mkdir(parents=True, exist_ok=True)
    change.path.write_text(change.after, encoding="utf-8")
    print(f"gravado: {change.path}")
    return 0
