"""check_analysis.py: tabela deve aceitar / deve rejeitar da E7 (CONTRATO §10.2), um caso por linha."""

from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_analysis as ca  # noqa: E402

SLUG = "app-x"
ANALISE_BASE = "---\nid: analysis:app-x\ntype: analysis\n---\n# app-x\n\n## 1. Visão\n\nTexto.\n"
SECAO_75 = "\n## 7.5 Dicionário / enums (domínio)\n\n| Enum | Valores |\n|---|---|\n"
SECAO_76 = "\n## 7.6 Erros / códigos de domínio\n\n| Código | Quando |\n|---|---|\n"
BFF = "\n### 5.5 Exposição HTTP / frontend\n\nRoute Handlers no mesmo processo (BFF-proxy).\n"
ROUTE = "\n### 5.5 Exposição HTTP / frontend\n\n- `src/app/api/search/route.ts` repassa ao backend.\n"
OWNS = f"  - from: svc:{SLUG}\n    to: api:{SLUG}\n    rel: owns\n"
OUTRA = f"  - from: svc:{SLUG}\n    to: svc:outro\n    rel: integrates_with\n"


def _ctx(tmp_path: Path, analise: str | None = ANALISE_BASE, *, kind: str | None = None, api: bool = False,
         arestas: str = "", playbook: bool = False, pack_76: bool = False, pack_outro: bool = False) -> Path:
    root = tmp_path / "ctx"
    arch = root / "docs" / "architecture"
    for d in ("analyses", "services", "apis", "graph"):
        (arch / d).mkdir(parents=True)
    (root / ".akp" / "playbooks").mkdir(parents=True)
    if analise is not None:
        (arch / "analyses" / f"{SLUG}.md").write_text(analise, encoding="utf-8")
    if kind is not None:
        (arch / "services" / f"{SLUG}.md").write_text(
            f"---\nid: svc:{SLUG}\ntype: service\nkind: {kind}\n---\n# {SLUG}\n", encoding="utf-8")
    if api:
        (arch / "apis" / f"{SLUG}.md").write_text(f"---\nid: api:{SLUG}\ntype: api\n---\n# api\n", encoding="utf-8")
    (arch / "graph" / "edges.yaml").write_text("schema_version: 1\nedges:\n" + (arestas or "  []\n"), encoding="utf-8")
    if playbook:
        (root / ".akp" / "playbooks" / "enums-mapping.md").write_text("# Enums\n", encoding="utf-8")
    ativos = []
    for nome, titulo, ligado in (("erros", "## 7.6 Erros / códigos de domínio", pack_76),
                                 ("mensageria", "### 5.3 Mensageria", pack_outro)):
        if ligado:
            pasta = root / ".akp" / "packs" / nome
            pasta.mkdir(parents=True)
            (pasta / "pack.yml").write_text("skill: akp-analyse\nrequires: {}\n", encoding="utf-8")
            (pasta / "report-section.md").write_text(f"{titulo}\n\nProtocolo.\n", encoding="utf-8")
            ativos.append(nome)
    if ativos:
        (root / ".akp" / "packs" / "packs.yml").write_text(f"active: [{', '.join(ativos)}]\n", encoding="utf-8")
    return root


def _codigos(root: Path, slug: str = SLUG) -> list[str]:
    erros, _ = ca.check(root, slug)
    return [e.split(":", 1)[0] for e in erros]


# --- tabela da §10.2 ---
def test_sem_secoes_e_sem_pack_aceita(tmp_path: Path) -> None:
    assert _codigos(_ctx(tmp_path)) == []


def test_75_com_playbook_aceita(tmp_path: Path) -> None:
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + SECAO_75, playbook=True)) == []


def test_75_sem_playbook_rejeita(tmp_path: Path) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + SECAO_75)
    erros, _ = ca.check(root, SLUG)
    assert erros == [f"analise-secao-sem-pack: docs/architecture/analyses/{SLUG}.md:11 — §7.5 presente "
                     "sem playbook `enums-mapping.md` no contexto (omitir a seção)"]


def test_76_sem_pack_rejeita(tmp_path: Path) -> None:
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + SECAO_76)) == ["analise-secao-sem-pack"]


def test_frontend_sem_route_handler_e_sem_api_aceita(tmp_path: Path) -> None:
    assert _codigos(_ctx(tmp_path, kind="frontend")) == []


@pytest.mark.parametrize("superficie", [BFF, ROUTE], ids=["termo", "route.ts"])
def test_frontend_bff_proxy_com_api_e_owns_aceita(tmp_path: Path, superficie: str) -> None:
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + superficie, kind="frontend", api=True, arestas=OWNS)) == []


@pytest.mark.parametrize("superficie", [BFF, ROUTE], ids=["termo", "route.ts"])
def test_frontend_bff_proxy_sem_api_rejeita(tmp_path: Path, superficie: str) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + superficie, kind="frontend")
    erros, _ = ca.check(root, SLUG)
    assert erros == [f"analise-api-sem-owns: docs/architecture/analyses/{SLUG}.md:13 — superfície BFF-proxy "
                     f"em `kind: frontend` sem nó `api:{SLUG}` e aresta `svc:{SLUG} owns api:{SLUG}`"]


def test_api_existe_sem_owns_rejeita(tmp_path: Path) -> None:
    root = _ctx(tmp_path, kind="frontend", api=True, arestas=OUTRA)
    erros, _ = ca.check(root, SLUG)
    assert erros == [f"analise-api-sem-owns: docs/architecture/analyses/{SLUG}.md:1 — `api:{SLUG}` existe sem aresta `owns`"]


@pytest.mark.parametrize(("kind", "esperado"), [("api", []), ("frontend", ["analise-api-sem-owns"]),
                                                ("Frontend", ["analise-api-sem-owns"]), ("BFF", ["analise-api-sem-owns"])])
def test_kind_api_sem_owns_aceita_e_o_par_frontend_rejeita(tmp_path: Path, kind: str, esperado: list[str]) -> None:
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + BFF, kind=kind, api=True)) == esperado


def test_analise_ausente_aceita_com_aviso(tmp_path: Path) -> None:
    erros, avisos = ca.check(_ctx(tmp_path, None), SLUG)
    assert erros == [] and len(avisos) == 1 and "análise ausente" in avisos[0]


# --- bordas ---
def test_bff_com_api_mas_owns_de_outro_svc_rejeita(tmp_path: Path) -> None:
    alheia = f"  - from: svc:outro\n    to: api:{SLUG}\n    rel: owns\n"
    root = _ctx(tmp_path, ANALISE_BASE + BFF, kind="bff", api=True, arestas=alheia)
    erros, _ = ca.check(root, SLUG)
    assert len(erros) == 1 and erros[0].endswith(f"sem aresta `svc:{SLUG} owns api:{SLUG}`")


def test_bff_com_owns_mas_sem_ficha_da_api_rejeita(tmp_path: Path) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + BFF, kind="bff", arestas=OWNS)
    erros, _ = ca.check(root, SLUG)
    assert len(erros) == 1 and erros[0].endswith(f"sem nó `api:{SLUG}`")


def test_76_com_pack_da_secao_aceita_e_pack_de_outra_secao_nao_conta(tmp_path: Path) -> None:
    assert _codigos(_ctx(tmp_path / "a", ANALISE_BASE + SECAO_76, pack_76=True)) == []
    assert _codigos(_ctx(tmp_path / "b", ANALISE_BASE + SECAO_76, pack_outro=True)) == ["analise-secao-sem-pack"]


@pytest.mark.parametrize("citacao", ["Route Handlers do vizinho (BFF-proxy).",
                                     "- mesmo desenho de `src/app/api/tours/tours/[...path]/route.ts` (outro repo)"])
@pytest.mark.parametrize("titulo", ["## 6. Fluxo das requisições", "## 21. Como adicionar uma nova funcionalidade"])
def test_superficie_citada_da_secao_6_em_diante_nao_conta(tmp_path: Path, citacao: str, titulo: str) -> None:
    analise = ANALISE_BASE + "\n## 5. Mapa de fluxo\n\nSem rota.\n" + f"\n{titulo}\n\n{citacao}\n"
    assert _codigos(_ctx(tmp_path, analise, kind="bff")) == []


@pytest.mark.parametrize("titulo", ["## 3. Arquitetura e estrutura", "## 5. Mapa de fluxo", "### 6.1 Sub sem H2"])
def test_superficie_ate_a_secao_5_conta(tmp_path: Path, titulo: str) -> None:
    analise = ANALISE_BASE + f"\n{titulo}\n\n- `src/app/api/x/[...path]/route.ts`\n"
    assert _codigos(_ctx(tmp_path, analise, kind="frontend")) == ["analise-api-sem-owns"]


def test_fluxo_h3_da_secao_7_nao_conta_e_h2_real_da_a_linha_certa(tmp_path: Path) -> None:
    analise = ANALISE_BASE + "\n## 7. Fluxos\n\n### 7.5 Ir ao carrinho\n\n## 7.5 Dicionário\n\n## 7.5 Repetido\n"
    erros, _ = ca.check(_ctx(tmp_path, analise), SLUG)
    assert [e.split(" — ")[0] for e in erros] == [f"analise-secao-sem-pack: docs/architecture/analyses/{SLUG}.md:15"]


def test_route_handler_na_raiz_de_app_api_conta(tmp_path: Path) -> None:
    analise = ANALISE_BASE + "\n## 3. Arquitetura\n\n- `src/app/api/route.ts` responde ao health.\n"
    assert _codigos(_ctx(tmp_path, analise, kind="frontend")) == ["analise-api-sem-owns"]


@pytest.mark.parametrize("texto", ["app/api/route.tsx", "app/api/x/route.js", "src/app/api/[...path]/route.ts"])
def test_route_handler_formas_aceitas(texto: str) -> None:
    assert ca.ROUTE_HANDLER.search(texto)


@pytest.mark.parametrize("texto", ["myapp/api/route.ts", "app/api/route.tsv", "app/api/routes.ts", "app/apix/route.ts"])
def test_route_handler_formas_recusadas(texto: str) -> None:
    assert not ca.ROUTE_HANDLER.search(texto)


def test_owns_para_outra_api_nao_vale(tmp_path: Path) -> None:
    alheia = f"  - from: svc:{SLUG}\n    to: api:outra\n    rel: owns\n"
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + BFF, kind="frontend", api=True, arestas=alheia)) == [
        "analise-api-sem-owns"]


def test_ficha_com_frontmatter_escalar_avisa_e_nao_derruba(tmp_path: Path) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + BFF)
    (root / "docs" / "architecture" / "services" / f"{SLUG}.md").write_text("---\nfrontend\n---\n", encoding="utf-8")
    erros, avisos = ca.check(root, SLUG)
    assert erros == [] and len(avisos) == 1 and "sem `kind` legível" in avisos[0]


def test_titulo_numerado_sem_ponto_tambem_corta(tmp_path: Path) -> None:
    analise = ANALISE_BASE + "\n## 6 Fluxo das requisições\n\nBFF-proxy do vizinho.\n"
    assert _codigos(_ctx(tmp_path, analise, kind="frontend")) == []


def test_analise_sem_titulo_numerado_confere_tudo_e_avisa(tmp_path: Path) -> None:
    analise = "---\nid: analysis:app-x\n---\n# app-x\n\n## Riscos\n\nBFF-proxy.\n"
    erros, avisos = ca.check(_ctx(tmp_path, analise, kind="frontend"), SLUG)
    assert [e.split(":", 1)[0] for e in erros] == ["analise-api-sem-owns"]
    assert any("sem título `## N`" in a for a in avisos)
    _, avisos = ca.check(_ctx(tmp_path / "num", kind="frontend"), SLUG)
    assert avisos == []


def test_cerca_so_fecha_com_o_mesmo_marcador(tmp_path: Path) -> None:
    analise = ANALISE_BASE + "\n```text\n~~~\n## 7.5 Dentro do bloco\n```\n"
    assert _codigos(_ctx(tmp_path, analise)) == []
    assert _codigos(_ctx(tmp_path / "b", ANALISE_BASE + "\n~~~\n```\n~~~\n## 7.5 Fora\n")) == [
        "analise-secao-sem-pack"]


def test_contexto_inexistente_e_erro(tmp_path: Path, capsys) -> None:
    erros, _ = ca.check(tmp_path / "nao-existe", SLUG)
    assert len(erros) == 1 and erros[0].startswith("contexto sem `docs/architecture`")
    assert ca.main(["--context", str(tmp_path / "nao-existe"), "--app", SLUG]) == 1
    capsys.readouterr()


def test_secao_dentro_de_bloco_de_codigo_nao_conta(tmp_path: Path) -> None:
    analise = ANALISE_BASE + "\n```markdown\n## 7.5 Dicionário\n## 7.6 Erros\nBFF-proxy src/app/api/x/route.ts\n```\n"
    assert _codigos(_ctx(tmp_path, analise, kind="frontend")) == []


def test_frontmatter_da_analise_nao_conta(tmp_path: Path) -> None:
    analise = "---\nid: analysis:app-x\nlabel: app-x BFF-proxy\n## 7.5 comentário YAML\n---\n# app-x\n"
    assert _codigos(_ctx(tmp_path, analise, kind="frontend")) == []


def test_aresta_svc_api_que_nao_e_owns_nao_conta(tmp_path: Path) -> None:
    outra_rel = f"  - from: svc:{SLUG}\n    to: api:{SLUG}\n    rel: exposes\n"
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + BFF, kind="frontend", api=True, arestas=outra_rel)) == [
        "analise-api-sem-owns"]


@pytest.mark.parametrize("titulo", ["## 7.50 Outra", "## 7.5.1 Sub", "Texto citando ## 7.5", "## 17.5 Outra",
                                    "## 7.60 Outra", "## 7.6.1 Sub", "# 7.6 Título H1", "##7.6 sem espaço",
                                    "### 7.5 Ir ao carrinho", "### 7.6 Pagar", "#### 7.5 Sub", "##### 7.5 Fundo"])
def test_titulo_parecido_nao_e_secao(tmp_path: Path, titulo: str) -> None:
    assert _codigos(_ctx(tmp_path, ANALISE_BASE + f"\n{titulo}\n")) == []


@pytest.mark.parametrize("slug", ["../x", "a/b", "A", "", ".x", "x" * 129, "a\\b"])
def test_slug_invalido_e_erro_sem_ler_caminho(tmp_path: Path, slug: str) -> None:
    erros, _ = ca.check(_ctx(tmp_path), slug)
    assert len(erros) == 1 and erros[0].startswith("app inválida")


def test_linha_longa_e_rapida(tmp_path: Path) -> None:
    longa = "app/api/" * 200_000 + "x"  # 1,6 M caracteres sem `route.ts`: repetição limitada
    root = _ctx(tmp_path, ANALISE_BASE + longa + "\n", kind="frontend")
    inicio = time.perf_counter()
    assert _codigos(root) == []
    assert time.perf_counter() - inicio < 2.0


def test_arquivo_ilegivel_e_pulado_com_aviso(tmp_path: Path) -> None:
    root = _ctx(tmp_path)
    (root / "docs" / "architecture" / "analyses" / f"{SLUG}.md").write_bytes(b"---\nid: x\n---\n\xff\xfe## 7.5\n")
    erros, avisos = ca.check(root, SLUG)
    assert erros == [] and len(avisos) == 1 and "ilegível (UnicodeDecodeError)" in avisos[0]


def test_arquivo_acima_do_teto_e_pulado_com_aviso(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(ca, "MAX_ARQUIVO_CHARS", 100)
    erros, avisos = ca.check(_ctx(tmp_path, ANALISE_BASE + SECAO_75 + "x" * 200), SLUG)
    assert erros == [] and len(avisos) == 1 and "acima do teto (100 caracteres)" in avisos[0]


def test_arestas_acima_do_teto_conferem_so_as_primeiras(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(ca, "MAX_ARESTAS", 1)
    root = _ctx(tmp_path, ANALISE_BASE + BFF, kind="frontend", api=True, arestas=OUTRA + OWNS)
    erros, avisos = ca.check(root, SLUG)
    assert [e.split(":", 1)[0] for e in erros] == ["analise-api-sem-owns"]
    assert any("mais de 1 arestas" in a for a in avisos)


@pytest.mark.parametrize("ruim", ["kind: !!bool maybe", "kind: [a", "kind: " + "[" * 2000 + "]" * 2000])
def test_ficha_ilegivel_nao_derruba(tmp_path: Path, ruim: str) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + BFF)
    (root / "docs" / "architecture" / "services" / f"{SLUG}.md").write_text(f"---\n{ruim}\n---\n", encoding="utf-8")
    assert _codigos(root) == []  # sem kind legível, a regra de BFF não se aplica; o validate acusa a ficha


def test_edges_ilegivel_e_aviso(tmp_path: Path) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + BFF, kind="frontend", api=True)
    (root / "docs" / "architecture" / "graph" / "edges.yaml").write_text("edges: [a\n", encoding="utf-8")
    erros, avisos = ca.check(root, SLUG)
    assert [e.split(":", 1)[0] for e in erros] == ["analise-api-sem-owns"]
    assert any("YAML ilegível (ParserError)" in a for a in avisos)


def test_mensagem_nunca_traz_o_texto_da_analise(tmp_path: Path) -> None:
    gerado = uuid.uuid4().hex
    analise = ANALISE_BASE + f"\nBFF-proxy {gerado}\n" + f"\n## 7.5 Enums {gerado}\n"
    erros, avisos = ca.check(_ctx(tmp_path, analise, kind="frontend"), SLUG)
    assert len(erros) == 2 and not any(gerado in m for m in erros + avisos)


def test_main_exit_e_saida(tmp_path: Path, capsys) -> None:
    root = _ctx(tmp_path, ANALISE_BASE + SECAO_75)
    assert ca.main(["--context", str(root), "--app", SLUG]) == 1
    err = capsys.readouterr().err
    assert err.startswith("ERROR: analise-secao-sem-pack: ") and "Traceback" not in err
    assert ca.main(["--context", str(_ctx(tmp_path / "ok")), "--app", SLUG]) == 0
    assert capsys.readouterr().err == f"OK: {SLUG} sem erro da checagem\n"
