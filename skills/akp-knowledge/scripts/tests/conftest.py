import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def pytest_configure():
    os.environ.setdefault(
        "AKP_CONTEXT", str(Path(__file__).resolve().parent / "fixtures" / "mini_docs")
    )


@pytest.fixture(autouse=True)
def _reset_bound_root():
    import context_root as cr

    cr._bound_root = None
    yield
    cr._bound_root = None
