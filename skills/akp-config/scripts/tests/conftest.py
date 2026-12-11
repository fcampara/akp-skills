from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cfg_helpers import PREFLIGHT, PreflightResult, make_stub  # noqa: E402
from engine import bash_executable  # noqa: E402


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
    if os.name == "nt":
        # No Windows um python.exe chamado via symlink calcula sys.prefix pelo
        # caminho do link e não acha Lib/ (import yaml falha): delegar por script.
        make_stub(fake_bin, "python3", f'exec "{Path(sys.executable).as_posix()}" "$@"')
    else:
        (fake_bin / "python3").symlink_to(sys.executable)
    return {}


@pytest.fixture
def run_preflight(fake_bin: Path, home: Path):
    def _run(env: dict[str, str] | None = None) -> PreflightResult:
        # Git Bash converte o PATH misto (Windows:posix) para posix; SYSTEMROOT é
        # obrigatório para qualquer processo Windows subir.
        full = {"PATH": f"{fake_bin}:/usr/bin:/bin", "HOME": str(home)}
        if os.name == "nt":
            # O preflight só lê HOME; estas variáveis são o mínimo para um processo
            # Windows subir e para o python do stub achar o site-packages do usuário.
            for var in ("SYSTEMROOT", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                        "PROGRAMDATA", "PATHEXT", "TEMP", "TMP"):
                if var in os.environ:
                    full[var] = os.environ[var]
        full.update(env or {})
        proc = subprocess.run(
            [bash_executable(), str(PREFLIGHT)], env=full, capture_output=True, text=True, timeout=30
        )
        lines = [l for l in proc.stdout.splitlines() if l.strip()]
        return PreflightResult(proc.returncode, lines)

    return _run


@pytest.fixture
def env_home(home: Path, monkeypatch) -> Path:
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("AKP_CONTEXT", raising=False)
    return home
