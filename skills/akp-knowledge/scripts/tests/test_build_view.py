from __future__ import annotations

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import build_view as bv  # noqa: E402

GEN = "2026-12-18T14:00:00-03:00"

PROFILE = {
    "team": {
        "repo_ownership": {
            "dev-backend": ["api-*", "core-* (exceto core-web)", "mono", "serviços Go"],
            "dev-frontend": ["fe-*", "core-web"],
        }
    },
    "graph": {"classificacao": {"plataforma": ["deploy-templates"], "terceiro": ["acme pay"]}},
}


def n(nid: str, ntype: str, label: str, *, domain: str | None = "shop", stub: bool = False, **attrs) -> dict:
    if stub:
        attrs["stub"] = True
    return {
        "id": nid, "type": ntype, "label": label, "domain": domain,
        "source": f"docs/architecture/{nid.split(':', 1)[1]}.md", "tags": [], "attrs": attrs,
    }


def e(f: str, t: str, rel: str, **extra) -> dict:
    return {"id": f"e:{f}->{t}:{rel}", "from": f, "to": t, "type": rel, "source": "x", "confidence": "validated", **extra}


def fixture() -> tuple[list[dict], list[dict]]:
    nodes = [
        n("svc:mono", "service", "mono (monorepo da loja)", kind="frontend", repo="mono"),
        n("svc:mono-pkg", "service", "mono-pkg"),
        n("svc:fe-shop", "service", "fe-shop", stack=["Next 14", "React 18"], repo="fe-shop"),
        n("svc:api-orders", "service", "api-orders — pedidos", kind="api", repo="api-orders",
          runtime="k8s", deploy_namespace="orders", deploy_repo="charts-orders", stack=["Java 21"]),
        n("svc:core-web", "service", "core-web", repo="core-web"),
        n("svc:core-pay", "service", "core-pay", camada="bff", repo="core-pay"),
        n("svc:edge", "service", "edge proxy", runtime="nginx", dono="dev-backend"),
        n("svc:tools-seed", "service", "tools-seed"),
        n("svc:ui-kit", "service", "ui-kit", kind="lib"),
        n("svc:stubby", "service", "stubby", stub=True),
        n("external_system:api-orders-ext", "external_system", "api-orders (HTTP)"),
        n("external_system:ords", "external_system", "Pedidos legados", aliases=["core-pay"]),
        n("external_system:vault", "external_system", "HashiCorp Vault"),
        n("external_system:tpl", "external_system", "Deploy-Templates repo"),
        n("external_system:acme", "external_system", "ACME Pay gateway"),
        n("external_system:legacy-crm", "external_system", "legacy-crm"),
        n("external_system:fe-forced", "external_system", "fe-shop", classe="terceiro"),
        n("api:orders-http", "api", "HTTP orders"),
        n("api:pay-http", "api", "HTTP pay"),
        n("db:orders", "database", "orders-db", engine="PostgreSQL"),
        n("db:shared", "database", "shared-db", engine='"MongoDB"'),
        n("topic:created", "topic", "order-created"),
        n("topic:lonely", "topic", "lonely-topic"),
        n("lib:design", "library", '"@acme/design"', version="1.2.3"),
        n("lib:tpl", "library", "deploy-templates"),
        n("concept:OrderStatus", "concept", "Order status"),
        n("analysis:api-orders", "analysis", "api-orders", stub=True),
        n("document:guide", "document", "Guia"),
        n("domain:shop", "domain", "shop"),
    ]
    edges = [
        e("svc:mono", "svc:mono-pkg", "contains"),
        e("svc:mono-pkg", "svc:api-orders", "integrates_with"),  # filho → pai
        e("svc:fe-shop", "external_system:api-orders-ext", "integrates_with"),  # externo duplicado
        e("svc:fe-shop", "svc:api-orders", "integrates_with"),  # duplicata após remap
        e("svc:fe-shop", "external_system:ords", "integrates_with"),  # alias → core-pay
        e("svc:api-orders", "external_system:vault", "uses"),
        e("svc:api-orders", "external_system:tpl", "uses"),
        e("svc:core-pay", "external_system:acme", "integrates_with"),
        e("svc:core-pay", "external_system:legacy-crm", "integrates_with"),
        e("svc:fe-shop", "external_system:fe-forced", "integrates_with"),
        e("svc:api-orders", "api:orders-http", "owns"),
        e("svc:fe-shop", "api:orders-http", "integrates_with"),
        e("svc:core-pay", "api:pay-http", "owns"),
        e("svc:fe-shop", "api:pay-http", "integrates_with"),
        e("svc:mono", "api:pay-http", "integrates_with"),
        e("svc:api-orders", "db:orders", "uses"),
        e("svc:api-orders", "db:shared", "uses"),
        e("svc:core-pay", "db:shared", "uses"),
        e("svc:api-orders", "topic:created", "publishes"),
        e("svc:core-pay", "topic:created", "consumes"),
        e("svc:core-pay", "topic:lonely", "publishes"),
        e("svc:fe-shop", "lib:design", "uses"),
        e("svc:mono", "lib:design", "uses"),
        e("svc:api-orders", "lib:tpl", "uses"),
        e("svc:mono", "svc:ui-kit", "contains"),
        e("concept:OrderStatus", "svc:api-orders", "updates"),
        e("analysis:api-orders", "svc:api-orders", "documents"),
        e("document:guide", "svc:core-pay", "documents"),
        e("svc:api-orders", "domain:shop", "belongs_to"),
        e("svc:api-orders", "svc:api-orders", "integrates_with"),  # laço
        e("svc:edge", "svc:api-orders", "references"),  # fora de FLOW
        e("svc:edge", "svc:api-orders", "integrates_with"),
    ]
    return nodes, edges


@pytest.fixture()
def view() -> dict:
    nodes, edges = fixture()
    return bv.build_view(nodes, edges, PROFILE, generated_at=GEN)


def _nodes(view: dict) -> dict[str, dict]:
    return {row["id"]: row for row in view["nodes"]}


def test_top_level_contract(view):
    assert list(view) == [
        "schema_version", "generated_at", "nodes", "edges", "domains", "dominios", "libs", "stats", "avisos",
    ]
    assert view["schema_version"] == 1 and view["generated_at"] == GEN
    row = _nodes(view)["svc:api-orders"]
    assert list(row) == [
        "id", "label", "full", "kind", "camada", "camada_fonte", "classe", "classe_fonte",
        "dono", "domain", "status", "hidden", "source", "meta", "ficha", "produto",
    ]
    assert "produto" not in _nodes(view)["external_system:acme"]
    json.dumps(view, ensure_ascii=False)


def test_build_view_is_pure():
    nodes, edges = fixture()
    before = copy.deepcopy((nodes, edges))
    first = bv.build_view(nodes, edges, PROFILE, generated_at=GEN)
    assert (nodes, edges) == before
    as_dicts = bv.build_view({x["id"]: x for x in nodes}, {x["id"]: x for x in edges}, PROFILE, generated_at=GEN)
    assert first == as_dicts


def test_short_label():
    assert bv.short('"@acme/design"') == "@acme/design"
    assert bv.short("api-orders — pedidos") == "api-orders"
    assert bv.short("mono (monorepo da loja)") == "mono"
    assert len(bv.short("x" * 80)) == 42


def test_contains_child_goes_to_parent(view):
    rows = _nodes(view)
    assert "svc:mono-pkg" not in rows
    assert rows["svc:mono"]["ficha"]["Pacotes do monorepo"] == ["mono-pkg"]
    assert {"id": "svc:mono->svc:api-orders", "source": "svc:mono", "target": "svc:api-orders",
            "rel": "integrates_with", "infra": False} in view["edges"]


def test_duplicate_external_merges_into_service(view):
    rows = _nodes(view)
    assert "external_system:api-orders-ext" not in rows
    assert "external_system:ords" not in rows  # alias bate com core-pay
    avisos = [a for a in view["avisos"] if a["tipo"] == "externo-duplicado-de-servico"]
    assert {"tipo": "externo-duplicado-de-servico", "id": "external_system:api-orders-ext", "alvo": "svc:api-orders"} in avisos
    assert {"tipo": "externo-duplicado-de-servico", "id": "external_system:ords", "alvo": "svc:core-pay"} in avisos
    pairs = [(x["source"], x["target"]) for x in view["edges"]]
    assert pairs.count(("svc:fe-shop", "svc:api-orders")) == 1  # primeira aresta vence
    assert ("svc:fe-shop", "svc:core-pay") in pairs


def test_explicit_classe_wins_over_merge(view):
    row = _nodes(view)["external_system:fe-forced"]
    assert (row["kind"], row["classe"], row["classe_fonte"]) == ("terceiro", "terceiro", "explicito")


def test_external_classes(view):
    rows = _nodes(view)
    vault, tpl, acme, crm = (rows[f"external_system:{k}"] for k in ("vault", "tpl", "acme", "legacy-crm"))
    assert (vault["kind"], vault["classe"], vault["hidden"]) == ("plataforma", "plataforma", True)
    assert (tpl["kind"], tpl["classe_fonte"]) == ("plataforma", "regra")  # lista do contexto
    assert (acme["kind"], acme["classe"], acme["hidden"]) == ("terceiro", "terceiro", False)
    assert acme["meta"] == {"Classe": "terceiro"}
    assert (crm["kind"], crm["classe"], crm["status"], crm["camada"], crm["camada_fonte"]) == (
        "service", "interno", "sem análise", "backend", "regra")
    assert {"tipo": "classe-por-regra", "id": "external_system:legacy-crm", "classe": "interno"} in view["avisos"]
    infra = {x["target"]: x["infra"] for x in view["edges"] if x["source"] == "svc:api-orders"}
    assert infra["external_system:vault"] is True
    assert rows["svc:api-orders"]["ficha"]["Plataforma (config e deploy)"] == ["HashiCorp Vault", "Deploy-Templates repo", "deploy-templates"]


def test_classe_match_uses_name_alias_and_id_never_description():
    """Spec 2.3: a lista bate no nome (ou alias), não na descrição do label."""
    plat, ter = ("consul",), ("acmegate",)

    def ext(nid: str, label: str, **attrs) -> dict:
        return {"id": f"external_system:{nid}", "type": "external_system", "label": label, "attrs": attrs}

    assert bv.classe_of(ext("booking-api", "Booking API (Consul booking-api-config)"), plat, ter) == ("interno", "regra")
    assert bv.classe_of(ext("static-store", "static-store — via AcmeGate"), plat, ter) == ("interno", "regra")
    assert bv.classe_of(ext("kv", "HashiCorp Consul KV (config)"), plat, ter) == ("plataforma", "regra")
    assert bv.classe_of(ext("gw", "API gateway", aliases=["AcmeGate APIM"]), plat, ter) == ("terceiro", "regra")
    assert bv.classe_of(ext("consul-kv", "KV store"), plat, ter) == ("plataforma", "regra")  # slug do id


def test_api_one_to_one_vs_shared(view):
    rows = _nodes(view)
    assert "api:orders-http" not in rows
    assert rows["svc:api-orders"]["ficha"]["Expõe (API 1 para 1)"] == ["HTTP orders"]
    pay = rows["api:pay-http"]
    assert pay["kind"] == "api" and pay["meta"]["Consumidores"] == "fe-shop, mono"


def test_database_single_owner_vs_shared(view):
    rows = _nodes(view)
    assert "db:orders" not in rows
    assert rows["svc:api-orders"]["ficha"]["Banco"] == ["orders-db · PostgreSQL"]
    shared = rows["db:shared"]
    assert shared["kind"] == "banco"
    assert shared["meta"] == {"Motor": "MongoDB", "Compartilhado por": "api-orders, core-pay"}


def test_topic_mapped_vs_not(view):
    rows = _nodes(view)
    assert rows["topic:created"]["kind"] == "topico"
    assert "topic:lonely" not in rows
    assert rows["svc:core-pay"]["ficha"]["Tópicos (consumidor não mapeado)"] == ["lonely-topic"]


def test_libs_and_platform_lib(view):
    rows = _nodes(view)
    assert view["libs"] == [
        {"id": "lib:design", "label": "@acme/design", "servicos": ["svc:fe-shop", "svc:mono"]},
        {"id": "svc:ui-kit", "label": "ui-kit", "servicos": ["svc:mono"]},
    ]
    assert rows["svc:fe-shop"]["ficha"]["Libs"] == ["@acme/design 1.2.3"]
    assert "svc:ui-kit" not in rows  # kind: lib não é nó
    assert all(lib["id"] != "lib:tpl" for lib in view["libs"])
    assert "Libs" not in rows["svc:api-orders"]["ficha"]


def test_never_nodes_and_ficha_links(view):
    kinds = {row["kind"] for row in view["nodes"]}
    assert kinds <= {"service", "terceiro", "plataforma", "banco", "topico", "api"}
    ids = set(_nodes(view))
    assert not any(i.startswith(("concept:", "analysis:", "document:", "domain:", "lib:")) for i in ids)
    ficha = _nodes(view)["svc:api-orders"]["ficha"]
    assert ficha["Regras e cenários"] == ["Order status"]
    assert ficha["Documentos"] == ["docs/architecture/analyses/api-orders.md"]
    assert _nodes(view)["svc:core-pay"]["ficha"]["Documentos"] == ["docs/architecture/guide.md"]


def test_edges_flow_only_no_loops(view):
    for x in view["edges"]:
        assert x["rel"] in bv.FLOW and x["source"] != x["target"]
        assert x["id"] == f"{x['source']}->{x['target']}"
    assert len({(x["source"], x["target"]) for x in view["edges"]}) == len(view["edges"])
    assert ("svc:edge", "svc:api-orders") in {(x["source"], x["target"]) for x in view["edges"]}


def test_camada_sources(view):
    rows = _nodes(view)
    got = {k: (rows[k]["camada"], rows[k]["camada_fonte"]) for k in (
        "svc:mono", "svc:fe-shop", "svc:api-orders", "svc:core-pay", "svc:edge", "svc:tools-seed", "svc:core-web")}
    assert got == {
        "svc:mono": ("frontend", "kind"),
        "svc:fe-shop": ("frontend", "regra"),
        "svc:api-orders": ("backend", "kind"),
        "svc:core-pay": ("bff", "explicito"),
        "svc:edge": ("borda", "regra"),
        "svc:tools-seed": ("ferramenta", "regra"),
        "svc:core-web": ("backend", "regra"),
    }
    regra = {a["id"] for a in view["avisos"] if a["tipo"] == "camada-por-regra"}
    assert {"svc:fe-shop", "svc:edge", "svc:tools-seed", "svc:mono-pkg"} <= regra
    assert "svc:api-orders" not in regra


def test_camada_rule_stack_with_nestjs_is_backend():
    node = n("svc:x", "service", "x", stack=["Node 22", "NestJS 10", "React 18"])
    assert bv.camada_of(node) == ("backend", "regra")
    assert bv.camada_of(n("svc:y", "service", "shop-bff")) == ("bff", "regra")
    assert bv.camada_of(n("svc:y", "service", "bffless", kind="worker")) == ("backend", "kind")
    assert bv.camada_of(n("svc:z", "service", '"@org/web"')) == ("frontend", "regra")


def test_dono_rules(view):
    rows = _nodes(view)
    assert rows["svc:api-orders"]["dono"] == "dev-backend"  # glob api-*
    assert rows["svc:core-web"]["dono"] == "dev-frontend"  # exato vence glob e exceção
    assert rows["svc:core-pay"]["dono"] == "dev-backend"  # core-* menos core-web
    assert rows["svc:edge"]["dono"] == "dev-backend"  # explícito
    assert rows["svc:fe-shop"]["meta"]["Dono"] == "dev-frontend"
    missing = {a["id"] for a in view["avisos"] if a["tipo"] == "dono-ausente"}
    assert {"svc:tools-seed", "svc:stubby", "external_system:legacy-crm"} <= missing
    assert "svc:mono-pkg" not in missing  # herda do pai


def test_ownership_ignores_free_entries():
    own = bv.parse_ownership(PROFILE)
    assert ("dev-backend", "serviços go", frozenset()) not in own
    assert ("dev-backend", "core-*", frozenset({"core-web"})) in own
    assert bv.owner_for("Core-Pay", own) == "dev-backend"
    assert bv.owner_for("nada", own) is None
    # "exceto": o glob não pega o repo excluído
    assert bv.owner_for("core-pay", [("dev-backend", "core-*", frozenset({"core-pay"}))]) is None
    assert bv.owner_for("core-api", [("dev-backend", "core-*", frozenset({"core-pay"}))]) == "dev-backend"


def test_meta_order_and_status(view):
    rows = _nodes(view)
    meta = rows["svc:api-orders"]["meta"]
    assert list(meta) == ["Camada", "Dono", "Stack", "Repo", "Onde roda", "Namespace", "Repo de deploy"]
    assert meta["Repo de deploy"] == "charts-orders" and meta["Namespace"] == "orders"
    assert rows["svc:api-orders"]["status"] == "analisado"
    assert rows["svc:stubby"]["status"] == "sem análise" and rows["svc:stubby"]["source"] == ""
    assert rows["external_system:acme"]["status"] is None


def test_stats(view):
    s = view["stats"]
    assert s["antes"] == 27  # 29 nós menos analysis e document
    assert s["depois"] == len(view["nodes"])
    assert s["visiveis_padrao"] == s["depois"] - 2  # vault e tpl ocultos
    assert list(s["depois_tipos"]) == list(bv.DEPOIS_TIPOS)
    assert s["depois_tipos"]["plataforma"] == 2 and s["depois_tipos"]["banco"] == 1
    assert s["depois_tipos"]["service-sem-analise"] == 2  # stubby + legacy-crm
    assert list(s["camadas"]) == list(bv.CAMADAS)
    assert s["arestas_infra"] == 2
    grau = {}
    for x in view["edges"]:
        if not x["infra"]:
            for k in (x["source"], x["target"]):
                grau[k] = grau.get(k, 0) + 1
    assert s["grau_max"]["grau"] == max(grau.values())
    assert view["domains"] == ["shop"]


def _facade_fixture() -> tuple[list[dict], list[dict]]:
    nodes = [
        n("svc:edge", "service", "edge", kind="proxy"),
        n("api:facade", "api", "facade HTTP"),
        n("svc:fe-a", "service", "fe-a", kind="frontend"),
        n("svc:fe-b", "service", "fe-b", kind="frontend"),
        n("svc:bff-y", "service", "bff-y", kind="bff"),
        n("svc:bff-z", "service", "bff-z", kind="bff"),
    ]
    edges = [
        e("svc:edge", "api:facade", "owns"),
        e("svc:fe-a", "api:facade", "integrates_with"),
        e("svc:fe-b", "api:facade", "integrates_with"),  # 2 consumidores: a fachada fica nó
        e("svc:edge", "svc:bff-y", "integrates_with"),
        e("api:facade", "svc:bff-y", "integrates_with"),  # cópia do dono (lift): some
        e("api:facade", "svc:bff-z", "integrates_with"),  # só da API: fica
        e("svc:edge", "svc:fe-a", "integrates_with"),
        e("api:facade", "svc:fe-a", "depends_on"),  # rel diferente do dono: fica
    ]
    return nodes, edges


def test_api_with_owner_drops_edges_copied_from_owner():
    nodes, edges = _facade_fixture()
    view = bv.build_view(nodes, edges, {}, generated_at=GEN)
    assert _nodes(view)["api:facade"]["kind"] == "api"
    pares = {(x["source"], x["target"], x["rel"]) for x in view["edges"]}
    assert ("svc:edge", "svc:bff-y", "integrates_with") in pares
    assert ("api:facade", "svc:bff-y", "integrates_with") not in pares
    assert ("api:facade", "svc:bff-z", "integrates_with") in pares
    assert ("api:facade", "svc:fe-a", "depends_on") in pares
    assert ("svc:fe-a", "api:facade", "integrates_with") in pares  # aresta de entrada da API fica
    # stats conta só as arestas desenhadas (sem a cópia apagada)
    s = view["stats"]
    assert s["arestas"] == len(view["edges"]) == 6
    assert s["grau_max"] == {"id": "api:facade", "grau": 4}


def test_excecoes_grau_go_to_stats_with_measured_degree():
    nodes, edges = _facade_fixture()
    profile = {"graph": {"excecoes_grau": [
        {"id": "svc:edge", "motivo": "borda de todos os frontends"},
        {"id": "svc:nao-existe", "motivo": "fora da visão"},
    ]}}
    s = bv.build_view(nodes, edges, profile, generated_at=GEN)["stats"]
    assert s["excecoes_a6"] == [{"id": "svc:edge", "grau": 2, "motivo": "borda de todos os frontends"}]
    assert bv.build_view(nodes, edges, {}, generated_at=GEN)["stats"]["excecoes_a6"] == []


def test_context_without_graph_block_uses_engine_list_only():
    nodes, edges = fixture()
    prof = {k: v for k, v in PROFILE.items() if k != "graph"}
    rows = _nodes(bv.build_view(nodes, edges, prof, generated_at=GEN))
    assert rows["external_system:vault"]["kind"] == "plataforma"
    assert rows["external_system:tpl"]["classe"] == "interno"
    assert rows["external_system:acme"]["classe"] == "interno"
    assert bv.classificacao(None) == (bv.ENGINE_PLATAFORMA, ())


def test_annotate_nodes_writes_attrs_and_rederives():
    nodes, edges = fixture()
    by = {x["id"]: x for x in nodes}
    bv.annotate_nodes(by, edges, {})
    assert by["svc:fe-shop"]["attrs"]["camada"] == "frontend"
    assert by["svc:fe-shop"]["attrs"]["camada_fonte"] == "regra"
    assert by["svc:core-pay"]["attrs"]["camada_fonte"] == "explicito"
    assert by["external_system:acme"]["attrs"]["classe"] == "interno"
    assert "classe" not in by["external_system:api-orders-ext"]["attrs"]  # mesclado
    assert "camada" not in by["svc:ui-kit"]["attrs"]  # kind: lib
    # derivado por regra não trava outra classificação depois
    rows = _nodes(bv.build_view(by, edges, PROFILE, generated_at=GEN))
    assert rows["external_system:acme"]["classe"] == "terceiro"
    assert (rows["svc:fe-shop"]["camada"], rows["svc:fe-shop"]["camada_fonte"]) == ("frontend", "regra")
    assert rows["svc:core-pay"]["camada_fonte"] == "explicito"


def test_profile_schema_accepts_graph_block():
    from jsonschema import Draft202012Validator

    schema = json.loads((TOOLS.parent / "contracts" / "profile.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    base = {"schema_version": 1, "context": "x", "label": "X", "paths": {"repos_root": "~/x"}}
    assert list(validator.iter_errors(base)) == []
    ok = {**base, "graph": {"queues": {"domain": "d"}, "classificacao": {"plataforma": ["a"], "terceiro": ["b"]}}}
    assert list(validator.iter_errors(ok)) == []
    bad = {**base, "graph": {"classificacao": {"plataforma": ["a"], "outro": ["c"]}}}
    assert list(validator.iter_errors(bad))
    exc = {**base, "graph": {"excecoes_grau": [{"id": "svc:edge", "motivo": "borda"}]}}
    assert list(validator.iter_errors(exc)) == []
    sem_motivo = {**base, "graph": {"excecoes_grau": [{"id": "svc:edge"}]}}
    assert list(validator.iter_errors(sem_motivo))


def test_lint_reads_view_avisos(tmp_path: Path):
    import lint_knowledge as lk

    root = tmp_path / "ctx"
    (root / "graph").mkdir(parents=True)
    (root / "docs" / "architecture" / "analyses").mkdir(parents=True)
    nodes, edges = fixture()
    view = bv.build_view(nodes, edges, PROFILE, generated_at=GEN)
    (root / "graph" / "nodes.json").write_text(json.dumps(nodes), encoding="utf-8")
    (root / "graph" / "view.json").write_text(json.dumps(view, ensure_ascii=False), encoding="utf-8")
    findings = lk.lint(root, links=False)
    report = lk.to_report(findings, root)
    ext = report["docs"]["docs/architecture/api-orders-ext.md"]
    assert ext["codes"] == ["externo-duplicado-de-servico"]
    assert "svc:api-orders" in ext["warns"][0]
    tools = report["docs"]["docs/architecture/tools-seed.md"]
    assert sorted(tools["codes"]) == ["camada-por-regra", "dono-ausente"]
    # svc:stubby é stub (sem ficha): avisos ficam no próprio view.json
    assert sorted(report["docs"]["graph/view.json"]["codes"]) == ["camada-por-regra", "dono-ausente"]
    total = sum(len(f.warns) for f in findings)
    assert total == len(view["avisos"])


def test_lint_without_view_json_is_silent(tmp_path: Path):
    import lint_knowledge as lk

    assert lk.view_findings(tmp_path) == []


def test_lint_flags_corrupt_view_json(tmp_path: Path):
    import lint_knowledge as lk

    gdir = lk.graph_dir(tmp_path)
    gdir.mkdir(parents=True, exist_ok=True)
    (gdir / "view.json").write_text("{nao é json", encoding="utf-8")
    findings = lk.view_findings(tmp_path)
    assert len(findings) == 1
    assert findings[0].path == gdir / "view.json"
    report = lk.to_report(findings, tmp_path)
    assert any("view-invalido" in d["codes"] for d in report["docs"].values())


def test_context_without_graph_block_builds_and_validates(tmp_path: Path, monkeypatch, capsys):
    """A15: contexto sem `graph.classificacao` (fixture mini_docs) gera view.json e valida."""
    import build_graph as bg
    import validate_knowledge as vk

    root = tmp_path / "ctx"
    shutil.copytree(Path(__file__).parent / "fixtures" / "mini_docs", root / "docs")
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    assert vk.main() == 0
    monkeypatch.setattr(sys, "argv", ["build_graph.py", "--context", str(root)])
    assert bg.main() == 0
    view = json.loads((root / "graph" / "view.json").read_text(encoding="utf-8"))
    assert view["schema_version"] == 1 and view["stats"]["depois"] == len(view["nodes"])
    nodes = json.loads((root / "graph" / "nodes.json").read_text(encoding="utf-8"))
    services = [x for x in nodes if x["type"] == "service"]
    assert services and all(x["attrs"].get("camada") and x["attrs"].get("camada_fonte") for x in services)


# --- aba Produto (AKP-ABA-PRODUTO §3) ------------------------------------------

def _prod(domain: str | None = "shop", validacao: str = "inferido", regras: int = 2, confirmadas: int = 0,
          duvidas: int = 1, divergencias: int = 0, slug: str = "api-orders") -> dict:
    return {"source": f"docs/produto/{slug}.md", "domain": domain, "validacao": validacao, "regras": regras,
            "confirmadas": confirmadas, "duvidas": duvidas, "divergencias": divergencias}


def _view_with(produtos: dict | None, extra_nodes: list[dict] | None = None) -> dict:
    nodes, edges = fixture()
    return bv.build_view(nodes + (extra_nodes or []), edges, PROFILE, generated_at=GEN, produtos=produtos)


def test_service_row_gets_produto_or_null():
    rows = _nodes(_view_with({"api-orders": _prod(), "legacy-crm": _prod(slug="legacy-crm")}))
    assert rows["svc:api-orders"]["produto"] == {
        "source": "docs/produto/api-orders.md", "validacao": "inferido",
        "regras": 2, "confirmadas": 0, "duvidas": 1, "divergencias": 0,
    }
    assert rows["svc:fe-shop"]["produto"] is None
    # externo `interno` vira kind service, mas não é `svc:` e não tem arquivo de produto
    assert rows["external_system:legacy-crm"]["kind"] == "service"
    assert rows["external_system:legacy-crm"]["produto"] is None


def test_without_produtos_every_service_is_null_and_domains_untouched(view):
    rows = [r for r in view["nodes"] if r["kind"] == "service"]
    assert rows and all(r["produto"] is None for r in rows)
    assert view["domains"] == ["shop"]  # `domains` continua a lista simples (modo "Por domínio")
    assert view["stats"]["produto"]["com_produto"] == 0


def test_dominios_block():
    extra = [
        {"id": "domain:shop", "type": "domain", "label": "shop", "domain": "shop",
         "source": "docs/domains/shop/README.md", "tags": [], "attrs": {}},
        {"id": "domain:solo", "type": "domain", "label": "solo", "domain": "solo",
         "source": "docs/domains/solo/README.md", "tags": [], "attrs": {}},
        {"id": "domain:vazio", "type": "domain", "label": "vazio", "domain": "vazio",
         "source": "docs/domains/vazio/", "tags": [], "attrs": {}},
        {"id": "concept:Zeta", "type": "concept", "label": "Zeta", "domain": "shop",
         "source": "docs/domains/shop/concepts/zeta.md", "tags": [], "attrs": {}},
        {"id": "concept:Orfao", "type": "concept", "label": "Orfao", "domain": "vazio",
         "source": "docs/domains/vazio/concepts/orfao.md", "tags": [], "attrs": {}},
    ]
    nodes_view = _view_with({"api-orders": _prod(), "core-pay": _prod(domain="pay", slug="core-pay", regras=3)}, extra)
    dom = {d["id"]: d for d in nodes_view["dominios"]}
    # só domínio com serviço ou README: `vazio` (só conceito, sem README) fica fora; `solo` (só README) entra
    assert list(dom) == ["shop", "solo"]  # `pay` só existia no arquivo de produto
    assert dom["shop"]["readme"] == "docs/domains/shop/README.md"
    assert dom["solo"] == {"id": "solo", "readme": "docs/domains/solo/README.md", "conceitos": [], "servicos": []}
    assert dom["shop"]["conceitos"] == ["concept:OrderStatus", "concept:Zeta"]
    # domain da ficha vence o do arquivo de produto (CONTRATO §3, adendo 18/12)
    shop = {s["slug"]: s for s in dom["shop"]["servicos"]}
    assert shop["core-pay"]["produto"] is True and shop["core-pay"]["regras"] == 3
    assert list(shop) == sorted(shop)
    assert shop["api-orders"] == {"slug": "api-orders", "produto": True, "validacao": "inferido",
                                  "regras": 2, "confirmadas": 0, "duvidas": 1}
    assert shop["fe-shop"] == {"slug": "fe-shop", "produto": False, "validacao": None,
                               "regras": 0, "confirmadas": 0, "duvidas": 0}
    assert all(not s["slug"].startswith("external_system") for d in dom.values() for s in d["servicos"])
    assert list(dom["shop"]) == ["id", "readme", "conceitos", "servicos"]
    assert nodes_view["domains"] == ["shop"]


def test_dominio_readme_needs_canonical_path_and_skips_sem_dominio():
    nodes, edges = fixture()
    nodes = [dict(x, domain=None) if x["id"] == "svc:fe-shop" else x for x in nodes]
    view = bv.build_view(nodes, edges, PROFILE, generated_at=GEN)
    assert "sem-dominio" not in [d["id"] for d in view["dominios"]]
    assert all(d["readme"] is None for d in view["dominios"])  # domain:shop aponta para docs/architecture/shop.md


def test_stats_produto():
    s = _view_with({
        "api-orders": _prod(validacao="validado", regras=4, confirmadas=4, duvidas=0),
        "core-pay": _prod(slug="core-pay", validacao="parcial", regras=3, confirmadas=1, duvidas=2),
        "fe-shop": _prod(slug="fe-shop"),
        "nao-existe": _prod(slug="nao-existe", regras=9),
    })["stats"]
    servicos = sum(1 for r in _view_with(None)["nodes"] if r["kind"] == "service" and r["id"].startswith("svc:"))
    # 3 produtos, 1 validado: `==` e `!=` dariam números diferentes
    assert s["produto"] == {"servicos": servicos, "com_produto": 3, "validados": 1,
                            "regras": 9, "confirmadas": 5, "duvidas": 3}


def test_dominio_readme_of_stub_node_is_null():
    stub = {"id": "domain:shop", "type": "domain", "label": "shop", "domain": "shop",
            "source": "docs/domains/shop/README.md", "tags": [], "attrs": {"stub": True}}
    dom = {d["id"]: d for d in _view_with(None, [stub])["dominios"]}
    assert dom["shop"]["readme"] is None


def _mini(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "ctx"
    shutil.copytree(Path(__file__).parent / "fixtures" / "mini_docs", root / "docs")
    return root, root / "docs" / "architecture"


def test_produto_entries_skips_too_big_and_keeps_missing_domain_as_none(tmp_path: Path, monkeypatch):
    import produto_doc as pd

    root, arch = _mini(tmp_path)
    alpha = root / "docs" / "produto" / "alpha.md"
    sem_dominio = alpha.read_text(encoding="utf-8").replace("domain: platform\n", "", 1)
    (root / "docs" / "produto" / "beta.md").write_text(sem_dominio, encoding="utf-8")
    entries = bv.produto_entries(arch, root)
    assert entries["beta"]["domain"] is None and entries["alpha"]["domain"] == "platform"
    monkeypatch.setattr(pd, "MAX_PRODUTO_CHARS", len(alpha.read_text(encoding="utf-8")) - 1)
    assert "alpha" not in bv.produto_entries(arch, root)


def test_build_graph_survives_unreadable_or_secret_produto(tmp_path: Path, monkeypatch):
    import uuid

    import build_graph as bg

    root, _ = _mini(tmp_path)
    produto = root / "docs" / "produto"
    texto = (produto / "alpha.md").read_text(encoding="utf-8")
    (produto / "ansi.md").write_bytes(texto.replace("alpha", "ansi").encode("cp1252", errors="replace"))
    (produto / "utf16.md").write_bytes(texto.replace("alpha", "utf16").encode("utf-16"))
    valor = uuid.uuid4().hex
    (produto / "vaza.md").write_text(texto.replace("alpha", "vaza") + f"\nacesso: tok" + f"en={valor}\n",
                                     encoding="utf-8")
    assert {"ansi", "utf16"}.isdisjoint(bv.produto_entries(root / "docs" / "architecture", root))
    monkeypatch.setattr(sys, "argv", ["build_graph.py", "--context", str(root)])
    assert bg.main() == 0
    graph = root / "graph"
    view = json.loads((graph / "view.json").read_text(encoding="utf-8"))
    assert (graph / "metadata.json").is_file()
    assert _nodes(view)["svc:alpha"]["produto"] is not None
    index_text = (graph / "search-index.json").read_text(encoding="utf-8")
    assert valor not in index_text
    paths = {Path(c["path"]).name for c in json.loads(index_text)["chunks"]}
    assert "alpha.md" in paths and not paths & {"ansi.md", "utf16.md", "vaza.md"}


def test_produto_view_is_pure_and_deterministic():
    nodes, edges = fixture()
    produtos = {"api-orders": _prod(), "core-pay": _prod(slug="core-pay", domain=None)}
    before = copy.deepcopy((nodes, edges, produtos))
    first = bv.build_view(nodes, edges, PROFILE, generated_at=GEN, produtos=produtos)
    assert (nodes, edges, produtos) == before
    again = bv.build_view(list(reversed(nodes)), list(reversed(edges)), PROFILE, generated_at=GEN,
                          produtos=dict(reversed(list(produtos.items()))))
    assert json.dumps(first["dominios"], sort_keys=False) == json.dumps(again["dominios"], sort_keys=False)
    assert first["stats"]["produto"] == again["stats"]["produto"]
    assert {r["id"]: r.get("produto") for r in first["nodes"]} == {r["id"]: r.get("produto") for r in again["nodes"]}
    # domain None no produto: vale o da ficha
    assert "core-pay" in [s["slug"] for d in first["dominios"] if d["id"] == "shop" for s in d["servicos"]]


def test_build_graph_writes_produto_from_disk(tmp_path: Path, monkeypatch):
    import build_graph as bg

    root = tmp_path / "ctx"
    shutil.copytree(Path(__file__).parent / "fixtures" / "mini_docs", root / "docs")
    monkeypatch.setattr(sys, "argv", ["build_graph.py", "--context", str(root)])
    assert bg.main() == 0
    first = (root / "graph" / "view.json").read_text(encoding="utf-8")
    view = json.loads(first)
    alpha = _nodes(view)["svc:alpha"]["produto"]
    assert alpha == {"source": "docs/produto/alpha.md", "validacao": "inferido",
                     "regras": 2, "confirmadas": 0, "duvidas": 1, "divergencias": 0}
    platform = next(d for d in view["dominios"] if d["id"] == "platform")
    assert {"slug": "alpha", "produto": True, "validacao": "inferido",
            "regras": 2, "confirmadas": 0, "duvidas": 1} in platform["servicos"]
    assert view["stats"]["produto"]["com_produto"] == 1
    assert not any(r["id"].startswith("product:") for r in view["nodes"])
    # determinismo: mesma entrada → mesmo view.json (fora o carimbo de hora)
    assert bg.main() == 0
    strip = lambda t: {k: v for k, v in json.loads(t).items() if k != "generated_at"}  # noqa: E731
    assert strip(first) == strip((root / "graph" / "view.json").read_text(encoding="utf-8"))
    index = json.loads((root / "graph" / "search-index.json").read_text(encoding="utf-8"))
    chunks = [c for c in index["chunks"] if c["id"] == "product:alpha"]
    assert chunks and {c["type"] for c in chunks} == {"product"}
    assert {Path(c["path"]).as_posix() for c in chunks} == {"docs/produto/alpha.md"}  # separador do SO (igual aos outros chunks)
