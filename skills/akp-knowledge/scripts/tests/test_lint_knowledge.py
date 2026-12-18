from __future__ import annotations

import datetime as dt
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import lint_knowledge as lk  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
        env={
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
            "GIT_AUTHOR_DATE": "2026-01-10T12:00:00",
            "GIT_COMMITTER_DATE": "2026-01-10T12:00:00",
            "PATH": __import__("os").environ["PATH"],
            "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
        },
    )
    return out.stdout.strip()


@pytest.fixture()
def ctx(tmp_path: Path) -> tuple[Path, Path, str]:
    repos = tmp_path / "repos"
    repo = repos / "app"
    (repo / "src").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / "src" / "old.ts").write_text("x\n", encoding="utf-8")
    (repo / "src" / "keep.ts").write_text("y\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "a")
    stamp = _git(repo, "rev-parse", "HEAD")
    _git(repo, "rm", "-q", "src/old.ts")
    _git(repo, "commit", "-q", "-m", "b")
    root = tmp_path / "ctx"
    (root / ".akp").mkdir(parents=True)
    (root / ".akp" / "profile.yml").write_text(
        f"paths:\n  repos_root: {repos.as_posix()}\n", encoding="utf-8"
    )
    (root / "docs" / "architecture" / "analyses").mkdir(parents=True)
    return root, repo, stamp


def _analysis(root: Path, fm: str, body: str = "") -> None:
    (root / "docs" / "architecture" / "analyses" / "app.md").write_text(
        f"---\nid: analysis:app\ntype: analysis\n{fm}---\n\n{body}", encoding="utf-8"
    )


def _warns(root: Path, **kw) -> list[str]:
    findings = lk.lint(root, today=dt.date(2026, 1, 20), links=False, **kw)
    return [w for f in findings for w in f.warns]


def test_stamp_behind_and_vanished_path(ctx) -> None:
    root, _repo, stamp = ctx
    _analysis(root, f"analyzed_commit: {stamp}\nanalyzed_ref: main\n", "Ver `src/old.ts:3` e `src/keep.ts`.")
    warns = _warns(root, max_behind=1)
    assert any("análise velha: 1 commit(s)" in w for w in warns)
    assert any("sumiram" in w and "src/old.ts" in w and "keep" not in w for w in warns)


def test_fresh_stamp_has_no_warning(ctx) -> None:
    root, repo, _stamp = ctx
    head = _git(repo, "rev-parse", "HEAD")
    _analysis(root, f"analyzed_commit: {head}\nanalyzed_ref: main\n")
    assert _warns(root) == []


def test_estimates_from_updated_date(ctx) -> None:
    root, _repo, _stamp = ctx
    _analysis(root, "updated: 2026-01-11\n")
    findings = lk.lint(root, today=dt.date(2026, 1, 20), links=False)
    info = [i for f in findings for i in f.info]
    assert any("estimado pela data 2026-01-11" in i for i in info)


def test_missing_stamp_and_date_warns(ctx) -> None:
    root, _repo, _stamp = ctx
    _analysis(root, "")
    assert any("sem `analyzed_commit` nem data" in w for w in _warns(root))


def test_unknown_commit_asks_full_reanalysis(ctx) -> None:
    root, _repo, _stamp = ctx
    _analysis(root, "analyzed_commit: deadbeefdeadbeef\nanalyzed_ref: main\n")
    assert any("reanálise completa" in w for w in _warns(root))


def test_pending_divergences_and_inferred_ratio(ctx) -> None:
    root, repo, _stamp = ctx
    head = _git(repo, "rev-parse", "HEAD")
    body = (
        "Legenda: Confirmado | Inferido\n"
        + "Inferido x\n" * 5
        + "Confirmado y\n"
        + "| 2026-01-20 | a | b | removido | pendente |\n"
        + "| 2026-01-20 | c | d | contradição | conferido |\n"
    )
    _analysis(root, f"analyzed_commit: {head}\nanalyzed_ref: main\n", body)
    warns = _warns(root)
    assert any("1 divergência(s)" in w for w in warns)
    assert any("5 Inferido x 1 Confirmado" in w for w in warns)


def test_broken_relative_link(ctx) -> None:
    root, _repo, _stamp = ctx
    docs = root / "docs" / "architecture"
    (docs / "ok.md").write_text("[a](analyses/app.md) [b](nao-existe.md) [c](https://x/y.md)", encoding="utf-8")
    _analysis(root, "updated: 2026-01-11\n")
    found = lk.broken_links(docs)
    assert len(found) == 1 and "nao-existe.md" in found[0].warns[0]


def test_report_codes_and_app_merge(ctx) -> None:
    import json

    root, _repo, stamp = ctx
    (root / "graph").mkdir()
    _analysis(root, f"analyzed_commit: {stamp}\nanalyzed_ref: main\n", "Ver `src/old.ts`.")
    findings = lk.lint(root, today=dt.date(2026, 1, 20), links=False, max_behind=1)
    out = lk.write_report(findings, root)
    doc = json.loads(out.read_text(encoding="utf-8"))["docs"]["docs/architecture/analyses/app.md"]
    assert doc["codes"] == ["stale", "vanished"]
    assert doc["metrics"]["behind"] == 1 and doc["metrics"]["vanished"] == ["src/old.ts"]
    # --app preserva as outras entradas
    data = json.loads(out.read_text(encoding="utf-8"))
    data["docs"]["docs/other.md"] = {"codes": ["broken_links"]}
    out.write_text(json.dumps(data), encoding="utf-8")
    lk.write_report(findings, root, app="app")
    merged = json.loads(out.read_text(encoding="utf-8"))["docs"]
    assert "docs/other.md" in merged and "docs/architecture/analyses/app.md" in merged


def test_report_merges_same_page(ctx) -> None:
    root, _repo, _stamp = ctx
    page = root / "docs" / "architecture" / "analyses" / "app.md"
    a = lk.Finding(page); a.warn("stale", "x")
    b = lk.Finding(page); b.warn("broken_links", "y")
    doc = lk.to_report([a, b], root)["docs"]["docs/architecture/analyses/app.md"]
    assert doc["codes"] == ["stale", "broken_links"]


def test_invalid_frontmatter_is_reported(ctx) -> None:
    root, _repo, _stamp = ctx
    docs = root / "docs" / "architecture"
    (docs / "guides").mkdir()
    (docs / "guides" / "bad.md").write_text(
        "---\nid: guide:bad\ntags:\n  - @scope-sem-aspas\n---\n\n# x\n", encoding="utf-8"
    )
    (docs / "guides" / "good.md").write_text(
        "---\nid: guide:good\ntags:\n  - \"@scope-com-aspas\"\n---\n\n# y\n", encoding="utf-8"
    )
    (docs / "node_modules").mkdir()
    (docs / "node_modules" / "ignored.md").write_text("---\n- @x\n---\n", encoding="utf-8")
    _analysis(root, "updated: 2026-01-11\n")
    findings = lk.lint(root, today=dt.date(2026, 1, 20), links=False)
    bad = [f for f in findings if "invalid_frontmatter" in f.codes]
    assert [f.path.name for f in bad] == ["bad.md"]
    assert "linha 4" in bad[0].warns[0]
    report = lk.to_report(findings, root)["docs"]
    assert report["docs/architecture/guides/bad.md"]["codes"] == ["invalid_frontmatter"]


def test_invalid_frontmatter_in_analysis_does_not_crash(ctx) -> None:
    root, _repo, _stamp = ctx
    _analysis(root, "tags:\n  - @x\n")
    findings = lk.lint(root, today=dt.date(2026, 1, 20), links=False)
    assert any("invalid_frontmatter" in f.codes for f in findings)
