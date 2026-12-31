"""Detector de segredo do `produto_doc` (CONTRATO AKP-ABA-PRODUTO §2, adendos de 18/12).

Cada linha das tabelas do contrato vira um caso. Valores fictícios; chaves montadas por
concatenação para o próprio teste não parecer credencial.
"""
from __future__ import annotations

import shutil
import sys
import time
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import produto_doc as pd  # noqa: E402

MINI = Path(__file__).parent / "fixtures" / "mini_docs"

TOK = "Tok" + "en"
SEN = "Sen" + "ha"
PAS = "Pass" + "word"
SEC = "Sec" + "ret"


def _context(tmp_path: Path) -> Path:
    root = tmp_path / "ctx"
    shutil.copytree(MINI, root / "docs")
    return root


def _errors_for(tmp_path: Path, linha: str) -> tuple[list[str], int]:
    """Põe a linha no fim do produto `alpha` e devolve (erros do validate, número da linha)."""
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    text = path.read_text(encoding="utf-8") + f"- Comentários: {linha}\n"
    path.write_text(text, encoding="utf-8")
    return pd.validate_products(root / "docs" / "architecture", root), len(text.splitlines())


# --- adendo 17h20 "Alfabeto do valor" (tabela 5×5) ---
ACEITA_17H20 = [
    f"{TOK}: R$10 por mês",
    f"{SEN}: R$ 1.000,00 de multa",
    f"{SEN}: 2FA via app",
    f"{TOK}: abc!",
    f"{PAS}: (ver cofre)",
]
REJEITA_17H20 = [
    (f"{SEN}: Xxxx@1234!", "Xxxx@1234!"),
    (f"{TOK}: a$b1c2d3", "a$b1c2d3"),
    (f"{SEN}: p@ss#w0rd", "p@ss#w0rd"),
    (f"{TOK}: $ecret9", "$ecret9"),
    (f"{SEN}: 'Xxxx@1234!'", "Xxxx@1234!"),
]

# --- adendo 17h35 "Prosa técnica e regex" (tabela 6×6) ---
ACEITA_17H35 = [
    f"{TOK}: OAuth2 via Keycloak",
    f"{SEN}: SHA256 no banco",
    f"{TOK}: 2025-01-01 expira",
    f"{SEN}: 10.000 por dia",
    f"{TOK}: 14:30 renova",
    f"{SEN}: RFC6749 descreve",
]
REJEITA_17H35 = [
    (f"{TOK}: ABC123", "ABC123"),
    (f"{SEN}: Sha256x9", "Sha256x9"),
    (f"{TOK}: 20250101ab", "20250101ab"),
    (f"{SEN}: 1000000", "1000000"),
    (f"{TOK}: eyJ" + "hbGciOiJIUzI1NiJ9.x", "hbGciOiJIUzI1NiJ9"),
    (f"{SEC}: base64abc1", "base64abc1"),
]

# --- adendo 16h10 "Valor após a chave", opção A (tabela 7×7) ---
ACEITA_16H10 = [
    f"{TOK}: opcional", f"{PAS}: required", f"{SEN}: confidencial", f"{TOK}: obrigatorio",
    "Passageiro: nome", "Passagem: trecho", "Boarding pa" + "ss: documento",
    f"{SEN}: abcdefgh",  # custo aceito no contrato
]
REJEITA_16H10 = [
    (f"{TOK}: abc12345", "abc12345"),
    (f"{SEN}: 'abcdefgh'", "abcdefgh"),
    ("api_" + "key: abcdefghijklmnop", "abcdefghijklmnop"),
    ("tok" + "en=opcional", "opcional"),
    ("access" + "Token=xyz", "xyz"),
    ("client" + "Secret: 1a2b", "1a2b"),
    (f"{TOK}: eyJ" + "hbGciOiJIUzI1NiJ9", "hbGciOiJIUzI1NiJ9"),
    ("Authorization: Bearer abcdef", "abcdef"),
    ("https://user:" + "senha@host", "senha"),
]

# --- adendo 16h45 "Mínimos" ---
ACEITA_16H45 = [f"{TOK}: 'abc'", f"{TOK}: 2FA", f"{SEN}: 1234", f"{SEN}: 12345", f"{TOK}: 30 min",
                "tok" + "en: xoxz-abcdefgh", "tok" + "en: xox-abcdefgh"]
REJEITA_16H45 = [(f"{TOK}: a1b2", "a1b2"), (f"{SEN}: 123456", "123456"), ("tok" + "en: xoxb-abcdefgh", "abcdefgh")]

# --- parecer E1+E2 r4: obrigatórios de Segurança, aspas na frente, mutantes e chaves sem teste ---
REJEITA_PARECER = [
    (f"{SEN}: Xxxx@1234!", "Xxxx@1234!"),
    (f"{PAS}: abc#123$x", "abc#123$x"),
    ('"pass' + 'word": "abc123"', "abc123"),  # JSON: aspas antes do valor
    ("sen" + "ha: '1234567'", "1234567"),
    (f"{TOK}: `abc123`", "abc123"),
    ("| R1 | tok" + "en: abc12345|", "abc12345"),  # M12: valor colado na barra da célula
    ("credencial=abc", "abc"),  # M17
    ("credenciais: abc12345", "abc12345"),
    ("pass" + "wd: abc12345", "abc12345"),
    ("db_pass" + "wd=xyz", "xyz"),
]
ACEITA_PARECER = [
    f'{TOK}: "abc"',  # M9: entre aspas só com 8+
    "chave=ABCDEFGH1234",  # M15: `chave=` só com 16+
    "eyJabcdefgh.abcdefgh",  # M18: JWT sem chave precisa das três partes
]

# Exatidão das isenções: só o termo inteiro, só número com separador, só moeda de verdade.
REJEITA_ISENCAO = [
    (f"{TOK}: OAuth2x", "OAuth2x"),
    (f"{SEN}: 10.000x", "10.000x"),
    (f"{TOK}: R$abc123", "R$abc123"),
    (f"{TOK}: RFCx6749", "RFCx6749"),
    (f"{TOK}: abc12345.", "abc12345"),  # `.`, `,` e `;` no fim não fazem parte do valor
    (f"{SEN}: 123456;", "123456"),
]
ACEITA_ISENCAO = [f"{TOK}: TLS1.2.", f"{TOK}: utf-8", f"{TOK}: 01/02/2025", f"{TOK}: rfc7519", f"{SEN}: 1.000,00"]

ACEITA = ACEITA_17H20 + ACEITA_17H35 + ACEITA_16H10 + ACEITA_16H45 + ACEITA_PARECER + ACEITA_ISENCAO
REJEITA = REJEITA_17H20 + REJEITA_17H35 + REJEITA_16H10 + REJEITA_16H45 + REJEITA_PARECER + REJEITA_ISENCAO


@pytest.mark.parametrize("linha", ACEITA)
def test_contract_accept_rows_are_not_secret(linha: str) -> None:
    assert not pd.looks_secret(linha)
    assert not pd.looks_secret(f"| R1 | {linha} |")
    assert pd.redact(linha) == linha


@pytest.mark.parametrize(("linha", "valor"), REJEITA)
def test_contract_reject_rows_are_secret_and_never_echoed(tmp_path: Path, linha: str, valor: str) -> None:
    """Tabela explícita (linha, valor): o erro aponta só arquivo:linha e o valor não aparece."""
    assert pd.looks_secret(linha)
    assert valor not in pd.redact(linha) and "***" in pd.redact(linha)
    errs, numero = _errors_for(tmp_path, linha)
    assert [e.split(":", 1)[0] for e in errs] == ["produto-segredo"]
    assert f"docs/produto/alpha.md:{numero}" in errs[0]
    assert valor not in errs[0]
    assert linha not in errs[0]


def test_generated_values_are_never_echoed(tmp_path: Path) -> None:
    gerado = uuid.uuid4().hex
    for linha in (f"{SEN}: {gerado[:4]}@{gerado[4:12]}!", f"{TOK}: ${gerado[:10]}", f"{SEC}: {gerado}"):
        errs, _ = _errors_for(tmp_path / gerado[:6] / str(len(linha)), linha)
        assert errs and not any(gerado[:8] in e or gerado[4:12] in e for e in errs)


def test_value_over_repetition_ceiling_is_still_detected() -> None:
    """O teto das repetições (`_MAXV`) não deixa um valor muito longo passar."""
    for linha in (f"{TOK}: " + "a1" * 3000, f"{TOK}: eyJ" + "a" * 5000, "tok" + "en=" + "b" * 5000):
        assert pd.looks_secret(linha)
        assert len(pd.redact(linha)) < 20


def test_regex_has_no_word_boundary() -> None:
    """Adendo 17h35: sem `\\b` (fronteira só com `(?<![\\w-])`), que fica quadrático encostado em `-`."""
    for pattern, _ in pd._SECRETS:
        assert "\\b" not in pattern.pattern


def _open_repeats(tree) -> list[str]:
    """Repetições sem teto (`+`, `*`, `{n,}`) na árvore do `re` (sre)."""
    try:
        from re import _constants as C, _parser as P  # Python 3.11+
    except ImportError:  # pragma: no cover
        import sre_constants as C, sre_parse as P  # type: ignore[no-redef]
    found = []
    for op, av in tree:
        if op in (C.MAX_REPEAT, C.MIN_REPEAT):
            if av[1] == C.MAXREPEAT:
                found.append(str(av[2])[:60])
            found += _open_repeats(av[2])
        elif op in (C.SUBPATTERN,):
            found += _open_repeats(av[-1])
        elif op in (C.ASSERT, C.ASSERT_NOT):
            found += _open_repeats(av[1])
        elif op == C.BRANCH:
            for item in av[1]:
                found += _open_repeats(item)
    return found


def test_regex_has_only_bounded_repetitions() -> None:
    """Adendo 17h35: nada de `+`, `*` ou `{n,}` abertos; toda repetição tem teto."""
    try:
        from re import _parser as P
    except ImportError:  # pragma: no cover
        import sre_parse as P  # type: ignore[no-redef]
    for pattern, _ in pd._SECRETS:
        assert _open_repeats(P.parse(pattern.pattern, pattern.flags)) == [], pattern.pattern[:60]



def test_tech_terms_constant_matches_contract() -> None:
    assert set(pd.TECH_TERMS) == {
        "OAuth2", "SHA1", "SHA256", "SHA512", "MD5", "HTTP2", "HTTP3", "TLS1.2", "TLS1.3", "UTF8", "UTF-8",
        "Base64", "ISO8601", "IPv4", "IPv6", "2FA", "MFA", "x86", "S3", "EC2",
    }


LINHAS_LONGAS = {
    "-eyJ repetido": "-eyJ" * 75_000,
    "Token: repetido": (f"{TOK}: " * 42_858)[:300_000],
    "$ repetido": "$" * 300_000,
    "misturado": (f"-eyJ{TOK}: $" * 25_000)[:300_000],
    "pontos": "." * 300_000,
    "chave + sublinhados": "pass" + "word" + "_" * 299_991 + ":",
    "dígitos após a chave": "tok" + "en: " + "1" * 299_992 + "ó",
}


@pytest.mark.parametrize("nome", list(LINHAS_LONGAS))
def test_detector_on_300k_line_under_one_second(nome: str) -> None:
    """Obrigatório (adendo 17h35): linha de 300 000 caracteres roda o detector inteiro em < 1 s."""
    linha = LINHAS_LONGAS[nome]
    assert len(linha) == 300_000
    inicio = time.perf_counter()
    pd.looks_secret(linha)
    pd.redact(linha)
    assert time.perf_counter() - inicio < 1.0


# --- CONTRATO §2 "Frontmatter inválido não derruba o corpus (18h05)" ---
INVALID = Path(__file__).parent / "fixtures" / "produto_invalido"


def _with_frontmatter(tmp_path: Path, linha: str | None) -> tuple[Path, int]:
    """Troca a linha `validado_em` do `alpha` (None tira a linha); devolve (raiz, nº da linha)."""
    root = _context(tmp_path)
    path = root / "docs" / "produto" / "alpha.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    numero = next(i for i, l in enumerate(lines) if l.startswith("validado_em:"))
    if linha is None:
        del lines[numero]
    else:
        lines[numero] = linha
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root, numero + 1


@pytest.mark.parametrize("linha", ["validado_em: 2025-01-31", 'validado_em: "2025-01-31"', None])
def test_frontmatter_valid_dates_pass(tmp_path: Path, linha: str | None) -> None:
    root, _ = _with_frontmatter(tmp_path, linha)
    assert pd.validate_products(root / "docs" / "architecture", root) == []


@pytest.mark.parametrize("linha", ["validado_em: 2024-13-45", "validado_em: 2025-02-30", ": :"])
def test_frontmatter_invalid_is_one_error_and_others_continue(tmp_path: Path, linha: str) -> None:
    root, numero = _with_frontmatter(tmp_path, linha)
    shutil.copy(INVALID / "sem-ficha.md", root / "docs" / "produto" / "beta.md")  # outro produto, com erro próprio
    errs = pd.validate_products(root / "docs" / "architecture", root)
    alpha = [e for e in errs if "alpha.md" in e]
    assert len(alpha) == 1
    assert alpha[0].startswith(f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero} ")
    assert any(e.startswith("produto-sem-ficha: docs/produto/beta.md") for e in errs)  # o resto segue


def test_frontmatter_invalid_does_not_break_validate_or_lint(tmp_path: Path, monkeypatch, capsys) -> None:
    import lint_knowledge as lk
    import validate_knowledge as vk

    root, numero = _with_frontmatter(tmp_path, "validado_em: 2024-13-45")
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root)])
    assert vk.main() == 1
    err = capsys.readouterr().err
    assert f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero}" in err
    assert "Traceback" not in err
    found = lk.produto_findings(root, root / "docs" / "architecture")  # laço dos produtos do lint
    assert any(f.path.name == "alpha.md" for f in found)


def test_frontmatter_invalid_still_reports_secret(tmp_path: Path) -> None:
    root, _ = _with_frontmatter(tmp_path, "validado_em: 2024-13-45")
    path = root / "docs" / "produto" / "alpha.md"
    gerado = uuid.uuid4().hex
    path.write_text(path.read_text(encoding="utf-8") + "- Comentários: tok" + f"en={gerado}\n", encoding="utf-8")
    errs = pd.validate_products(root / "docs" / "architecture", root)
    assert sorted(e.split(":", 1)[0] for e in errs) == ["produto-frontmatter-invalido", "produto-segredo"]
    assert not any(gerado in e for e in errs)


def test_ficha_with_impossible_date_does_not_break_product_check(tmp_path: Path) -> None:
    root = _context(tmp_path)
    ficha = root / "docs" / "architecture" / "services" / "alpha.md"
    text = ficha.read_text(encoding="utf-8")
    ficha.write_text(text.replace("---\n", "---\nrevisado_em: 2024-13-45\n", 1), encoding="utf-8")
    assert pd.validate_products(root / "docs" / "architecture", root) == []


@pytest.mark.parametrize("linha", ["validado_em: 2024-13-45", "validado_em: 2025-02-30"])
def test_full_lint_survives_impossible_date_in_product(tmp_path: Path, linha: str) -> None:
    """Lint completo (sem `--app`, `lint_knowledge.py:252`): data impossível num produto vira 1 aviso com a linha; os demais seguem (decisão 18h15)."""
    import lint_knowledge as lk

    root, numero = _with_frontmatter(tmp_path, linha)
    (root / ".akp").mkdir()
    shutil.copy(MINI.parent / "sample_profile.yml", root / ".akp" / "profile.yml")
    shutil.copy(INVALID / "lint-jargao.md", root / "docs" / "produto" / "beta.md")
    path = root / "docs" / "produto" / "alpha.md"
    findings = lk.lint(root, links=False)
    warns = [w for f in findings if f.path == path and "invalid_frontmatter" in f.codes for w in f.warns]
    assert len(warns) == 1 and f"(linha {numero})" in warns[0]
    beta = root / "docs" / "produto" / "beta.md"
    assert any("produto-jargao" in f.codes for f in findings if f.path == beta)


# --- CONTRATO §2 "Tetos de regex não são bypass (19h00)" ---
def _jwt(cabecalho: int, carga: int, assinatura: int = 10) -> str:
    return "eyJ" + "h" * cabecalho + "." + "p" * carga + "." + "s" * assinatura


TETO_REJEITA = {
    "jwt 2001": _jwt(10, 1976),  # 2 001 caracteres
    "jwt carga 2001": _jwt(10, 2001),
    "jwt carga 2001 sem assinatura": "eyJ" + "h" * 10 + "." + "p" * 2001,
    "jwt cabeçalho 2001": "eyJ" + "h" * 2001 + "." + "p" * 10 + ".s",
    "token= 6001": "tok" + "en=" + "b" * 6001,
    "token: 6001": TOK + ": " + "a1" * 3001,
    "bearer 6001": "Bearer " + "c" * 6001,
    "authorization 6001": "Authorization: Bearer " + "d" * 6001,
    "chave= 6001": "api_" + "key=" + "e" * 6001,
    "chave longa= 6001": "cha" + "ve=" + "f" * 6001,  # só a regra `chave=valor longo`
    "authorization sem esquema 6001": "Authorization: " + "g" * 6001,  # só a regra `Authorization:`
    "jwt carga 6001": _jwt(10, 6001),  # cauda do token acima de 2 x teto
}


def test_jwt_of_2001_chars_has_contract_length() -> None:
    assert len(TETO_REJEITA["jwt 2001"]) == 2001 and len(TETO_REJEITA["token= 6001"]) == len("token=") + 6001


@pytest.mark.parametrize("nome", list(TETO_REJEITA))
def test_value_over_ceiling_is_detected_and_redacted_to_end_of_line(nome: str) -> None:
    """Detecção pelo começo do valor; redação da chave até o fim da linha, sem cauda."""
    linha = TETO_REJEITA[nome] + " | outra célula"
    assert pd.looks_secret(linha)
    out = pd.redact(linha)
    if nome.startswith("jwt"):  # sem chave: o token inteiro vira `eyJ***`, o resto da linha fica
        assert out == "eyJ*** | outra célula", out[:60]
    else:
        assert out.endswith("***") and len(out) < 40, out[:60]


@pytest.mark.parametrize("nome", list(TETO_REJEITA))
def test_value_over_ceiling_is_one_error_without_value(tmp_path: Path, nome: str) -> None:
    errs, numero = _errors_for(tmp_path, TETO_REJEITA[nome])
    assert [e.split(":", 1)[0] for e in errs] == ["produto-segredo"]
    assert f"docs/produto/alpha.md:{numero}" in errs[0] and "p" * 20 not in errs[0] and "b" * 20 not in errs[0]


def test_redact_hides_value_with_pipe_or_backtick() -> None:
    gerado = uuid.uuid4().hex
    for linha in ("tok" + f"en={gerado[:8]}|{gerado[8:]}", "tok" + f"en={gerado[:8]}`{gerado[8:]}`"):
        assert gerado[8:] not in pd.redact(linha)


def test_forbid_related_gate_survives_impossible_date(tmp_path: Path, monkeypatch, capsys) -> None:
    """Modo do gate (`--forbid-related`, `sdg_catalog.py` laço do related): 1 erro do produto, sem traceback (19h00)."""
    import validate_knowledge as vk

    root, numero = _with_frontmatter(tmp_path, "validado_em: 2024-13-45")
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), "--forbid-related"])
    assert vk.main() == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    do_produto = [l for l in err.splitlines() if "produto/alpha.md" in l.replace("\\", "/")]
    assert len(do_produto) == 1 and "produto-frontmatter-invalido" in do_produto[0]
    assert f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero}" in err


def test_forbid_related_gate_reports_invalid_concept_without_value(tmp_path: Path, monkeypatch, capsys) -> None:
    """Arquivo que não é produto: 1 erro `frontmatter inválido: <arquivo>` no passo principal, sem o valor."""
    import sdg_catalog
    import validate_knowledge as vk

    root = _context(tmp_path)
    ruim = root / "docs" / "architecture" / "topics" / "ruim.md"
    ruim.parent.mkdir(parents=True, exist_ok=True)
    ruim.write_text("---\nid: topic:ruim\nupdated: 2024-13-45\n---\n\n# ruim\n", encoding="utf-8")
    bom = root / "docs" / "architecture" / "topics" / "bom.md"
    bom.write_text("---\nid: topic:bom\nrelated: [x]\n---\n\n# bom\n", encoding="utf-8")
    arch = root / "docs" / "architecture"
    errs = sdg_catalog.validate_catalog([], set(), md_paths=[ruim, bom], forbid_frontmatter_related=True)
    assert errs == [f"related residual no frontmatter: {bom}"]  # o laço só pula o ilegível
    assert vk.frontmatter_errors([ruim, bom], arch) == [f"frontmatter inválido: {ruim} (FrontmatterInvalido)"]
    monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), "--forbid-related"])
    assert vk.main() == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err and "2024-13-45" not in err
    assert [l for l in err.splitlines() if "ruim.md" in l] == [f"ERROR: frontmatter inválido: {ruim} (FrontmatterInvalido)"]



# --- tag YAML explícita no frontmatter (sonda E3.1 r2; CONTRATO §2 adendo 19h55) ---
# q01–q15 da sonda: toda tag explícita é recusada antes de construir, até as que o PyYAML aceita.
TAGS = ["validado_em: !!int abc", "validado_em: !!float x", "validado_em: !!bool maybe", "validado_em: !!timestamp abc",
        "validado_em: !!timestamp 2024-13-45", "validado_em: !!null x", "validado_em: !!binary @@@",
        "validado_em: !!int 0x1G", "validado_em: !!str 2024-13-45", "validado_em: !!int 12", "validado_em: !!map {}",
        "validado_em: !!seq abc", "validado_em: !!set {a}", "validado_em: !!omap [a]",
        "validado_em: !!python/name:os.system"]
SINTAXE = {"validado_em: !!binary @@@"}  # `@` não começa valor: erro de sintaxe do `yaml.parse`, mesma linha
# q19–q26 (furos da regex por linha, correção 20h35) e outras formas
FUROS = ["validado_em: &x !!null x", "validado_em: &x !!timestamp 2024-13-45", "validado_em: &x !!omap [a]",
         "? !!str k\n: v", "validado_em:\n" + " " * 12 + "!!null x", "validado_em:\n" + " " * 11 + "!!null x",
         "validado_em: [x, &y !!null z]", "validado_em: !<tag:x,2000:y> v"]
TAG_REJEITA = [*TAGS, *FUROS, "validado_em: !!str x", "validado_em:\n  - !x", "validado_em: {a: !!str b}",
               "validado_em: [!x]", "validado_em: !local x", "validado_em:   !!str x", "validado_em: {!!str a: b}",
               "validado_em: [a, !!str x]", "validado_em: ! x"]  # `! x`: tag não específica, também explícita
SEM_TAG = "\n".join(["nota_base: &b {x: 1}", "nota_ref: *b", "nota_merge:", "  <<: *b", "  y: ~", "nota_sim: yes",
                      "nota_oct: 0o17", "? nota_m", ": v", "nota_bloco: |", "  !x texto"])  # anchor, alias, merge, `?`, `|`
TAG_ACEITA = ["validado_em: 2025-01-31", 'validado_em: "2025-01-31"', "validado_em: 0o17", "validado_em: 1_000",
              'titulo: "Oi!"', "titulo: a!b", 'titulo: "!importante"', "titulo: Oi! tudo bem", "titulo: Oi, ! sim",
              'nota: "a: !b"', "nota: x # !y", "nota: 'x' # !y", "nota: >\n  !x", SEM_TAG]  # o `!` ali é texto
TAGS_RECUSADAS = ["validado_em: !!bool maybe", "validado_em: !!timestamp abc", "validado_em: !!int abc",
                  "validado_em: !!python/name:os.system"]  # o PyYAML nem constrói: também pelo lint completo


def _tag_line(numero: int, linha: str) -> int:
    """Linha no arquivo da 1ª tag de `linha` (que substituiu a linha `numero`)."""
    return numero + next(i for i, parte in enumerate(linha.split("\n")) if "!" in parte)


def _tag_error(numero: int) -> str:
    return (f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero} — "
            f"tag YAML explícita não permitida (linha {numero}); produto não conferido")


@pytest.mark.parametrize("linha", [*TAG_REJEITA, *TAG_ACEITA, "validado_em: 2024-13-45T10:00:00"])
def test_explicit_tag_never_breaks_parse(tmp_path: Path, linha: str) -> None:
    root, _ = _with_frontmatter(tmp_path, linha)
    doc = pd.parse(root / "docs" / "produto" / "alpha.md")
    assert (doc.fm is None) == (doc.fm_invalid_line is not None)


@pytest.mark.parametrize("linha", TAG_REJEITA)
def test_explicit_tag_is_one_error_at_its_line(tmp_path: Path, linha: str, monkeypatch, capsys) -> None:
    """validate (com e sem `--forbid-related`): 1 `produto-frontmatter-invalido` na linha da tag, sem traceback."""
    import validate_knowledge as vk

    import lint_knowledge as lk

    root, numero = _with_frontmatter(tmp_path, linha)
    numero = _tag_line(numero, linha)
    erros = pd.validate_products(root / "docs" / "architecture", root)
    if linha in SINTAXE:
        assert len(erros) == 1 and erros[0].startswith(f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero} ")
    else:
        assert erros == [_tag_error(numero)]
    for extra in ([], ["--forbid-related"]):
        monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), *extra])
        assert vk.main() == 1
        err = capsys.readouterr().err
        assert "Traceback" not in err
        assert [l.strip() for l in err.splitlines() if "produto/alpha.md" in l] == ["ERROR: " + erros[0]]
    path = root / "docs" / "produto" / "alpha.md"
    warns = [w for f in lk.lint(root, links=False) if f.path == path and "invalid_frontmatter" in f.codes for w in f.warns]
    assert len(warns) == 1 and f"(linha {numero})" in warns[0]
    if linha not in SINTAXE:
        assert warns[0] == f"frontmatter YAML inválido (linha {numero}): tag YAML explícita não permitida"


@pytest.mark.parametrize("linha", TAG_ACEITA)
def test_value_without_tag_is_accepted(tmp_path: Path, linha: str) -> None:
    import lint_knowledge as lk

    root, _ = _with_frontmatter(tmp_path, linha)
    doc = pd.parse(root / "docs" / "produto" / "alpha.md")
    assert doc.fm is not None and doc.fm_invalid_line is None
    erros = pd.validate_products(root / "docs" / "architecture", root)
    assert not any(e.startswith("produto-frontmatter-invalido") for e in erros)
    assert not any("invalid_frontmatter" in f.codes for f in lk.lint(root, links=False))


def test_tag_in_ficha_is_not_product_rule(tmp_path: Path) -> None:
    """A proibição é do frontmatter de produto: ficha com `!!str` segue carregando (`sem_tag` só no produto)."""
    import lint_knowledge as lk
    import sdg_catalog

    root = _context(tmp_path)
    ficha = root / "docs" / "architecture" / "services" / "alpha.md"
    ficha.write_text(ficha.read_text(encoding="utf-8").replace("---\n", "---\nnota: !!str x\n", 1), encoding="utf-8")
    assert sdg_catalog._load_frontmatter(ficha)["nota"] == "x"  # noqa: SLF001
    assert not any(f.path == ficha and "invalid_frontmatter" in f.codes for f in lk.lint(root, links=False))
    with pytest.raises(pd.FrontmatterInvalido) as exc:
        pd.load_yaml("a: 1\nb: !!str x", sem_tag=True)
    assert exc.value.linha == 1 and exc.value.tag_proibida and "x" not in str(exc.value).replace("explícita", "")


def test_impossible_timestamp_without_tag_is_yaml_error_not_tag(tmp_path: Path) -> None:
    root, numero = _with_frontmatter(tmp_path, "validado_em: 2024-13-45T10:00:00")  # q16
    erros = pd.validate_products(root / "docs" / "architecture", root)
    assert len(erros) == 1 and erros[0].startswith(f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero} ")
    assert "tag YAML" not in erros[0] and "2024-13-45" not in erros[0]


def test_tag_rule_on_300k_frontmatter_is_fast(tmp_path: Path) -> None:
    # Teto: MAX_PRODUTO_CHARS. Lista em fluxo com ~98 mil itens custa ~3 s só no `safe_load` (PyYAML puro, já antes).
    root, _ = _with_frontmatter(tmp_path, "nota: '" + "a! " * ((pd.MAX_PRODUTO_CHARS - 5000) // 3) + "'")
    inicio = time.perf_counter()
    assert pd.parse(root / "docs" / "produto" / "alpha.md").fm is not None
    assert time.perf_counter() - inicio < 1


def test_load_yaml_is_the_single_helper() -> None:
    import lint_knowledge as lk
    import sdg_catalog

    assert pd.load_yaml is sdg_catalog.load_yaml is lk.load_yaml
    assert pd.FrontmatterInvalido is sdg_catalog.FrontmatterInvalido and issubclass(pd.FrontmatterInvalido, ValueError)


@pytest.mark.parametrize("linha", TAGS_RECUSADAS)
def test_rejected_tag_is_one_error_in_every_mode(tmp_path: Path, linha: str, monkeypatch, capsys) -> None:
    """validate (com e sem `--forbid-related`) e lint completo: 1 erro na linha da tag, sem traceback."""
    import lint_knowledge as lk
    import validate_knowledge as vk

    root, numero = _with_frontmatter(tmp_path, linha)
    assert pd.validate_products(root / "docs" / "architecture", root) == [_tag_error(numero)]
    for extra in ([], ["--forbid-related"]):
        monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), *extra])
        assert vk.main() == 1
        err = capsys.readouterr().err
        assert "Traceback" not in err and _tag_error(numero) in err
    path = root / "docs" / "produto" / "alpha.md"
    warns = [w for f in lk.lint(root, links=False) if f.path == path and "invalid_frontmatter" in f.codes for w in f.warns]
    assert len(warns) == 1 and f"(linha {numero})" in warns[0]


def test_rejected_tag_message_never_has_the_value(tmp_path: Path) -> None:
    import lint_knowledge as lk

    gerado = uuid.uuid4().hex
    root, _ = _with_frontmatter(tmp_path, f"validado_em: !!int {gerado}")
    erros = pd.validate_products(root / "docs" / "architecture", root)
    warns = [w for f in lk.lint(root, links=False) for w in f.warns]
    assert erros and not any(gerado in e for e in erros + warns)
    with pytest.raises(pd.FrontmatterInvalido) as exc:
        pd.load_yaml(f"a: !!int {gerado}")
    assert gerado not in str(exc.value)


def test_load_frontmatter_raises_frontmatter_invalido_without_value(tmp_path: Path) -> None:
    import sdg_catalog

    gerado = uuid.uuid4().hex
    ficha = tmp_path / "ficha.md"
    for valor in ("!!bool maybe", "!!timestamp abc", f"!!int {gerado}"):
        ficha.write_text(f"---\nid: svc:x\nupdated: {valor}\n---\n", encoding="utf-8")
        with pytest.raises(sdg_catalog.FrontmatterInvalido) as exc:  # sdg_catalog.py:75 pelo helper
            sdg_catalog._load_frontmatter(ficha)  # noqa: SLF001
        assert gerado not in str(exc.value)


def test_full_lint_survives_rejected_tag_in_ficha_and_analysis(tmp_path: Path) -> None:
    """Chamadores do `_load_frontmatter` no lint (análise do produto, fichas, análises) pegam `ValueError` também."""
    import lint_knowledge as lk

    root = _context(tmp_path)
    arch = root / "docs" / "architecture"
    ficha = arch / "services" / "alpha.md"
    ficha.write_text(ficha.read_text(encoding="utf-8").replace("---\n", "---\nupdated: !!bool maybe\n", 1), encoding="utf-8")
    (arch / "analyses").mkdir()
    (arch / "analyses" / "alpha.md").write_text("---\nid: analysis:alpha\nupdated: !!bool maybe\n---\n# alpha\n", encoding="utf-8")
    paths = {f.path for f in lk.lint(root, links=False)}  # não lança
    assert arch / "analyses" / "alpha.md" in paths


def test_ficha_with_rejected_tag_does_not_break_check(tmp_path: Path) -> None:
    root = _context(tmp_path)
    ficha = root / "docs" / "architecture" / "services" / "alpha.md"
    ficha.write_text(ficha.read_text(encoding="utf-8").replace("---\n", "---\nupdated: !!bool maybe\n", 1), encoding="utf-8")
    pd.validate_products(root / "docs" / "architecture", root)  # não lança


def test_forbid_related_loop_survives_rejected_tag(tmp_path: Path) -> None:
    import sdg_catalog
    import validate_knowledge as vk

    ruim = tmp_path / "ruim.md"
    ruim.write_text("---\nid: topic:ruim\nupdated: !!timestamp abc\n---\n", encoding="utf-8")
    assert sdg_catalog.validate_catalog([], set(), md_paths=[ruim], forbid_frontmatter_related=True) == []
    assert vk.frontmatter_errors([ruim], tmp_path / "architecture") == [
        f"frontmatter inválido: {ruim} (FrontmatterInvalido)"]


def test_bad_file_at_architecture_root_is_one_error(tmp_path: Path, monkeypatch, capsys) -> None:
    import validate_knowledge as vk

    root = _context(tmp_path)
    raiz = root / "docs" / "architecture" / "capability-map.md"
    raiz.write_text("---\nid: document:capability-map\nupdated: !!bool maybe\n---\n# mapa\n", encoding="utf-8")
    for extra in ([], ["--forbid-related"]):
        monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), *extra])
        vk.main()
        err = capsys.readouterr().err
        assert "Traceback" not in err
        assert [l for l in err.splitlines() if "capability-map" in l] == [f"ERROR: frontmatter inválido: {raiz} (FrontmatterInvalido)"]


FICHA_FUNDA = {"fundo 150": "[" * 150 + "x" + "]" * 150, "fundo 600": "[" * 600 + "x" + "]" * 600}  # adendo 21h50


@pytest.mark.parametrize("valor", ["!!bool maybe", "2024-13-45", "[a", "*ALIAS", *FICHA_FUNDA.values()],
                         ids=["tag", "data", "sintaxe", "alias", *FICHA_FUNDA])
def test_bad_ficha_is_one_error_per_tool(tmp_path: Path, valor: str, monkeypatch, capsys) -> None:
    """Adendo 20h50: ficha de `services/` ilegível → validate (com e sem `--forbid-related`), lint completo e
    `build_view.produto_entries` sem traceback; 1 erro no validate, 1 aviso no lint, nunca o valor.
    Total do validate: 2 erros (o do frontmatter e a aresta da ficha, que fica sem nó); o produto segue listado."""
    import build_view
    import lint_knowledge as lk
    import validate_knowledge as vk

    gerado = uuid.uuid4().hex
    root = _context(tmp_path)
    arch = root / "docs" / "architecture"
    ficha = arch / "services" / "alpha.md"
    valor = valor.replace("ALIAS", "y" + gerado)  # alias indefinido: o `problem` do PyYAML traria o nome
    texto = ficha.read_text(encoding="utf-8").replace("---\n", f"---\nnota_{gerado}: &{gerado} x\nupdated: {valor}\n", 1)
    ficha.write_text(texto, encoding="utf-8")
    numero = texto.splitlines().index(f"updated: {valor}") + 1
    for extra in ([], ["--forbid-related"]):
        monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), *extra])
        vk.main()
        err = capsys.readouterr().err
        assert "Traceback" not in err and gerado not in err
        assert len([l for l in err.splitlines() if "frontmatter inválido" in l and "alpha.md" in l]) == 1
        resto = [l for l in err.splitlines() if l.startswith("ERROR") and "frontmatter inválido" not in l]
        assert resto == ["ERROR: edges[0]: from órfão (não existe nó): svc:alpha"]  # sem a ficha, a aresta fica órfã
    warns = [w for f in lk.lint(root, links=False) if f.path == ficha and "invalid_frontmatter" in f.codes for w in f.warns]
    assert len(warns) == 1 and gerado not in warns[0] and valor not in warns[0]
    linhas = (numero, numero + 1) if valor == "[a" else (numero,)  # `[a`: o PyYAML marca onde faltou o `]`
    assert any(warns[0].startswith(f"frontmatter YAML inválido (linha {n}): ") for n in linhas)
    assert "alpha" in build_view.produto_entries(arch, root)  # não lança; o produto ao lado segue listado
    if valor in FICHA_FUNDA.values():
        assert "teto (100 níveis)" in warns[0]


# --- teto de aninhamento (CONTRATO §2 adendo 21h40, ajuste 21h50) ---
# O nível conta a coleção raiz do frontmatter: `nota_fundo: [x]` tem 2 níveis. Casos gerados, não à mão.
def _fluxo(niveis: int, *, tag: bool = False) -> str:
    """`niveis` coleções em fluxo; com `tag`, a coleção do nível `niveis` leva `!!seq`."""
    return "nota_fundo: " + "[" * (niveis - 1 - tag) + ("!!seq [x]" if tag else "x") + "]" * (niveis - 1 - tag)


def _lista(niveis: int) -> str:
    """`niveis` coleções em bloco, listas compactas (`- - - x`) na linha seguinte à chave."""
    return "nota_fundo:\n  " + "- " * (niveis - 1) + "x"


def _mapa(niveis: int) -> str:
    """`niveis` coleções em bloco, um mapa por linha: o nível N começa na linha N-1 depois da chave."""
    return "\n".join(["nota_fundo:", *(" " * j + "k:" for j in range(1, niveis))]) + " x"


LARGO = "\n".join(f"nota_{i:05d}: v" for i in range(10_000))  # 10 000 chaves no nível 1
IRMAS = "\n".join(f"nota_{i:03d}: [[x], {{a: [y]}}]" for i in range(300))  # 1200 coleções irmãs, 4 níveis: o fim desconta
FUNDO_ACEITA = {"fluxo 100": _fluxo(100), "lista 100": _lista(100), "mapa 100": _mapa(100), "largo e raso": LARGO,
                "irmãs rasas": IRMAS}
# (texto, linhas depois da chave até o 101º início)
FUNDO_REJEITA = {"fluxo 101": (_fluxo(101), 0), "lista 101": (_lista(101), 1), "mapa 101": (_mapa(101), 100),
                 "fluxo 101 com tag no 101º": (_fluxo(101, tag=True), 0)}


def _teto_error(numero: int) -> str:
    return (f"produto-frontmatter-invalido: docs/produto/alpha.md:{numero} — "
            f"aninhamento de YAML acima do teto (100 níveis), linha {numero}; produto não conferido")


def _profundidade(no) -> int:
    import yaml

    if isinstance(no, yaml.MappingNode):
        return 1 + max((max(_profundidade(k), _profundidade(v)) for k, v in no.value), default=0)
    if isinstance(no, yaml.SequenceNode):
        return 1 + max((_profundidade(v) for v in no.value), default=0)
    return 0


def test_nesting_generators_have_exact_depth() -> None:
    import yaml

    for niveis, gerar in ((100, _fluxo), (100, _lista), (100, _mapa), (101, _fluxo), (101, _lista), (101, _mapa)):
        assert _profundidade(yaml.compose(gerar(niveis))) == niveis
    assert _profundidade(yaml.compose(_fluxo(100, tag=True))) == 100
    assert _profundidade(yaml.compose(LARGO)) == 1 and len(LARGO) < pd.MAX_PRODUTO_CHARS
    assert _profundidade(yaml.compose(IRMAS)) == 4


@pytest.mark.parametrize("nome", list(FUNDO_ACEITA))
def test_nesting_up_to_ceiling_is_accepted(tmp_path: Path, nome: str) -> None:
    import lint_knowledge as lk

    root, _ = _with_frontmatter(tmp_path, FUNDO_ACEITA[nome])
    inicio = time.perf_counter()
    doc = pd.parse(root / "docs" / "produto" / "alpha.md")
    assert time.perf_counter() - inicio < 2.0  # varredura linear
    assert doc.fm is not None and doc.fm_invalid_line is None
    erros = pd.validate_products(root / "docs" / "architecture", root)
    assert not any(e.startswith("produto-frontmatter-invalido") for e in erros)
    assert not any("invalid_frontmatter" in f.codes for f in lk.lint(root, links=False))


@pytest.mark.parametrize("nome", list(FUNDO_REJEITA))
def test_nesting_over_ceiling_is_one_error_at_its_line(tmp_path: Path, nome: str, monkeypatch, capsys) -> None:
    """101 níveis (fluxo, lista, mapa; com tag no 101º o teto vem antes): 1 erro na linha do 101º início em
    validate (com e sem `--forbid-related`) e no lint, sem traceback."""
    import lint_knowledge as lk
    import validate_knowledge as vk

    texto, depois = FUNDO_REJEITA[nome]
    root, numero = _with_frontmatter(tmp_path, texto)
    numero += depois
    assert pd.validate_products(root / "docs" / "architecture", root) == [_teto_error(numero)]
    for extra in ([], ["--forbid-related"]):
        monkeypatch.setattr(sys, "argv", ["validate_knowledge.py", "--context", str(root), *extra])
        assert vk.main() == 1
        err = capsys.readouterr().err
        assert "Traceback" not in err
        assert [l.strip() for l in err.splitlines() if "produto/alpha.md" in l] == ["ERROR: " + _teto_error(numero)]
    path = root / "docs" / "produto" / "alpha.md"
    warns = [w for f in lk.lint(root, links=False) if f.path == path and "invalid_frontmatter" in f.codes for w in f.warns]
    assert warns == [f"frontmatter YAML inválido (linha {numero}): aninhamento de YAML acima do teto (100 níveis)"]


def test_tag_at_level_100_is_refused_by_the_tag(tmp_path: Path) -> None:
    root, numero = _with_frontmatter(tmp_path, _fluxo(100, tag=True))
    assert pd.validate_products(root / "docs" / "architecture", root) == [_tag_error(numero)]


@pytest.mark.parametrize("gerar", [_fluxo, _lista], ids=["fluxo", "lista"])
def test_20000_levels_is_refused_fast(tmp_path: Path, gerar) -> None:
    """20 000 níveis em ~40 KB: recusado em menos de 1 s (limite 2 s); na r6 eram 106 s."""
    texto = gerar(20_000)
    assert len(texto) < 41_000
    root, _ = _with_frontmatter(tmp_path, texto)
    inicio = time.perf_counter()
    doc = pd.parse(root / "docs" / "produto" / "alpha.md")
    assert time.perf_counter() - inicio < 2.0
    assert doc.fm is None and "teto (100 níveis)" in doc.fm_error
    inicio = time.perf_counter()
    with pytest.raises(pd.FrontmatterInvalido) as exc:  # ficha: sem `sem_tag`, o teto vale igual
        pd.load_yaml(texto)
    assert time.perf_counter() - inicio < 2.0 and exc.value.teto_excedido


def test_ceiling_applies_to_every_frontmatter_and_tag_rule_only_to_product() -> None:
    """Ajuste 21h50: teto sempre; tag só com `sem_tag`. Sem `RecursionError` (antes: ~500 níveis)."""
    assert pd.load_yaml(_fluxo(100))["nota_fundo"] is not None
    assert pd.load_yaml(_fluxo(100, tag=True)) is not None  # ficha: tag segue aceita
    for texto in (_fluxo(101), _fluxo(600), _fluxo(101, tag=True)):
        for sem_tag in (False, True):
            with pytest.raises(pd.FrontmatterInvalido) as exc:
                pd.load_yaml(texto, sem_tag=sem_tag)
            assert exc.value.teto_excedido and not exc.value.tag_proibida and exc.value.linha == 0
            assert str(exc.value) == "aninhamento de YAML acima do teto (100 níveis)"
