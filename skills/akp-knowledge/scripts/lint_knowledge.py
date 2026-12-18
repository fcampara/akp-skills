#!/usr/bin/env python3
"""Lint de frescor do corpus (só leitura dos docs e clones; nunca faz fetch).

Para cada `analyses/<app>.md`:
- carimbo: `analyzed_commit` / `analyzed_ref` no frontmatter (fallback: primeiro
  `(<ref> <sha>` em `sources`, formato legado);
- distância: commits e arquivos mudados no clone local desde o carimbo;
- caminhos citados que existiam no commit analisado e sumiram no ref atual;
- excesso de afirmações "Inferido" frente a "Confirmado";
- divergências da reanálise ainda `pendente`;
- links markdown relativos quebrados (corpus inteiro);
- frontmatter que o parser YAML recusa (`invalid_frontmatter`, corpus inteiro);
- avisos da visão por camadas lidos de `graph/view.json` (`camada-por-regra`,
  `dono-ausente`, `externo-duplicado-de-servico`, `classe-por-regra`);
- arquivos de produto `docs/produto/<slug>.md` (`produto-jargao`,
  `produto-defasado`, `produto-divergencia-pendente`, `produto-regra-repetida`,
  `produto-confianca-sobe`; info `produto-sem-arquivo`) e métricas `produto_*`.

`--write` grava o resultado em `graph/lint.json` (lido pelo viewer); com
`--app`, atualiza só aquela análise no arquivo existente.

Avisos são sinal de revisão, não falha: exit 0. `--strict` → exit 1 com aviso.
Exit 2 = contexto/argumento inválido. Ideia de auditoria só leitura com avisos
como prompt de revisão: ECC `docs-governance` (MIT, affaan-m/ECC).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from context_root import ContextRootError, architecture_dir, bind_context_root, graph_dir, load_profile, repos_root
from produto_doc import MAX_PRODUTO_CHARS, ProductDoc, confianca_of, iter_products, parse, redact, summary
from produto_doc import _yaml_error_line, load_yaml  # noqa: SLF001 — mesma linha que o validate aponta
from sdg_catalog import _load_frontmatter  # noqa: SLF001 — mesmo parser das fichas
from sdg_catalog import iter_md_files

LEGACY_SOURCE = re.compile(r"\(([\w./-]+) ([0-9a-f]{7,40})\b")
CITED_PATH = re.compile(r"`([A-Za-z0-9_.@-]+(?:/[A-Za-z0-9_.@\[\]()-]+)+\.[A-Za-z0-9]+)(?::\d+)?`")
MD_LINK = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)]*)?\)")
PENDING_ROW = re.compile(r"^\|.*\|\s*pendente\s*\|\s*$", re.IGNORECASE | re.MULTILINE)
INFERRED = re.compile(r"\bInferid[oa]s?\b")
CONFIRMED = re.compile(r"\bConfirmad[oa]s?\b")


@dataclass
class Stamp:
    commit: str | None = None
    ref: str | None = None
    legacy: bool = False
    date: str | None = None  # sem commit: estimar pelo último commit até esta data


@dataclass
class Finding:
    path: Path
    warns: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)  # um por warn, para a tela (selos)
    metrics: dict = field(default_factory=dict)

    def warn(self, code: str, msg: str) -> None:
        self.codes.append(code)
        self.warns.append(msg)


def _git(repo: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def read_stamp(fm: dict) -> Stamp:
    commit = fm.get("analyzed_commit")
    if commit:
        return Stamp(str(commit).strip(), (str(fm.get("analyzed_ref") or "").strip() or None))
    for src in fm.get("sources") or []:
        match = LEGACY_SOURCE.search(str(src))
        if match:
            return Stamp(match.group(2), match.group(1), legacy=True)
    dates = [fm.get("updated")] + [
        s.get("validated_at") for s in fm.get("sources") or [] if isinstance(s, dict)
    ]
    dates = sorted(str(d) for d in dates if d)
    return Stamp(date=dates[-1] if dates else None)


def resolve_repo(app: str, fm: dict, repos: Path | None) -> Path | None:
    for src in fm.get("sources") or []:
        raw = src.get("path") if isinstance(src, dict) else src
        head = str(raw or "").split(" (", 1)[0].strip()
        if head and Path(head).is_dir() and (Path(head) / ".git").exists():
            return Path(head)
    if repos and (repos / app / ".git").exists():
        return repos / app
    return None


def resolve_ref(repo: Path, ref: str | None) -> str | None:
    candidates = [ref, f"origin/{ref}" if ref and not ref.startswith("origin/") else None]
    candidates += ["origin/HEAD", "HEAD"] if not ref else []
    for cand in candidates:
        if cand and _git(repo, "rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}"):
            return cand
    return None


def text_checks(path: Path, body: str, finding: Finding, max_inferred_ratio: float) -> None:
    inferred = len(INFERRED.findall(body))
    confirmed = len(CONFIRMED.findall(body))
    # A legenda do cabeçalho cita as duas palavras uma vez; não conta.
    inferred, confirmed = max(inferred - 1, 0), max(confirmed - 1, 0)
    total = inferred + confirmed
    if total >= 6 and inferred / total > max_inferred_ratio:
        finding.warn("inferred", 
            f"{inferred} Inferido x {confirmed} Confirmado — confirmar no código os pontos críticos"
        )
    pending = len(PENDING_ROW.findall(body))
    if pending:
        finding.warn("pending", f"{pending} divergência(s) da reanálise pendente(s) de conferência")


def git_checks(
    path: Path,
    body: str,
    fm: dict,
    repos: Path | None,
    finding: Finding,
    *,
    max_behind: int,
    max_days: int,
    today: dt.date,
) -> None:
    app = path.stem
    stamp = read_stamp(fm)
    if not stamp.commit and not stamp.date:
        finding.warn("no_stamp", "sem `analyzed_commit` nem data — próxima análise será completa")
        return
    if stamp.legacy:
        finding.info.append(f"carimbo legado em sources ({stamp.ref} {stamp.commit}); gravar `analyzed_commit`")
    repo = resolve_repo(app, fm, repos)
    if repo is None:
        finding.info.append("clone local não encontrado — frescor não verificado")
        return
    ref = resolve_ref(repo, stamp.ref)
    if not ref:
        finding.info.append(f"ref `{stamp.ref}` não encontrado no clone — frescor não verificado")
        return
    estimated = ""
    if stamp.commit:
        full = _git(repo, "rev-parse", "--verify", "--quiet", f"{stamp.commit}^{{commit}}")
        if not full:
            finding.warn("unknown_commit", 
                f"commit {stamp.commit} não existe no clone (rebase/clone raso?) — reanálise completa"
            )
            return
    else:
        full = _git(repo, "rev-list", "-1", f"--before={stamp.date} 23:59:59", ref)
        if not full:
            finding.info.append(f"nenhum commit em {ref} até {stamp.date} — frescor não verificado")
            return
        estimated = f" (estimado pela data {stamp.date}; gravar `analyzed_commit` na reanálise)"
        finding.info.append("sem `analyzed_commit`" + estimated)
    behind = int(_git(repo, "rev-list", "--count", f"{full}..{ref}") or 0)
    changed = [l for l in (_git(repo, "diff", "--name-only", full, ref) or "").splitlines() if l]
    when = _git(repo, "log", "-1", "--format=%cs", full)
    finding.metrics.update(
        commit=full, ref=ref, behind=behind, changed=len(changed),
        commit_date=when, estimated=bool(estimated), repo=repo.as_posix(),
    )
    age = (today - dt.date.fromisoformat(when)).days if when else None
    if behind == 0:
        finding.info.append(f"em dia com {ref}")
    else:
        msg = f"{behind} commit(s) e {len(changed)} arquivo(s) desde {full[:8]} em {ref}{estimated}"
        if behind >= max_behind or (age is not None and age >= max_days):
            finding.warn("stale", f"análise velha: {msg} (commit de {when})")
        else:
            finding.info.append(msg)
    gone: list[str] = []
    for cited in sorted(set(CITED_PATH.findall(body))):
        if _git(repo, "cat-file", "-e", f"{full}:{cited}") is None:
            continue  # não é caminho do repo no commit analisado: ignora
        if _git(repo, "cat-file", "-e", f"{ref}:{cited}") is None:
            gone.append(cited)
    if gone:
        finding.metrics["vanished"] = gone
        sample = ", ".join(gone[:5]) + (" …" if len(gone) > 5 else "")
        finding.warn("vanished", f"{len(gone)} caminho(s) citado(s) sumiram em {ref}: {sample}")


def broken_links(arch: Path) -> list[Finding]:
    out: list[Finding] = []
    root = arch.parent
    for path in sorted(root.rglob("*.md")):
        try:
            body = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        missing = [
            link
            for link in MD_LINK.findall(body)
            if "://" not in link and not (path.parent / link).resolve().exists()
        ]
        if missing:
            uniq = sorted(set(missing))
            found = Finding(path)
            found.warn("broken_links", f"link(s) quebrado(s): {', '.join(uniq[:5])}")
            found.metrics["broken_links"] = uniq
            out.append(found)
    return out


SKIP_DIRS = frozenset({"node_modules", ".git"})


def iter_corpus_md(docs: Path) -> list[Path]:
    """Todos os .md de `docs/`, sem `node_modules/`, `.git/` e pastas ocultas."""
    return [
        p
        for p in sorted(docs.rglob("*.md"))
        if not any(part in SKIP_DIRS or part.startswith(".") for part in p.relative_to(docs).parts[:-1])
    ]


def frontmatter_error(text: str, *, sem_tag: bool = False) -> str | None:
    """Mensagem do erro de YAML do frontmatter, ou None se válido/ausente; `sem_tag`: produto (§2 19h55)."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return "frontmatter sem a linha `---` de fechamento"
    try:
        load_yaml(text[3:end], sem_tag=sem_tag)
    except (yaml.YAMLError, ValueError) as exc:  # ValueError: data impossível, tag recusada, teto (sem o valor)
        # Só tipo + linha (adendo 20h50): `problem`/`str(exc)` do PyYAML ecoam alias e trechos do texto.
        mark = getattr(exc, "problem_mark", None)
        tag = getattr(exc, "linha", None)  # text[3:end] começa no fim da linha do `---`: 0-based + 1
        if mark is not None:
            line = mark.line + 1
        else:
            line = tag + 1 if tag is not None else _yaml_error_line(exc, text[3:end].split("\n")[1:])
        if getattr(exc, "tag_proibida", False) or getattr(exc, "teto_excedido", False):  # regras do helper, sem valor
            return f"frontmatter YAML inválido (linha {line}): {exc}"
        return f"frontmatter YAML inválido (linha {line}): {type(exc).__name__}"
    return None


def invalid_frontmatter(docs: Path) -> list[Finding]:
    """Arquivos cujo frontmatter o parser YAML recusa (derrubam o build da wiki)."""
    out: list[Finding] = []
    for path in iter_corpus_md(docs):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        err = frontmatter_error(text, sem_tag=path.parent == docs / "produto")  # tag proibida só no produto
        if err:
            found = Finding(path)
            found.warn("invalid_frontmatter", err)
            out.append(found)
    return out


VIEW_AVISOS = {
    "camada-por-regra": "{id}: camada deduzida por regra de nome/stack (ficha sem `kind` nem `camada`) — preencher `kind` na próxima análise",
    "dono-ausente": "{id}: dono não encontrado em `team.repo_ownership` — preencher `dono` na ficha ou o padrão de repo no profile",
    "externo-duplicado-de-servico": "{id} duplica o serviço {alvo} — mesclado na visão; remover a ficha do externo na próxima análise",
    "classe-por-regra": "{id}: classe `{classe}` deduzida por regra (lista do motor/contexto ou omissão) — confirmar `classe` na ficha",
}


def view_findings(root: Path) -> list[Finding]:
    """Avisos de `graph/view.json` (build_graph.py), presos à ficha de cada nó."""
    gdir = graph_dir(root)
    view_path = gdir / "view.json"
    if not view_path.is_file():
        return []  # grafo ainda não gerado: sem avisos de visão
    try:
        view = json.loads(view_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        broken = Finding(view_path)
        broken.warn("view-invalido", f"graph/view.json ilegível ({type(exc).__name__}); rode build_graph.py de novo")
        return [broken]
    avisos = view.get("avisos") if isinstance(view, dict) else None
    if not isinstance(avisos, list) or not avisos:
        return []
    sources: dict[str, str] = {}
    try:
        for node in json.loads((gdir / "nodes.json").read_text(encoding="utf-8")):
            if isinstance(node, dict) and not (node.get("attrs") or {}).get("stub"):
                sources[str(node.get("id"))] = str(node.get("source") or "")
    except (OSError, ValueError, TypeError):
        pass
    for node in view.get("nodes") or []:
        if isinstance(node, dict) and node.get("source"):
            sources[str(node.get("id"))] = str(node["source"])
    by_path: dict[Path, Finding] = {}
    for aviso in avisos:
        if not isinstance(aviso, dict):
            continue
        tipo = str(aviso.get("tipo") or "")
        template = VIEW_AVISOS.get(tipo)
        if not template:
            continue
        values = defaultdict(str, {k: str(v) for k, v in aviso.items()})
        src = sources.get(values["id"])
        path = root / src if src else gdir / "view.json"
        found = by_path.setdefault(path, Finding(path))
        found.warn(tipo, template.format_map(values))
    return list(by_path.values())


# --- arquivo de produto (docs/produto/<slug>.md) -------------------------------

PRODUTO_TEXTO = ("O que é", "Quem usa", "O que atende", "O que não faz")  # + coluna Regra
SEM_ARQUIVO = "produto-sem-arquivo"
MAX_JARGAO = 500  # termos de `produto.jargao` lidos do profile (entrada externa)
ANALYSIS_ANCHOR = re.compile(r"analysis:([\w.-]+)#([^\s`|),;]+)")


def jargon_terms(profile: dict) -> list[tuple[str, str]]:
    """`produto.jargao` do profile: item texto ou `{termo, equivalente}`."""
    raw = ((profile.get("produto") or {}) if isinstance(profile.get("produto"), dict) else {}).get("jargao")
    out: list[tuple[str, str]] = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict):
            term, equiv = str(item.get("termo") or "").strip(), str(item.get("equivalente") or "").strip()
        else:
            term, equiv = str(item or "").strip(), ""
        if term:
            out.append((term, equiv))
    return out[: MAX_JARGAO + 1]  # +1: quem chama sabe que passou do teto


def _term_pattern(term: str) -> re.Pattern:
    body = r"\s+".join(re.escape(part) for part in term.split())
    return re.compile(rf"(?<![\w-]){body}s?(?![\w-])", re.IGNORECASE)


def _looks_separator(text: str) -> bool:
    """Começo de `|---` / `:---` (string, sem regex com retrocesso em linha longa)."""
    return text.lstrip().lstrip("|").lstrip().lstrip(":").startswith("---")


def _plain_lines(doc: ProductDoc) -> list[tuple[int, str]]:
    """Texto para leitor de negócio: 4 blocos + coluna Regra (Evidência fica de fora)."""
    out: list[tuple[int, str]] = []
    for title in PRODUTO_TEXTO:
        out += [(n, t) for n, t in doc.section_lines(title) if not _looks_separator(t)]
    out += [(r.line, r.cells.get("Regra", "")) for r in doc.rules]
    return sorted(out)


def normalize_rule(text: str) -> str:
    import unicodedata

    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    plain = re.sub(r"[^\w\s]", " ", plain)
    return re.sub(r"\s+", " ", plain).strip()


def _heading_slug(text: str) -> str:
    return re.sub(r"[^\w-]", "", re.sub(r"\s+", "-", text.strip().lower()))


def _analysis_section(analysis_text: str, anchor: str) -> str | None:
    """Trecho da análise cujo título bate com a âncora (slug ou número `7`/`7.5`)."""
    lines = analysis_text.splitlines()
    want = anchor.lower().lstrip("§")
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s", line)
        title = line[m.end():].strip() if m else ""
        if not title:
            continue
        number = re.match(r"^§?\s*(\d+(?:\.\d+)*)", title)
        if _heading_slug(title) != want and not (number and number.group(1) == want):
            continue
        level = len(m.group(1))
        end = next(
            (j for j in range(i + 1, len(lines)) if (h := re.match(r"^(#{1,6})\s", lines[j])) and len(h.group(1)) <= level),
            len(lines),
        )
        return "\n".join(lines[i:end])
    return None


APP_SLUG = re.compile(r"\w[\w.-]*")  # `fonte_analise` vem do arquivo: nada de `../` nem caminho


def _app_of(doc: ProductDoc) -> str:
    fonte = doc.fm_str("fonte_analise")
    app = fonte.split(":", 1)[1].strip() if fonte.startswith("analysis:") else ""
    return app if APP_SLUG.fullmatch(app) else ""


def _inside(path: Path, folder: Path) -> bool:
    try:
        return path.resolve().is_relative_to(folder.resolve())
    except OSError:
        return False


def _ficha_analysis(arch: Path, ficha: Path, fm: dict) -> Path | None:
    cand = arch / "analyses" / f"{ficha.stem}.md"
    if cand.is_file():
        return cand
    raw = str(fm.get("analysis") or "").strip()
    if raw:
        target = (arch / raw) if not raw.startswith("analysis:") else arch / "analyses" / f"{raw.split(':', 1)[1]}.md"
        if target.suffix != ".md":
            target = target.with_suffix(".md")
        if target.is_file() and _inside(target, arch):
            return target
    return None


def _read_analysis(path: Path) -> str | None:
    """Texto da análise; None se não existe, passa do teto ou não é UTF-8 (o lint segue sem ela)."""
    try:
        if not path.is_file() or path.stat().st_size > 4 * MAX_PRODUTO_CHARS:
            return None
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def produto_findings(root: Path, arch: Path, *, app: str | None = None) -> list[Finding]:
    """Avisos `produto-*`, métricas por arquivo e info `produto-sem-arquivo`."""
    out: list[Finding] = []
    listed = jargon_terms(load_profile(root))
    if len(listed) > MAX_JARGAO:
        over = Finding(root / ".akp" / "profile.yml")
        over.warn("produto-jargao", f"`produto.jargao` passa de {MAX_JARGAO} termos; só os {MAX_JARGAO} primeiros contam")
        out.append(over)
    terms = [(t, e, _term_pattern(t)) for t, e in listed[:MAX_JARGAO]]
    docs = [d for d in (parse(p) for p in iter_products(arch)) if not d.too_big]  # grande demais: erro no validate
    picked = [d for d in docs if not app or d.slug == app or _app_of(d) == app]
    by_text: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for doc in docs:
        domain = doc.fm_str("domain")
        for row in doc.rules:
            text = normalize_rule(row.cells.get("Regra", ""))
            if domain and text and row.cells.get("Validação", "").strip() != "Obsoleta":
                by_text[(domain, text)].append((doc.slug, row.cells.get("ID", "").strip()))
    for doc in picked:
        f = Finding(doc.path)
        s = summary(doc)
        f.metrics.update(
            produto_validacao=s["validacao"], produto_regras=s["regras"], produto_confirmadas=s["confirmadas"],
            produto_duvidas=s["duvidas"], produto_divergencias=s["divergencias"],
        )
        for term, equiv, pattern in terms:
            hits = [n for n, text in _plain_lines(doc) if pattern.search(text)]
            if hits:
                tip = f" — trocar por \"{equiv}\"" if equiv else " — ver glossário em `.akp/playbooks/produto.md`"
                f.warn("produto-jargao", f"jargão `{term}` fora da Evidência (linha {', '.join(map(str, hits[:5]))}){tip}")
        analysis = arch / "analyses" / f"{_app_of(doc)}.md" if _app_of(doc) else None
        analysis_text = ""
        if analysis and analysis.is_file():
            analysis_text = _read_analysis(analysis)
            if analysis_text is None:
                f.warn("analise-ilegivel", f"análise `{analysis.name}` ilegível (não UTF-8 ou acima do limite) — conferência com a análise pulada")
                analysis_text = ""
            try:
                a_commit = (read_stamp(_load_frontmatter(analysis) or {}).commit or "") if analysis_text else ""
            except (yaml.YAMLError, ValueError, OSError, UnicodeDecodeError):  # ValueError: FrontmatterInvalido
                a_commit = ""
            p_commit = doc.fm_str("analyzed_commit")
            if a_commit and p_commit and not (a_commit.startswith(p_commit) or p_commit.startswith(a_commit)):
                f.warn("produto-defasado", f"analyzed_commit {p_commit[:12]} ≠ {a_commit[:12]} da análise — revisar com a análise nova")
        if s["divergencias"]:
            f.warn("produto-divergencia-pendente", f"{s['divergencias']} divergência(s) da reanálise `pendente` — produto decide")
        for row in doc.rules:
            rid = row.cells.get("ID", "").strip() or "?"
            twins = sorted({slug for slug, _ in by_text.get((doc.fm_str("domain"), normalize_rule(row.cells.get("Regra", ""))), [])} - {doc.slug})
            if twins and row.cells.get("Validação", "").strip() != "Obsoleta":
                f.warn("produto-regra-repetida", f"regra `{rid}` repete texto de {', '.join(twins)} no domínio `{doc.fm_str('domain')}` — promover para o README do domínio")
            if confianca_of(row.cells.get("Confiança", "")) != "🟢":
                continue
            evid = row.cells.get("Evidência", "")
            source_inferred = bool(re.search(r"\binferid", evid, re.IGNORECASE))
            for a_app, anchor in ANALYSIS_ANCHOR.findall(evid):
                a_path = arch / "analyses" / f"{a_app}.md"
                text = analysis_text if a_path == analysis else (_read_analysis(a_path) or "")
                section = _analysis_section(text, anchor) if text else None
                if section and INFERRED.search(section) and not CONFIRMED.search(section):
                    source_inferred = True
            if source_inferred:
                f.warn("produto-confianca-sobe", f"regra `{rid}` está 🟢, mas a fonte na análise é Inferido — usar 🟡")
        out.append(f)
    have = {d.slug for d in docs}
    by_analysis: dict[Path, Finding] = {}
    for ficha in iter_md_files(arch / "services"):
        try:
            fm = _load_frontmatter(ficha) or {}
        except (yaml.YAMLError, ValueError):  # ValueError: FrontmatterInvalido (CONTRATO §2 19h55)
            continue
        if not (fm.get("type") == "service" or str(fm.get("id") or "").startswith("svc:")):
            continue
        if str(fm.get("kind") or "").strip().lower() == "lib" or ficha.stem in have:
            continue
        analysis = _ficha_analysis(arch, ficha, fm)
        if analysis is None or (app and app not in (ficha.stem, analysis.stem)):
            continue
        found = by_analysis.setdefault(analysis, Finding(analysis))
        found.info.append(f"{SEM_ARQUIVO}: serviço `{ficha.stem}` tem análise e não tem `docs/produto/{ficha.stem}.md` — fila do akp-analyse (Tipo = produto)")
    out.extend(by_analysis.values())
    for f in out:  # ID, domínio, termo e commit vêm do arquivo: nunca imprimir credencial
        f.warns = [redact(w) for w in f.warns]
        f.info = [redact(i) for i in f.info]
    return out


def produto_metrics(docs: dict[str, dict]) -> dict:
    """Agregado do relatório: `produto_total`, `_regras`, `_confirmadas`, `_duvidas`, `_sem_arquivo`."""
    prods = [e.get("metrics") or {} for k, e in docs.items() if k.startswith("docs/produto/")]
    return {
        "produto_total": len(prods),
        "produto_regras": sum(int(m.get("produto_regras") or 0) for m in prods),
        "produto_confirmadas": sum(int(m.get("produto_confirmadas") or 0) for m in prods),
        "produto_duvidas": sum(int(m.get("produto_duvidas") or 0) for m in prods),
        "produto_sem_arquivo": sum(1 for e in docs.values() for i in e.get("info") or [] if str(i).startswith(SEM_ARQUIVO + ":")),
    }


def lint(
    root: Path,
    *,
    app: str | None = None,
    max_behind: int = 20,
    max_days: int = 180,
    max_inferred_ratio: float = 0.5,
    links: bool = True,
    today: dt.date | None = None,
) -> list[Finding]:
    arch = architecture_dir(root)
    repos = repos_root(root)
    today = today or dt.date.today()
    findings: list[Finding] = []
    for path in iter_md_files(arch / "analyses"):
        if app and path.stem != app:
            continue
        text = _read_analysis(path)
        if text is None:
            finding = Finding(path)
            finding.warn("analise-ilegivel", "análise não é UTF-8, não abre ou passa do limite — salvar em UTF-8; não conferida")
            findings.append(finding)
            continue
        try:
            fm = _load_frontmatter(path) or {}
        except (yaml.YAMLError, ValueError):  # ValueError: FrontmatterInvalido (CONTRATO §2 19h55)
            fm = {}  # reportado por invalid_frontmatter
        finding = Finding(path)
        text_checks(path, text, finding, max_inferred_ratio)
        git_checks(path, text, fm, repos, finding, max_behind=max_behind, max_days=max_days, today=today)
        findings.append(finding)
    findings.extend(produto_findings(root, arch, app=app))
    if not app:
        findings.extend(invalid_frontmatter(arch.parent))
    if links and not app:
        findings.extend(broken_links(arch))
    if not app:
        findings.extend(view_findings(root))
    return findings


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def to_report(findings: list[Finding], root: Path, *, previous: dict | None = None, app: str | None = None) -> dict:
    """JSON para o viewer. Com `app`, preserva as demais entradas de `previous`."""
    docs: dict[str, dict] = {}
    if previous and app:
        docs = dict(previous.get("docs") or {})
    fresh: set[str] = set()
    for f in findings:
        key = _rel(f.path, root)
        if key not in fresh:  # mesma página pode vir da análise e dos links
            fresh.add(key)
            docs[key] = {
                "kind": "analysis" if f.path.parent.name == "analyses" else "doc",
                "codes": [], "warns": [], "info": [], "metrics": {},
            }
        entry = docs[key]
        entry["codes"] += f.codes
        entry["warns"] += f.warns
        entry["info"] += f.info
        entry["metrics"].update(f.metrics)
    return {
        "schema_version": 1,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "generator": "akp-knowledge/lint_knowledge.py",
        "metrics": produto_metrics(docs),
        "docs": dict(sorted(docs.items())),
    }


def write_report(findings: list[Finding], root: Path, app: str | None = None) -> Path:
    out = graph_dir(root) / "lint.json"
    previous = None
    if app and out.is_file():
        try:
            previous = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = None
    out.parent.mkdir(parents=True, exist_ok=True)
    report = to_report(findings, root, previous=previous, app=app)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--context", default=None, help="Root do corpus (default: AKP_CONTEXT / registry)")
    parser.add_argument("--app", default=None, help="Só esta análise (stem de analyses/<app>.md)")
    parser.add_argument("--max-behind", type=int, default=20, help="Commits atrás para avisar (default 20)")
    parser.add_argument("--max-days", type=int, default=180, help="Idade do commit analisado para avisar")
    parser.add_argument("--max-inferred-ratio", type=float, default=0.5)
    parser.add_argument("--no-links", action="store_true", help="Pular checagem de links do corpus")
    parser.add_argument("--verbose", action="store_true", help="Mostrar também INFO")
    parser.add_argument("--strict", action="store_true", help="Exit 1 se houver aviso")
    parser.add_argument("--write", action="store_true", help="Gravar graph/lint.json para o viewer")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        root = bind_context_root(args.context)
    except ContextRootError as exc:
        print(exc, file=sys.stderr)
        return 2
    findings = lint(
        root,
        app=args.app,
        max_behind=args.max_behind,
        max_days=args.max_days,
        max_inferred_ratio=args.max_inferred_ratio,
        links=not args.no_links,
    )
    n_warn = 0
    for f in findings:
        rel = f.path.relative_to(root).as_posix() if f.path.is_relative_to(root) else f.path.as_posix()
        for w in f.warns:
            n_warn += 1
            print(f"WARN {rel}: {w}")
        if args.verbose:
            for i in f.info:
                print(f"INFO {rel}: {i}")
    analyses = len({f.path for f in findings if f.path.parent.name == "analyses"})
    if args.write:
        print(f"gravado: {write_report(findings, root, args.app).as_posix()}")
    print(f"lint: {analyses} análise(s), {n_warn} aviso(s) — só leitura, clone local sem fetch")
    return 1 if (args.strict and n_warn) else 0


if __name__ == "__main__":
    raise SystemExit(main())
