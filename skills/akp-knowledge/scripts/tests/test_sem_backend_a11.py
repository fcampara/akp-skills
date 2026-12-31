"""`sem_backend` e medida A11 (contrato AKP-GRAFO-CAMADAS etapa 3 §3).

Cada linha da tabela "Deve aceitar / Deve rejeitar" vira um teste, sobre uma cópia
da fixture `mini_docs` (contexto fictício) com fichas extras. O caminho completo
(validate → build_graph → view.json) roda nas duas camadas que leem o campo.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import build_graph as bg  # noqa: E402
import build_view as bv  # noqa: E402
import validate_knowledge as vk  # noqa: E402

MINI = Path(__file__).parent / "fixtures" / "mini_docs"


def ficha(nid: str, kind: str, extra: str = "", body: str = "") -> str:
    slug = nid.split(":", 1)[1]
    return (
        f"---\nid: {nid}\ntype: service\ndomain: shop\nlabel: {slug}\nkind: {kind}\n"
        f"{extra}---\n\n# {slug}\n\n{body}"
    )


def edge(f: str, t: str, rel: str) -> str:
    return f"  - from: {f}\n    to: {t}\n    rel: {rel}\n    confidence: validated\n    evidence:\n      - fixture\n"


def ctx(tmp_path: Path, fichas: dict[str, str], edges: list[str] | None = None, externos: dict[str, str] | None = None) -> Path:
    root = tmp_path / "ctx"
    shutil.copytree(MINI, root / "docs")
    services = root / "docs" / "architecture" / "services"
    for name, text in {**fichas, **(externos or {})}.items():
        (services / f"{name}.md").write_text(text, encoding="utf-8", newline="\n")
    catalog = root / "docs" / "architecture" / "graph" / "edges.yaml"
    with catalog.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(edges or []))
    return root


def externo(nid: str, label: str, classe: str | None = None) -> str:
    extra = f"classe: {classe}\n" if classe else ""
    return f"---\nid: {nid}\ntype: external_system\ndomain: shop\nlabel: {label}\n{extra}---\n\n# {label}\n"


def validate(root: Path, monkeypatch, capsys) -> tuple[int, str]:
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    code = vk.main()
    return code, capsys.readouterr().err


def view(root: Path, monkeypatch) -> dict:
    monkeypatch.setattr(sys, "argv", ["build_graph.py", "--context", str(root)])
    assert bg.main() == 0
    return json.loads((root / "graph" / "view.json").read_text(encoding="utf-8"))


def row(v: dict, nid: str) -> dict:
    return next(r for r in v["nodes"] if r["id"] == nid)


# --- deve aceitar ---------------------------------------------------------------

def test_aceita_frontend_sem_backend_true_com_motivo(tmp_path, monkeypatch, capsys):
    motivo = "site estático, só CMS no build (`next.config` L12)"
    root = ctx(tmp_path, {"fe-static": ficha("svc:fe-static", "frontend", "sem_backend: true\n", f"Sem backend: {motivo}\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 0, err
    assert "sem_backend" not in err
    v = view(root, monkeypatch)
    assert row(v, "svc:fe-static")["meta"]["Sem backend"] == motivo
    a11 = v["stats"]["a11"]
    assert a11["sem_backend"] == 1 and "svc:fe-static" not in a11["fora"]
    assert a11["cobertos"] == a11["denominador"] == 1 and a11["ligados"] == 0


def test_aceita_kind_frontend_com_maiuscula(tmp_path, monkeypatch, capsys):
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "Frontend", "sem_backend: true\n", "Sem backend: estático\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 0 and "sem_backend" not in err
    a11 = view(root, monkeypatch)["stats"]["a11"]
    assert a11["denominador"] == 1 and a11["sem_backend"] == 1 and a11["cobertos"] == 1


def test_aceita_ligacao_direta_a_api_sem_dono(tmp_path, monkeypatch, capsys):
    root = ctx(tmp_path, {"fe-shop": ficha("svc:fe-shop", "frontend")},
               [edge("svc:fe-shop", "api:pagamentos", "integrates_with")])
    api = root / "docs" / "architecture" / "apis"
    api.mkdir()
    (api / "pagamentos.md").write_text("---\nid: api:pagamentos\ntype: api\ndomain: shop\nlabel: pagamentos\n---\n",
                                       encoding="utf-8")
    assert validate(root, monkeypatch, capsys)[0] == 0
    a11 = view(root, monkeypatch)["stats"]["a11"]
    assert a11["ligados"] == 1 and a11["fora"] == []


@pytest.mark.parametrize("rel", ["uses", "integrates_with"])
def test_aceita_frontend_ligado_a_bff_sem_campo(tmp_path, monkeypatch, capsys, rel):
    root = ctx(
        tmp_path,
        {"fe-shop": ficha("svc:fe-shop", "frontend"), "bff-x": ficha("svc:bff-x", "bff")},
        [edge("svc:fe-shop", "svc:bff-x", rel)],
    )
    assert validate(root, monkeypatch, capsys)[0] == 0
    v = view(root, monkeypatch)
    a11 = v["stats"]["a11"]
    assert a11["ligados"] == 1 and a11["fora"] == [] and a11["cobertos"] == a11["denominador"] == 1
    assert "Sem backend" not in row(v, "svc:fe-shop")["meta"]


def test_aceita_frontend_ligado_so_a_externo_interno_sem_analise(tmp_path, monkeypatch, capsys):
    root = ctx(
        tmp_path,
        {"fe-shop": ficha("svc:fe-shop", "frontend")},
        [edge("svc:fe-shop", "external_system:legacy-crm", "integrates_with")],
        {"legacy-crm": externo("external_system:legacy-crm", "legacy-crm")},
    )
    assert validate(root, monkeypatch, capsys)[0] == 0
    v = view(root, monkeypatch)
    assert row(v, "external_system:legacy-crm")["status"] == "sem análise"
    assert v["stats"]["a11"]["ligados"] == 1 and v["stats"]["a11"]["fora"] == []


def test_aceita_legacy_alvo_de_contains_fora_do_denominador(tmp_path, monkeypatch, capsys):
    root = ctx(
        tmp_path,
        {
            "fe-mono": ficha("svc:fe-mono", "frontend"),
            "legacy-a": ficha("svc:legacy-a", "frontend"),
            "bff-x": ficha("svc:bff-x", "bff"),
        },
        [edge("svc:fe-mono", "svc:legacy-a", "contains"), edge("svc:legacy-a", "svc:bff-x", "integrates_with")],
    )
    assert validate(root, monkeypatch, capsys)[0] == 0
    a11 = view(root, monkeypatch)["stats"]["a11"]
    # o legacy sai do denominador; a aresta dele conta para o hub (mesma visão)
    assert a11["denominador"] == 1 and a11["ligados"] == 1 and a11["fora"] == []


def test_aceita_ligacao_pela_api_do_frontend(tmp_path, monkeypatch, capsys):
    """BFF-proxy: a saída mora no `api:` do frontend (`owns`); conta para o frontend."""
    root = ctx(
        tmp_path,
        {"fe-shop": ficha("svc:fe-shop", "frontend"), "bff-x": ficha("svc:bff-x", "bff")},
        [edge("svc:fe-shop", "api:fe-shop", "owns"), edge("api:fe-shop", "svc:bff-x", "integrates_with")],
    )
    api = root / "docs" / "architecture" / "apis"
    api.mkdir()
    (api / "fe-shop.md").write_text("---\nid: api:fe-shop\ntype: api\ndomain: shop\nlabel: fe-shop api\n---\n", encoding="utf-8")
    assert validate(root, monkeypatch, capsys)[0] == 0
    assert view(root, monkeypatch)["stats"]["a11"]["ligados"] == 1


# --- deve rejeitar ----------------------------------------------------------------

@pytest.mark.parametrize("valor", ['"sim"', "1", '"true"', "True", "yes", "on", "true # comentário"])
def test_rejeita_sem_backend_que_nao_e_boolean_literal(tmp_path, monkeypatch, capsys, valor):
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "frontend", f"sem_backend: {valor}\n", "Sem backend: motivo\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 1
    assert "sem_backend não é boolean literal" in err and "svc:fe-x" in err
    # e o build_graph não conta: as duas camadas leem igual
    a11 = view(root, monkeypatch)["stats"]["a11"]
    assert a11["sem_backend"] == 0 and a11["fora"] == ["svc:fe-x"]


@pytest.mark.parametrize("extra", [
    "meta:\n  sem_backend: true\n",  # dentro de um mapa
    "notas: |\n  sem_backend: true\n",  # dentro de um bloco literal
    "meta:\n\tsem_backend: true\n",  # recuo com tab (o YAML recusa; o build promoveria)
])
def test_rejeita_sem_backend_indentado(tmp_path, monkeypatch, capsys, extra):
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "frontend", extra, "Sem backend: motivo\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 1
    if "\t" not in extra:  # com tab o YAML já recusa no `frontmatter_errors`
        assert "sem_backend só vale no nível raiz do frontmatter" in err and "svc:fe-x" in err
    # D3.9: o build_graph também não conta a chave com recuo
    v = view(root, monkeypatch)
    assert v["stats"]["a11"]["sem_backend"] == 0 and v["stats"]["a11"]["fora"] == ["svc:fe-x"]
    assert "Sem backend" not in row(v, "svc:fe-x")["meta"]


@pytest.mark.parametrize("extra", ["sem_backend: false\nsem_backend: true\n", "sem_backend: true\nsem_backend: true\n"])
def test_rejeita_sem_backend_repetido_e_a11_nao_conta(tmp_path, monkeypatch, capsys, extra):
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "frontend", extra, "Sem backend: motivo\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 1 and "sem_backend repetido" in err and "svc:fe-x" in err
    assert view(root, monkeypatch)["stats"]["a11"]["sem_backend"] == 0


def test_rejeita_frontmatter_todo_indentado_com_mensagem_de_raiz(tmp_path):
    services = tmp_path / "services"
    services.mkdir()
    path = services / "fe-x.md"
    path.write_text("---\n  id: svc:fe-x\n  type: service\n  kind: frontend\n  sem_backend: true\n---\n\nSem backend: x\n",
                    encoding="utf-8")
    errs, _ = vk.sem_backend_findings([path])
    assert len(errs) == 1 and "nível raiz" in errs[0] and "não é boolean literal" not in errs[0]


def test_sem_backend_na_raiz_e_texto_parecido_aninhado_nao_confundem(tmp_path, monkeypatch, capsys):
    """Só a chave com recuo é recusada; `sem_backend_x:` aninhado não é a chave."""
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "frontend", "sem_backend: true\nmeta:\n  sem_backend_x: 1\n",
                                        "Sem backend: motivo\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 0, err


@pytest.mark.parametrize("kind", ["backend", "bff"])
def test_rejeita_sem_backend_fora_de_frontend(tmp_path, monkeypatch, capsys, kind):
    root = ctx(tmp_path, {"svc-y": ficha("svc:svc-y", kind, "sem_backend: true\n", "Sem backend: x\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 1 and "sem_backend só vale em kind: frontend" in err


def test_rejeita_frontend_sem_fluxo_e_sem_campo_fica_fora(tmp_path, monkeypatch, capsys):
    root = ctx(
        tmp_path,
        {"fe-solto": ficha("svc:fe-solto", "frontend"), "lib-ui": ficha("svc:lib-ui", "lib")},
        [
            edge("svc:fe-solto", "svc:lib-ui", "uses"),  # lib não é backend
            edge("svc:fe-solto", "external_system:consul", "integrates_with"),  # plataforma
            edge("svc:fe-solto", "external_system:acme", "integrates_with"),  # terceiro
            edge("svc:fe-solto", "external_system:crm-doc", "references"),  # rel fora do fluxo
        ],
        {
            "consul": externo("external_system:consul", "Consul KV"),
            "acme": externo("external_system:acme", "ACME Pay", "terceiro"),
            "crm-doc": externo("external_system:crm-doc", "crm-doc"),
        },
    )
    assert validate(root, monkeypatch, capsys)[0] == 0
    a11 = view(root, monkeypatch)["stats"]["a11"]
    assert a11 == {"denominador": 1, "cobertos": 0, "ligados": 0, "sem_backend": 0,
                   "fora": ["svc:fe-solto"], "fora_total": 1}


@pytest.mark.parametrize("rel", ["uses", "integrates_with"])
def test_rejeita_frontend_ligado_so_a_outro_frontend(tmp_path, monkeypatch, capsys, rel):
    """D3.9: frontend → frontend não prova backend; o outro lado também fica fora."""
    root = ctx(
        tmp_path,
        {"fe-a": ficha("svc:fe-a", "frontend"), "fe-b": ficha("svc:fe-b", "frontend")},
        [edge("svc:fe-a", "svc:fe-b", rel)],
    )
    assert validate(root, monkeypatch, capsys)[0] == 0
    a11 = view(root, monkeypatch)["stats"]["a11"]
    assert a11["denominador"] == 2 and a11["ligados"] == 0 and a11["fora"] == ["svc:fe-a", "svc:fe-b"]


def test_rejeita_self_loop_do_frontend(tmp_path, monkeypatch, capsys):
    root = ctx(tmp_path, {"fe-a": ficha("svc:fe-a", "frontend")}, [edge("svc:fe-a", "svc:fe-a", "uses")])
    validate(root, monkeypatch, capsys)
    assert view(root, monkeypatch)["stats"]["a11"]["fora"] == ["svc:fe-a"]


def test_frontend_ligado_a_frontend_e_a_bff_conta_pelo_bff(tmp_path, monkeypatch, capsys):
    root = ctx(
        tmp_path,
        {"fe-a": ficha("svc:fe-a", "frontend"), "fe-b": ficha("svc:fe-b", "frontend"), "bff-x": ficha("svc:bff-x", "bff")},
        [edge("svc:fe-a", "svc:fe-b", "uses"), edge("svc:fe-a", "svc:bff-x", "integrates_with")],
    )
    assert validate(root, monkeypatch, capsys)[0] == 0
    a11 = view(root, monkeypatch)["stats"]["a11"]
    assert a11["ligados"] == 1 and a11["fora"] == ["svc:fe-b"]


@pytest.mark.parametrize("alvo", ["topic:orders.created", "external_system:crm"])
def test_rejeita_contains_para_no_que_nao_e_svc_ou_lib(tmp_path, monkeypatch, capsys, alvo):
    root = ctx(
        tmp_path,
        {"fe-mono": ficha("svc:fe-mono", "frontend")},
        [edge("svc:fe-mono", alvo, "contains")],
        {"crm": externo("external_system:crm", "crm")},
    )
    code, err = validate(root, monkeypatch, capsys)
    assert code == 1 and f"contains exige svc → svc/lib: svc:fe-mono → {alvo}" in err


def test_contains_de_origem_que_nao_e_svc_e_erro():
    assert vk.contains_errors([{"from": "lib:a", "to": "lib:b", "rel": "contains"}])
    assert vk.contains_errors([{"from": "svc:a", "to": "lib:b", "rel": "contains"},
                               {"from": "svc:a", "to": "svc:c", "rel": "contains"}]) == []


# --- avisos, tetos e entradas longas ---------------------------------------------

def test_sem_backend_false_avisa_omitir(tmp_path, monkeypatch, capsys):
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "frontend", "sem_backend: false\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 0 and "sem_backend: false" in err and "omitir" in err
    assert view(root, monkeypatch)["stats"]["a11"]["fora"] == ["svc:fe-x"]


def test_sem_backend_true_sem_motivo_avisa_e_meta_sim(tmp_path, monkeypatch, capsys):
    root = ctx(tmp_path, {"fe-x": ficha("svc:fe-x", "frontend", "sem_backend: true\n", "Texto sem a linha.\n")})
    code, err = validate(root, monkeypatch, capsys)
    assert code == 0 and "sem linha" in err
    assert row(view(root, monkeypatch), "svc:fe-x")["meta"]["Sem backend"] == "sim"


def test_motivo_primeira_linha_e_teto():
    assert bv.sem_backend_motivo("a\nSem backend: um\nSem backend: dois\n") == "um"
    assert bv.sem_backend_motivo("  Sem backend:   com espaço  ") == "com espaço"
    assert bv.sem_backend_motivo("Sem backend:   \n") is None
    assert bv.sem_backend_motivo("**Sem backend:** negrito não conta") is None
    longo = bv.sem_backend_motivo("Sem backend: " + "x" * 5000)
    assert len(longo) == bv.SEM_BACKEND_MOTIVO_MAX and longo.endswith("…")


def test_motivo_teto_de_linhas():
    corpo = "\n" * bv.SEM_BACKEND_LINHAS_MAX + "Sem backend: tarde demais\n"
    assert bv.sem_backend_motivo(corpo) is None
    corpo = "\n" * (bv.SEM_BACKEND_LINHAS_MAX - 1) + "Sem backend: na última\n"
    assert bv.sem_backend_motivo(corpo) == "na última"


def test_linha_longa_no_frontmatter_dentro_do_tempo(tmp_path):
    services = tmp_path / "services"
    services.mkdir()
    path = services / "fe-x.md"
    path.write_text(ficha("svc:fe-x", "frontend", "sem_backend: " + "t" * 200_000 + "\n"), encoding="utf-8")
    inicio = time.perf_counter()
    errs, _ = vk.sem_backend_findings([path])
    assert time.perf_counter() - inicio < 2
    assert errs and "não é boolean literal" in errs[0]
    inicio = time.perf_counter()
    assert bv.sem_backend_motivo("Sem backend:" + " " * 200_000 + "x") == "x"
    assert time.perf_counter() - inicio < 2


def test_teto_da_lista_fora():
    total = bv.A11_FORA_MAX + 5
    nodes = [{"id": f"svc:fe-{i:03d}", "type": "service", "label": f"fe-{i:03d}", "domain": "shop",
              "source": "x", "tags": [], "attrs": {"kind": "frontend"}} for i in range(total)]
    a11 = bv.build_view(nodes, [], None, generated_at="2026-12-18T00:00:00-03:00")["stats"]["a11"]
    assert a11["fora_total"] == total and len(a11["fora"]) == bv.A11_FORA_MAX
    assert a11["fora"] == sorted(a11["fora"])
