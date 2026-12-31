"""Resumo e recusa de formato do produto_doc.py para cada .md de paridade (viewer × python).

Uso (na raiz do akp-skills):
  python -I packages/viewer/src/data/fixtures/paridade/gerar_esperado.py \
    skills/akp-knowledge/scripts packages/viewer/src/data/fixtures/paridade \
    packages/viewer/src/data/fixtures/paridade/esperado.json

`formato_ok` = o `check` de lá não acusa formato (`produto-frontmatter-invalido`, ou
`produto-bloco-faltando` fora da linha 1 do frontmatter e fora do aviso de tabela cortada): é
quando a aba Produto mostra os blocos; senão, o fallback com o documento inteiro.
`_datas` = veredito do construtor de data de lá para cada valor de `datas.json` (dataImpossivelPy).
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 4:
    sys.exit("uso: python -I gerar_esperado.py <pasta-dos-scripts> <pasta-dos-md> <saida.json>")
scripts, pasta, saida = (Path(a) for a in sys.argv[1:4])
sys.path.insert(0, str(scripts))
import produto_doc  # noqa: E402


def formato_ok(doc, arch: Path) -> bool:
    if doc.too_big:
        return False
    return not any(
        i.code == "produto-frontmatter-invalido"
        or (i.code == "produto-bloco-faltando" and i.line != 1 and "passa de " not in i.msg)
        for i in produto_doc.check(doc, arch)
    )


ref = scripts / "produto_doc.py"
# Bytes do disco com quebras em LF (o checkout no Windows pode trazer CRLF).
sha = hashlib.sha256(ref.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
out = {
    "_origem": "produto_doc.summary + check (gerar_esperado.py nesta pasta); não editar à mão; "
    f"produto_doc.py sha256 {sha}"
}
with tempfile.TemporaryDirectory() as tmp:
    for md in sorted(pasta.glob("*.md")):
        doc = produto_doc.parse(md)
        out[md.stem] = {**produto_doc.summary(doc), "formato_ok": formato_ok(doc, Path(tmp))}


def data_impossivel(valor: str) -> bool:
    """Veredito do `dataImpossivelPy` do viewer: o construtor de lá recusa o valor sem aspas."""
    try:
        produto_doc.load_yaml(f"v: {valor}")
    except produto_doc.FrontmatterInvalido:
        return True
    return False


datas = json.loads((pasta / "datas.json").read_text(encoding="utf-8"))
out["_datas"] = {v: data_impossivel(v) for v in datas}
Path(saida).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
print(len(out) - 2, "casos e", len(datas), "datas ->", saida)
