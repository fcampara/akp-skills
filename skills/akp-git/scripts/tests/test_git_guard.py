from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import git_guard as gg  # noqa: E402


GITFLOW = """# Gitflow — airflow-dags

## Branches de ambiente

| Branch | Ambiente | Deploy |
|---|---|---|
| `dev` | STG | Composer STG |
| `migracao_airflow_hml` | INT | Composer INT |
| `migracao_airflow_prd` | PRD | Composer PRD |

## Naming

`fix|feat/DEP-XXXX-slug`
"""


def test_parse_gitflow_bases():
    assert gg.parse_gitflow_bases(GITFLOW) == [
        "dev",
        "migracao_airflow_hml",
        "migracao_airflow_prd",
    ]


def test_normalize_strips_origin():
    assert gg.normalize_branch("origin/main") == "main"
    assert gg.normalize_branch("  feat/x  ") == "feat/x"


@pytest.mark.parametrize(
    "current,bases,ok",
    [
        ("main", ["main", "dev"], False),
        ("dev", ["main", "dev"], False),
        ("origin/dev", ["dev"], False),
        ("fix/DEP-1-foo", ["main", "dev"], True),
        ("feat/DEP-2-bar-hml", ["migracao_airflow_hml"], True),
    ],
)
def test_assert_not_base(current, bases, ok):
    status, code = gg.assert_not_base(current, bases)
    if ok:
        assert status == "ok" and code == 0
    else:
        assert status == "on-base" and code == gg.EXIT_ON_BASE


def test_assert_not_base_empty_current():
    status, code = gg.assert_not_base("", ["main"])
    assert code == gg.EXIT_USAGE
    assert status == "empty-current"


def test_assert_not_base_requires_bases():
    status, code = gg.assert_not_base("fix/x", [])
    assert code == gg.EXIT_USAGE
    assert status == "no-bases"


def test_find_pr_template_github(tmp_path: Path):
    path = tmp_path / ".github" / "pull_request_template.md"
    path.parent.mkdir(parents=True)
    path.write_text("## Summary\n", encoding="utf-8")
    found = gg.find_pr_template(tmp_path)
    assert found == path


def test_find_pr_template_azure(tmp_path: Path):
    path = tmp_path / ".azuredevops" / "pull_request_template.md"
    path.parent.mkdir(parents=True)
    path.write_text("## O que\n", encoding="utf-8")
    found = gg.find_pr_template(tmp_path)
    assert found == path


def test_find_pr_template_dir(tmp_path: Path):
    d = tmp_path / ".github" / "PULL_REQUEST_TEMPLATE"
    d.mkdir(parents=True)
    default = d / "default.md"
    default.write_text("## Test plan\n", encoding="utf-8")
    found = gg.find_pr_template(tmp_path)
    assert found == default


def test_find_pr_template_profile_wins(tmp_path: Path):
    custom = tmp_path / "docs" / "pr.md"
    custom.parent.mkdir()
    custom.write_text("# corpo\n", encoding="utf-8")
    github = tmp_path / ".github" / "pull_request_template.md"
    github.parent.mkdir()
    github.write_text("github\n", encoding="utf-8")
    found = gg.find_pr_template(tmp_path, profile_template=custom)
    assert found == custom


def test_find_pr_template_none(tmp_path: Path):
    assert gg.find_pr_template(tmp_path) is None


def test_ai_trailers_detected():
    msg = (
        "fix: foo\n\n"
        "Resumo: bar.\n\n"
        "Co-authored-by: Cursor <cursoragent@cursor.com>\n"
    )
    hits = gg.find_ai_attribution(msg)
    assert any("cursoragent" in h.lower() or "cursor" in h.lower() for h in hits)


def test_made_with_cursor_detected():
    msg = "fix: foo\n\nResumo: bar.\n\nMade with Cursor\n"
    hits = gg.find_ai_attribution(msg)
    assert hits


def test_human_coauthor_kept():
    msg = (
        "fix: foo\n\n"
        "Resumo: bar.\n\n"
        "Co-authored-by: Ana Silva <ana@empresa.com>\n"
    )
    assert gg.find_ai_attribution(msg) == []


def test_human_coauthor_ai_domain_kept():
    msg = (
        "fix: foo\n\n"
        "Resumo: bar.\n\n"
        "Co-authored-by: Jane Doe <jane@company.ai>\n"
    )
    assert gg.find_ai_attribution(msg) == []


def test_sanitize_strips_ai_keeps_human():
    msg = (
        "fix: foo\n\n"
        "Resumo: bar.\n\n"
        "Co-authored-by: Ana Silva <ana@empresa.com>\n"
        "Co-authored-by: Cursor <cursoragent@cursor.com>\n"
        "Made with Cursor\n"
    )
    out = gg.sanitize_message(msg)
    assert "Cursor" not in out
    assert "cursoragent" not in out.lower()
    assert "Ana Silva" in out
    assert "Resumo: bar." in out


def test_assert_message_requires_body():
    status, code = gg.assert_message("fix: só o título\n")
    assert status == "missing-body"
    assert code == gg.EXIT_MISSING_BODY


def test_assert_message_ok():
    status, code = gg.assert_message(
        "fix(DEP-1): restaurar path GCS\n\n"
        "Resumo: o job ATC lia o bucket com prefixo errado. Removi o prefixo no path HML.\n"
    )
    assert status == "ok" and code == 0


def test_assert_message_ai_trailer():
    status, code = gg.assert_message(
        "fix: foo\n\nResumo: bar.\n\nCo-authored-by: Cursor <cursoragent@cursor.com>\n"
    )
    assert status == "ai-trailer"
    assert code == gg.EXIT_AI_TRAILER


def test_body_generated_with_claude_detected():
    msg = "fix: foo\n\nResumo: bar.\n\nGenerated with Claude\n"
    hits = gg.find_ai_attribution(msg)
    assert hits
    status, code = gg.assert_message(msg)
    assert status == "ai-trailer" and code == gg.EXIT_AI_TRAILER


def test_body_gerado_pelo_cursor_detected():
    msg = "fix: foo\n\nResumo: bar.\n\nGerado pelo Cursor\n"
    assert gg.find_ai_attribution(msg)


def test_body_robot_generated_detected():
    msg = "fix: foo\n\nResumo: bar.\n\n🤖 Generated\n"
    assert gg.find_ai_attribution(msg)


def test_cursor_pagination_not_flagged():
    msg = (
        "fix: foo\n\n"
        "Resumo: usei cursor pagination no endpoint de lista.\n"
    )
    assert gg.find_ai_attribution(msg) == []
    status, code = gg.assert_message(msg)
    assert status == "ok" and code == 0


def test_sanitize_strips_body_ai_phrase():
    msg = (
        "fix: foo\n\n"
        "Resumo: bar.\n\n"
        "Generated with Claude\n"
        "Co-authored-by: Ana Silva <ana@empresa.com>\n"
    )
    out = gg.sanitize_message(msg)
    assert "Claude" not in out
    assert "Ana Silva" in out
    assert "Resumo: bar." in out


def test_resolve_reuse_single_candidate_while_on_base():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-3685",
        "dev",
        ["dev", "feat/DEP-3685-foo", "origin/main"],
        ["dev", "main"],
    )
    assert status == "reuse" and code == 0
    assert branch == "feat/DEP-3685-foo"
    assert cands == []


def test_resolve_reuse_current_even_if_other_candidates():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "feat/DEP-1-aaa",
        ["feat/DEP-1-aaa", "feat/DEP-1-bbb", "dev"],
        ["dev"],
    )
    assert status == "reuse" and code == 0
    assert branch == "feat/DEP-1-aaa"
    assert cands == []


def test_resolve_ambiguous_when_current_not_a_candidate():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "dev",
        ["feat/DEP-1-aaa", "feat/DEP-1-bbb", "dev"],
        ["dev"],
    )
    assert status == "ambiguous" and code == gg.EXIT_AMBIGUOUS
    assert branch == ""
    assert cands == ["feat/DEP-1-aaa", "feat/DEP-1-bbb"]


def test_resolve_none():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-9",
        "dev",
        ["dev", "feat/other"],
        ["dev"],
    )
    assert status == "none" and code == gg.EXIT_NONE
    assert branch == "" and cands == []


def test_resolve_no_key():
    status, code, branch, cands = gg.resolve_work_branch(
        None, "dev", ["feat/DEP-1-x"], ["dev"]
    )
    assert status == "no-key" and code == gg.EXIT_NO_KEY
    status2, code2, _, _ = gg.resolve_work_branch("  ", "dev", ["feat/DEP-1-x"], ["dev"])
    assert status2 == "no-key" and code2 == gg.EXIT_NO_KEY


def test_resolve_dedupes_origin():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "dev",
        ["origin/feat/DEP-1-foo", "feat/DEP-1-foo", "dev"],
        ["dev"],
    )
    assert status == "reuse" and code == 0
    assert branch == "feat/DEP-1-foo"
    assert cands == []


def test_resolve_base_containing_key_is_not_candidate():
    status, code, branch, cands = gg.resolve_work_branch(
        "DEP-1",
        "main",
        ["main", "hotfix-DEP-1-prod"],
        ["main", "hotfix-DEP-1-prod"],
    )
    assert status == "none" and code == gg.EXIT_NONE


def test_cli_resolve_reuse(capsys):
    code = gg.main(
        [
            "resolve-work-branch",
            "--key",
            "DEP-2",
            "--current",
            "dev",
            "--base",
            "dev",
            "--branches",
            "dev,feat/DEP-2-x",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "status=reuse" in out
    assert "branch=feat/DEP-2-x" in out


def test_cli_resolve_no_key(capsys):
    code = gg.main(
        [
            "resolve-work-branch",
            "--current",
            "dev",
            "--base",
            "dev",
            "--branches",
            "feat/DEP-2-x",
        ]
    )
    assert code == gg.EXIT_NO_KEY
    assert "status=no-key" in capsys.readouterr().out


def test_cli_resolve_ambiguous(capsys):
    code = gg.main(
        [
            "resolve-work-branch",
            "--key",
            "DEP-2",
            "--current",
            "dev",
            "--base",
            "dev",
            "--branches",
            "feat/DEP-2-a,feat/DEP-2-b,dev",
        ]
    )
    assert code == gg.EXIT_AMBIGUOUS
    out = capsys.readouterr().out
    assert "status=ambiguous" in out
    assert "candidates=feat/DEP-2-a,feat/DEP-2-b" in out


def _git_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t.t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t.t",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _init_work_repo(root: Path) -> None:
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", "dev"],
        cwd=root,
        check=True,
        capture_output=True,
        env=env,
    )
    (root / "README").write_text("x\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(root), "add", "README"],
        check=True,
        capture_output=True,
        env=env,
    )
    subprocess.run(
        ["git", "-C", str(root), "commit", "-m", "init"],
        check=True,
        capture_output=True,
        env=env,
    )
    subprocess.run(
        ["git", "-C", str(root), "checkout", "-b", "feat/DEP-1-foo"],
        check=True,
        capture_output=True,
        env=env,
    )


def test_cli_resolve_from_subdirectory_is_git(tmp_path: Path, capsys):
    _init_work_repo(tmp_path)
    sub = tmp_path / "skills"
    sub.mkdir()
    argv = [
        "resolve-work-branch",
        "--key",
        "DEP-1",
        "--base",
        "dev",
        "--repo",
        str(sub),
    ]
    code = gg.main([*argv, "--branches", "dev,feat/DEP-1-foo"])
    out = capsys.readouterr().out
    assert code != gg.EXIT_NOT_GIT
    assert "status=not-git" not in out
    assert code == 0
    assert "status=reuse" in out
    assert "branch=feat/DEP-1-foo" in out

    code2 = gg.main(argv)
    out2 = capsys.readouterr().out
    assert code2 != gg.EXIT_NOT_GIT
    assert "status=not-git" not in out2
    assert code2 == 0
    assert "status=reuse" in out2
    assert "branch=feat/DEP-1-foo" in out2


def test_assert_has_diff_pure():
    assert gg.assert_has_diff([]) == ("empty-diff", gg.EXIT_EMPTY_DIFF)
    assert gg.assert_has_diff(["", "  "]) == ("empty-diff", gg.EXIT_EMPTY_DIFF)
    assert gg.assert_has_diff(["a.py"]) == ("ok", gg.EXIT_OK)


def test_cli_assert_has_diff_empty_then_ok(tmp_path: Path, capsys):
    _init_work_repo(tmp_path)
    argv = ["assert-has-diff", "--base", "dev", "--repo", str(tmp_path)]

    code = gg.main(argv)
    out = capsys.readouterr().out
    assert code == gg.EXIT_EMPTY_DIFF
    assert "status=empty-diff" in out
    assert "changed=0" in out

    env = _git_env()
    (tmp_path / "novo.txt").write_text("y\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "novo.txt"], check=True, capture_output=True, env=env)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "novo"], check=True, capture_output=True, env=env)

    code2 = gg.main(argv)
    out2 = capsys.readouterr().out
    assert code2 == gg.EXIT_OK
    assert "status=ok" in out2
    assert "changed=1" in out2


def test_cli_assert_has_diff_bad_base(tmp_path: Path, capsys):
    _init_work_repo(tmp_path)
    code = gg.main(["assert-has-diff", "--base", "origin/nao-existe", "--repo", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == gg.EXIT_USAGE
    assert "status=bad-base" in out


def test_cli_assert_has_diff_not_git(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    code = gg.main(["assert-has-diff", "--base", "main", "--repo", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == gg.EXIT_NOT_GIT
    assert "status=not-git" in out


MERMAID_BODY = "## Visão geral da mudança\n\n```mermaid\nflowchart LR\n  A --> B\n```\n"


def test_diagram_not_required_for_small_change():
    status, reasons = gg.check_diagram(["src/ui/button.tsx", "README.md"], ["const a = 1"], "sem diagrama")
    assert status == "not-required"
    assert reasons == []


@pytest.mark.parametrize(
    "path",
    [
        "db/migrations/V12__add_col.sql",
        "infra/pubsub_topics.tf",
        "services/api/event_listener.py",
        "contracts/openapi.yaml",
    ],
)
def test_diagram_required_by_path(path):
    status, reasons = gg.check_diagram([path], [], "texto sem diagrama")
    assert status == "missing"
    assert reasons


@pytest.mark.parametrize(
    "path",
    [
        "consumer/README.md",
        ".github/workflows/consumer-cd.yaml",
        "src/test/java/FooPubSubTest.java",
        "src/mocks/topic.msw.ts",
    ],
)
def test_diagram_ignores_docs_tests_ci(path):
    assert gg.check_diagram([path], [], "x")[0] == "not-required"


def test_diagram_required_by_added_line():
    status, _ = gg.check_diagram(["src/x.py"], ["client = PublisherClient()"], "x")
    assert status == "missing"


def test_diagram_ok_with_mermaid_and_unknown_body():
    assert gg.check_diagram(["a/migrations/1.sql"], [], MERMAID_BODY)[0] == "ok"
    assert gg.check_diagram(["a/migrations/1.sql"], [], None)[0] == "unknown-body"


def test_cli_check_diagram_warns_without_blocking(tmp_path: Path, capsys):
    _init_work_repo(tmp_path)
    (tmp_path / "migrations").mkdir()
    (tmp_path / "migrations" / "001.sql").write_text("create table t(id int);\n", encoding="utf-8")
    env = _git_env()
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True, capture_output=True, env=env)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "mig"], check=True, capture_output=True, env=env)
    base = ["check-diagram", "--base", "dev", "--repo", str(tmp_path)]
    assert gg.main([*base, "--body", "sem diagrama"]) == gg.EXIT_OK
    out = capsys.readouterr().out
    assert "diagram=missing" in out and "warning=" in out
    assert gg.main([*base, "--body", MERMAID_BODY]) == gg.EXIT_OK
    assert "diagram=ok" in capsys.readouterr().out
