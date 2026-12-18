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
  `dono-ausente`, `externo-duplicado-de-servico`, `classe-por-regra`).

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

from context_root import ContextRootError, architecture_dir, bind_context_root, graph_dir, repos_root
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


def frontmatter_error(text: str) -> str | None:
    """Mensagem do erro de YAML do frontmatter, ou None se válido/ausente."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return "frontmatter sem a linha `---` de fechamento"
    try:
        yaml.safe_load(text[3:end])
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (linha {mark.line + 1})" if mark is not None else ""
        problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
        return f"frontmatter YAML inválido{where}: {problem}"
    return None


def invalid_frontmatter(docs: Path) -> list[Finding]:
    """Arquivos cujo frontmatter o parser YAML recusa (derrubam o build da wiki)."""
    out: list[Finding] = []
    for path in iter_corpus_md(docs):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        err = frontmatter_error(text)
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
        text = path.read_text(encoding="utf-8")
        try:
            fm = _load_frontmatter(path) or {}
        except yaml.YAMLError:
            fm = {}  # reportado por invalid_frontmatter
        finding = Finding(path)
        text_checks(path, text, finding, max_inferred_ratio)
        git_checks(path, text, fm, repos, finding, max_behind=max_behind, max_days=max_days, today=today)
        findings.append(finding)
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
