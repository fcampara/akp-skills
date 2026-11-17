"""Edição validada do registry e do profile (akp-config set)."""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

FLAG_UNKNOWN = "allow_unknown"
FLAG_COMMENTS = "allow_comment_loss"
FLAG_DELIVERY = "allow_delivery_comment"

_FLAG_HELP = {
    FLAG_UNKNOWN: "--allow-unknown (chave desconhecida)",
    FLAG_COMMENTS: "--allow-comment-loss (o arquivo tem comentários; PyYAML os descarta)",
    FLAG_DELIVERY: "--allow-delivery-comment (liga comentário de entrega no tracker)",
}


@dataclass
class Change:
    path: Path
    before: str
    after: str
    warnings: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    needs: set[str] = field(default_factory=set)
    copy_skeleton: bool = False


def dump(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def has_comments(text: str) -> bool:
    for line in text.splitlines():
        single = double = False
        for i, ch in enumerate(line):
            if ch == "'" and not double:
                single = not single
            elif ch == '"' and not single:
                double = not double
            elif ch == "#" and not single and not double and (i == 0 or line[i - 1].isspace()):
                return True
    return False


def _set_dotted(data: dict, dotted: str, value) -> None:
    parts = dotted.split(".")
    node = data
    for part in parts[:-1]:
        nxt = node.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            node[part] = nxt
        node = nxt
    node[parts[-1]] = value


def _finish(change: Change) -> Change:
    if has_comments(change.before):
        change.needs.add(FLAG_COMMENTS)
    return change


def _read(path: Path) -> tuple[str, dict | None, str | None]:
    """(texto, mapa | None, erro | None). Nunca levanta por YAML quebrado."""
    before = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not before.strip():
        return before, {}, None
    try:
        data = yaml.safe_load(before)
    except yaml.YAMLError as exc:
        return before, None, f"YAML inválido em {path}: " + " ".join(str(exc).split())
    if data is None:
        return before, {}, None
    if not isinstance(data, dict):
        return before, None, f"{path} não é um mapa YAML; corrija à mão antes de editar"
    return before, data, None


def _schema_blockers(before_data: dict | None, after_data: dict, schema: dict, change: Change) -> None:
    """Bloqueia só erros NOVOS: set nunca piora o profile, mas permite corrigir aos poucos."""
    import checks

    before_errs = set(checks.schema_errors(before_data, schema)) if before_data else set()
    after_errs = checks.schema_errors(after_data, schema)
    change.blockers += [f"schema: {e}" for e in after_errs if e not in before_errs]
    for e in after_errs:
        if e in before_errs:
            change.warnings.append(f"erro pré-existente no profile: {e}")


def plan_profile_set(context_root: Path, key: str, raw_value: str, schema: dict) -> Change:
    import copy

    from known_keys import schema_type_at, unknown_paths

    path = context_root / ".akp" / "profile.yml"
    before, data, err = _read(path)
    if err:
        return Change(path, before, before, blockers=[err])
    original = copy.deepcopy(data)

    if schema_type_at(schema, key) == "string":
        value = raw_value
    else:
        try:
            value = yaml.safe_load(raw_value)
        except yaml.YAMLError as exc:
            return Change(path, before, before,
                          blockers=[f"valor inválido para {key}: " + " ".join(str(exc).split())])
    _set_dotted(data, key, value)

    change = Change(path, before, dump(data))
    _schema_blockers(original, data, schema, change)
    if key in unknown_paths(data, schema):
        change.needs.add(FLAG_UNKNOWN)
        change.warnings.append(f"chave desconhecida: {key}")
    if key == "git.delivery_comment.enabled" and value is True:
        change.needs.add(FLAG_DELIVERY)
    return _finish(change)


def apply_change(change: Change, *, yes: bool, allow_unknown: bool,
                 allow_comment_loss: bool, allow_delivery_comment: bool) -> int:
    diff = difflib.unified_diff(
        change.before.splitlines(), change.after.splitlines(),
        fromfile=f"{change.path} (antes)", tofile=f"{change.path} (depois)", lineterm="",
    )
    text = "\n".join(diff)
    print(text if text else "(sem mudança)")
    for w in change.warnings:
        print(f"aviso: {w}")
    if change.blockers:
        for b in change.blockers:
            print(f"bloqueado: {b}")
        return 1

    granted = {FLAG_UNKNOWN: allow_unknown, FLAG_COMMENTS: allow_comment_loss,
               FLAG_DELIVERY: allow_delivery_comment}
    missing = sorted(f for f in change.needs if not granted[f])
    for f in missing:
        print(f"requer {_FLAG_HELP[f]}")
    if not yes:
        print("dry-run: nada gravado. Confirme com o humano e rode de novo com --yes.")
        return 0
    if missing:
        return 1
    change.path.parent.mkdir(parents=True, exist_ok=True)
    change.path.write_text(change.after, encoding="utf-8")
    print(f"gravado: {change.path}")
    return 0


def _registry_change(registry_path: Path, mutate) -> Change:
    if not registry_path.is_file():
        return Change(registry_path, "", "", blockers=["registry ausente: rode akp-init"])
    before, data, err = _read(registry_path)
    if err:
        return Change(registry_path, before, before, blockers=[err])
    if not before.strip():
        return Change(registry_path, before, before, blockers=["registry vazio: rode akp-init"])
    change = Change(registry_path, before, before)
    mutate(data, change)
    if not change.blockers:
        change.after = dump(data)
    return _finish(change)


def _contexts(data: dict) -> list | None:
    ctxs = data.get("contexts")
    if ctxs is None:
        return []
    return ctxs if isinstance(ctxs, list) else None


def _names(data: dict) -> list[str]:
    return [str(c.get("name")) for c in (_contexts(data) or []) if isinstance(c, dict)]


def plan_context_add(registry_path: Path, name: str, context_root: str) -> Change:
    root = Path(context_root).expanduser()

    def mutate(data: dict, change: Change) -> None:
        if name in _names(data):
            change.blockers.append(f"contexto '{name}' já registrado")
            return
        if not root.is_dir():
            change.blockers.append(f"{root} inexistente")
            return
        ctxs = _contexts(data)
        if ctxs is None:
            change.blockers.append("contexts não é uma lista; corrija o registry à mão")
            return
        ctxs.append({"name": name, "context_root": str(root.resolve())})
        data["contexts"] = ctxs
        change.copy_skeleton = not (root / ".akp").exists()
        if change.copy_skeleton:
            change.warnings.append(f"{root}/.akp ausente: use --skeleton para copiar o esqueleto")

    return _registry_change(registry_path, mutate)


def plan_context_remove(registry_path: Path, name: str) -> Change:
    def mutate(data: dict, change: Change) -> None:
        if name not in _names(data):
            change.blockers.append(f"contexto '{name}' não registrado")
            return
        data["contexts"] = [c for c in _contexts(data) or []
                            if not (isinstance(c, dict) and str(c.get("name")) == name)]
        if data.get("default_context") == name:
            del data["default_context"]
            change.warnings.append(f"default_context era '{name}' e foi removido")
        change.warnings.append("a pasta do corpus não é apagada")

    return _registry_change(registry_path, mutate)


def plan_default(registry_path: Path, name: str) -> Change:
    def mutate(data: dict, change: Change) -> None:
        if name not in _names(data):
            change.blockers.append(f"contexto '{name}' não registrado")
            return
        data["default_context"] = name

    return _registry_change(registry_path, mutate)


def plan_engine_root(registry_path: Path, path: str) -> Change:
    def mutate(data: dict, change: Change) -> None:
        if not (Path(path).expanduser() / "skills").is_dir():
            change.blockers.append(f"{path} não parece um clone do engine (sem skills/)")
            return
        data["engine_root"] = str(Path(path).expanduser().resolve())

    return _registry_change(registry_path, mutate)


def copy_skeleton(template_dir: Path, context_root: Path) -> bool:
    import shutil

    target = context_root / ".akp"
    if target.exists():
        return False
    shutil.copytree(template_dir, target, symlinks=False)
    return True


def plan_pack(context_root: Path, action: str, pack_id: str, schema: dict | None = None) -> Change:
    import copy

    import checks

    try:
        source, ids = checks.active_pack_source(context_root)
    except yaml.YAMLError as exc:
        p = context_root / ".akp" / "packs" / "packs.yml"
        return Change(p, "", "", blockers=["packs.yml YAML inválido: " + " ".join(str(exc).split())])
    if source == "packs.yml":
        path = context_root / ".akp" / "packs" / "packs.yml"
    else:
        path = context_root / ".akp" / "profile.yml"
    before, data, err = _read(path)
    if err:
        return Change(path, before, before, blockers=[err])
    original = copy.deepcopy(data)
    change = Change(path, before, before)

    if action == "add":
        if not (context_root / ".akp" / "packs" / pack_id / "pack.yml").is_file():
            change.blockers.append(f".akp/packs/{pack_id}/pack.yml ausente: não invento pack")
            return change
        if pack_id in ids:
            change.warnings.append(f"pack '{pack_id}' já ativo")
            return _finish(change)
        new_ids = ids + [pack_id]
    else:
        if pack_id not in ids:
            change.blockers.append(f"pack '{pack_id}' não está ativo")
            return change
        new_ids = [i for i in ids if i != pack_id]

    if source == "packs.yml":
        key = "packs" if "packs" in data and "active" not in data else "active"
        data[key] = new_ids
    else:
        data["packs"] = new_ids
        if schema is None:
            from engine import engine_root, registry_path

            registry, _ = checks.load_registry_safe(registry_path())
            schema = checks.load_schema(engine_root(registry or {}))
        _schema_blockers(original, data, schema, change)
    change.after = dump(data)
    return _finish(change)
