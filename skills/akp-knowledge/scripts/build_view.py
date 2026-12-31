#!/usr/bin/env python3
"""Visão "quem fala com quem" (`graph/view.json`) derivada de nodes/edges.

`nodes.json`/`edges.json` continuam o grafo completo. Este módulo reduz o grafo
para os nós que um humano lê na visão geral: serviços (por camada), terceiros,
plataforma (oculta por padrão), bancos compartilhados, tópicos com produtor e
consumidor distintos e APIs com 2+ consumidores. O resto vira ficha do serviço.

Regras genéricas do motor. Listas de um cliente ficam no contexto:
`profile.yml` → `graph.classificacao.{plataforma,terceiro}` e
`team.repo_ownership` (dono). Contrato: `view.json` v1 (spec 2026-12-18
"AKP grafo por camadas").

Aba Produto (contrato AKP-ABA-PRODUTO §3): nó `kind: service` ganha `produto`
(resumo de `docs/produto/<slug>.md` ou `null`), o bloco `dominios` fica ao lado
de `domains` (intocado) e `stats.produto` soma as contagens. Os resumos chegam
prontos em `produtos=` (`produto_entries()` lê os arquivos com `produto_doc`).

A11 (contrato etapa 3 §3): `stats.a11` mede os frontends (`kind: frontend`, fora os
filhos de `contains`) ligados por aresta de fluxo a `svc`/`api`/externo `interno`
(inclusive "sem análise") ou com `sem_backend: true`; o nó com `sem_backend: true`
ganha a meta "Sem backend" (motivo vindo do corpo, `sem_backend_motivo()`).

`build_view()` é pura: não lê disco nem altera os dicts recebidos.
`annotate_nodes()` é o passo do `build_graph.py` que grava `camada`,
`camada_fonte`, `dono`, `classe` e `classe_fonte` nos `attrs` de `nodes.json`.
"""
from __future__ import annotations

import fnmatch
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

SCHEMA_VERSION = 1

# Só ferramentas universais de plataforma (A13: nada de nome de cliente aqui).
ENGINE_PLATAFORMA = (
    "consul", "argocd", "gitlab", "vault", "jenkins", "kibana", "opensearch",
    "elasticsearch", "nexus", "sonar", "veracode", "slack", "jira",
    "cloudflare", "influx", "grafana", "prometheus",
)

FLOW = frozenset({
    "integrates_with", "uses", "consumes", "depends_on", "publishes",
    "reads", "updates", "produces", "processes",
})
API_CONSUMER_RELS = frozenset({"integrates_with", "uses", "consumes", "depends_on"})
LIB_RELS = frozenset({"uses", "contains"})

CAMADAS = ("frontend", "borda", "bff", "backend", "ferramenta")
KIND_CAMADA = {
    "frontend": "frontend",
    "proxy": "borda",
    "bff": "bff",
    "api": "backend",
    "backend": "backend",
    "worker": "backend",
    "tool": "ferramenta",
}
CLASSES = frozenset({"terceiro", "interno", "plataforma"})
DEPOIS_TIPOS = ("service", "service-sem-analise", "terceiro", "plataforma", "banco", "api", "topico")
PRODUTO_CAMPOS = ("source", "validacao", "regras", "confirmadas", "duvidas", "divergencias")
CONTAGENS = ("regras", "confirmadas", "duvidas")

META_ORDER = (
    "Camada", "Dono", "Stack", "Repo", "Onde roda", "Namespace", "Ambiente",
    "Repo de deploy", "Status", "Confiança", "Sem backend", "Classe", "Motor",
    "Compartilhado por", "Consumidores",
)
FICHA_ORDER = (
    "Libs", "Banco", "Tópicos (consumidor não mapeado)",
    "Tópicos consumidos (produtor não mapeado)", "Plataforma (config e deploy)",
    "Regras e cenários", "Documentos", "Expõe (API 1 para 1)", "Pacotes do monorepo",
)
ATTR_META = (
    ("Stack", "stack"), ("Repo", "repo"), ("Onde roda", "runtime"),
    ("Namespace", "deploy_namespace"), ("Ambiente", "deploy_env"),
    ("Repo de deploy", "deploy_repo"), ("Status", "status"), ("Confiança", "confidence"),
)

SEM_BACKEND_PREFIXO = "Sem backend:"
SEM_BACKEND_LINHAS_MAX = 2000  # linhas do corpo lidas atrás do motivo
SEM_BACKEND_MOTIVO_MAX = 300  # caracteres do motivo na meta
A11_FORA_MAX = 100  # ids listados em stats.a11.fora (o total vai em fora_total)
A11_ALVOS = frozenset({"service", "api"})

_SHORT_CUT = re.compile(r"\s+\(|\s+—\s+")
_ORG_PACKAGE = re.compile(r"^@[\w.-]+/")
_FRONT_STACK = re.compile(r"next|react 1|react\b|storybook|vite")
_EXCETO = re.compile(r"^\s*(\S+)\s*\(\s*exceto\s+(.+?)\s*\)\s*$", re.IGNORECASE)
_REPO_TOKEN = re.compile(r"^[\w.@/*?\[\]-]+$")


# --- helpers ------------------------------------------------------------------

def short(label: object) -> str:
    """Rótulo curto: corta em " (" ou " — ", máx. 42 caracteres."""
    text = str(label or "").strip().strip('"').strip()
    return _SHORT_CUT.split(text, maxsplit=1)[0][:42]


def _full(label: object) -> str:
    return str(label or "").strip().strip('"').strip()


def _attrs(node: dict) -> dict:
    attrs = node.get("attrs")
    return attrs if isinstance(attrs, dict) else {}


def _bare(nid: str) -> str:
    return nid.split(":", 1)[1] if ":" in nid else nid


def _as_list(value: object) -> list:
    if value in (None, "", []):
        return []
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _text(value: object) -> str:
    return ", ".join(str(v).strip().strip('"').strip() for v in _as_list(value))


def sem_backend_motivo(body: str) -> str | None:
    """Motivo da primeira linha do corpo que começa com "Sem backend:" (sem regex).

    Lê no máximo `SEM_BACKEND_LINHAS_MAX` linhas; corta o motivo em
    `SEM_BACKEND_MOTIVO_MAX` caracteres (com "…"). Sem linha ou motivo vazio: None.
    """
    for i, line in enumerate(str(body or "").splitlines()):
        if i >= SEM_BACKEND_LINHAS_MAX:
            break
        text = line.strip()
        if text.startswith(SEM_BACKEND_PREFIXO):
            motivo = text[len(SEM_BACKEND_PREFIXO):].strip()
            if not motivo:
                return None
            if len(motivo) > SEM_BACKEND_MOTIVO_MAX:
                motivo = motivo[:SEM_BACKEND_MOTIVO_MAX - 1].rstrip() + "…"
            return motivo
    return None


def is_frontend(node: dict) -> bool:
    return node.get("type") == "service" and \
        str(_attrs(node).get("kind") or "").strip().lower() == "frontend"


def effective_type(node: dict | None) -> str | None:
    """Tipo para a view: ficha `services/` com `kind: lib` conta como library."""
    if not node:
        return None
    ntype = node.get("type")
    if ntype == "service" and str(_attrs(node).get("kind") or "").strip().lower() == "lib":
        return "library"
    return ntype


def names_of(node: dict) -> list[str]:
    """Label + aliases, para o match das listas de classificação."""
    out = [_full(node.get("label")) or _bare(str(node.get("id") or ""))]
    out += [str(a) for a in _as_list(_attrs(node).get("aliases"))]
    return [n for n in out if n]


def match_names(node: dict) -> list[str]:
    """Nome (label antes de " (" / " — "), aliases e slug do id, em minúsculas.

    Nunca a descrição: um label "booking-api (config no Consul)" não é plataforma.
    """
    label = _SHORT_CUT.split(_full(node.get("label")), maxsplit=1)[0]
    out = [label, _bare(str(node.get("id") or ""))]
    out += [str(a).strip() for a in _as_list(_attrs(node).get("aliases"))]
    return [n.lower() for n in out if n]


def matches(node: dict, terms: Iterable[str]) -> bool:
    """Substring, sem caixa, de algum termo em `match_names(node)`."""
    names = match_names(node)
    return any(t and t in n for t in terms for n in names)


def classificacao(profile: dict | None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(plataforma motor+contexto, terceiro do contexto), minúsculas."""
    graph = (profile or {}).get("graph") if isinstance(profile, dict) else None
    block = graph.get("classificacao") if isinstance(graph, dict) else None
    block = block if isinstance(block, dict) else {}

    def clean(values: object) -> tuple[str, ...]:
        return tuple(str(v).strip().lower() for v in _as_list(values) if str(v).strip())

    return ENGINE_PLATAFORMA + clean(block.get("plataforma")), clean(block.get("terceiro"))


# --- camada / classe / dono -----------------------------------------------------

def camada_of(node: dict) -> tuple[str, str]:
    """(camada, camada_fonte): explícito → kind → regra por nome/stack."""
    attrs = _attrs(node)
    explicit = str(attrs.get("camada") or "").strip().lower()
    # Só a correção manual é confiada; camada derivada (kind/regra) é recalculada.
    if explicit in CAMADAS and attrs.get("camada_fonte") in (None, "", "explicito"):
        return explicit, "explicito"
    kind = str(attrs.get("kind") or "").strip().lower()
    if kind in KIND_CAMADA:
        return KIND_CAMADA[kind], "kind"
    return camada_by_rule(node), "regra"


def camada_by_rule(node: dict) -> str:
    attrs = _attrs(node)
    label = _full(node.get("label")).lower()
    bare = _bare(str(node.get("id") or "")).lower()
    stack = " ".join(str(s) for s in _as_list(attrs.get("stack"))).lower()
    runtime = str(attrs.get("runtime") or "").strip().lower()
    if "automation" in label or "automation" in bare or "packer" in label or "packer" in bare \
            or label.startswith("tools-") or bare.startswith("tools-"):
        return "ferramenta"
    if "nginx" in label or "proxy" in label or runtime == "nginx":
        return "borda"
    if label.startswith("bff") or "-bff" in label or "(bff" in label or bare.startswith("bff"):
        return "bff"
    if label.startswith("fe-") or bare.startswith("fe-") or _ORG_PACKAGE.match(label) \
            or "frontend" in label or (_FRONT_STACK.search(stack) and "nestjs" not in stack):
        return "frontend"
    return "backend"


def classe_of(node: dict, plataforma: Iterable[str], terceiro: Iterable[str]) -> tuple[str, str]:
    """(classe, classe_fonte) de um externo que não mesclou em serviço."""
    if _has_explicit_classe(node):
        return str(_attrs(node)["classe"]).strip().lower(), "explicito"
    if matches(node, plataforma):
        return "plataforma", "regra"
    if matches(node, terceiro):
        return "terceiro", "regra"
    return "interno", "regra"


def _has_explicit_classe(node: dict) -> bool:
    attrs = _attrs(node)
    return str(attrs.get("classe") or "").strip().lower() in CLASSES and \
        attrs.get("classe_fonte") in (None, "", "explicito")


def parse_ownership(profile: dict | None) -> list[tuple[str, str, frozenset[str]]]:
    """`team.repo_ownership` → [(papel, padrão, exceções)], na ordem do arquivo.

    `X (exceto Y, Z)` = padrão X menos Y e Z. Entradas livres (com espaço, ex.
    "serviços Go") não são padrão de repo e ficam de fora.
    """
    team = (profile or {}).get("team") if isinstance(profile, dict) else None
    raw = team.get("repo_ownership") if isinstance(team, dict) else None
    out: list[tuple[str, str, frozenset[str]]] = []
    if not isinstance(raw, dict):
        return out
    for role, entries in raw.items():
        for entry in _as_list(entries):
            text = str(entry).strip()
            m = _EXCETO.match(text)
            if m:
                pattern = m.group(1)
                excludes = frozenset(x.strip().lower() for x in m.group(2).split(",") if x.strip())
            else:
                pattern, excludes = text, frozenset()
            if _REPO_TOKEN.match(pattern):
                out.append((str(role), pattern.lower(), excludes))
    return out


def _is_glob(pattern: str) -> bool:
    return any(ch in pattern for ch in "*?[")


def owner_for(name: str, ownership: list[tuple[str, str, frozenset[str]]]) -> str | None:
    """Nome exato vence glob; glob por fnmatch, respeitando as exceções."""
    key = name.strip().lower()
    if not key:
        return None
    for role, pattern, _ in ownership:
        if not _is_glob(pattern) and pattern == key:
            return role
    for role, pattern, excludes in ownership:
        if _is_glob(pattern) and key not in excludes and fnmatch.fnmatchcase(key, pattern):
            return role
    return None


def _repo_name(node: dict) -> str:
    repo = str(_attrs(node).get("repo") or "").strip().rstrip("/")
    if repo:
        repo = re.split(r"[/\\]", repo)[-1]
        return repo[:-4] if repo.endswith(".git") else repo
    return _bare(str(node.get("id") or ""))


# --- derivação compartilhada (attrs e view) --------------------------------------

def _index(nodes: dict | list) -> dict[str, dict]:
    if isinstance(nodes, dict):
        return nodes
    return {n["id"]: n for n in nodes if isinstance(n, dict) and n.get("id")}


def _edge_list(edges: dict | list) -> list[dict]:
    items = edges.values() if isinstance(edges, dict) else edges
    return [e for e in items if isinstance(e, dict) and e.get("from") and e.get("to")]


def _edge_rel(edge: dict) -> str:
    return str(edge.get("type") or edge.get("rel") or "")


def derive(nodes: dict | list, edges: dict | list, profile: dict | None) -> dict:
    """Classificação por nó + remapeamentos de estrutura (contains, externo duplicado)."""
    by = _index(nodes)
    elist = _edge_list(edges)
    ty = {nid: effective_type(n) for nid, n in by.items()}
    plataforma, terceiro = classificacao(profile)
    ownership = parse_ownership(profile)

    parent: dict[str, str] = {}
    children: dict[str, list[str]] = defaultdict(list)
    for e in elist:
        f, t = e["from"], e["to"]
        if _edge_rel(e) == "contains" and ty.get(f) == "service" and ty.get(t) == "service" \
                and t not in parent and f != t:
            parent[t] = f
            children[f].append(t)

    services = [nid for nid, t in ty.items() if t == "service"]
    svc_by_short: dict[str, str] = {}
    for nid in [s for s in services if s not in parent] + [s for s in services if s in parent]:
        svc_by_short.setdefault(short(by[nid].get("label")).lower(), nid)

    merged: dict[str, str] = {}
    classe: dict[str, tuple[str, str]] = {}
    for nid, t in ty.items():
        if t != "external_system":
            continue
        node = by[nid]
        if not _has_explicit_classe(node):
            keys = [short(n).lower() for n in names_of(node)]
            target = next((svc_by_short[k] for k in keys if k in svc_by_short), None)
            if target:
                merged[nid] = target
                continue
        classe[nid] = classe_of(node, plataforma, terceiro)

    camada: dict[str, tuple[str, str]] = {}
    for nid in services:
        camada[nid] = camada_of(by[nid])
    for nid, (cls, _) in classe.items():
        if cls == "interno":
            camada[nid] = camada_of(by[nid])

    dono: dict[str, str | None] = {}
    explicit_dono = {
        nid for nid in camada if str(_attrs(by[nid]).get("dono") or "").strip()
    }
    for nid in camada:
        if nid in explicit_dono:
            dono[nid] = str(_attrs(by[nid])["dono"]).strip()
        else:
            dono[nid] = owner_for(_repo_name(by[nid]), ownership)

    def root_of(nid: str) -> str:
        seen = {nid}
        while nid in parent and parent[nid] not in seen:
            nid = parent[nid]
            seen.add(nid)
        return nid

    for child in parent:
        if child not in explicit_dono:
            top = root_of(child)
            if dono.get(top):
                dono[child] = dono[top]

    return {
        "by": by, "edges": elist, "ty": ty, "parent": parent, "children": children,
        "merged": merged, "classe": classe, "camada": camada, "dono": dono,
        "plataforma": plataforma, "terceiro": terceiro,
    }


def annotate_nodes(nodes: dict, edges: dict | list, profile: dict | None) -> None:
    """Grava camada/camada_fonte/dono (services) e classe/classe_fonte (externos) em attrs."""
    d = derive(nodes, edges, profile)
    for nid, (cam, fonte) in d["camada"].items():
        if d["ty"][nid] != "service":
            continue
        attrs = nodes[nid].setdefault("attrs", {})
        attrs["camada"], attrs["camada_fonte"] = cam, fonte
        if d["dono"].get(nid):
            attrs["dono"] = d["dono"][nid]
    for nid, (cls, fonte) in d["classe"].items():
        attrs = nodes[nid].setdefault("attrs", {})
        attrs["classe"], attrs["classe_fonte"] = cls, fonte


# --- view ---------------------------------------------------------------------

def build_view(
    nodes: dict | list,
    edges: dict | list,
    profile: dict | None,
    *,
    generated_at: str | None = None,
    produtos: dict[str, dict] | None = None,
) -> dict:
    """`produtos`: slug → resumo do arquivo de produto (`produto_entries`)."""
    d = derive(nodes, edges, profile)
    by, elist, ty = d["by"], d["edges"], d["ty"]
    classe, camada, dono = d["classe"], d["camada"], d["dono"]
    plataforma = d["plataforma"]

    remap: dict[str, str] = dict(d["parent"])
    remap.update(d["merged"])

    def R(nid: str) -> str:
        seen = {nid}
        while nid in remap and remap[nid] not in seen:
            nid = remap[nid]
            seen.add(nid)
        return nid

    def rty(nid: str) -> str | None:
        return ty.get(R(nid))

    # 4. API 1 para 1 → dono
    api_owner: dict[str, str] = {}
    for e in elist:
        if _edge_rel(e) == "owns" and ty.get(e["to"]) == "api" and e["from"] in by:
            api_owner.setdefault(e["to"], e["from"])
    api_consumers: dict[str, set[str]] = defaultdict(set)
    for e in elist:
        if ty.get(e["to"]) == "api" and _edge_rel(e) in API_CONSUMER_RELS \
                and rty(e["from"]) in ("service", "library", "external_system"):
            api_consumers[e["to"]].add(R(e["from"]))
    exposed: dict[str, str] = {}
    for api in [nid for nid, t in ty.items() if t == "api"]:
        owner = api_owner.get(api)
        if owner and len(api_consumers[api]) < 2:
            remap[api] = owner
            exposed[api] = owner

    # 5/6. bancos e tópicos
    db_users: dict[str, set[str]] = defaultdict(set)
    topic_prod: dict[str, set[str]] = defaultdict(set)
    topic_cons: dict[str, set[str]] = defaultdict(set)
    for e in elist:
        t, rel = e["to"], _edge_rel(e)
        if ty.get(t) == "database":
            db_users[t].add(R(e["from"]))
        if ty.get(t) == "topic" and rel == "publishes":
            topic_prod[t].add(R(e["from"]))
        if ty.get(t) == "topic" and rel == "consumes":
            topic_cons[t].add(R(e["from"]))

    def topic_shared(t: str) -> bool:
        return bool(topic_prod[t] and topic_cons[t] and topic_prod[t] != topic_cons[t])

    def label(nid: str) -> str:
        return short(by[nid].get("label")) if nid in by else _bare(nid)

    # fichas
    ficha: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

    def add(nid: str, key: str, value: str) -> None:
        if value and value not in ficha[nid][key]:
            ficha[nid][key].append(value)

    lib_users: dict[str, set[str]] = defaultdict(set)
    for e in elist:
        f, t, rel = e["from"], e["to"], _edge_rel(e)
        tt = ty.get(t)
        if tt == "library" and ty.get(f) == "service" and rel in LIB_RELS:
            lib = by[t]
            if matches(lib, plataforma):
                add(R(f), "Plataforma (config e deploy)", label(t))
            else:
                version = str(e.get("version") or _attrs(lib).get("version") or "").strip()
                add(R(f), "Libs", f"{label(t)} {version}".strip())
                lib_users[t].add(R(f))
        if tt == "database" and len(db_users[t]) < 2:
            engine = _text(_attrs(by[t]).get("engine"))
            add(R(f), "Banco", f"{_full(by[t].get('label'))} · {engine}".strip(" ·"))
        if tt == "topic" and not topic_shared(t):
            if rel == "publishes":
                add(R(f), "Tópicos (consumidor não mapeado)", _full(by[t].get("label")))
            elif rel == "consumes":
                add(R(f), "Tópicos consumidos (produtor não mapeado)", _full(by[t].get("label")))
        if tt == "external_system" and classe.get(t, ("",))[0] == "plataforma":
            add(R(f), "Plataforma (config e deploy)", label(t))
        if ty.get(f) == "concept" and rty(t) == "service":
            add(R(t), "Regras e cenários", _full(by[f].get("label")))
        if rel == "documents" and rty(t) == "service" and f in by:
            add(R(t), "Documentos", _doc_source(by[f]))
    for api, owner in exposed.items():
        add(R(owner), "Expõe (API 1 para 1)", _full(by[api].get("label")))
    for par, kids in d["children"].items():
        for kid in kids:
            add(R(par), "Pacotes do monorepo", label(kid))

    # nós visíveis
    vis: dict[str, dict] = {}
    for nid, node in by.items():
        if nid in remap:
            continue
        t = ty[nid]
        attrs = _attrs(node)
        row = {
            "id": nid, "label": short(node.get("label")), "full": _full(node.get("label")),
            "kind": None, "camada": None, "camada_fonte": None, "classe": None,
            "classe_fonte": None, "dono": None, "domain": node.get("domain") or "sem-dominio",
            "status": None, "hidden": False,
            "source": "" if attrs.get("stub") else str(node.get("source") or ""),
        }
        meta: dict[str, str] = {}
        if t == "service":
            cam, fonte = camada[nid]
            row.update(kind="service", camada=cam, camada_fonte=fonte, dono=dono.get(nid),
                       status="sem análise" if attrs.get("stub") else "analisado")
            if attrs.get("sem_backend") is True:
                meta["Sem backend"] = str(attrs.get("sem_backend_motivo") or "").strip() or "sim"
        elif t == "external_system":
            cls, cfonte = classe[nid]
            row.update(classe=cls, classe_fonte=cfonte)
            if cls == "interno":
                cam, fonte = camada[nid]
                row.update(kind="service", camada=cam, camada_fonte=fonte, dono=dono.get(nid),
                           status="sem análise")
            elif cls == "plataforma":
                row.update(kind="plataforma", hidden=True)
            else:
                row.update(kind="terceiro")
            meta["Classe"] = cls
        elif t == "database" and len(db_users[nid]) >= 2:
            row["kind"] = "banco"
            meta["Motor"] = _text(attrs.get("engine"))
            meta["Compartilhado por"] = ", ".join(sorted(label(u) for u in db_users[nid]))
        elif t == "topic" and topic_shared(nid):
            row["kind"] = "topico"
        elif t == "api":
            row["kind"] = "api"
            meta["Consumidores"] = ", ".join(sorted(label(c) for c in api_consumers[nid]))
        else:
            continue
        if row["kind"] == "service":
            meta["Camada"] = row["camada"]
            meta["Dono"] = row["dono"] or ""
        for key, attr in ATTR_META:
            meta[key] = _text(attrs.get(attr))
        row["meta"] = {k: meta[k] for k in META_ORDER if meta.get(k)}
        vis[nid] = row

    for nid, row in vis.items():
        items = ficha.get(nid, {})
        row["ficha"] = {k: list(items[k]) for k in FICHA_ORDER if items.get(k)}
        if row["kind"] == "service":
            row["produto"] = _produto_row(nid, produtos)

    # arestas de fluxo
    seen: set[tuple[str, str]] = set()
    out_edges: list[dict] = []
    for e in elist:
        if _edge_rel(e) not in FLOW:
            continue
        f, t = R(e["from"]), R(e["to"])
        if f == t or f not in vis or t not in vis or (f, t) in seen:
            continue
        seen.add((f, t))
        out_edges.append({
            "id": f"{f}->{t}", "source": f, "target": t, "rel": _edge_rel(e),
            "infra": vis[f]["kind"] == "plataforma" or vis[t]["kind"] == "plataforma",
        })
    out_edges = _drop_api_copies(out_edges, vis, {api: R(o) for api, o in api_owner.items()})

    libs = [
        {"id": lid, "label": label(lid), "servicos": sorted(s for s in users if s in vis)}
        for lid, users in lib_users.items()
    ]
    libs = [lib for lib in libs if lib["servicos"]]
    libs.sort(key=lambda lib: (-len(lib["servicos"]), lib["label"].lower(), lib["id"]))

    stats = _stats(by, vis, out_edges, excecoes_grau(profile))
    stats["a11"] = _a11(d, R, api_owner)

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at or datetime.now(timezone.utc).astimezone().isoformat(),
        "nodes": list(vis.values()),
        "edges": out_edges,
        "domains": sorted({r["domain"] for r in vis.values()} - {"sem-dominio"}),
        "dominios": _dominios(by, vis, produtos),
        "libs": libs,
        "stats": stats,
        "avisos": _avisos(d),
    }


def produto_entries(arch: Path, root: Path) -> dict[str, dict]:
    """slug → resumo para `build_view(produtos=...)` (lê disco; `build_view` segue pura).

    Usa `produto_doc` (mesmo parser e teto de arquivos do validate). Arquivo grande
    demais ou não UTF-8 fica de fora (o validate já dá erro). `domain` vem do frontmatter do
    produto (None se faltar); só informativo: o agrupamento usa o da ficha.
    """
    from produto_doc import NOT_UTF8, iter_products, parse, summary

    out: dict[str, dict] = {}
    for path in iter_products(arch):
        doc = parse(path)
        if doc.too_big or doc.fm_error == NOT_UTF8:
            continue
        dom = doc.fm_str("domain") if doc.fm else ""
        try:
            source = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            source = path.as_posix()
        out[doc.slug] = {"source": source, "domain": dom or None, **summary(doc)}
    return out


def _produto_row(nid: str, produtos: dict[str, dict] | None) -> dict | None:
    """Resumo do produto de um nó `svc:<slug>`; outros ids (externo interno) não têm arquivo."""
    if not nid.startswith("svc:"):
        return None
    entry = (produtos or {}).get(_bare(nid))
    return {k: entry[k] for k in PRODUTO_CAMPOS} if entry else None


def _dominios(by: dict, vis: dict, produtos: dict[str, dict] | None) -> list[dict]:
    """Bloco `dominios`: README, conceitos e serviços de cada domínio.

    Serviço = nó `svc:` visível, no `domain` da ficha (vence o do arquivo de
    produto, CONTRATO §3). Só domínio com serviço ou README; sem `sem-dominio`.
    """
    readme: dict[str, str] = {}
    conceitos: dict[str, list[str]] = defaultdict(list)
    for nid, node in by.items():
        dom = str(node.get("domain") or "").strip()
        if not dom:
            continue
        if node.get("type") == "domain":
            src = str(node.get("source") or "")
            if src == f"docs/domains/{dom}/README.md" and not _attrs(node).get("stub"):
                readme[dom] = src
        elif node.get("type") == "concept":
            conceitos[dom].append(nid)
    servicos: dict[str, list[dict]] = defaultdict(list)
    for nid, row in vis.items():
        if row["kind"] != "service" or not nid.startswith("svc:"):
            continue
        slug = _bare(nid)
        entry = (produtos or {}).get(slug)
        dom = str(row["domain"])
        item = {"slug": slug, "produto": entry is not None,
                "validacao": entry["validacao"] if entry else None}
        item.update({k: entry[k] if entry else 0 for k in CONTAGENS})
        servicos[dom].append(item)
    ids = (set(servicos) | set(readme)) - {"sem-dominio"}
    return [
        {
            "id": dom,
            "readme": readme.get(dom),
            "conceitos": sorted(conceitos.get(dom, [])),
            "servicos": sorted(servicos.get(dom, []), key=lambda x: x["slug"]),
        }
        for dom in sorted(ids)
    ]


def _doc_source(node: dict) -> str:
    """Caminho do documento; análise stub (só citada no catálogo) usa o caminho canônico."""
    if not _attrs(node).get("stub"):
        return str(node.get("source") or "")
    if node.get("type") == "analysis":
        return f"docs/architecture/analyses/{_bare(str(node.get('id') or ''))}.md"
    return ""


def _drop_api_copies(out_edges: list[dict], vis: dict, owner_of: dict[str, str]) -> list[dict]:
    """Sem duplicata (spec 3.2): API visível com dono (`owns`) perde a aresta API→Y
    quando o dono já tem dono→Y com o mesmo rel (a cópia é o mesmo fato); a do dono fica."""
    keys = {(e["source"], e["target"], e["rel"]) for e in out_edges}
    out = []
    for e in out_edges:
        owner = owner_of.get(e["source"])
        if owner and owner != e["target"] and owner in vis and (owner, e["target"], e["rel"]) in keys:
            continue
        out.append(e)
    return out


def excecoes_grau(profile: dict | None) -> list[tuple[str, str]]:
    """`graph.excecoes_grau` do profile → [(id, motivo)]: nós centrais confirmados por evidência."""
    graph = (profile or {}).get("graph") if isinstance(profile, dict) else None
    items = graph.get("excecoes_grau") if isinstance(graph, dict) else None
    out = []
    for item in _as_list(items):
        if isinstance(item, dict) and str(item.get("id") or "").strip():
            out.append((str(item["id"]).strip(), str(item.get("motivo") or "").strip()))
    return out


def _stats(by: dict, vis: dict, out_edges: list[dict], excecoes: list[tuple[str, str]] | None = None) -> dict:
    antes = Counter(n.get("type") for n in by.values() if n.get("type") not in ("analysis", "document"))
    depois = Counter()
    camadas = Counter()
    for row in vis.values():
        if row["kind"] == "service":
            depois["service-sem-analise" if row["status"] == "sem análise" else "service"] += 1
            camadas[row["camada"]] += 1
        else:
            depois[row["kind"]] += 1
    grau: Counter = Counter()
    for e in out_edges:
        if not e["infra"] and not vis[e["source"]]["hidden"] and not vis[e["target"]]["hidden"]:
            grau[e["source"]] += 1
            grau[e["target"]] += 1
    top = min(grau.items(), key=lambda kv: (-kv[1], kv[0])) if grau else (None, 0)
    com = [r["produto"] for r in vis.values() if r["kind"] == "service" and r["id"].startswith("svc:")]
    produto = {
        "servicos": len(com),
        "com_produto": sum(1 for p in com if p),
        "validados": sum(1 for p in com if p and p["validacao"] == "validado"),
        **{k: sum(p[k] for p in com if p) for k in CONTAGENS},
    }
    return {
        "antes": sum(antes.values()),
        "depois": len(vis),
        "visiveis_padrao": sum(1 for r in vis.values() if not r["hidden"]),
        "antes_tipos": dict(sorted(antes.items())),
        "depois_tipos": {k: depois.get(k, 0) for k in DEPOIS_TIPOS},
        "camadas": {k: camadas.get(k, 0) for k in CAMADAS},
        "arestas": len(out_edges),
        "arestas_infra": sum(1 for e in out_edges if e["infra"]),
        "grau_max": {"id": top[0], "grau": top[1]},
        "excecoes_a6": [
            {"id": nid, "grau": grau.get(nid, 0), "motivo": motivo}
            for nid, motivo in (excecoes or []) if nid in vis
        ],
        "produto": produto,
    }


def _a11(d: dict, R, api_owner: dict[str, str]) -> dict:
    """Medida A11. Origem: o frontend, seus filhos de `contains` e as APIs dele (`owns`).
    Alvo (após o remapeamento da visão): `svc`/`api` ou externo `interno`; plataforma,
    terceiro, lib, banco, tópico e `svc` com `kind: frontend` (D3.9) não contam."""
    by, ty, classe = d["by"], d["ty"], d["classe"]
    fronts = sorted(nid for nid, node in by.items() if is_frontend(node) and nid not in d["parent"])
    front_set = set(fronts)
    ligados: set[str] = set()
    for e in d["edges"]:
        if _edge_rel(e) not in FLOW:
            continue
        frm = e["from"]
        src = R(api_owner[frm]) if ty.get(frm) == "api" and frm in api_owner else R(frm)
        if src not in front_set or src in ligados:
            continue
        tgt = R(e["to"])
        tt = ty.get(tgt)
        if tgt in by and is_frontend(by[tgt]):
            continue  # D3.9: frontend → frontend não prova backend
        if tgt != src and (tt in A11_ALVOS or (tt == "external_system" and classe.get(tgt, ("",))[0] == "interno")):
            ligados.add(src)
    sem = {nid for nid in fronts if _attrs(by[nid]).get("sem_backend") is True}
    fora = [nid for nid in fronts if nid not in ligados and nid not in sem]
    return {
        "denominador": len(fronts),
        "cobertos": len(fronts) - len(fora),
        "ligados": len(ligados),
        "sem_backend": len(sem),
        "fora": fora[:A11_FORA_MAX],
        "fora_total": len(fora),
    }


def _avisos(d: dict) -> list[dict]:
    out: list[dict] = []
    for nid in sorted(d["merged"]):
        out.append({"tipo": "externo-duplicado-de-servico", "id": nid, "alvo": d["merged"][nid]})
    for nid in sorted(d["camada"]):
        if d["camada"][nid][1] == "regra":
            out.append({"tipo": "camada-por-regra", "id": nid})
    for nid in sorted(d["camada"]):
        if not d["dono"].get(nid):
            out.append({"tipo": "dono-ausente", "id": nid})
    for nid in sorted(d["classe"]):
        cls, fonte = d["classe"][nid]
        if fonte == "regra":
            out.append({"tipo": "classe-por-regra", "id": nid, "classe": cls})
    return out
