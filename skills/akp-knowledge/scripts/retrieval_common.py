from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterable
from pathlib import Path


def normalize_search_text(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or "").lower())
    return "".join(char for char in text if not unicodedata.combining(char))


def coerce_string_list(value: object) -> list[str]:
    values = value if isinstance(value, list) else ([] if value is None else [value])
    return [text for item in values if (text := str(item or "").strip())]


def fingerprint_files(paths: Iterable[Path], root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: str(item.relative_to(root))):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}"
