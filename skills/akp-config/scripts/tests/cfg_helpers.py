from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
ENGINE_ROOT = Path(__file__).resolve().parents[4]
PREFLIGHT = SCRIPTS / "preflight.sh"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def make_stub(directory: Path, name: str, script: str = "exit 0") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(f"#!/usr/bin/env bash\n{script}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


@dataclass
class PreflightResult:
    returncode: int
    lines: list[str]

    def item(self, name: str) -> tuple[str, str]:
        for line in self.lines:
            parts = line.split("|", 3)
            if len(parts) >= 2 and parts[1] == name:
                return parts[0], (parts[3] if len(parts) > 3 else "")
        raise AssertionError(f"item {name} ausente em {self.lines}")


def write_registry(home: Path, data: dict | str) -> Path:
    import yaml

    path = home / ".akp" / "config.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else yaml.safe_dump(data, sort_keys=False)
    path.write_text(text, encoding="utf-8")
    return path


def make_context(base: Path, name: str = "ctx", profile: dict | None = None,
                 dirs: tuple[str, ...] = ()) -> Path:
    import yaml

    root = base / name
    (root / ".akp").mkdir(parents=True)
    for d in dirs:
        (root / d).mkdir(parents=True, exist_ok=True)
    if profile is not None:
        (root / ".akp" / "profile.yml").write_text(
            yaml.safe_dump(profile, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return root


def full_profile(repos_root: str) -> dict:
    return {"schema_version": 1, "context": "ctx", "label": "Ctx",
            "paths": {"repos_root": repos_root}}
