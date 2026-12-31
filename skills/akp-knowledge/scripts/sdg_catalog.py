from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import yaml

from context_root import architecture_dir, bound_context_root

MESSAGE_RELS = frozenset({"publishes", "consumes"})
TOPIC_LIKE = frozenset({"topic", "subscription", "queue"})


def schema_path(root: Path | None = None) -> Path:
    engine_schema = (
        Path(__file__).resolve().parent.parent / "contracts" / "sdg.schema.json"
    )
    if engine_schema.is_file():
        return engine_schema
    r = root if root is not None else bound_context_root()
    return architecture_dir(r) / "schema" / "sdg.schema.json"


def edges_yaml(root: Path | None = None) -> Path:
    r = root if root is not None else bound_context_root()
    return architecture_dir(r) / "graph" / "edges.yaml"


def load_schema() -> dict:
    return json.loads(schema_path().read_text(encoding="utf-8"))


def rel_types() -> frozenset[str]:
    return frozenset(load_schema()["$defs"]["rel"]["enum"])


class _LazyRelTypes:
    """Proxy lazy: `from sdg_catalog import REL_TYPES` não chama load_schema() no import."""

    def _data(self) -> frozenset[str]:
        return rel_types()

    def __contains__(self, item: object) -> bool:
        return item in self._data()

    def __iter__(self):
        return iter(self._data())

    def __len__(self) -> int:
        return len(self._data())

    def __eq__(self, other: object) -> bool:
        return self._data() == other


REL_TYPES = _LazyRelTypes()


def EDGE_ID(frm: str, to: str, rel: str) -> str:
    return f"e:{frm}->{to}:{rel}"


def node_id_prefix(node_id: str) -> str:
    return node_id.split(":", 1)[0] if ":" in node_id else ""


TETO_ANINHAMENTO = 100  # níveis de coleção em todo frontmatter (CONTRATO §2 adendo 21h40, ajuste 21h50)
_ABRE_COLECAO = (yaml.MappingStartEvent, yaml.SequenceStartEvent)
_FECHA_COLECAO = (yaml.MappingEndEvent, yaml.SequenceEndEvent)


class FrontmatterInvalido(ValueError):
    """Frontmatter recusado (tag explícita, data impossível, aninhamento fundo); a mensagem nunca traz o valor.

    `linha`: linha (0-based, no texto passado ao `load_yaml`) do acerto da varredura (tag explícita ou
    101º início de coleção), quando há;
    `tag_proibida`: recusado pela regra de tag do produto (`sem_tag`), não pelo construtor;
    `teto_excedido`: recusado pelo teto de aninhamento (`TETO_ANINHAMENTO`).
    """

    def __init__(
        self, mensagem: str, linha: int | None = None, *, tag_proibida: bool = False, teto_excedido: bool = False
    ) -> None:
        super().__init__(mensagem)
        self.linha = linha
        self.tag_proibida = tag_proibida
        self.teto_excedido = teto_excedido


def _varredura(text: str, *, sem_tag: bool) -> tuple[str, int] | None:
    """Uma passada pelos eventos do `yaml.parse` (não constrói valores) que para no 1º acerto.

    ("teto", linha): início de coleção acima de `TETO_ANINHAMENTO` (o nível conta a coleção raiz:
    `a: [x]` tem 2); com `sem_tag`, ("tag", linha): 1º nó com tag explícita. No mesmo nó, o início do
    nível 101 vem antes da tag. Custo de um documento fundo: o de 101 eventos. Erro de sintaxe: None
    (o `safe_load` relança com a marca).
    """
    nivel = 0
    try:
        for evento in yaml.parse(text):
            if isinstance(evento, _ABRE_COLECAO):
                nivel += 1
                if nivel > TETO_ANINHAMENTO:
                    return ("teto", evento.start_mark.line)
            elif isinstance(evento, _FECHA_COLECAO):
                nivel -= 1
            if sem_tag and getattr(evento, "tag", None) is not None:
                return ("tag", evento.start_mark.line)
    except yaml.YAMLError:
        return None
    return None


def load_yaml(text: str, *, sem_tag: bool = False) -> object:
    """Único `yaml.safe_load` de frontmatter (CONTRATO §2 19h55; `produto_doc.load_yaml` reexporta).

    Entrada externa: erro do construtor vira `FrontmatterInvalido` (ValueError). Com tag explícita o
    PyYAML lança KeyError (`!!bool maybe`), AttributeError (`!!timestamp abc`), ValueError (`2024-13-45`,
    `!!int abc`, com o valor na mensagem) etc.; `YAMLError` segue como é.
    Antes de construir, uma varredura só (adendo 21h40/21h50): teto de `TETO_ANINHAMENTO` níveis sempre
    (o `safe_load` nunca vê mais, sem `RecursionError`); com `sem_tag` (frontmatter de produto, correção
    20h35), recusa também tag explícita (`!x`, `!!str`, `!<...>`).
    """
    try:
        acerto = _varredura(text, sem_tag=sem_tag)
        if acerto is not None:
            motivo, linha = acerto
            if motivo == "teto":
                raise FrontmatterInvalido(
                    f"aninhamento de YAML acima do teto ({TETO_ANINHAMENTO} níveis)", linha, teto_excedido=True
                )
            raise FrontmatterInvalido("tag YAML explícita não permitida", linha, tag_proibida=True)
        return yaml.safe_load(text)
    except (yaml.YAMLError, FrontmatterInvalido):
        raise
    except Exception as exc:  # noqa: BLE001 — qualquer erro do construtor = frontmatter inválido
        # linha: a da 1ª tag (`!!bool maybe`), pela mesma varredura (limitada: o texto já passou do teto);
        # sem tag (data impossível), quem chama acha pela data
        tag = _varredura(text, sem_tag=True)
        raise FrontmatterInvalido(f"valor inválido no YAML ({type(exc).__name__})", tag[1] if tag else None) from None


def _load_frontmatter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    data = load_yaml(text[3:end])
    return data if isinstance(data, dict) else None


def _frontmatter_or_none(path: Path) -> dict | None:
    """`_load_frontmatter` dos laços: YAML ilegível segue como sem frontmatter.

    O erro do arquivo sai uma vez no passo principal (`validate_knowledge.frontmatter_errors`,
    `lint_knowledge.invalid_frontmatter`), não em cada laço (CONTRATO §2 adendo 20h50).
    """
    try:
        return _load_frontmatter(path)
    except (yaml.YAMLError, ValueError):  # ValueError: FrontmatterInvalido, data impossível
        return None


def iter_md_files(folder: Path, *, recursive: bool = False) -> list[Path]:
    """Lista .md; ignora `_index.md` e arquivos `_*.md`."""
    if not folder.is_dir():
        return []
    pattern = "**/*.md" if recursive else "*.md"
    return [p for p in sorted(folder.glob(pattern)) if not p.name.startswith("_")]


def collect_node_ids_with_errors(
    arch: Path | None = None,
    *,
    root: Path | None = None,
) -> tuple[set[str], list[str]]:
    if arch is None:
        arch = architecture_dir(root if root is not None else bound_context_root())
    ids: set[str] = set()
    errors: list[str] = []
    id_paths: dict[str, Path] = {}
    folders = [
        (arch / "glossary", True),
        (arch / "services", False),
        (arch / "databases", False),
        (arch / "libs", False),
        (arch / "topics", False),
        (arch / "apis", False),
        (arch / "layouts", False),
        (arch / "analyses", False),
        (arch / "activities", False),
        (arch / "decisions", False),
    ]
    for folder, recursive in folders:
        for path in iter_md_files(folder, recursive=recursive):
            frontmatter = _frontmatter_or_none(path)
            if not frontmatter or not frontmatter.get("id"):
                continue
            node_id = str(frontmatter["id"]).strip()
            if node_id in id_paths:
                errors.append(
                    f"id duplicado {node_id}: {id_paths[node_id]} e {path}"
                )
            else:
                id_paths[node_id] = path
            ids.add(node_id)
    for path in iter_md_files(arch, recursive=False):
        frontmatter = _frontmatter_or_none(path)
        if not frontmatter or not frontmatter.get("id"):
            continue
        node_id = str(frontmatter["id"]).strip()
        if node_id in id_paths:
            errors.append(
                f"id duplicado {node_id}: {id_paths[node_id]} e {path}"
            )
        else:
            id_paths[node_id] = path
        ids.add(node_id)
    domains = arch.parent / "domains"
    if domains.is_dir():
        for path in iter_md_files(domains, recursive=True):
            # Fichas com frontmatter id: concepts/ e how-to operacionais (build_graph.py)
            posix = str(path).replace("\\", "/")
            if "/concepts/" not in posix and not path.name.startswith("how-to-"):
                continue
            frontmatter = _frontmatter_or_none(path)
            if not frontmatter or not frontmatter.get("id"):
                continue
            node_id = str(frontmatter["id"]).strip()
            if node_id in id_paths:
                errors.append(
                    f"id duplicado {node_id}: {id_paths[node_id]} e {path}"
                )
            else:
                id_paths[node_id] = path
            ids.add(node_id)
        for domain in domains.iterdir():
            if (
                domain.is_dir()
                and not domain.name.startswith(".")
                and not domain.name.startswith("__pycache__")
            ):
                node_id = f"domain:{domain.name}"
                if node_id in id_paths:
                    errors.append(
                        f"id duplicado {node_id}: {id_paths[node_id]} e {domain}"
                    )
                else:
                    id_paths[node_id] = domain
                ids.add(node_id)
    return ids, errors


def collect_node_ids(
    arch: Path | None = None, *, root: Path | None = None
) -> set[str]:
    ids, _ = collect_node_ids_with_errors(arch, root=root)
    return ids


def _message_path_between(a: str, b: str, edges: list[object]) -> bool:
    """True se A publishes T e B consumes T (ou inverso) no catálogo."""
    pubs = {
        (e["from"], e["to"])
        for e in edges
        if isinstance(e, dict)
        and e.get("rel") == "publishes"
        and e.get("from")
        and e.get("to")
    }
    cons = {
        (e["from"], e["to"])
        for e in edges
        if isinstance(e, dict)
        and e.get("rel") == "consumes"
        and e.get("from")
        and e.get("to")
    }
    for frm, topic in pubs:
        if frm == a and (b, topic) in cons:
            return True
        if frm == b and (a, topic) in cons:
            return True
    return False


def validate_catalog(
    edges: list[object],
    node_ids: set[str],
    *,
    forbid_frontmatter_related: bool,
    md_paths: Iterable[Path],
) -> list[str]:
    errs: list[str] = []
    seen: set[str] = set()
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errs.append(f"edges[{i}]: aresta deve ser um objeto")
            continue
        frm, to, rel = edge.get("from"), edge.get("to"), edge.get("rel")
        confidence = edge.get("confidence")
        evidence = edge.get("evidence") or []
        if not frm or not to or not rel:
            errs.append(f"edges[{i}]: from/to/rel obrigatórios")
            continue
        if rel not in rel_types():
            errs.append(f"edges[{i}]: rel inválido: {rel}")
        if frm not in node_ids:
            errs.append(f"edges[{i}]: from órfão (não existe nó): {frm}")
        if to not in node_ids:
            errs.append(f"edges[{i}]: to órfão (não existe nó): {to}")
        edge_id = EDGE_ID(frm, to, rel)
        if edge_id in seen:
            errs.append(f"edges[{i}]: duplicata {edge_id}")
        seen.add(edge_id)
        if confidence == "validated" and not evidence:
            errs.append(
                f"edges[{i}]: confidence=validated exige evidence: {edge_id}"
            )
        from_prefix, to_prefix = node_id_prefix(frm), node_id_prefix(to)
        if rel in MESSAGE_RELS:
            if from_prefix not in TOPIC_LIKE and to_prefix not in TOPIC_LIKE:
                errs.append(
                    f"edges[{i}]: matriz tipos — {rel} exige "
                    f"topic/subscription numa ponta: {edge_id}"
                )
        if rel == "integrates_with" and from_prefix == "svc" and to_prefix == "svc":
            if not evidence:
                errs.append(
                    f"edges[{i}]: integrates_with svc↔svc exige evidência: {edge_id}"
                )
            if _message_path_between(frm, to, edges):
                errs.append(
                    "edges["
                    f"{i}]: dedup — integrates_with sobrescreve caminho de mensagem: "
                    f"{edge_id}"
                )
    if forbid_frontmatter_related:
        for path in md_paths:
            frontmatter = _frontmatter_or_none(path)  # ilegível: erro no `frontmatter_errors` do validate
            if frontmatter and frontmatter.get("related"):
                errs.append(f"related residual no frontmatter: {path}")
    return errs


def load_edges_yaml(
    path: Path | None = None, *, root: Path | None = None
) -> list[dict]:
    p = path if path is not None else edges_yaml(root)
    if not p.is_file():
        return []
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return list(data.get("edges") or [])
