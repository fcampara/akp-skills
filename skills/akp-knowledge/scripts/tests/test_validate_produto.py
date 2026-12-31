"""Erros `produto-*` do validate_knowledge (contrato AKP-ABA-PRODUTO §2)."""
from __future__ import annotations

import re
import shutil
import sys
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import produto_doc as pd  # noqa: E402
import validate_knowledge as vk  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
MINI = FIXTURES / "mini_docs"
INVALID = FIXTURES / "produto_invalido"
TEMPLATE = SCRIPTS.parents[1] / "akp-analyse" / "produto-template.md"


def _context(tmp_path: Path, fixture: str | None = None, slug: str = "alpha") -> Path:
    root = tmp_path / "ctx"
    shutil.copytree(MINI, root / "docs")
    if fixture:
        (root / "docs" / "produto" / "alpha.md").unlink()
        shutil.copy(INVALID / fixture, root / "docs" / "produto" / f"{slug}.md")
    return root


def _codes(root: Path) -> set[str]:
    arch = root / "docs" / "architecture"
    return {e.split(":", 1)[0] for e in pd.validate_products(arch, root)}


def test_valid_product_passes_and_is_listed(tmp_path: Path) -> None:
    root = _context(tmp_path)
    arch = root / "docs" / "architecture"
    assert pd.validate_products(arch, root) == []
    assert root / "docs" / "produto" / "alpha.md" in vk.iter_entity_mds(arch)
    doc = pd.parse(root / "docs" / "produto" / "alpha.md")
    assert pd.summary(doc) == {"validacao": "inferido", "regras": 2, "confirmadas": 0, "duvidas": 1, "divergencias": 0}


def test_validate_main_ok_with_product(tmp_path: Path, monkeypatch, capsys) -> None:
    root = _context(tmp_path)
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    assert vk.main() == 0
    assert "produto-" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("fixture", "slug", "code"),
    [
        ("bloco-faltando.md", "alpha", "produto-bloco-faltando"),
        ("sem-ficha.md", "beta", "produto-sem-ficha"),
        ("regra-sem-evidencia.md", "alpha", "produto-regra-sem-evidencia"),
        ("id-duplicado.md", "alpha", "produto-id-duplicado"),
        ("validacao-invalida.md", "alpha", "produto-validacao-invalida"),
        ("validado-sem-quem.md", "alpha", "produto-validado-sem-quem"),
        ("confianca-incoerente.md", "alpha", "produto-confianca-incoerente"),
        ("confianca-incoerente-vermelho.md", "alpha", "produto-confianca-incoerente"),
    ],
)
def test_each_error_code(tmp_path: Path, fixture: str, slug: str, code: str) -> None:
    assert _codes(_context(tmp_path, fixture, slug)) == {code}


def test_error_fails_validate_main(tmp_path: Path, monkeypatch, capsys) -> None:
    root = _context(tmp_path, "id-duplicado.md")
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    assert vk.main() == 1
    err = capsys.readouterr().err
    assert re.search(r"ERROR: produto-id-duplicado: docs/produto/alpha\.md:\d+ — ID `RALPHA-01` repetido", err)


def test_slug_mismatch_with_ficha_is_sem_ficha(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    path.write_text(path.read_text(encoding="utf-8").replace("service: svc:alpha", "service: svc:outro"), encoding="utf-8")
    assert _codes(root) == {"produto-sem-ficha"}


def test_blocks_out_of_order(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    text = path.read_text(encoding="utf-8")
    quem = text[text.index("## Quem usa") : text.index("## O que atende")]
    text = text.replace(quem, "")
    text = text.replace("## Validação", quem + "## Validação")
    path.write_text(text, encoding="utf-8")
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert [e for e in errs if "fora da ordem" in e]
    assert {e.split(":", 1)[0] for e in errs} == {"produto-bloco-faltando"}


def test_estado_typed_must_be_known(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    path.write_text(path.read_text(encoding="utf-8").replace("- Estado: inferido", "- Estado: aprovado"), encoding="utf-8")
    assert _codes(root) == {"produto-validacao-invalida"}


def test_typed_estado_validado_must_match_rows(tmp_path: Path) -> None:
    """`Estado: validado` digitado com linhas que derivam `inferido` (o viewer usa o digitado)."""
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    path.write_text(path.read_text(encoding="utf-8").replace("- Estado: inferido", "- Estado: validado"), encoding="utf-8")
    assert pd.derived_state(pd.parse(path)) == "inferido"
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert [e.split(":", 1)[0] for e in errs] == ["produto-confianca-incoerente"]
    assert "produto/alpha.md:51" in errs[0]


def test_secret_reports_line_without_value(tmp_path: Path, monkeypatch, capsys) -> None:
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    gerado = uuid.uuid4().hex
    text = path.read_text(encoding="utf-8") + f"- Comentários: acesso de teste pass{'word'}={gerado}\n"
    path.write_text(text, encoding="utf-8")
    line = len(text.splitlines())
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    assert vk.main() == 1
    err = capsys.readouterr().err
    assert f"produto-segredo: docs/produto/alpha.md:{line}" in err
    assert gerado not in err


@pytest.mark.parametrize(
    "linha",
    [
        "- Passageiro: pessoa que viaja.",
        "- Passagem: bilhete comprado.",
        "- Tokenização: o cartão vira um código.",
        "- Secretaria: área que recebe o aviso.",
        "- Senhorio: dono do imóvel.",
        "- Autorização: o banco aprova o pagamento.",
        "- Chave: código curto da reserva.",
        "- Regra: chave=ABC123 (curta, não é credencial).",
        "- Cor: \x1b[31mvermelho\x1b[0m",  # ANSI não é credencial
        # palavra inteira com `:` e valor de negócio (parecer E1+E2 rodada 2, Correção)
        "- Tok" + "en: código temporário que substitui o cartão.",
        "- Pass" + "word: campo obrigatório no login.",
        "- Sec" + "ret: nome do cofre.",
        "- Boarding pa" + "ss: documento de embarque.",
        "- Tok" + "en: expira em 30 min",
        "- Sen" + "ha: mínimo 8 caracteres.",
        # sufixo sem fronteira: o lookbehind protege (mutante P1)
        "- Compa" + "ss: norte",
        "- Bypa" + "ss: regra",
        "- BYPA" + "SS: regra",
        "- Regra: passageiros=3",
        "- Regra: bypa" + "ss=sim no fluxo legado.",
    ],
)
def test_secret_detector_is_whole_word(tmp_path: Path, linha: str) -> None:
    """Palavra que só começa com pass/token/secret não é credencial (texto de negócio)."""
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_text(path.read_text(encoding="utf-8").replace("## O que atende", f"{linha}\n\n## O que atende"), encoding="utf-8")
    assert pd.validate_products(root / "docs" / "architecture", root) == []


@pytest.mark.parametrize(
    "molde",
    [
        "pass" + "word={v}",
        "api_" + "key: {v}",
        "access_" + "token={v}",
        "Authorization: Bearer {v}",
        "Authorization: {v}",
        "authorization = Digest {v}",
        "Sen" + "ha: {v}",
        "sen" + "ha_admin={v}",
        "cha" + "ve={v}",
        "client_" + "key = {v}",
        "https://leitor:{v}@exemplo.invalid/x",
        # camelCase e colada (parecer E1+E2 rodada 2, Segurança)
        "access" + "Token={v}",
        "client" + "Secret: {v}",
        "db" + "Password={v}",
        "secret" + "Key={v}",
        "token" + "Value={v}",
        "API" + "TOKEN={v}",
        "DB_PASS" + "WORD={v}",
        "x-api-" + "key={v}",
        "pass" + "wd={v}",
        "sen" + "ha={v}",
        # marcação e JSON
        "**tok" + "en**: {v}",
        "`tok" + "en`: {v}",
        '"pass' + 'word": "{v}"',
        "| R9 | Tok" + "en: {v} |",
    ],
)
def test_secret_formats_are_detected_and_omitted(tmp_path: Path, molde: str) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    gerado = uuid.uuid4().hex
    path.write_text(path.read_text(encoding="utf-8") + f"- Comentários: {molde.format(v=gerado)}\n", encoding="utf-8")
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert {e.split(":", 1)[0] for e in errs} == {"produto-segredo"}
    assert not any(gerado in e for e in errs)


def test_secret_in_fields_never_printed(tmp_path: Path, monkeypatch, capsys) -> None:
    """Credencial em `id`, `confidence`, `service`, ID e Validação da regra: as outras
    mensagens `produto-*` citam esses valores, e nenhuma pode imprimir o segredo."""
    root = _context(tmp_path)
    path = _alpha(root)
    gerado = uuid.uuid4().hex
    cred = "tok" + f"en={gerado}"
    text = path.read_text(encoding="utf-8")
    text = text.replace("id: product:alpha", f'id: "product:alpha {cred}"')
    text = text.replace("confidence: inferred", f'confidence: "{cred}"')
    text = text.replace("service: svc:alpha", f'service: "svc:alpha {cred}"')
    text = text.replace("| RALPHA-01 |", f"| RALPHA-01 {cred} |")
    text = text.replace("orders.created` | 🟢 | Inferido |", f"orders.created` | 🟢 | {cred} |")
    path.write_text(text, encoding="utf-8")
    errs = pd.validate_products(root / "docs" / "architecture", root)
    codes = {e.split(":", 1)[0] for e in errs}
    assert {"produto-segredo", "produto-sem-ficha", "produto-validacao-invalida"} <= codes
    assert not any(gerado in e for e in errs)
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    assert vk.main() == 1
    assert gerado not in capsys.readouterr().err


def test_redact_keeps_key_and_hides_value() -> None:
    gerado = uuid.uuid4().hex
    out = pd.redact(f"regra `R1 sec" + f"ret={gerado}` e Bearer {gerado}")
    assert gerado not in out and "***" in out


@pytest.mark.parametrize(
    "linha",
    ["tok" + "en=abc12345", "pass" + "word: abc12345", "pass" + "word=minhasenha",
     "access_" + "token=abc", "api_" + "key: 3f9a8c7d6e5b4a3f", "x-api-" + "key: AbCdEf12",
     "tok" + "en: abc12345 vai no header"],
)
def test_short_secret_lines_are_detected(linha: str) -> None:
    """Valor curto com `=`, com dígito ou fechando a linha conta (mutante P19: linha curta)."""
    assert pd.looks_secret(linha)


# CONTRATO §2, adendo "Valor após a chave" (18/12 16h10): cada linha da tabela é um caso.
CONTRATO_ACEITA = [
    "Tok" + "en: opcional", "Pass" + "word: required", "Sen" + "ha: confidencial", "Tok" + "en: obrigatorio",
    "Passageiro: nome", "Passagem: trecho", "Boarding pa" + "ss: documento",
    "Sen" + "ha: abcdefgh",  # custo aceito no contrato
]
CONTRATO_REJEITA = [
    "Tok" + "en: abc12345", "Sen" + "ha: 'abcdefgh'", "api_" + "key: abcdefghijklmnop", "tok" + "en=opcional",
    "access" + "Token=xyz", "client" + "Secret: 1a2b", "Tok" + "en: eyJ" + "hbGciOiJIUzI1NiJ9",
    "Authorization: Bearer abcdef", "https://user:" + "senha@host",
]


@pytest.mark.parametrize("linha", CONTRATO_ACEITA)
def test_contract_value_rule_accepts(linha: str) -> None:
    assert not pd.looks_secret(linha)
    assert not pd.looks_secret(f"| R1 | {linha} |")


@pytest.mark.parametrize("linha", CONTRATO_REJEITA)
def test_contract_value_rule_rejects_without_echo(tmp_path: Path, linha: str) -> None:
    assert pd.looks_secret(linha)
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_text(path.read_text(encoding="utf-8") + f"- Comentários: {linha}\n", encoding="utf-8")
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert {e.split(":", 1)[0] for e in errs} == {"produto-segredo"}
    valor = linha.rsplit(":", 1)[-1].rsplit("=", 1)[-1].strip(" '@host").split()[-1]
    assert not any(valor in e for e in errs)


@pytest.mark.parametrize("prefixo", ["eyJ", "ghp_", "glpat-", "sk-", "AKIA", "xoxb-"])
def test_known_credential_prefix_counts_after_colon(prefixo: str) -> None:
    assert pd.looks_secret("tok" + f"en: {prefixo}abcdefgh")
    assert not pd.looks_secret("tok" + "en: abcdefgh")


# Adendo 18/12 16h45: prefixo do Slack só na forma xox[abeprs]-.
@pytest.mark.parametrize("valor", ["xoxz-abcdefgh", "xox-abcdefgh", "xoxbabcdefgh"])
def test_slack_prefix_only_in_slack_form(valor: str) -> None:
    assert not pd.looks_secret("tok" + f"en: {valor}")


@pytest.mark.parametrize("linha", ["Tok" + "en: 'abc'", "Sen" + "ha: 12345"])
def test_contract_minimums_pass(linha: str) -> None:
    assert not pd.looks_secret(linha)


# Leitura de "tem dígito" (adendo 16h10): letra e dígito com 4+, ou só dígitos/símbolos com 6+;
# número curto de prosa ("30 min", "2FA") passa. Crase conta como aspas (8+ dentro).
@pytest.mark.parametrize("linha", ["Sen" + "ha: 123456", "Sen" + "ha: 12345678", "Sen" + "ha: `abcdefgh`",
                                   "Tok" + "en: `abcdefgh` no header", "Tok" + "en: a1b2"])
def test_colon_value_with_digits_or_backticks_is_detected(linha: str) -> None:
    assert pd.looks_secret(linha)


@pytest.mark.parametrize("linha", ["Tok" + "en: 30 min de validade", "Tok" + "en: 2FA no app", "Sen" + "ha: 6 dígitos",
                                   "Sen" + "ha: `curta`", "Tok" + "en: 12345 tentativas",
                                   "Tok" + "en: v1234ção"])  # valor não pode ser cortado no acento
def test_colon_short_numbers_in_prose_are_not_detected(linha: str) -> None:
    assert not pd.looks_secret(linha)


def test_secret_shapes_without_key_are_detected() -> None:
    gerado = uuid.uuid4().hex.upper()
    for linha in (f"AKIA{gerado[:16]}", f"eyJ{gerado[:10]}.{gerado[10:20]}.{gerado[20:]}",
                  "-----BEGIN RSA PRIV" + "ATE KEY-----"):
        assert pd.looks_secret(linha)
        assert "***" in pd.redact(linha) and gerado[:16] not in pd.redact(linha)


def test_redact_hides_whole_value_with_quotes_or_spaces() -> None:
    gerado = uuid.uuid4().hex
    for linha in (f'pass' + f'word: "frase {gerado} longa"', f"pass" + f"word = abc {gerado} x", f"| a | tok" + f"en={gerado} b | c |"):
        out = pd.redact(linha)
        assert gerado not in out and "***" in out
    assert pd.redact(f"| a | tok" + f"en={gerado} b | c |") == "| a | tok" + "en=***"  # até o fim da linha (19h00)


def test_redact_keeps_scheme_of_authorization_header() -> None:
    gerado = uuid.uuid4().hex
    out = pd.redact(f"Authorization: Bearer {gerado}")
    assert gerado not in out and out.startswith("Authorization: Bearer ")


def test_secret_regex_is_linear_on_long_lines() -> None:
    """Linha enorme sem credencial (entrada externa): o detector termina rápido."""
    import time

    for linha in ("chave" * 60_000, "a_" * 120_000 + "=", "Authorization:" + " " * 200_000,
                  "tok" + "en:" + "a" * 200_000 + "ó", "aT" * 150_000 + "oken", "TOK" + "EN" * 60_000,
                  "tok" + "en" + "_a" * 100_000 + ":", '"' + "tok" + "en:" * 50_000):
        inicio = time.perf_counter()
        pd.looks_secret(linha)
        assert time.perf_counter() - inicio < 1.0


# --- Robustez do parser (entrada externa) ---


@pytest.mark.parametrize(
    ("linha", "titulo"),
    [("## Quem usa", "Quem usa"), ("## Quem usa ##", "Quem usa"), ("##\tQuem usa", "Quem usa"),
     ("### Quem usa", None), ("##Quem usa", None), ("##   ", None), ("# Quem usa", None)],
)
def test_h2_title(linha: str, titulo: str | None) -> None:
    assert pd.h2_title(linha) == titulo


def test_long_lines_parse_fast(tmp_path: Path) -> None:
    """Linha `## a` + espaços + `x` (regex antiga era cúbica) e separador de tabela longo."""
    import time

    root = _context(tmp_path)
    path = _alpha(root)
    n = 20_000
    text = path.read_text(encoding="utf-8")
    text = text.replace("## O que não faz", "## a" + " " * n + "x\n\n## O que não faz")
    text = text.replace("|---|---|---|---|---|", "|---" + " " * n + "x")
    text += "- Comentários: token_" + "a" * n + "\n" + "://a:" + "b/" * (n // 2) + "\n"
    path.write_text(text, encoding="utf-8")
    start = time.perf_counter()
    doc = pd.parse(path)
    pd.check(doc, root / "docs" / "architecture")
    assert time.perf_counter() - start < 2.0
    assert ("a" + " " * n + "x").strip() in [t for t, _ in doc.h2]


def test_is_separator() -> None:
    assert pd.is_separator("|---|:---:|---:|")
    assert pd.is_separator("--- | ---")
    assert not pd.is_separator("| a | b |")
    assert not pd.is_separator("|--|")


def test_not_utf8_is_one_error(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_bytes(path.read_text(encoding="utf-8").encode("latin-1", errors="replace"))
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert len(errs) == 1 and errs[0].startswith("produto-bloco-faltando:") and "UTF-8" in errs[0]


def test_file_over_byte_ceiling_is_not_read(tmp_path: Path, monkeypatch) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    monkeypatch.setattr(pd, "MAX_PRODUTO_CHARS", 100)
    path.write_text("x" * 401, encoding="utf-8")
    monkeypatch.setattr(Path, "read_bytes", lambda self: pytest.fail("leu arquivo acima do teto"))
    assert pd.parse(path).too_big == 401


def test_estado_with_bold_label(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_text(path.read_text(encoding="utf-8").replace("- Estado: inferido", "- **Estado**: parcial"), encoding="utf-8")
    assert pd.parse(path).estado == "parcial"


def test_fm_str_ignores_non_scalar(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_text(path.read_text(encoding="utf-8").replace('validado_por: ""', "validado_por: [a, b]"), encoding="utf-8")
    assert pd.parse(path).fm_str("validado_por") == ""


@pytest.mark.parametrize(
    ("validacoes", "validado_por", "esperado"),
    [
        (("Inferido", "Inferido"), "", "inferido"),
        (("Confirmado", "Inferido"), "Produto", "parcial"),
        (("Corrigido", "Obsoleta"), "Produto", "validado"),
        (("Confirmado", "Confirmado"), "", "parcial"),
    ],
)
def test_derived_state(tmp_path: Path, validacoes, validado_por: str, esperado: str) -> None:
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    text = path.read_text(encoding="utf-8").replace('validado_por: ""', f'validado_por: "{validado_por}"')
    rows = [l for l in text.splitlines() if l.startswith("| RALPHA-")]
    for row, val in zip(rows, validacoes):
        text = text.replace(row, row.replace("| Inferido |", f"| {val} |"))
    text = text.replace("- Estado: inferido\n", "")
    path.write_text(text, encoding="utf-8")
    assert pd.derived_state(pd.parse(path)) == esperado


def test_engine_template_skeleton_matches_contract(tmp_path: Path) -> None:
    """O molde do akp-analyse tem os 7 blocos e as tabelas que o validador espera."""
    body = TEMPLATE.read_text(encoding="utf-8")
    skeleton = body.split("```markdown\n", 1)[1].split("\n```", 1)[0]
    path = tmp_path / "produto" / "x.md"
    path.parent.mkdir()
    path.write_text(skeleton + "\n", encoding="utf-8")
    doc = pd.parse(path)
    assert [t for t, _ in doc.h2] == list(pd.BLOCKS)
    assert doc.table("Regras de negócio").headers == pd.RULE_HEADERS
    assert doc.table("Dúvidas para produto").headers == pd.DOUBT_HEADERS
    assert doc.estado == "inferido"
    assert pd.secret_lines(doc) == []


def test_spec_example_shape_is_valid(tmp_path: Path) -> None:
    """Molde da spec §9 (IDs `R1`, Estado com texto depois) só como fixture de teste."""
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace("RALPHA-01", "R1").replace("RALPHA-02", "R2").replace("DALPHA-01", "D1")
    text = text.replace("- Estado: inferido\n- Validado por:\n- Validado em:\n", "- Estado: inferido (nenhuma linha confirmada).\n- Última rodada: ainda não validado.\n")
    text = text.replace("## Validação", "Ver também: conceitos do domínio.\n\n## Validação")
    path.write_text(text, encoding="utf-8")
    assert pd.validate_products(root / "docs" / "architecture", root) == []


# --- Tetos de entrada externa (tamanho, linhas, arquivos, blocos repetidos) ---


def _alpha(root: Path) -> Path:
    return root / "docs" / "produto" / "alpha.md"


def test_file_over_size_ceiling_is_error_and_not_parsed(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_text(path.read_text(encoding="utf-8") + "x" * (pd.MAX_PRODUTO_CHARS + 1), encoding="utf-8")
    doc = pd.parse(path)
    assert doc.too_big > pd.MAX_PRODUTO_CHARS and doc.lines == []
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert len(errs) == 1 and errs[0].startswith("produto-bloco-faltando:") and "limite" in errs[0]


def test_file_at_size_ceiling_is_parsed(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    text = path.read_text(encoding="utf-8")
    path.write_text(text + "\n" * (pd.MAX_PRODUTO_CHARS - len(text)), encoding="utf-8")
    assert pd.parse(path).too_big == 0
    assert pd.validate_products(root / "docs" / "architecture", root) == []


def _rules_rows(n: int) -> str:
    return "".join(f"| RALPHA-{i:04d} | Regra {i}. | 🟢 `src/a.ts:{i}` | 🟢 | Inferido |\n" for i in range(1, n + 1))


def _with_rules(root: Path, n: int) -> None:
    path = _alpha(root)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    header = next(i for i, l in enumerate(lines) if l.startswith("| ID | Regra |"))
    end = header + 2
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    lines[header + 2 : end] = [_rules_rows(n)]
    path.write_text("".join(lines), encoding="utf-8")


def test_table_at_row_ceiling_is_valid(tmp_path: Path) -> None:
    root = _context(tmp_path)
    _with_rules(root, pd.MAX_TABLE_ROWS)
    assert pd.validate_products(root / "docs" / "architecture", root) == []
    assert len(pd.parse(_alpha(root)).rules) == pd.MAX_TABLE_ROWS


def test_table_over_row_ceiling_is_error(tmp_path: Path) -> None:
    root = _context(tmp_path)
    _with_rules(root, pd.MAX_TABLE_ROWS + 3)
    doc = pd.parse(_alpha(root))
    assert len(doc.rules) == pd.MAX_TABLE_ROWS
    assert doc.table("Regras de negócio").truncated == 3
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert any(e.startswith("produto-bloco-faltando:") and "3 além do limite" in e for e in errs)


def test_products_over_count_ceiling_is_error(tmp_path: Path, monkeypatch) -> None:
    root = _context(tmp_path)
    arch = root / "docs" / "architecture"
    monkeypatch.setattr(pd, "MAX_PRODUCTS", 1)
    shutil.copy(_alpha(root), root / "docs" / "produto" / "zeta.md")
    assert pd.iter_products(arch) == [_alpha(root)]
    errs = pd.validate_products(arch, root)
    assert errs[0].startswith("produto-bloco-faltando: docs/produto/") and "2 arquivos" in errs[0]
    monkeypatch.setattr(pd, "MAX_PRODUCTS", 2)
    assert len(pd.iter_products(arch)) == 2
    assert not any("arquivos passam" in e for e in pd.validate_products(arch, root))


def test_repeated_block_is_error(tmp_path: Path) -> None:
    root = _context(tmp_path)
    path = _alpha(root)
    path.write_text(path.read_text(encoding="utf-8").replace("## Validação", "## Quem usa\n\nDe novo.\n\n## Validação"), encoding="utf-8")
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert any("`## Quem usa` repetido" in e for e in errs)
