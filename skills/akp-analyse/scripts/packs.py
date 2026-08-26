#!/usr/bin/env python3
"""Carrega packs ativos de um context_root. Sem nome de empresa.

Viaja com a skill `akp-analyse` no `npx skills add` (pasta scripts/).
"""

from __future__ import annotations

from pathlib import Path

import yaml


def load_profile(context_root: Path) -> dict:
    path = Path(context_root) / ".akp" / "profile.yml"
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _pack_ids(context_root: Path) -> list[str]:
    profile_ids = list(load_profile(context_root).get("packs") or [])
    if profile_ids:
        return [str(x) for x in profile_ids]
    packs_yml = Path(context_root) / ".akp" / "packs" / "packs.yml"
    if not packs_yml.is_file():
        return []
    data = yaml.safe_load(packs_yml.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return []
    raw = data.get("active") or data.get("packs") or []
    return [str(x) for x in raw]


def load_active_packs(context_root: Path | str) -> list[dict]:
    root = Path(context_root).expanduser().resolve()
    result: list[dict] = []
    for pack_id in _pack_ids(root):
        folder = root / ".akp" / "packs" / pack_id
        pack_yml = folder / "pack.yml"
        if not pack_yml.is_file():
            continue
        meta = yaml.safe_load(pack_yml.read_text(encoding="utf-8")) or {}
        if not isinstance(meta, dict):
            meta = {}
        meta["id"] = pack_id
        meta["path"] = folder
        result.append(meta)
    return result
