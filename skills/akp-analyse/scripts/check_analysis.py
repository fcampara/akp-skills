#!/usr/bin/env python3
"""Checagem automática de uma análise antes do pedido de review (passo 8e do SKILL.md).

Lê `analyses/<slug>.md`, `services/<slug>.md`, `apis/<slug>.md` e `graph/edges.yaml` do knowledge
(`<context>/docs/architecture`), e os playbooks e packs ativos do contexto (`<context>/.akp`).

Códigos (erro, exit 1):
  analise-secao-sem-pack  §7.5 sem playbook `enums-mapping.md`, ou §7.6 sem pack ativo cujo
                          `report-section.md` traga a §7.6 (`report-template.md`: "Sem pack: omitir").
  analise-api-sem-owns    `kind` frontend/bff com superfície BFF-proxy declarada até a §5 (termo
                          `BFF-proxy` ou `app/api/**/route.ts`) sem `api:<slug>` e
                          aresta `svc:<slug> owns api:<slug>`; ou `api:<slug>` existe sem aresta `owns`.

Aviso (exit 0): análise ausente, arquivo ilegível ou acima do teto. A mensagem nunca traz o texto
da análise: só código, arquivo, linha e a regra.

Viaja com a skill `akp-analyse` no `npx skills add` (não depende de engine_root).

Uso: check_analysis.py --context <raiz> --app <slug>
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

from packs import load_active_packs
from render import _first_heading_line

MAX_ARQUIVO_CHARS = 2_000_000  # análise, ficha ou pack: acima disso, aviso e não confere
MAX_EDGES_CHARS = 20_000_000  # graph/edges.yaml do corpus inteiro
MAX_ARESTAS = 200_000
SLUG = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")  # vira caminho: sem `/`, `\` nem `..` no início
# só H2, como o template e o `render.py`: os fluxos da §7 são H3 (`### 7.5 Ir ao carrinho`) e não contam
SECAO = {"7.5": re.compile(r"##[ \t]+7\.5(?![\d.])"), "7.6": re.compile(r"##[ \t]+7\.6(?![\d.])")}
BFF_PROXY = re.compile(r"BFF-proxy", re.I)
# Route Handler do app router (`app/api/**/route.ts`, `**` pode ser zero pastas); repetição limitada
ROUTE_HANDLER = re.compile(r"(?<![\w-])app/api/(?:[^\s`'\"|()]{0,300}?/)?route\.[jt]sx?(?![\w])")
KINDS_BFF = frozenset({"frontend", "bff"})
# superfície do próprio app = do início até a §5 (topologia, módulos, mapa de fluxo, exposição HTTP);
# da §6 em diante (configuração, guia, riscos) o Route Handler citado costuma ser de outro repo
FIM_DA_SUPERFICIE = re.compile(r"##[ \t]+(\d{1,3})(?![\d])")  # `## 6.`, `## 6 Fluxo`


def _ler(path: Path, teto: int, avisos: list[str]) -> str | None:
    """Texto do arquivo, ou None com aviso (ausente fica sem aviso: quem chama decide)."""
    if not path.is_file():
        return None
    try:
        if path.stat().st_size > teto * 4:  # UTF-8: até 4 bytes por caractere
            avisos.append(f"{path}: arquivo acima do teto ({teto} caracteres), não conferido")
            return None
        texto = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        avisos.append(f"{path}: arquivo ilegível ({type(exc).__name__}), não conferido")
        return None
    if len(texto) > teto:
        avisos.append(f"{path}: arquivo acima do teto ({teto} caracteres), não conferido")
        return None
    return texto


def _frontmatter(texto: str) -> dict:
    """Frontmatter como dict; ilegível ou ausente → {} (o validate do knowledge já dá o erro)."""
    if not texto.startswith("---"):
        return {}
    fim = texto.find("\n---", 3)
    if fim == -1:
        return {}
    try:
        data = yaml.safe_load(texto[3:fim])
    except Exception:  # noqa: BLE001 — YAMLError, ValueError do construtor, RecursionError
        return {}
    return data if isinstance(data, dict) else {}


def _linhas_fora_de_bloco(texto: str):
    """(número 1-based, linha) fora de bloco de código cercado e do frontmatter."""
    linhas = texto.splitlines()
    inicio = 0
    if linhas and linhas[0].strip() == "---":
        inicio = next((i + 1 for i in range(1, len(linhas)) if linhas[i].strip() == "---"), 0)
    cerca = ""  # marcador que abriu o bloco: só o mesmo caractere fecha
    for i in range(inicio, len(linhas)):
        linha = linhas[i]
        marca = linha.lstrip()[:3]
        if marca in ("```", "~~~") and (not cerca or marca == cerca):
            cerca = "" if cerca else marca
            continue
        if not cerca:
            yield i + 1, linha


def _secoes(texto: str) -> dict[str, int]:
    """Seção → linha do 1º título `## 7.5`/`## 7.6` (fora de bloco de código)."""
    achou: dict[str, int] = {}
    for numero, linha in _linhas_fora_de_bloco(texto):
        for secao, padrao in SECAO.items():
            if secao not in achou and padrao.match(linha):
                achou[secao] = numero
    return achou


def _bff_proxy(texto: str) -> int | None:
    """Linha da 1ª superfície BFF-proxy (termo da regra ou Route Handler), antes da §6.

    Sem nenhum título `## N` (template antigo) não há onde cortar: o arquivo inteiro é conferido.
    """
    for numero, linha in _linhas_fora_de_bloco(texto):
        fim = FIM_DA_SUPERFICIE.match(linha)
        if fim and int(fim.group(1)) >= 6:
            return None
        if BFF_PROXY.search(linha) or ROUTE_HANDLER.search(linha):
            return numero
    return None


def _numerada(texto: str) -> bool:
    return any(FIM_DA_SUPERFICIE.match(linha) for _, linha in _linhas_fora_de_bloco(texto))


def _pack_da_secao_76(context: Path, avisos: list[str]) -> bool:
    """Há pack ativo cujo `report-section.md` traz a §7.6 (o `render.py` troca a seção por ele)?"""
    try:
        packs = load_active_packs(context)
    except Exception as exc:  # noqa: BLE001 — pack.yml/profile.yml ilegível
        avisos.append(f"{context / '.akp'}: packs ilegíveis ({type(exc).__name__}), tratados como ausentes")
        return False
    for pack in packs:
        corpo = _ler(Path(pack["path"]) / "report-section.md", MAX_ARQUIVO_CHARS, avisos)
        titulo = _first_heading_line(corpo) if corpo else None
        if titulo and SECAO["7.6"].match(titulo):
            return True
    return False


def _arestas(arch: Path, avisos: list[str]) -> list[dict]:
    texto = _ler(arch / "graph" / "edges.yaml", MAX_EDGES_CHARS, avisos)
    if texto is None:
        return []
    try:
        data = yaml.safe_load(texto)
    except Exception as exc:  # noqa: BLE001
        avisos.append(f"{arch / 'graph' / 'edges.yaml'}: YAML ilegível ({type(exc).__name__}), arestas ausentes")
        return []
    edges = data.get("edges") if isinstance(data, dict) else None
    if not isinstance(edges, list):
        return []
    if len(edges) > MAX_ARESTAS:
        avisos.append(f"{arch / 'graph' / 'edges.yaml'}: mais de {MAX_ARESTAS} arestas, só as primeiras conferidas")
    return [e for e in edges[:MAX_ARESTAS] if isinstance(e, dict)]


def check(context: Path | str, slug: str) -> tuple[list[str], list[str]]:
    """(erros, avisos) da análise `slug`. Erro: `<código>: <arquivo>:<linha> — <regra>`."""
    context = Path(context)
    avisos: list[str] = []
    if not SLUG.fullmatch(slug):
        return ["app inválida: use minúsculas, dígitos, `.`, `_` e `-` (até 128)"], avisos
    arch = context / "docs" / "architecture"
    if not arch.is_dir():
        return [f"contexto sem `docs/architecture`: {context}"], avisos
    analise = arch / "analyses" / f"{slug}.md"
    texto = _ler(analise, MAX_ARQUIVO_CHARS, avisos)
    if texto is None:
        if not analise.is_file():
            avisos.append(f"{analise}: análise ausente, nada a checar")
        return [], avisos
    try:
        rel = analise.relative_to(context).as_posix()
    except ValueError:
        rel = analise.as_posix()
    erros: list[str] = []

    secoes = _secoes(texto)
    if "7.5" in secoes and not (context / ".akp" / "playbooks" / "enums-mapping.md").is_file():
        erros.append(f"analise-secao-sem-pack: {rel}:{secoes['7.5']} — §7.5 presente sem playbook "
                     "`enums-mapping.md` no contexto (omitir a seção)")
    if "7.6" in secoes and not _pack_da_secao_76(context, avisos):
        erros.append(f"analise-secao-sem-pack: {rel}:{secoes['7.6']} — §7.6 presente sem pack com "
                     "`report-section.md` da seção (omitir a seção)")

    ficha = _ler(arch / "services" / f"{slug}.md", MAX_ARQUIVO_CHARS, avisos)
    kind = str(_frontmatter(ficha).get("kind") or "").strip().lower() if ficha else ""
    if ficha and not kind:
        avisos.append(f"{arch / 'services' / f'{slug}.md'}: sem `kind` legível, regra de api não conferida")
    if kind in KINDS_BFF:
        svc, api = f"svc:{slug}", f"api:{slug}"
        tem_api = (arch / "apis" / f"{slug}.md").is_file()
        owns = [e for e in _arestas(arch, avisos) if e.get("rel") == "owns" and e.get("to") == api]
        # com superfície declarada, o dono tem de ser o próprio app (§10.2); sem ela, basta a api
        # não estar órfã: `owns` vindo de outro svc é decisão do grafo, não desta análise
        tem_owns = any(e.get("from") == svc for e in owns)
        linha = _bff_proxy(texto)
        if not _numerada(texto):
            avisos.append(f"{rel}: sem título `## N`, superfície BFF-proxy conferida no arquivo inteiro")
        if linha is not None and not (tem_api and tem_owns):
            falta = " e ".join(x for x, ok in ((f"nó `{api}`", tem_api), (f"aresta `{svc} owns {api}`", tem_owns)) if not ok)
            erros.append(f"analise-api-sem-owns: {rel}:{linha} — superfície BFF-proxy em `kind: {kind}` sem {falta}")
        elif linha is None and tem_api and not owns:
            erros.append(f"analise-api-sem-owns: {rel}:1 — `{api}` existe sem aresta `owns`")
    return erros, avisos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Checagem automática da análise antes do review.")
    parser.add_argument("--context", required=True, help="raiz do contexto (contém docs/ e .akp/)")
    parser.add_argument("--app", required=True, help="slug da app (analyses/<slug>.md)")
    args = parser.parse_args(argv)
    if hasattr(sys.stderr, "reconfigure"):  # console Windows (cp1252) troca acento por `?`
        sys.stderr.reconfigure(encoding="utf-8")
    erros, avisos = check(Path(args.context).expanduser(), args.app.strip())
    for aviso in avisos:
        print(f"WARN: {aviso}", file=sys.stderr)
    for erro in erros:
        print(f"ERROR: {erro}", file=sys.stderr)
    if not erros:
        print(f"OK: {args.app.strip()} sem erro da checagem", file=sys.stderr)
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
