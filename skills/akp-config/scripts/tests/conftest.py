from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cfg_helpers import PREFLIGHT, PreflightResult, make_stub  # noqa: E402


@pytest.fixture
def home(tmp_path: Path) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def fake_bin(tmp_path: Path) -> Path:
    d = tmp_path / "bin"
    d.mkdir()
    return d


@pytest.fixture
def stubs_all_ok(fake_bin: Path) -> dict[str, str]:
    make_stub(fake_bin, "fnm", 'if [ "${1:-}" = current ]; then echo v20.0.0; fi')
    make_stub(fake_bin, "git")
    make_stub(fake_bin, "npx")
    (fake_bin / "python3").symlink_to(sys.executable)
    return {}


@pytest.fixture
def run_preflight(fake_bin: Path, home: Path):
    def _run(env: dict[str, str] | None = None) -> PreflightResult:
        full = {"PATH": f"{fake_bin}:/usr/bin:/bin", "HOME": str(home)}
        full.update(env or {})
        proc = subprocess.run(
            ["bash", str(PREFLIGHT)], env=full, capture_output=True, text=True, timeout=30
        )
        lines = [l for l in proc.stdout.splitlines() if l.strip()]
        return PreflightResult(proc.returncode, lines)

    return _run


@pytest.fixture
def env_home(home: Path, monkeypatch) -> Path:
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    return home
