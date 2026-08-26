from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from sdg_catalog import REL_TYPES, load_schema  # noqa: E402


def test_rel_types_include_message_and_runtime():
    schema = load_schema()
    assert "publishes" in REL_TYPES
    assert "consumes" in REL_TYPES
    assert "integrates_with" in REL_TYPES
    assert "documents" in REL_TYPES
    assert set(schema["$defs"]["rel"]["enum"]) == set(REL_TYPES)
