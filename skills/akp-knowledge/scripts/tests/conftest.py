import os
from pathlib import Path


def pytest_configure():
    os.environ.setdefault(
        "AKP_CONTEXT", str(Path.home() / "projects" / "context" / "cerc")
    )
