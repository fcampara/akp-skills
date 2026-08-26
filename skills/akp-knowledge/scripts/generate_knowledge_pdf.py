#!/usr/bin/env python3
"""
Gera PDF da base de conhecimento do contexto (`docs/`) para compartilhamento.

Uso:
  python3 generate_knowledge_pdf.py
  python3 generate_knowledge_pdf.py --mode glossary
  python3 generate_knowledge_pdf.py --mode full --out ../exports/meu.pdf

Dependência: fpdf2  (pip install -r requirements-pdf.txt)
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
except ImportError:
    print(
        "fpdf2 não encontrado. Instale com:\n"
        "  pip install -r requirements-pdf.txt\n"
        "ou: pip install 'fpdf2>=2.7.0'",
        file=sys.stderr,
    )
    sys.exit(1)

from context_root import ContextRootError, architecture_dir, bind_context_root, load_profile

FONT_REGULAR = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
FONT_MONO = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")


DOCS_DIR = ARCH_DIR = DOMAINS_DIR = EXPORTS_DIR = GLOSSARY_DIR = GLOSSARY_MONOLITH = None
PDF_TITLE = "Base de conhecimento"
PDF_SOURCE = "docs/"


def _bind_paths(context: str | None = None) -> Path:
    global DOCS_DIR, ARCH_DIR, DOMAINS_DIR, EXPORTS_DIR, GLOSSARY_DIR, GLOSSARY_MONOLITH
    global PDF_TITLE, PDF_SOURCE
    root = bind_context_root(context)
    DOCS_DIR = root / "docs"
    ARCH_DIR = architecture_dir(root)
    DOMAINS_DIR = DOCS_DIR / "domains"
    EXPORTS_DIR = DOCS_DIR / "exports"
    GLOSSARY_DIR = ARCH_DIR / "glossary"
    GLOSSARY_MONOLITH = ARCH_DIR / "glossary.md"
    profile = load_profile(root)
    PDF_TITLE = profile.get("label") or profile.get("context") or "Base de conhecimento"
    PDF_SOURCE = str(DOCS_DIR)
    return root


try:
    _bind_paths()
except ContextRootError:
    pass


def collect_glossary_sections() -> list[tuple[str, Path]]:
    """Preferência: glossary/**/*.md (exceto _*). Fallback: glossary.md monólito/stub com conteúdo ##."""
    items: list[tuple[str, Path]] = []
    if GLOSSARY_DIR.is_dir():
        files = sorted(
            p
            for p in GLOSSARY_DIR.rglob("*.md")
            if p.name != "_index.md" and not p.name.startswith("_")
        )
        if files:
            index = GLOSSARY_DIR / "_index.md"
            if index.is_file():
                items.append(("Glossário — índice", index))
            for p in files:
                title = p.stem
                try:
                    text = p.read_text(encoding="utf-8")
                    m = re.search(r"^label:\s*(.+)$", text, re.M)
                    if m:
                        title = m.group(1).strip()
                except OSError:
                    pass
                items.append((f"Glossário — {title}", p))
            return items
    if GLOSSARY_MONOLITH.is_file():
        return [("Glossário", GLOSSARY_MONOLITH)]
    return items


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4 :].lstrip("\n")
    return text


def strip_md_noise(text: str) -> str:
    """Remove blocos Mermaid (não renderizáveis) e normaliza HTML leve."""
    text = re.sub(r"```mermaid[\s\S]*?```", "\n[Diagrama Mermaid omitido no PDF — ver markdown fonte]\n", text)
    text = re.sub(r"<br\s*/?>", " / ", text, flags=re.I)
    text = text.replace("**", "").replace("__", "").replace("*", "")
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text


class KnowledgePDF(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4", unit="mm")
        self.set_auto_page_break(auto=True, margin=18)
        if not FONT_REGULAR.is_file():
            raise SystemExit(f"Fonte não encontrada: {FONT_REGULAR}")
        self.add_font("DejaVu", "", str(FONT_REGULAR))
        self.add_font("DejaVu", "B", str(FONT_BOLD if FONT_BOLD.is_file() else FONT_REGULAR))
        if FONT_MONO.is_file():
            self.add_font("DejaVuMono", "", str(FONT_MONO))
        self._has_mono = FONT_MONO.is_file()

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("DejaVu", "", 8)
        self.set_text_color(100, 100, 100)
        self.cell(0, 6, f"{PDF_TITLE} — Base de conhecimento arquitetural", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(200, 200, 200)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)
        self.set_text_color(0, 0, 0)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, f"Página {self.page_no()}/{{nb}}", align="C")
        self.set_text_color(0, 0, 0)

    def cover(self, mode: str) -> None:
        self.add_page()
        self.ln(40)
        self.set_font("DejaVu", "B", 22)
        self.multi_cell(0, 10, PDF_TITLE, align="C")
        self.ln(4)
        self.set_font("DejaVu", "", 14)
        subtitle = (
            "Glossário"
            if mode == "glossary"
            else "Arquitetura, glossário, filas, domínios e integrações"
        )
        self.multi_cell(0, 8, subtitle, align="C")
        self.ln(12)
        self.set_font("DejaVu", "", 11)
        now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
        self.multi_cell(
            0,
            7,
            f"Gerado em: {now}\nFonte: {PDF_SOURCE}\nUso: compartilhamento interno (devs, arquitetura, PO, onboarding)",
            align="C",
        )
        self.ln(20)
        self.set_font("DejaVu", "", 9)
        self.set_text_color(80, 80, 80)
        self.multi_cell(
            0,
            5,
            "Documento gerado automaticamente a partir da documentação viva. "
            "Diagramas Mermaid são omitidos — consulte o markdown em docs/ para o mapa visual.",
            align="C",
        )
        self.set_text_color(0, 0, 0)

    def chapter_title(self, title: str) -> None:
        self.add_page()
        self.set_font("DejaVu", "B", 16)
        self.set_fill_color(20, 50, 90)
        self.set_text_color(255, 255, 255)
        self.cell(0, 10, f"  {title}", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0, 0, 0)
        self.ln(6)

    def _ensure_left(self) -> None:
        self.set_x(self.l_margin)

    def _safe_width(self) -> float:
        return self.w - self.l_margin - self.r_margin

    def render_markdown(self, md: str) -> None:
        md = strip_md_noise(md)
        in_code = False
        code_buf: list[str] = []

        def flush_code() -> None:
            nonlocal code_buf
            if not code_buf:
                return
            self._ensure_left()
            self.set_font("DejaVuMono" if self._has_mono else "DejaVu", "", 8)
            self.set_fill_color(245, 245, 245)
            block = "\n".join(code_buf)
            # quebra linhas muito longas para não estourar a margem
            wrapped: list[str] = []
            for ln in block.splitlines() or [""]:
                while len(ln) > 110:
                    wrapped.append(ln[:110])
                    ln = ln[110:]
                wrapped.append(ln)
            self.multi_cell(self._safe_width(), 4, "\n".join(wrapped), fill=True)
            self.ln(2)
            self.set_font("DejaVu", "", 10)
            code_buf = []

        def write_body(text: str, size: int = 10, style: str = "", h: float = 5) -> None:
            self._ensure_left()
            self.set_font("DejaVu", style, size)
            # evita string vazia / só espaços
            t = text if text.strip() else " "
            try:
                self.multi_cell(self._safe_width(), h, t)
            except Exception:
                # fallback: força quebra artificial
                chunk = 90
                for i in range(0, len(t), chunk):
                    self._ensure_left()
                    self.multi_cell(self._safe_width(), h, t[i : i + chunk])

        for raw in md.splitlines():
            line = raw.rstrip()

            if line.startswith("```"):
                if in_code:
                    flush_code()
                    in_code = False
                else:
                    in_code = True
                    code_buf = []
                continue

            if in_code:
                code_buf.append(line)
                continue

            if not line.strip():
                self.ln(2)
                continue

            if line.lstrip().startswith("|") and re.search(r"\|\s*-+", line):
                continue  # separator row

            if line.lstrip().startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                row = " · ".join(c for c in cells if c)
                write_body(row, size=8, h=4)
                continue

            if line.startswith("# "):
                write_body(line[2:].strip(), size=14, style="B", h=8)
                self.ln(2)
            elif line.startswith("## "):
                write_body(line[3:].strip(), size=12, style="B", h=7)
                self.ln(1)
            elif line.startswith("### "):
                write_body(line[4:].strip(), size=11, style="B", h=6)
            elif line.startswith("> "):
                self.set_text_color(70, 70, 70)
                write_body(line[2:].strip(), size=9, h=5)
                self.set_text_color(0, 0, 0)
            elif re.match(r"^[-*] ", line):
                write_body(f"• {line[2:].strip()}")
            elif re.match(r"^\d+\. ", line):
                write_body(line)
            else:
                write_body(line)

        if in_code:
            flush_code()
        self.set_font("DejaVu", "", 10)

def collect_domain_files() -> list[tuple[str, Path]]:
    items: list[tuple[str, Path]] = []
    if not DOMAINS_DIR.is_dir():
        return items
    for d in sorted(DOMAINS_DIR.iterdir()):
        if not d.is_dir():
            continue
        readme = d / "README.md"
        if readme.is_file():
            items.append((f"Domínio — {d.name}", readme))
    return items


def build_pdf(mode: str, out: Path) -> Path:
    pdf = KnowledgePDF()
    pdf.alias_nb_pages()
    pdf.cover(mode)

    if mode == "glossary":
        sections = collect_glossary_sections()
    else:
        # glossário após system-map (posição equivalente ao monólito antigo)
        sections: list[tuple[str, Path]] = [
            ("Visão geral", ARCH_DIR / "overview.md"),
            ("Contextos delimitados", ARCH_DIR / "bounded-contexts.md"),
            ("Mapa do sistema", ARCH_DIR / "system-map.md"),
        ]
        sections.extend(collect_glossary_sections())
        sections.extend(
            [
                ("Eventos", ARCH_DIR / "events.md"),
                ("Filas e tópicos Pub/Sub", ARCH_DIR / "queues.md"),
                ("Integrações", ARCH_DIR / "integrations.md"),
                ("Dependências", ARCH_DIR / "dependencies.md"),
                ("Fontes", ARCH_DIR / "SOURCES.md"),
            ]
        )
        sections.extend(collect_domain_files())

    for title, path in sections:
        if not path.is_file():
            print(f"aviso: arquivo ausente, pulando: {path}", file=sys.stderr)
            continue
        pdf.chapter_title(title)
        raw = path.read_text(encoding="utf-8")
        pdf.render_markdown(strip_frontmatter(raw))

    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera PDF da base de conhecimento do contexto")
    parser.add_argument(
        "--mode",
        choices=("full", "glossary"),
        default="full",
        help="full = arquitetura+glossário+domínios; glossary = só pasta glossary/",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Caminho do PDF de saída (default: docs/exports/knowledge-YYYYMMDD-mode.pdf)",
    )
    parser.add_argument(
        "--context",
        default=None,
        help="Root do corpus (default: AKP_CONTEXT / registry)",
    )
    args = parser.parse_args()
    try:
        _bind_paths(args.context)
    except ContextRootError as exc:
        print(exc, file=sys.stderr)
        return 2

    stamp = datetime.now().strftime("%Y%m%d")
    out = args.out or (EXPORTS_DIR / f"knowledge-{stamp}-{args.mode}.pdf")
    if not out.is_absolute():
        out = (Path.cwd() / out).resolve()

    path = build_pdf(args.mode, out)
    print(f"PDF gerado: {path}")
    print(f"Tamanho: {path.stat().st_size / 1024:.1f} KiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
