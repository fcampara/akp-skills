import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import replay_blind  # noqa: E402


def test_pack_and_reveal(tmp_path):
    files = {}
    for label in ("base", "inv", "dom"):
        f = tmp_path / f"{label}.md"
        f.write_text(f"saida {label}", encoding="utf-8")
        files[label] = f
    run = tmp_path / "run"
    out = replay_blind.pack(run, [f"{k}={v}" for k, v in files.items()], seed=7)
    assert len(out["cego"]) == 3
    assert not any(label in name for name in out["cego"] for label in files)
    mapa = json.loads((run / ".mapa.json").read_text(encoding="utf-8"))
    for anon, label in mapa.items():
        assert (run / "cego" / f"{anon}.md").read_text(encoding="utf-8") == f"saida {label}"
    anon_base = next(k for k, v in mapa.items() if v == "base")
    assert replay_blind.reveal(run, anon_base)["versao"] == "base"
