#!/usr/bin/env python3
"""Portões mecânicos do akp-git: branch-base, diff vs base, template de PR, trailers de IA."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_ON_BASE = 2
EXIT_AI_TRAILER = 3
EXIT_MISSING_BODY = 4
EXIT_NOT_GIT = 5
EXIT_AMBIGUOUS = 6
EXIT_NONE = 7
EXIT_NO_KEY = 8
EXIT_EMPTY_DIFF = 9

AI_NAME_RE = re.compile(
    r"(?i)(?:cursoragent|github\s*copilot|\bcopilot\b|\bcursor\b|"
    r"\bclaude\b|\banthropic\b|\bchatgpt\b|\bopenai\b|gpt-\d|"
    r"\bgemini\b|\bbard\b|\bdevin\b|\bwindsurf\b|\bcodeium\b|"
    r"\btabnine\b|\baider\b|\bcody\b|\bsourcegraph\b|"
    r"amazon\s*q|\bcodewhisperer\b)"
)
COAUTHOR_RE = re.compile(r"(?i)^co-authored-by:\s*(.+)$")
MADE_WITH_RE = re.compile(r"(?i)^(?:made-with|made with)(?:\s*:)?\s*(.+)$")
AI_BODY_RE = re.compile(
    r"(?i)(?:"
    r"generated\s+with\s+(?:claude|cursor|copilot|chatgpt|openai|gemini|anthropic)|"
    r"generated\s+by\s+(?:claude|cursor|copilot|chatgpt|openai|gemini|anthropic|an?\s+ai)|"
    r"made\s+with\s+cursor|"
    r"gerado\s+pel[oa]\s+(?:cursor|claude|copilot|ia)|"
    r"gerado\s+por\s+(?:cursor|claude|copilot|ia)|"
    r"🤖\s*generated"
    r")"
)
GITFLOW_HEADING_RE = re.compile(r"^##\s+.*branches de ambiente", re.I)
GITFLOW_SECTION_RE = re.compile(r"^##\s+")
GITFLOW_CELL_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|")

PR_TEMPLATE_FILES = (
    ".github/pull_request_template.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.md",
    "docs/PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.txt",
    "pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
    ".azuredevops/pull_request_template.md",
    ".azuredevops/PULL_REQUEST_TEMPLATE.md",
)
PR_TEMPLATE_GLOBS = (
    ".github/PULL_REQUEST_TEMPLATE/*",
    ".github/pull_request_template/*",
    ".azuredevops/pull_request_template/*",
    ".gitlab/merge_request_templates/*",
)

# Heurística do aviso de diagrama (check-diagram). Só aviso, nunca bloqueia.
# Caminho (path) que indica schema, integração ou fluxo. Casa em minúsculas.
DIAGRAM_PATH_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "schema",
        re.compile(
            r"(?:^|/)(?:migrations?|migrate|liquibase|flyway|changelog\.d)(?:/|$)"
            r"|\.sql$|(?:^|/)db/(?:changelog|schema)|\.proto$|\.avsc$"
            r"|(?:^|/)(?:openapi|swagger)[^/]*\.(?:ya?ml|json)$|schema[^/]*\.(?:json|ya?ml)$"
        ),
    ),
    (
        "integração",
        re.compile(
            r"pub[-_]?sub|topic|subscri|queue|kafka|rabbit|\bsqs\b|\bsns\b"
            r"|webhook|publisher|listener|(?:^|/)(?:integrations?|clients?)/"
        ),
    ),
)
# Linhas adicionadas no diff que indicam nova conexão entre serviços.
DIAGRAM_ADDED_RE = re.compile(
    r"google_pubsub_(?:topic|subscription)|@(?:Pub)?Sub(?:scriber|lisher)?\b"
    r"|@KafkaListener|@RabbitListener|@SqsListener|FeignClient|WebClient\b"
    r"|RestTemplate|\bpubsub_v1\b|\bPublisherClient\b|\bSubscriberClient\b"
)
# Não conta como pista: docs, testes, CI e mocks (o nome do arquivo engana).
DIAGRAM_IGNORE_RE = re.compile(
    r"\.(?:md|txt|rst)$|(?:^|/)(?:tests?|__tests__|mocks?|fixtures?|\.github)/"
    r"|(?:test|spec)s?\.[a-z]+$|test\.[a-z]+$|\.spec\.|\.msw\."
)
MERMAID_FENCE_RE = re.compile(r"(?m)^\s*(?:```|~~~)\s*mermaid\b")


def normalize_branch(name: str) -> str:
    n = name.strip()
    if n.startswith("origin/"):
        n = n[len("origin/") :]
    if n.startswith("refs/heads/"):
        n = n[len("refs/heads/") :]
    return n


def parse_gitflow_bases(text: str) -> list[str]:
    bases: list[str] = []
    in_section = False
    for line in text.splitlines():
        if GITFLOW_SECTION_RE.match(line):
            in_section = bool(GITFLOW_HEADING_RE.match(line))
            continue
        if not in_section:
            continue
        m = GITFLOW_CELL_RE.match(line)
        if not m:
            continue
        cell = m.group(1).strip()
        if cell.lower() in {"branch", "---"}:
            continue
        bases.append(cell)
    return bases


def assert_not_base(current: str, bases: list[str]) -> tuple[str, int]:
    cur = normalize_branch(current)
    if not cur:
        return "empty-current", EXIT_USAGE
    cleaned = [normalize_branch(b) for b in bases if normalize_branch(b)]
    if not cleaned:
        return "no-bases", EXIT_USAGE
    if cur in set(cleaned):
        return "on-base", EXIT_ON_BASE
    return "ok", EXIT_OK


def resolve_work_branch(
    key: str | None,
    current: str,
    branches: list[str],
    bases: list[str],
) -> tuple[str, int, str, list[str]]:
    raw = (key or "").strip()
    if not raw:
        return "no-key", EXIT_NO_KEY, "", []
    needle = raw.lower()
    base_set = {normalize_branch(b) for b in bases if normalize_branch(b)}
    seen: set[str] = set()
    candidates: list[str] = []
    for b in branches:
        n = normalize_branch(b)
        if not n or n in base_set or n in seen:
            continue
        if needle not in n.lower():
            continue
        seen.add(n)
        candidates.append(n)
    candidates.sort()
    cur = normalize_branch(current)
    if cur in seen:
        return "reuse", EXIT_OK, cur, []
    if len(candidates) == 1:
        return "reuse", EXIT_OK, candidates[0], []
    if len(candidates) > 1:
        return "ambiguous", EXIT_AMBIGUOUS, "", candidates
    return "none", EXIT_NONE, "", []


def find_pr_template(
    repo: Path, profile_template: Path | None = None
) -> Path | None:
    if profile_template is not None:
        p = profile_template.expanduser()
        if not p.is_absolute():
            p = repo / p
        if p.is_file():
            return p.resolve()
    for rel in PR_TEMPLATE_FILES:
        p = repo / rel
        if p.is_file():
            return p.resolve()
    candidates: list[Path] = []
    for pattern in PR_TEMPLATE_GLOBS:
        candidates.extend(
            sorted(p for p in repo.glob(pattern) if p.is_file())
        )
    if not candidates:
        return None
    for p in candidates:
        if p.name.lower() in {"default.md", "pull_request_template.md"}:
            return p.resolve()
    return candidates[0].resolve()


def _is_ai_attribution_line(line: str) -> bool:
    s = line.strip()
    m = COAUTHOR_RE.match(s)
    if m and AI_NAME_RE.search(m.group(1)):
        return True
    m = MADE_WITH_RE.match(s)
    if m and AI_NAME_RE.search(m.group(1)):
        return True
    if re.match(r"(?i)^made with cursor\s*$", s):
        return True
    if AI_BODY_RE.search(s):
        return True
    return False


def find_ai_attribution(message: str) -> list[str]:
    return [ln for ln in message.splitlines() if _is_ai_attribution_line(ln)]


def sanitize_message(message: str) -> str:
    kept = [ln for ln in message.splitlines() if not _is_ai_attribution_line(ln)]
    text = "\n".join(kept).rstrip() + "\n"
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def _body_lines(message: str) -> list[str]:
    lines = message.splitlines()
    if not lines:
        return []
    rest = lines[1:]
    return [ln for ln in rest if ln.strip()]


def assert_message(message: str) -> tuple[str, int]:
    if find_ai_attribution(message):
        return "ai-trailer", EXIT_AI_TRAILER
    if not _body_lines(message):
        return "missing-body", EXIT_MISSING_BODY
    return "ok", EXIT_OK


def assert_has_diff(changed: list[str]) -> tuple[str, int]:
    if not [c for c in changed if c.strip()]:
        return "empty-diff", EXIT_EMPTY_DIFF
    return "ok", EXIT_OK


def _changed_vs_base(repo: Path, base: str) -> list[str]:
    import subprocess

    r = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-dir"],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise FileNotFoundError("not a git repo")
    r = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise ValueError(base)
    r = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-only", base, "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise FileNotFoundError("not a git repo")
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def diagram_reasons(changed: list[str], added_lines: list[str]) -> list[str]:
    """Motivos pelos quais o PR pede diagrama (schema, integração, fluxo)."""
    reasons: list[str] = []
    for path in changed:
        low = path.strip().lower()
        if not low or DIAGRAM_IGNORE_RE.search(low):
            continue
        for kind, rx in DIAGRAM_PATH_RULES:
            if rx.search(low):
                reasons.append(f"{kind}:{path.strip()}")
                break
    for ln in added_lines:
        m = DIAGRAM_ADDED_RE.search(ln)
        if m:
            reasons.append(f"integração:{m.group(0)}")
            break
    return reasons


def has_mermaid(body: str) -> bool:
    return bool(MERMAID_FENCE_RE.search(body))


def check_diagram(
    changed: list[str], added_lines: list[str], body: str | None
) -> tuple[str, list[str]]:
    reasons = diagram_reasons(changed, added_lines)
    if not reasons:
        return "not-required", []
    if body is None:
        return "unknown-body", reasons
    if has_mermaid(body):
        return "ok", reasons
    return "missing", reasons


def _added_lines_vs_base(repo: Path, base: str) -> list[str]:
    import subprocess

    r = subprocess.run(
        ["git", "-C", str(repo), "diff", "-U0", base, "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        return []
    return [
        ln[1:]
        for ln in r.stdout.splitlines()
        if ln.startswith("+") and not ln.startswith("+++")
    ]


def _git_rev_parse_abbrev_head(repo: Path) -> str:
    import subprocess

    r = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise FileNotFoundError("not a git repo")
    name = r.stdout.strip()
    if name == "HEAD":
        return ""
    return name


def _read_current_branch(repo: Path) -> str:
    head = repo / ".git" / "HEAD"
    if not head.is_file():
        git_file = repo / ".git"
        if git_file.is_file():
            raw = git_file.read_text(encoding="utf-8").strip()
            if raw.startswith("gitdir:"):
                gitdir = Path(raw.split(":", 1)[1].strip())
                if not gitdir.is_absolute():
                    gitdir = (repo / gitdir).resolve()
                head = gitdir / "HEAD"
    if not head.is_file():
        return _git_rev_parse_abbrev_head(repo)
    content = head.read_text(encoding="utf-8").strip()
    if content.startswith("ref: refs/heads/"):
        return content[len("ref: refs/heads/") :]
    return ""


def _split_bases(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


def _list_branches(repo: Path) -> list[str]:
    import subprocess

    r = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "branch",
            "-a",
            "--format=%(refname:short)",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        raise FileNotFoundError("not a git repo")
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def _emit(pairs: dict[str, str]) -> None:
    for k, v in pairs.items():
        print(f"{k}={v}")


def cmd_assert_not_base(args: argparse.Namespace) -> int:
    bases = _split_bases(args.bases)
    if args.base:
        bases = [args.base, *bases]
    if args.gitflow:
        text = Path(args.gitflow).read_text(encoding="utf-8")
        bases.extend(parse_gitflow_bases(text))
    current = args.current
    if not current:
        repo = Path(args.repo or os.getcwd())
        try:
            current = _read_current_branch(repo)
        except FileNotFoundError:
            _emit({"status": "not-git", "current": ""})
            return EXIT_NOT_GIT
    status, code = assert_not_base(current, bases)
    _emit(
        {
            "current": normalize_branch(current),
            "bases": ",".join(dict.fromkeys(normalize_branch(b) for b in bases if b)),
            "status": status,
        }
    )
    return code


def cmd_resolve_work_branch(args: argparse.Namespace) -> int:
    bases = _split_bases(args.bases)
    if args.base:
        bases = [args.base, *bases]
    if args.gitflow:
        text = Path(args.gitflow).read_text(encoding="utf-8")
        bases.extend(parse_gitflow_bases(text))
    repo = Path(args.repo or os.getcwd())
    current = args.current
    if not current:
        try:
            current = _read_current_branch(repo)
        except FileNotFoundError:
            _emit({"status": "not-git", "current": ""})
            return EXIT_NOT_GIT
    if args.branches is not None:
        branches = _split_bases(args.branches)
    else:
        try:
            branches = _list_branches(repo)
        except FileNotFoundError:
            _emit({"status": "not-git", "current": normalize_branch(current)})
            return EXIT_NOT_GIT
    status, code, branch, candidates = resolve_work_branch(
        args.key, current, branches, bases
    )
    payload = {
        "current": normalize_branch(current),
        "status": status,
    }
    if branch:
        payload["branch"] = branch
    if candidates:
        payload["candidates"] = ",".join(candidates)
    _emit(payload)
    return code


def cmd_assert_has_diff(args: argparse.Namespace) -> int:
    repo = Path(args.repo or os.getcwd())
    base = args.base.strip()
    try:
        changed = _changed_vs_base(repo, base)
    except ValueError:
        _emit({"base": base, "status": "bad-base"})
        return EXIT_USAGE
    except FileNotFoundError:
        _emit({"base": base, "status": "not-git"})
        return EXIT_NOT_GIT
    status, code = assert_has_diff(changed)
    _emit({"base": base, "changed": str(len(changed)), "status": status})
    return code


def cmd_find_pr_template(args: argparse.Namespace) -> int:
    repo = Path(args.repo or os.getcwd()).resolve()
    profile = Path(args.profile_template) if args.profile_template else None
    found = find_pr_template(repo, profile)
    _emit({"template": str(found) if found else "none"})
    return EXIT_OK


def cmd_assert_message(args: argparse.Namespace) -> int:
    if args.file:
        message = Path(args.file).read_text(encoding="utf-8")
    elif args.text is not None:
        message = args.text
    else:
        message = sys.stdin.read()
    status, code = assert_message(message)
    hits = find_ai_attribution(message)
    _emit({"status": status})
    for h in hits:
        print(f"hit={h}")
    return code


def cmd_sanitize_message(args: argparse.Namespace) -> int:
    if args.file:
        message = Path(args.file).read_text(encoding="utf-8")
    elif args.text is not None:
        message = args.text
    else:
        message = sys.stdin.read()
    sys.stdout.write(sanitize_message(message))
    return EXIT_OK


def cmd_check_diagram(args: argparse.Namespace) -> int:
    """Aviso (sempre exit 0): PR que toca fluxo/integração/schema sem bloco mermaid."""
    repo = Path(args.repo or os.getcwd())
    base = args.base.strip()
    try:
        changed = _changed_vs_base(repo, base)
    except ValueError:
        _emit({"base": base, "status": "bad-base"})
        return EXIT_USAGE
    except FileNotFoundError:
        _emit({"base": base, "status": "not-git"})
        return EXIT_NOT_GIT
    body: str | None
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8")
    elif args.body is not None:
        body = args.body
    elif args.stdin:
        body = sys.stdin.read()
    else:
        body = None
    status, reasons = check_diagram(changed, _added_lines_vs_base(repo, base), body)
    _emit({"base": base, "diagram": status})
    if reasons:
        print("reasons=" + ",".join(dict.fromkeys(reasons[:8])))
    if status == "missing":
        print(
            "warning=PR muda fluxo/integração/schema e a descrição não tem bloco "
            "```mermaid (seção 'Visão geral da mudança'). Aviso, não bloqueia."
        )
    elif status == "unknown-body":
        print("warning=PR pede diagrama; descrição não informada (--body-file|--body|--stdin).")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="git_guard.py")
    sub = p.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("assert-not-base")
    n.add_argument("--current")
    n.add_argument("--base")
    n.add_argument("--bases")
    n.add_argument("--gitflow")
    n.add_argument("--repo")
    n.set_defaults(func=cmd_assert_not_base)

    r = sub.add_parser("resolve-work-branch")
    r.add_argument("--key")
    r.add_argument("--current")
    r.add_argument("--base")
    r.add_argument("--bases")
    r.add_argument("--gitflow")
    r.add_argument("--repo")
    r.add_argument("--branches")
    r.set_defaults(func=cmd_resolve_work_branch)

    d = sub.add_parser("assert-has-diff")
    d.add_argument("--base", required=True)
    d.add_argument("--repo")
    d.set_defaults(func=cmd_assert_has_diff)

    t = sub.add_parser("find-pr-template")
    t.add_argument("--repo")
    t.add_argument("--profile-template")
    t.set_defaults(func=cmd_find_pr_template)

    c = sub.add_parser("check-diagram")
    c.add_argument("--base", required=True)
    c.add_argument("--repo")
    c.add_argument("--body-file")
    c.add_argument("--body")
    c.add_argument("--stdin", action="store_true")
    c.set_defaults(func=cmd_check_diagram)

    a = sub.add_parser("assert-message")
    a.add_argument("--file")
    a.add_argument("--text")
    a.set_defaults(func=cmd_assert_message)

    s = sub.add_parser("sanitize-message")
    s.add_argument("--file")
    s.add_argument("--text")
    s.set_defaults(func=cmd_sanitize_message)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
