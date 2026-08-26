import os
from pathlib import Path

import pytest


def pytest_configure():
    os.environ.setdefault(
        "AKP_CONTEXT", str(Path.home() / "projects" / "context" / "cerc")
    )


@pytest.fixture(autouse=True)
def _reset_bound_root():
    import context_root as cr

    cr._bound_root = None
    yield
    cr._bound_root = None
