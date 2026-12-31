#!/usr/bin/env python3
"""Arquivo de produto `docs/produto/<slug>.md` (type: product): parser e checagens.

Um parser só para `validate_knowledge.py` (erros), `lint_knowledge.py` (avisos e
métricas) e `build_view.py` (resumo por serviço). Blocos são achados pelo título
H2, nunca pela posição. Contrato: `contracts/frontmatter.md` § Produto.
"""
from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from sdg_catalog import FrontmatterInvalido, _frontmatter_or_none, load_yaml  # noqa: SLF001 — mesmo parser das fichas; helper único reexportado (CONTRATO §2 19h55)

BLOCKS = (
    "O que é",
    "Quem usa",
    "O que atende",
    "Regras de negócio",
    "O que não faz",
    "Dúvidas para produto",
    "Validação",
)
DIVERGENCIAS = "Divergências da reanálise"  # opcional, entre Dúvidas e Validação
RULE_HEADERS = ("ID", "Regra", "Evidência", "Confiança", "Validação")
DOUBT_HEADERS = ("ID", "Pergunta", "Por que importa", "Origem")
VALIDACOES = ("Inferido", "Confirmado", "Corrigido", "Obsoleta")
CONFIRMA = frozenset({"Confirmado", "Corrigido"})
CONFIANCAS = ("🟢", "🟡", "🔴")
ESTADOS = ("inferido", "parcial", "validado")
CONFIDENCES = ("inferred", "validated")

# Tetos (entrada externa). Os dois primeiros iguais ao viewer (packages/viewer/src/data/produto.ts).
MAX_PRODUTO_CHARS = 300_000  # arquivo maior não é lido (erro no validate)
MAX_TABLE_ROWS = 500  # linhas por tabela; além disso é erro
MAX_PRODUCTS = 2000  # arquivos em docs/produto/ (folga grande para um corpus típico)

NOT_UTF8 = "arquivo não é UTF-8"

FENCE = re.compile(r"^\s*(```|~~~)")
SEPARATOR_CELL = re.compile(r":?-{3,}:?")
CELL_SPLIT = re.compile(r"(?<!\\)\|")
ESTADO_LINE = re.compile(r"^[\s*_>-]*Estado[*_]*\s*:\s*[*_]*\s*(.*)$", re.IGNORECASE)


def h2_title(line: str) -> str | None:
    """Título de `## X` (sem `#` de fechamento), ou None. Operação de string: sem regex
    com retrocesso (linha longa de espaços travava o validate)."""
    if not line.startswith("##") or not line[2:3].isspace():
        return None
    title = line[2:].strip().rstrip("#").rstrip()
    return title or None


def is_separator(line: str) -> bool:
    """Linha `|---|:---:|` de tabela markdown (cada célula com 3+ hífens)."""
    cells = split_cells(line)
    return bool(cells) and all(SEPARATOR_CELL.fullmatch(c) for c in cells)


@dataclass
class Row:
    line: int  # 1-based no arquivo
    cells: dict[str, str]


@dataclass
class Table:
    line: int
    headers: tuple[str, ...]
    rows: list[Row] = field(default_factory=list)
    truncated: int = 0  # linhas além de MAX_TABLE_ROWS (não lidas)


@dataclass
class Issue:
    code: str
    line: int | None
    msg: str


@dataclass
class ProductDoc:
    path: Path
    lines: list[str]
    fm: dict | None
    fm_error: str | None
    h2: list[tuple[str, int]]  # (título, linha 1-based), ordem do arquivo
    sections: dict[str, tuple[int, int]]  # título → (início, fim) em índices de `lines`
    estado: str | None = None  # valor digitado em "Estado:" (bruto, minúsculo)
    estado_line: int | None = None
    too_big: int = 0  # tamanho em caracteres quando passa de MAX_PRODUTO_CHARS
    fm_invalid_line: int | None = None  # linha do YAML inválido (`produto-frontmatter-invalido`)

    @property
    def slug(self) -> str:
        return self.path.stem

    def section_lines(self, title: str) -> list[tuple[int, str]]:
        """Linhas do bloco (sem o título), como (linha 1-based, texto)."""
        span = self.sections.get(title)
        if not span:
            return []
        start, end = span
        return [(i + 1, self.lines[i]) for i in range(start + 1, end)]

    def table(self, title: str) -> Table | None:
        """Primeira tabela markdown do bloco, ou None."""
        body = self.section_lines(title)
        for idx, (lineno, text) in enumerate(body):
            if not text.strip().startswith("|"):
                continue
            if idx + 1 >= len(body) or not is_separator(body[idx + 1][1]):
                continue
            headers = tuple(_clean_header(c) for c in split_cells(text))
            table = Table(lineno, headers)
            for row_no, row_text in body[idx + 2 :]:
                if not row_text.strip().startswith("|"):
                    break
                if len(table.rows) >= MAX_TABLE_ROWS:
                    table.truncated += 1
                    continue
                cells = split_cells(row_text)
                cells += [""] * (len(headers) - len(cells))
                table.rows.append(Row(row_no, dict(zip(headers, cells))))
            return table
        return None

    @property
    def rules(self) -> list[Row]:
        t = self.table("Regras de negócio")
        return t.rows if t and t.headers == RULE_HEADERS else []

    @property
    def doubts(self) -> list[Row]:
        t = self.table("Dúvidas para produto")
        return t.rows if t and t.headers == DOUBT_HEADERS else []

    @property
    def pending_divergences(self) -> list[Row]:
        t = self.table(DIVERGENCIAS)
        if not t:
            return []
        return [r for r in t.rows if _last_cell(r).strip("`*_ ").lower() == "pendente"]

    def fm_str(self, key: str) -> str:
        value = (self.fm or {}).get(key)
        if value is None or isinstance(value, (dict, list)):
            return ""  # não escalar: `str()` expandiria alias YAML aninhado
        return str(value).strip()


def _clean_header(cell: str) -> str:
    return cell.replace("*", "").replace("`", "").strip()


def _last_cell(row: Row) -> str:
    values = [v for v in row.cells.values() if v.strip()]
    return values[-1] if values else ""


def split_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in CELL_SPLIT.split(s)]


_FM_DATE = re.compile(r"^[^:#\n]{1,80}:[ \t]{0,10}[\"']?(\d{4})-(\d{1,2})-(\d{1,2})(?![\d-])")




def _yaml_error_line(exc: Exception, fm_lines: list[str]) -> int:
    """Linha no arquivo (1-based; a 1 é o `---`) do erro de YAML; sem marca, a da data impossível."""
    mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
    if mark is not None:
        return min(mark.line, len(fm_lines) - 1) + 2 if fm_lines else 2
    for i, line in enumerate(fm_lines[:MAX_TABLE_ROWS]):
        m = _FM_DATE.match(line)
        if m:
            try:
                datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                return i + 2
    return 2


def parse(path: Path) -> ProductDoc:
    size = path.stat().st_size
    if size > 4 * MAX_PRODUTO_CHARS:  # nem lê: UTF-8 tem no máximo 4 bytes por caractere
        return ProductDoc(path, [], None, "arquivo grande demais", [], {}, too_big=size)
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return ProductDoc(path, [], None, NOT_UTF8, [], {})
    text = text.replace("\r\n", "\n").replace("\r", "\n")  # igual ao read_text (newline universal)
    if len(text) > MAX_PRODUTO_CHARS:
        return ProductDoc(path, [], None, "arquivo grande demais", [], {}, too_big=len(text))
    lines = text.splitlines()
    fm: dict | None = None
    fm_error: str | None = None
    fm_invalid_line: int | None = None
    body_start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is None:
            fm_error = "frontmatter sem fechamento '---'"
        else:
            body_start = end + 1
            try:
                data = load_yaml("\n".join(lines[1:end]), sem_tag=True)  # CONTRATO §2 19h55/20h35/21h40
            except FrontmatterInvalido as exc:
                # o bloco começa na linha 2 do arquivo; sem acerto da varredura (data impossível), a linha vem da data
                fm_invalid_line = exc.linha + 2 if exc.linha is not None else _yaml_error_line(exc, lines[1:end])
                if exc.tag_proibida:
                    fm_error = f"tag YAML explícita não permitida (linha {fm_invalid_line})"
                elif exc.teto_excedido:  # adendo 21h40: "aninhamento de YAML acima do teto (100 níveis), linha N"
                    fm_error = f"{exc}, linha {fm_invalid_line}"
                else:
                    fm_error = f"frontmatter YAML inválido ({type(exc).__name__})"
            except (yaml.YAMLError, ValueError) as exc:
                # CONTRATO §2 18h05: data impossível (`2024-13-45`) vem como ValueError do
                # construtor de timestamp; um arquivo ruim é um erro, os outros produtos seguem.
                fm_error = f"frontmatter YAML inválido ({type(exc).__name__})"
                fm_invalid_line = _yaml_error_line(exc, lines[1:end])
            else:
                if isinstance(data, dict):
                    fm = data
                else:
                    fm_error = "frontmatter não é um mapa"
    else:
        fm_error = "frontmatter ausente"
    h2: list[tuple[str, int]] = []
    in_fence = False
    for i in range(body_start, len(lines)):
        if FENCE.match(lines[i]):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        title = h2_title(lines[i])
        if title:
            h2.append((title, i))
    sections: dict[str, tuple[int, int]] = {}
    for n, (title, idx) in enumerate(h2):
        end_idx = h2[n + 1][1] if n + 1 < len(h2) else len(lines)
        sections.setdefault(title, (idx, end_idx))
    doc = ProductDoc(path, lines, fm, fm_error, [(t, i + 1) for t, i in h2], sections,
                     fm_invalid_line=fm_invalid_line)
    for lineno, text_line in doc.section_lines("Validação"):
        m = ESTADO_LINE.match(text_line)
        if m:
            word = re.match(r"[\wÀ-ÿ]+", m.group(1).strip("*_ `"))
            doc.estado = word.group(0).lower() if word else ""
            doc.estado_line = lineno
            break
    return doc


def derived_state(doc: ProductDoc) -> str:
    """inferido (0 Confirmado/Corrigido) | parcial | validado (todas fechadas + validado_por)."""
    rules = doc.rules
    confirmed = sum(1 for r in rules if r.cells.get("Validação", "").strip() in CONFIRMA)
    if confirmed == 0:
        return "inferido"
    closed = all(r.cells.get("Validação", "").strip() in (*CONFIRMA, "Obsoleta") for r in rules)
    if closed and doc.fm_str("validado_por"):
        return "validado"
    return "parcial"


def state(doc: ProductDoc) -> str:
    """Estado do bloco Validação quando digitado e válido; senão o derivado."""
    if doc.estado in ESTADOS:
        return doc.estado
    return derived_state(doc)


def summary(doc: ProductDoc) -> dict:
    rules = doc.rules
    return {
        "validacao": state(doc),
        "regras": len(rules),
        "confirmadas": sum(1 for r in rules if r.cells.get("Validação", "").strip() in CONFIRMA),
        "duvidas": len(doc.doubts),
        "divergencias": len(doc.pending_divergences),
    }


def confianca_of(cell: str) -> str | None:
    hits = [(cell.find(e), e) for e in CONFIANCAS if e in cell]
    return min(hits)[1] if hits else None


# --- segredo: detector próprio ---------------------------------------------------
# Formatos do adendo de 18/12 do CONTRATO §2: os do `mask()` de log do engine (tools/gitlab)
# mais `senha`, `Authorization:` e `chave=valor longo`, sempre com a palavra inteira: o `mask()` casa prefixo ("Passageiro:", "tokenização:") e também tira ANSI,
# então `mask(t) != t` não serve como "tem segredo?". Repetições limitadas: sem
# retrocesso quadrático em linha longa.

# Chave: palavra inteira (`token`, `db_password`, `x-api-key`), fim camelCase (`accessToken`,
# `clientSecret`) ou colada em maiúsculas (`APITOKEN`; `PASS` solto fica de fora por "BYPASS").
# O sufixo só entra depois de separador ou maiúscula: "Passageiro:" e "Tokenização:" não casam.
_SECRET_WORD = r"(?:pass(?:word|wd)?|senha|secret|token|api[_-]?key|credencia(?:l|is))"
_SECRET_KEY = (
    rf"(?:(?<![A-Za-z]){_SECRET_WORD}|(?-i:(?<=[a-z0-9])(?=[A-Z])){_SECRET_WORD}"
    r"|(?-i:(?<=[A-Z0-9])(?:PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY)))"
    r"s?(?:[_.-][\w.-]{0,40}|(?-i:[A-Z])[\w.-]{0,40})?"
    r"[*_`'\"]{0,3}"  # `**token**:`, `` `token`: ``, `"password":`
)
# Valor com `:` precisa ter cara de credencial (CONTRATO §2, adendo 18/12 16h10, opção A):
# entre aspas ('/"/`, 8+ dentro), prefixo conhecido (eyJ, ghp_, glpat-, sk-, AKIA, Slack xox[abeprs]-),
# letra e dígito com 4+, só dígitos/símbolos com 6+ (mínimos do adendo 16h45), ou 16+.
# "Token: opcional" e "Senha: abcdefgh" passam (custo aceito no contrato).
# Alfabeto do valor (adendo 17h20): ASCII imprimível sem espaço, sem `:` e sem os fechos
# `) ] } > " ' `` ` `` e `|` (barra de célula); `.`, `,` e `;` no fim não contam. `$` entra,
# exceto valor que começa como moeda (`R$10`, `R$ 1.000`), que não conta pelas regras de dígito/tamanho.
# Prosa técnica (adendo 17h35) também não conta por essas regras: data, número com separador
# (`10.000`, `1.000,00`) e os termos de `TECH_TERMS` (valor inteiro, sem caixa). Hora (`14:30`) já
# não casa: `:` fica fora do alfabeto. Toda repetição é limitada (`_MAXV`): linha de 300 mil
# caracteres roda o detector inteiro em menos de 1 s, sem `\b` encostado em classe com `-`.
_MAXV = 2000
TECH_TERMS = (
    "OAuth2", "SHA1", "SHA256", "SHA512", "MD5", "HTTP2", "HTTP3", "TLS1.2", "TLS1.3", "UTF8", "UTF-8",
    "Base64", "ISO8601", "IPv4", "IPv6", "2FA", "MFA", "x86", "S3", "EC2",
)
_TOK = r"[!#$%&(*+\-./0-9;<=?@A-Z\[\\^_a-z{~,]"  # um caractere do valor
_TOK_LAST = r"[!#$%&(*+\-/0-9<=?@A-Z\[\\^_a-z{~]"  # último caractere: sem `.`, `,` e `;`
_VALUE_END = r"(?=[.,;]{0,10}(?:$|[\s|`\"')\]}>]))"
_QUOTED = r"\"[^\"\n]{8,200}\"|'[^'\n]{8,200}'|`[^`\n]{8,200}`"
_PREFIXED = rf"(?:eyJ|ghp_|glpat-|sk-|AKIA|xox[abeprs]-)(?:{_TOK}{{0,{_MAXV}}}{_TOK_LAST})?"
_TECH = "|".join(re.escape(t) for t in TECH_TERMS) + r"|RFC\d{1,6}"
_NUMBER = r"\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{1,3}(?:[.,]\d{3}){0,20}(?:[.,]\d{1,20})?"
_NOT_PROSE = rf"(?!R\$ ?\d)(?!(?i:{_TECH}|{_NUMBER}){_VALUE_END})"  # moeda, termo técnico, data, número
_ALNUM_DIGIT = rf"(?={_TOK}{{0,{_MAXV}}}\d)(?={_TOK}{{0,{_MAXV}}}[A-Za-z]){_TOK}{{3,{_MAXV}}}{_TOK_LAST}"
_DIGITS = rf"(?={_TOK}{{0,{_MAXV}}}\d){_TOK}{{5,{_MAXV}}}{_TOK_LAST}"
_LONG = rf"{_TOK}{{15,{_MAXV}}}{_TOK_LAST}"
# Valor com _MAXV+ caracteres conta sem achar o fim: o teto da repetição não deixa segredo longo passar.
_COLON_VALUE = (
    rf"(?:{_QUOTED}|[\"'`]?(?:{_TOK}{{{_MAXV}}}"
    rf"|(?:{_PREFIXED}|{_NOT_PROSE}(?:{_ALNUM_DIGIT}|{_DIGITS}|{_LONG})){_VALUE_END}))"
)
# Com `=` qualquer valor conta (`password=x`). A detecção casa pelo começo do valor; a redação
# tapa até o fim da linha (valor com espaço, crase ou `|` não vaza o resto).
_EQ_VALUE = rf"(?:\"[^\"\n]{{1,200}}\"|'[^'\n]{{1,200}}'|[^\s`|]{{1,{_MAXV}}})"
# Redação: da chave até o fim da linha, sem cauda (adendo 19h00 "tetos não são bypass").
_REST = rf"[^\n]{{0,{MAX_PRODUTO_CHARS}}}"
# `chave=valor longo`: só com `=` e valor de 16+ caracteres sem espaço ("Chave: código" é negócio).
# Sem prefixo `[\w.-]{0,40}[_.-]` antes de chave/key: não muda o que é achado (o prefixo
# fica fora do `***`) e custava 40 passos por posição numa linha longa.
_LONG_KEY = r"(?<![A-Za-z])(?:chave|key)s?"
_SECRETS = (
    (re.compile(r"://[^/@\s:]{1,512}:[^/@\s]{1,512}@"), "://***@"),  # URL com usuário:senha
    (re.compile(rf"(?i)(?<![\w-])(basic|bearer)\s{{1,10}}[A-Za-z0-9+/=._-]{{8}}{_REST}"), r"\1 ***"),
    (re.compile(rf"(?im)({_SECRET_KEY}[ \t]{{0,10}}=[ \t]{{0,10}}){_EQ_VALUE}{_REST}"), r"\1***"),
    (re.compile(rf"(?im)({_SECRET_KEY}[ \t]{{0,10}}:[ \t]{{0,10}}){_COLON_VALUE}{_REST}"), r"\1***"),
    (re.compile(rf"(?i)(?<![A-Za-z])(authorization\s{{0,10}}[:=]\s{{0,10}}(?:(?:basic|bearer|digest|token)\s{{1,10}})?)\S{_REST}"),
     r"\1***"),
    (re.compile(rf"(?i)({_LONG_KEY}\s{{0,10}}=\s{{0,10}})[A-Za-z0-9+/._~-]{{16}}{_REST}"), r"\1***"),
    # formatos com cara própria, sem chave na frente
    (re.compile(r"(?<![\w-])AKIA[0-9A-Z]{16}(?![\w-])"), "AKIA***"),
    # JWT solto: casa pelo começo (cabeçalho e payload até o teto, ou só o teto), sem exigir o fim.
    (re.compile(rf"(?<![\w-])eyJ(?:[\w-]{{8,{_MAXV}}}\.(?:[\w-]{{8,{_MAXV}}}\.|[\w-]{{{_MAXV}}})|[\w-]{{{_MAXV}}})"
                rf"[\w.-]{{0,{MAX_PRODUTO_CHARS}}}"), "eyJ***"),
    (re.compile(r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----"), "-----BEGIN *** PRIVATE KEY-----"),
)


def looks_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern, _ in _SECRETS)


def redact(text: str) -> str:
    """Troca o valor de credencial por `***` (toda mensagem `produto-*` passa aqui)."""
    for pattern, repl in _SECRETS:
        text = pattern.sub(repl, text)
    return text


def secret_lines(doc: ProductDoc) -> list[int]:
    """Linhas (1-based) em que o detector acha credencial."""
    return [i + 1 for i, text in enumerate(doc.lines) if text and looks_secret(text)]


# --- checagens de erro (validate_knowledge) -----------------------------------


def check(doc: ProductDoc, arch: Path) -> list[Issue]:
    issues: list[Issue] = []
    add = lambda code, line, msg: issues.append(Issue(code, line, msg))  # noqa: E731
    slug = doc.slug
    fm = doc.fm or {}
    if doc.too_big:
        add("produto-bloco-faltando", None, f"arquivo com {doc.too_big} caracteres passa do limite de {MAX_PRODUTO_CHARS}; não conferido")
        return issues
    if doc.fm_error == NOT_UTF8:
        add("produto-bloco-faltando", None, f"{NOT_UTF8}; não conferido")
        return issues

    # frontmatter e ligação com a ficha
    if doc.fm is None and doc.fm_invalid_line:
        add("produto-frontmatter-invalido", doc.fm_invalid_line, f"{doc.fm_error}; produto não conferido")
        for line in secret_lines(doc):  # o resto não é conferido, o segredo sim
            add("produto-segredo", line, "padrão de credencial no texto (valor omitido)")
        return issues
    if doc.fm is None:
        add("produto-bloco-faltando", 1, doc.fm_error or "frontmatter ausente")
    else:
        if doc.fm_str("type") != "product":
            add("produto-bloco-faltando", 1, "frontmatter: `type` deve ser `product`")
        if doc.fm_str("id") != f"product:{slug}":
            add("produto-sem-ficha", 1, f"id `{doc.fm_str('id')}` difere de `product:{slug}` (slug do arquivo)")
        confidence = doc.fm_str("confidence")
        if confidence not in CONFIDENCES:
            add("produto-validacao-invalida", 1, f"confidence `{confidence}` fora de inferred|validated")
    ficha = arch / "services" / f"{slug}.md"
    service = doc.fm_str("service")
    if not ficha.is_file():
        add("produto-sem-ficha", 1, f"ficha `services/{slug}.md` não existe")
    elif doc.fm is not None:
        # ficha ilegível: sem id, segue (o erro sai no `frontmatter_errors` do validate; adendo 20h50)
        ficha_id = str((_frontmatter_or_none(ficha) or {}).get("id") or "").strip()
        if service != f"svc:{slug}":
            add("produto-sem-ficha", 1, f"service `{service}` difere de `svc:{slug}` (slug do arquivo)")
        elif ficha_id and ficha_id != service:
            add("produto-sem-ficha", 1, f"service `{service}` não bate com o id `{ficha_id}` da ficha")

    # blocos: os 7 títulos, nesta ordem; Divergências só entre Dúvidas e Validação
    order = [t for t, _ in doc.h2]
    positions: list[int] = []
    for title in BLOCKS:
        if title not in doc.sections:
            add("produto-bloco-faltando", None, f"falta o bloco `## {title}`")
        else:
            positions.append(order.index(title))
    if positions != sorted(positions):
        add("produto-bloco-faltando", None, "blocos fora da ordem do contrato")
    for title in (*BLOCKS, DIVERGENCIAS):
        if order.count(title) > 1:
            add("produto-bloco-faltando", None, f"bloco `## {title}` repetido")
    if DIVERGENCIAS in doc.sections and {BLOCKS[5], BLOCKS[6]} <= doc.sections.keys():
        d = order.index(DIVERGENCIAS)
        if not order.index(BLOCKS[5]) < d < order.index(BLOCKS[6]):
            add("produto-bloco-faltando", None, f"`## {DIVERGENCIAS}` deve ficar entre Dúvidas e Validação")
    for title, expected in (("Regras de negócio", RULE_HEADERS), ("Dúvidas para produto", DOUBT_HEADERS)):
        table = doc.table(title)
        if table and table.headers != expected:
            add("produto-bloco-faltando", table.line, f"tabela de `{title}` fora do contrato: esperado `| {' | '.join(expected)} |`")
        if table and table.truncated:
            add("produto-bloco-faltando", table.line, f"tabela de `{title}` passa de {MAX_TABLE_ROWS} linhas ({table.truncated} além do limite, não conferidas)")

    # linhas
    validado_por, validado_em = doc.fm_str("validado_por"), doc.fm_str("validado_em")
    seen: dict[str, int] = {}
    for kind, rows in (("regra", doc.rules), ("dúvida", doc.doubts)):
        for row in rows:
            rid = row.cells.get("ID", "").strip()
            if not rid:
                add("produto-id-duplicado", row.line, f"{kind} sem ID")
            elif rid in seen:
                add("produto-id-duplicado", row.line, f"ID `{rid}` repetido (primeiro na linha {seen[rid]})")
            else:
                seen[rid] = row.line
    for row in doc.rules:
        rid = row.cells.get("ID", "").strip() or "?"
        evid = row.cells.get("Evidência", "").strip()
        conf = confianca_of(row.cells.get("Confiança", ""))
        if not evid or conf is None:
            falta = " e ".join(x for x, miss in (("evidência", not evid), ("confiança 🟢/🟡/🔴", conf is None)) if miss)
            add("produto-regra-sem-evidencia", row.line, f"regra `{rid}` sem {falta}")
        val = row.cells.get("Validação", "").strip()
        if val not in VALIDACOES:
            add("produto-validacao-invalida", row.line, f"regra `{rid}`: Validação `{val}` fora de {'|'.join(VALIDACOES)}")
        if val in CONFIRMA and not (validado_por and validado_em):
            add("produto-validado-sem-quem", row.line, f"regra `{rid}` {val} com `validado_por`/`validado_em` vazio no frontmatter")
        if val == "Confirmado" and conf == "🔴":
            add("produto-confianca-incoerente", row.line, f"regra `{rid}` Confirmado com 🔴 (não encontrado)")

    # estado e confidence
    if doc.estado is not None and doc.estado not in ESTADOS:
        add("produto-validacao-invalida", doc.estado_line, f"Estado `{doc.estado}` fora de {'|'.join(ESTADOS)}")
    derived = derived_state(doc)
    if doc.estado == "validado" and derived != "validado":
        add("produto-confianca-incoerente", doc.estado_line, f"Estado validado, mas as linhas dão `{derived}`")
    if fm.get("confidence") == "validated":
        if derived != "validado" or (doc.estado in ESTADOS and doc.estado != "validado"):
            add("produto-confianca-incoerente", 1, f"confidence validated com estado `{state(doc) if doc.estado in ESTADOS else derived}`")
        if not validado_por:
            add("produto-confianca-incoerente", 1, "confidence validated com `validado_por` vazio")

    # segredo: só arquivo:linha, nunca o valor
    for line in secret_lines(doc):
        add("produto-segredo", line, "padrão de credencial no texto (valor omitido)")
    return issues


def produto_dir(arch: Path) -> Path:
    """`docs/produto/` (irmã de `docs/architecture/`)."""
    return arch.parent / "produto"


def all_products(arch: Path) -> list[Path]:
    folder = produto_dir(arch)
    if not folder.is_dir():
        return []
    return [p for p in sorted(folder.glob("*.md")) if not p.name.startswith("_")]


def iter_products(arch: Path) -> list[Path]:
    """Arquivos de produto, no máximo MAX_PRODUCTS (o excesso vira erro no validate)."""
    return all_products(arch)[:MAX_PRODUCTS]


def validate_products(arch: Path, root: Path | None = None) -> list[str]:
    """Erros `produto-*` formatados para o `validate_knowledge` (arquivo:linha — msg)."""
    errs: list[str] = []
    total = len(all_products(arch))
    if total > MAX_PRODUCTS:
        errs.append(f"produto-bloco-faltando: docs/produto/ — {total} arquivos passam do limite de {MAX_PRODUCTS}; só os primeiros foram conferidos")
    for path in iter_products(arch):
        rel = _rel(path, root or arch.parent.parent)
        for issue in check(parse(path), arch):
            where = f"{rel}:{issue.line}" if issue.line else rel
            errs.append(redact(f"{issue.code}: {where} — {issue.msg}"))  # caminho e mensagem: nunca o valor
    return errs


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()
