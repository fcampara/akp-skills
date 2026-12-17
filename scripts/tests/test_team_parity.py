import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import team_parity as tp  # noqa: E402

MD = """# Regras

## Papel
- Faço o merge só com review aprovado.
- Espera longa vai para segundo plano
  e o turno termina.

| Ação | Quem |
|---|---|
| deploy | release |

Texto solto vira regra.
"""


def _setup(tmp_path: Path):
    src = tmp_path / "AGENTS.md"
    src.write_text(MD, encoding="utf-8")
    engine = tmp_path / "engine"
    (engine / "roles" / "release").mkdir(parents=True)
    (engine / "roles" / "release" / "ROLE.md").write_text("# Release", encoding="utf-8")
    ctx = tmp_path / "ctx"
    (ctx / ".akp").mkdir(parents=True)
    (ctx / ".akp" / "profile.yml").write_text("policies:\n  human_approval: [prod]\n", encoding="utf-8")
    ledger = ctx / ".akp" / "team" / "parity.yml"
    return src, engine, ctx, ledger


def test_extract_rules_joins_continuation_and_skips_table_header():
    rules = tp.extract_rules(MD)
    texts = [r["text"] for r in rules]
    assert "Espera longa vai para segundo plano e o turno termina." in texts
    assert "| deploy | release |" in texts
    assert not any("Ação" in t for t in texts)
    assert len(rules) == 4


def test_check_fails_until_every_rule_has_destination(tmp_path, capsys):
    src, engine, ctx, ledger = _setup(tmp_path)
    tp.main(["init", "--ledger", str(ledger), "--map", f"release={src}"])
    args = ["check", "--ledger", str(ledger), "--engine", str(engine), "--context", str(ctx)]
    assert tp.main(args) == 1

    data = yaml.safe_load(ledger.read_text(encoding="utf-8"))
    rules = data["agents"]["release"]["rules"]
    dests = ["role", "profile:policies.human_approval", "local", "dropped"]
    for item, to in zip(rules.values(), dests):
        item["to"] = to
    ledger.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert tp.main(args) == 1  # dropped sem approved_by

    list(rules.values())[3]["approved_by"] = "dono"
    ledger.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert tp.main(args) == 0


def test_new_rule_in_source_breaks_parity(tmp_path):
    src, engine, ctx, ledger = _setup(tmp_path)
    tp.main(["init", "--ledger", str(ledger), "--map", f"release={src}"])
    data = yaml.safe_load(ledger.read_text(encoding="utf-8"))
    for item in data["agents"]["release"]["rules"].values():
        item["to"] = "local"
    ledger.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    args = ["check", "--ledger", str(ledger), "--engine", str(engine), "--context", str(ctx)]
    assert tp.main(args) == 0
    src.write_text(MD + "\n- Regra nova do dono.\n", encoding="utf-8")
    assert tp.main(args) == 1


def test_invalid_destination_is_reported(tmp_path):
    src, engine, ctx, ledger = _setup(tmp_path)
    tp.main(["init", "--ledger", str(ledger), "--map", f"release={src}"])
    data = yaml.safe_load(ledger.read_text(encoding="utf-8"))
    for item in data["agents"]["release"]["rules"].values():
        item["to"] = "profile:environments.qa"
    ledger.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    args = ["check", "--ledger", str(ledger), "--engine", str(engine), "--context", str(ctx)]
    assert tp.main(args) == 1


def test_rerender_accepts_extension_and_flags_loss(tmp_path: Path):
    old = tmp_path / "old.md"
    new = tmp_path / "new.md"
    old.write_text(MD, encoding="utf-8")
    ext = MD.replace("- Faço o merge só com review aprovado.",
                     "- Faço o merge só com review aprovado. Pipeline verde também.")
    new.write_text(ext, encoding="utf-8")
    assert tp.main(["rerender", "--pair", f"{old}={new}"]) == 0
    new.write_text(ext.replace("Texto solto vira regra.\n", ""), encoding="utf-8")
    assert tp.lost_rules(MD, new.read_text(encoding="utf-8")) == ["Texto solto vira regra."]
    assert tp.main(["rerender", "--pair", f"{old}={new}"]) == 1


def test_rerender_moved_and_expected(tmp_path: Path):
    moved = MD.replace("- Faço o merge só com review aprovado.\n", "").replace(
        "Texto solto vira regra.", "Antes: checar. Faço o merge só com review aprovado. Texto solto vira regra.")
    assert tp.lost_rules(MD, moved) == []
    changed = MD.replace("| deploy | release |", "| deploy | devops |")
    assert tp.lost_rules(MD, changed) == ["| deploy | release |"]
    assert tp.lost_rules(MD, changed, ("| deploy",)) == []
