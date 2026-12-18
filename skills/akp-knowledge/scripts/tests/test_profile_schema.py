from __future__ import annotations

from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

AKP_ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = (
    Path(__file__).resolve().parents[2] / "contracts" / "profile.schema.json"
)
# Fonte real: `{engine_root}/templates/context` é só um symlink para ela e, no
# Windows sem symlink, o git materializa esse link como arquivo de texto.
TEMPLATE_PATH = AKP_ROOT / "skills" / "akp-init" / "templates" / "context" / "profile.yml"
SAMPLE_PROFILE = Path(__file__).parent / "fixtures" / "sample_profile.yml"


def _schema() -> dict:
    return json_loads()


def json_loads() -> dict:
    import json

    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _validator() -> Draft202012Validator:
    schema = _schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _load_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_sample_profile_validates():
    errors = list(_validator().iter_errors(_load_yaml(SAMPLE_PROFILE)))
    assert errors == []


def test_template_delivery_comment_enabled_is_false():
    profile = _load_yaml(TEMPLATE_PATH)
    assert profile["git"]["delivery_comment"]["enabled"] is False
    errors = list(_validator().iter_errors(profile))
    assert errors == []


def test_pr_body_template_is_optional_string():
    field = _schema()["properties"]["git"]["properties"]["pr_body_template"]
    assert field["type"] == "string"
    profile = {
        "schema_version": 1,
        "context": "x",
        "label": "X",
        "paths": {"repos_root": "~/projects/x"},
        "git": {"pr_body_template": "docs/pull_request_template.md"},
    }
    assert list(_validator().iter_errors(profile)) == []


def test_delivery_comment_enabled_defaults_false_in_schema():
    enabled = _schema()["properties"]["git"]["properties"]["delivery_comment"][
        "properties"
    ]["enabled"]
    assert enabled["default"] is False


def test_invalid_capability_level_is_rejected():
    profile = {
        "schema_version": 1,
        "context": "x",
        "label": "X",
        "paths": {"repos_root": "~/projects/x"},
        "capabilities": {"jira": {"level": "mandatory"}},
    }
    errors = list(_validator().iter_errors(profile))
    assert errors
    assert any("mandatory" in e.message or "level" in e.message for e in errors)


def test_template_profile_validates_with_produto_jargao():
    template = _load_yaml(TEMPLATE_PATH)
    assert template["produto"]["jargao"], "template traz a lista genérica de jargão"
    errors = list(_validator().iter_errors(template))
    assert errors == [], [e.message for e in errors]


def test_produto_jargao_accepts_text_and_term_with_equivalent():
    profile = _load_yaml(SAMPLE_PROFILE)
    profile["produto"] = {"jargao": ["BFF", {"termo": "flag", "equivalente": "chave que liga ou desliga"}, {"termo": "SSR"}]}
    assert list(_validator().iter_errors(profile)) == []


def test_produto_jargao_rejects_invalid_items():
    validator = _validator()
    base = _load_yaml(SAMPLE_PROFILE)
    for bad in (
        {"jargao": [""]},
        {"jargao": [{"equivalente": "sem termo"}]},
        {"jargao": [{"termo": "BFF", "outro": "x"}]},
        {"jargao": "BFF"},
        {"lista": ["BFF"]},
    ):
        profile = dict(base, produto=bad)
        assert list(validator.iter_errors(profile)), bad
