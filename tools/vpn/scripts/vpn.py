#!/usr/bin/env python3
"""vpn — liga, confere e desliga a VPN por qualquer provedor (adaptador).

  vpn.py --provider pritunl --set client=... --set profile_id=... --set address_prefix=10.11.40. status
  vpn.py --provider pritunl --set ... up --pin-file ARQ [--wait 60]
  vpn.py --provider pritunl --set ... down

Adaptadores ficam em scripts/providers/<provedor>.py (contrato no docstring do pritunl.py).
Exit: 0 ativo (up/status) ou desligado (down); 1 inativo/tempo esgotado; 3 erro de uso/cliente.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_provider(name: str):
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise ValueError(f"provedor inválido: {name}")
    path = HERE / "providers" / f"{name}.py"
    if not path.is_file():
        raise ValueError(f"adaptador '{name}' não existe em {path.parent}")
    spec = importlib.util.spec_from_file_location(f"vpn_provider_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_cfg(pairs: list[str]) -> dict:
    cfg = {}
    for p in pairs:
        if "=" not in p:
            raise ValueError(f"--set espera chave=valor, recebi '{p}'")
        k, v = p.split("=", 1)
        cfg[k] = v
    return cfg


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", required=True)
    ap.add_argument("--set", action="append", default=[], dest="cfg", metavar="chave=valor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("up")
    u.add_argument("--pin-file", required=True)
    u.add_argument("--wait", type=int, default=60)
    sub.add_parser("status")
    sub.add_parser("down")
    a = ap.parse_args()
    try:
        prov = load_provider(a.provider)
        cfg = parse_cfg(a.cfg)
        if a.cmd == "up":
            code, msg = prov.up(cfg, a.pin_file, a.wait)
        elif a.cmd == "status":
            code, msg = prov.status(cfg)
        else:
            code, msg = prov.down(cfg)
    except (ValueError, KeyError, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 3
    except Exception as e:  # ClientError de qualquer adaptador
        if type(e).__name__ != "ClientError":
            raise
        print(f"erro: {e}", file=sys.stderr)
        return 3
    print(msg, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
