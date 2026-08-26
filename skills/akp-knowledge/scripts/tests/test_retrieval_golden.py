from __future__ import annotations

import argparse
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import retrieve_knowledge as rk  # noqa: E402


def _args(query: str, *, type_: str | None = None) -> argparse.Namespace:
    return argparse.Namespace(
        query=query,
        type=type_,
        domain=None,
        include_inferred=False,
        include_stubs=False,
        limit=10,
    )


def test_liquidacao_query_returns_expected_concept_or_service() -> None:
    result = rk.mode_search(_args("liquidação"))
    assert result["results"]
    assert result["results"][0]["id"] == "concept:Expiration-vencimento-Book"


def test_registries_book_returns_topic() -> None:
    result = rk.mode_search(_args("registries-book", type_="topic"))
    assert any(
        item["id"] == "topic:depositaria.registries-book.topic"
        for item in result["results"]
    )


def test_expiration_flow_has_semantic_groups() -> None:
    args = argparse.Namespace(id="svc:expiration", hops=1)
    result = rk.mode_flow(args)
    assert result["upstream"]
    assert result["downstream"]
    assert result["runtime"]
