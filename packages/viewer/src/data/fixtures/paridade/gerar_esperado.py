"""Resumo e recusa de formato do produto_doc.py para cada .md de paridade (viewer × python).

Uso (na raiz do akp-skills):
  python -I packages/viewer/src/data/fixtures/paridade/gerar_esperado.py \
    skills/akp-knowledge/scripts packages/viewer/src/data/fixtures/paridade \
    packages/viewer/src/data/fixtures/paridade/esperado.json

`formato_ok` = o `check` de lá não acusa formato (`produto-bloco-faltando` fora da linha 1 do
frontmatter e fora do aviso de tabela cortada): é quando a aba Produto mostra os blocos; senão,
o fallback com o documento inteiro.
"""
import json
import sys
import tempfile
from pathlib import Path

scripts, pasta, saida = (Path(a) for a in sys.argv[1:4])
sys.path.insert(0, str(scripts))
import produto_doc  # noqa: E402


def formato_ok(doc, arch: Path) -> bool:
    if doc.too_big:
        return False
    return not any(
        i.code == "produto-bloco-faltando" and i.line != 1 and "passa de " not in i.msg
        for i in produto_doc.check(doc, arch)
    )


out = {"_origem": "produto_doc.summary + check (gerar_esperado.py nesta pasta); não editar à mão"}
with tempfile.TemporaryDirectory() as tmp:
    for md in sorted(pasta.glob("*.md")):
        doc = produto_doc.parse(md)
        out[md.stem] = {**produto_doc.summary(doc), "formato_ok": formato_ok(doc, Path(tmp))}
Path(saida).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
print(len(out) - 1, "casos ->", saida)
