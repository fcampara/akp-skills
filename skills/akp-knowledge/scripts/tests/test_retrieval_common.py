from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from retrieval_common import coerce_string_list, fingerprint_files, normalize_search_text  # noqa: E402


def test_normalize_search_text_removes_diacritics_and_keeps_ids() -> None:
    assert normalize_search_text("LIQUIDAÇÃO svc:Preço_Unitário-v2") == (
        "liquidacao svc:preco_unitario-v2"
    )


def test_coerce_string_list_accepts_scalar_list_and_empty_values() -> None:
    assert coerce_string_list("PU") == ["PU"]
    assert coerce_string_list(["PU", "", None, "Preço Unitário"]) == [
        "PU",
        "Preço Unitário",
    ]
    assert coerce_string_list(None) == []


def test_fingerprint_is_stable_and_changes_with_content(tmp_path: Path) -> None:
    first = tmp_path / "a.md"
    second = tmp_path / "b.md"
    first.write_text("A", encoding="utf-8")
    second.write_text("B", encoding="utf-8")

    before = fingerprint_files([second, first], tmp_path)
    assert before == fingerprint_files([first, second], tmp_path)

    second.write_text("C", encoding="utf-8")
    assert fingerprint_files([first, second], tmp_path) != before
