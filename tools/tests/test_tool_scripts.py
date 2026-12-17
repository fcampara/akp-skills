"""Scripts das tools github/atlantis/sonar: lógica pura, sem rede."""
import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load(rel):
    spec = importlib.util.spec_from_file_location(Path(rel).stem, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_tool_yml_e_tool_md_existem():
    for t in ("github", "atlantis", "wiz", "sonar"):
        d = ROOT / "tools" / t
        y = yaml.safe_load((d / "tool.yml").read_text(encoding="utf-8"))
        assert y["id"] == t and y["guards"] and y["used_by"]
        assert (d / "TOOL.md").is_file()


def test_plan_check():
    pc = load("tools/atlantis/scripts/plan_check.py")
    ok = "Plan: 1 to add, 0 to change, 0 to destroy."
    assert pc.analyze(ok, "1 to add, 0 to change, 0 to destroy", False, False, []) == []
    assert pc.analyze("Plan: 1 to add, 0 to change, 1 to destroy.\n# x.secret will be destroyed", None, False, False, [])
    assert pc.analyze(ok, "2 to add, 0 to change, 0 to destroy", False, False, [])
    assert pc.analyze("No changes. Your infrastructure matches the configuration.", "no changes", False, False, []) == []
    assert pc.analyze("lixo", None, False, False, [])  # sem resumo = parar
    prd = "Ran Plan for dir: prd\nPlan: 1 to add, 0 to change, 0 to destroy."
    assert pc.analyze(prd, None, False, False, ["PRD"])


def test_classify_pr_watch():
    pw = load("tools/github/scripts/pr_watch.py")
    snap = lambda checks: {"checks": checks, "failed": [c for c in checks if c["state"] == "failure"],
                           "pending": [c for c in checks if c["state"] == "in_progress"]}
    green = [{"name": "build", "state": "success"}, {"name": "Wiz scan", "state": "success"}]
    assert pw.classify(snap(green), ["wiz"])[0] == "pronto"
    assert pw.classify(snap(green), ["wiz", "sonar"])[0] == "esperando"  # robô ainda não apareceu
    assert pw.classify(snap(green + [{"name": "x", "state": "failure"}]), [])[0] == "falhou"
    assert pw.in_flow({"title": "[DIR-12] x", "head": {"ref": "feat/a"}}, ["DIR-"])
    assert not pw.in_flow({"title": "x", "head": {"ref": "a"}}, ["DIR-"])


def test_sonar_summary():
    sp = load("tools/sonar/scripts/sonar_pr.py")
    gate = {"projectStatus": {"status": "ERROR", "conditions": [
        {"status": "ERROR", "metricKey": "new_coverage", "actualValue": "50", "errorThreshold": "80"}]}}
    issues = {"total": 1, "issues": [{"severity": "MAJOR", "rule": "r:1", "component": "k:a.py", "line": 3, "message": "m"}]}
    code, lines = sp.summarize(gate, issues, 30)
    assert code == 1 and any("new_coverage" in l for l in lines)


def test_vpn_parse_and_gcp_guard():
    vp = load("tools/vpn/scripts/providers/pritunl.py")
    out = "ID  NAME  STATE  CLIENT ADDRESS\nabc123  OpenVPN  Active  10.11.40.7\nzzz  Other  Inactive  -"
    assert vp.parse_list(out, "abc123") == ("Active", "10.11.40.7")
    assert vp.parse_list(out, "zzz")[0] == "Inactive"
    assert vp.parse_list(out, "nao")[0] is None
    g = load("tools/gcp/scripts/gcp_ro.py")
    assert g.selftest() == 0


def test_vpn_dispatcher():
    v = load("tools/vpn/scripts/vpn.py")
    assert v.parse_cfg(["a=1", "b=x=y"]) == {"a": "1", "b": "x=y"}
    assert v.load_provider("pritunl").status
    for bad in ("../x", "nao_existe"):
        try:
            v.load_provider(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_review_bot_shift():
    pw = load("tools/github/scripts/pr_watch.py")
    snap = {"checks": [{"name": "build", "state": "success"}], "failed": [], "pending": []}
    bot = "review-bot[bot]"
    spec = bot + "=WAITING FOR AUTHOR"
    rv = lambda state, body="", sha="abc": [{"user": {"login": bot}, "state": state, "body": body, "commit_id": sha, "html_url": "u"}]
    assert pw.classify(snap, [], [], [spec], "abc")[0] == "esperando"            # sem revisão ainda
    assert pw.classify(snap, [], rv("COMMENTED", sha="old"), [spec], "abc")[0] == "esperando"  # commit antigo
    assert pw.classify(snap, [], rv("APPROVED"), [spec], "abc")[0] == "pronto"
    assert pw.classify(snap, [], rv("COMMENTED", "Verdict: WAITING FOR AUTHOR"), [spec], "abc")[0] == "falhou"
    assert pw.classify(snap, [], rv("CHANGES_REQUESTED"), [spec], "abc")[0] == "falhou"
    assert pw.classify(snap, ["wiz"])[0] == "esperando"  # compatível com a chamada antiga


def test_ai_reviews_verdict():
    ar = load("tools/ai-tools/scripts/ai_reviews.py")
    bot = "review-bot[bot]"
    spec = bot + "=WAITING FOR AUTHOR"
    rv = lambda state, body="", sha="abc": [{"user": {"login": bot}, "state": state, "body": body, "commit_id": sha}]
    assert ar.verdict([], spec, "abc")[0] == "ESPERANDO"
    assert ar.verdict(rv("COMMENTED", sha="old"), spec, "abc")[0] == "DESATUALIZADA"
    assert ar.verdict(rv("APPROVED"), spec, "abc")[0] == "OK"
    assert ar.verdict(rv("COMMENTED", "WAITING FOR AUTHOR"), spec, "abc")[0] == "BLOQUEIA"
    assert ar.verdict(rv("CHANGES_REQUESTED"), spec, "abc")[0] == "BLOQUEIA"


def test_registries_route_and_versions():
    rq = load("tools/registries/scripts/registry_query.py")
    regs = [
        {"id": "npmjs", "ecosystem": "npm", "visibility": "public", "default": True},
        {"id": "pub-match", "ecosystem": "npm", "visibility": "public", "match": ["@corp/*"]},
        {"id": "nexus", "ecosystem": "npm", "visibility": "private", "match": ["@corp/*"]},
        {"id": "central", "ecosystem": "maven", "visibility": "public", "default": True},
    ]
    assert rq.route(regs, "npm", "@corp/ui")["id"] == "nexus"  # privado vence
    assert rq.route(regs, "npm", "react")["id"] == "npmjs"
    assert rq.route(regs, "gradle", "org.x:y")["id"] == "central"
    assert rq.safe("https://u:p@host:8081/x?token=1") == "https://host:8081/x"
    assert sorted(["1.10.0", "1.2.0", "1.10.0-rc.1"], key=rq.vkey) == ["1.2.0", "1.10.0-rc.1", "1.10.0"]
    assert rq.pypi_file_version("my_pkg-2.0.1-py3-none-any.whl", "my-pkg") == "2.0.1"
    assert rq.go_escape("github.com/Azure/x") == "github.com/!azure/x"
