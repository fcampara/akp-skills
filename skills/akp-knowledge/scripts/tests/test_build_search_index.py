from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import build_search_index as bsi  # noqa: E402


def _configure_corpus(tmp_path: Path, monkeypatch) -> Path:
    docs = tmp_path / "docs"
    architecture = docs / "architecture"
    services = architecture / "services"
    services.mkdir(parents=True)
    monkeypatch.setattr(bsi, "ROOT", tmp_path)
    monkeypatch.setattr(bsi, "DOCS", docs)
    monkeypatch.setattr(bsi, "ARCH", architecture)
    monkeypatch.setattr(bsi, "DOMAINS", docs / "domains")
    return services


def test_build_index_includes_aliases_normalized_search_and_fingerprint(
    tmp_path: Path,
    monkeypatch,
) -> None:
    services = _configure_corpus(tmp_path, monkeypatch)
    (services / "liquidation.md").write_text(
        """---
id: svc:liquidation
type: service
label: Liquidação
aliases: [Liquidacao, Settlement]
confidence: validated
---
# Liquidação
""",
        encoding="utf-8",
    )

    payload = bsi.build_index()
    chunk = payload["chunks"][0]

    assert payload["schema_version"] == 2
    assert payload["corpus_fingerprint"].startswith("sha256:")
    assert chunk["aliases"] == ["Liquidacao", "Settlement"]
    assert "liquidacao" in chunk["search_text"]
    assert "settlement" in chunk["search_text"]


def test_short_document_stays_in_one_chunk() -> None:
    chunks = bsi._chunk_body("svc:test", "## Propósito\n\nTexto curto.")

    assert chunks == [("svc:test#body", None, "## Propósito\n\nTexto curto.")]


def test_long_section_is_split_without_content_loss_and_with_stable_ids() -> None:
    marker_a = "A" * 3500
    marker_b = "B" * 3500
    body = f"## Fluxo\n\n{marker_a}{marker_b}"

    chunks = bsi._chunk_body("svc:test", body)
    reconstructed = "".join(text for _, _, text in chunks)

    assert [chunk_id for chunk_id, _, _ in chunks] == [
        "svc:test#section-1-fluxo-part-1",
        "svc:test#section-1-fluxo-part-2",
    ]
    assert reconstructed == body
    assert marker_a in reconstructed
    assert marker_b in reconstructed


def test_repeated_and_colliding_section_slugs_get_unique_stable_ids() -> None:
    body = (
        f"## Fluxo!\n\n{'A' * 1500}"
        f"\n## Fluxo?\n\n{'B' * 1500}"
        f"\n## Fluxo!\n\n{'C' * 1500}"
    )

    chunks = bsi._chunk_body("svc:test", body)

    assert [chunk_id for chunk_id, _, _ in chunks] == [
        "svc:test#section-1-fluxo",
        "svc:test#section-2-fluxo",
        "svc:test#section-3-fluxo",
    ]
    assert len({chunk_id for chunk_id, _, _ in chunks}) == len(chunks)


def test_chunking_preserves_preamble_sections_and_all_whitespace() -> None:
    body = (
        "\n\n  Preâmbulo com espaços.  \n\n"
        "## Primeira seção  \n\n"
        f"{'A' * 2600} \n\n"
        "### Segunda seção\t\n\n"
        f"{'B' * 2600}\n\nFim com espaços.  \n"
    )

    chunks = bsi._chunk_body("svc:test", body)

    assert "".join(text for _, _, text in chunks) == body
    assert chunks[0] == (
        "svc:test#preamble",
        None,
        "\n\n  Preâmbulo com espaços.  \n\n",
    )
    assert [section for _, section, _ in chunks[1:]] == [
        "Primeira seção",
        "Primeira seção",
        "Segunda seção",
        "Segunda seção",
    ]


def test_libraries_and_guides_are_indexed_and_bad_yaml_is_skipped(
    tmp_path: Path,
    monkeypatch,
) -> None:
    _configure_corpus(tmp_path, monkeypatch)
    arch = tmp_path / "docs" / "architecture"
    for folder, node_id in (("libraries", "lib:alpha"), ("guides", "guide:beta")):
        (arch / folder).mkdir()
        (arch / folder / f"{node_id.split(':')[1]}.md").write_text(
            f"---\nid: {node_id}\n---\n# T\n\nTexto.\n", encoding="utf-8"
        )
    (arch / "guides" / "bad.md").write_text(
        "---\nid: guide:bad\ntags:\n  - @reserved\n---\n# Bad\n", encoding="utf-8"
    )

    ids = {chunk["id"] for chunk in bsi.build_index()["chunks"]}

    assert {"lib:alpha", "guide:beta"} <= ids
    assert "guide:bad" not in ids
