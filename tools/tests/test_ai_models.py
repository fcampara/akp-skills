"""Script da tool ai-models: lógica pura, sem rede."""
import importlib.util
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load(rel):
    spec = importlib.util.spec_from_file_location(Path(rel).stem, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


mq = load("tools/ai-models/scripts/models_query.py")

MODELS = {
    "checked_at": "2026-12-01", "max_age_days": 30,
    "available": [{"id": "a"}, {"id": "b"}, {"id": "gone"}],
    "tiers": {"reasoning": {"model": "a", "fallback": ["b"]}, "strong": {"model": "x", "fallback": []}},
    "role_overrides": {"orq": {"model": "b", "fallback": ["a"]}},
}


def test_tool_yml():
    y = yaml.safe_load((ROOT / "tools/ai-models/tool.yml").read_text(encoding="utf-8"))
    assert y["id"] == "ai-models" and y["guards"] and y["used_by"]
    assert (ROOT / "tools/ai-models/TOOL.md").is_file()


def test_is_chat():
    assert not mq.is_chat("titan-embed-text", None) and not mq.is_chat("cohere-rerank-v3-5", None)
    assert mq.is_chat("claude-opus-5-5", None)
    assert not mq.is_chat("x-embed", ["*embed*"]) and mq.is_chat("titan-embed", [])


def test_compare_aponta_nivel_fora_da_fonte_e_mudancas():
    res = mq.compare(MODELS, ["a", "b", "novo", "titan-embed"], None, date(2026, 12, 17))
    assert ("erro", "tiers.strong") in {(l, i) for l, i, _ in res}
    avisos = [m for l, _, m in res if l == "aviso"]
    assert any("gone" in m for m in avisos) and any("novo" in m for m in avisos)
    assert not any("titan-embed" in m for _, _, m in res)
    assert not any(i == "models.checked_at" for _, i, _ in res)


def test_compare_tudo_certo_e_data_vencida():
    full = {**MODELS, "available": MODELS["available"] + [{"id": "x"}]}
    ok = mq.compare(full, ["a", "b", "x", "gone"], None, date(2026, 12, 17))
    assert [l for l, _, _ in ok] == ["ok"]
    old = mq.compare({**MODELS, "checked_at": "2026-10-01"}, ["a", "b", "x", "gone"], None, date(2026, 12, 17))
    assert any(i == "models.checked_at" for _, i, _ in old)
    bad = mq.compare({**MODELS, "checked_at": "17/12"}, ["a", "b", "x", "gone"], None, date(2026, 12, 17))
    assert ("erro", "models.checked_at") in {(l, i) for l, i, _ in bad}


def test_headers_e_safe():
    h = mq.headers({"provider": "anthropic"}, "k")
    assert h["x-api-key"] == "k" and "Authorization" not in h and h["anthropic-version"]
    assert mq.headers({"provider": "openai-compatible"}, "k")["Authorization"] == "Bearer k"
    assert mq.safe("http://u:p@host:4000/v1/models?k=1") == "http://host:4000/v1/models"


def test_yaml_available():
    out = mq.yaml_available(["a", "titan-embed"], {"a": "bedrock"}, None, date(2026, 12, 17))
    assert 'checked_at: "2026-12-17"' in out
    assert '{ id: a, note: "bedrock" }' in out and "não são de chat: titan-embed" in out
