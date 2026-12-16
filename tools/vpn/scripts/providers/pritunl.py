"""Adaptador Pritunl para a ferramenta vpn.

Contrato de um adaptador (igual para qualquer provedor):
  status(cfg)             -> (código, mensagem)   0 ativo, 1 inativo, 3 erro
  up(cfg, pin_file, wait) -> (código, mensagem)
  down(cfg)               -> (código, mensagem)   0 desligado, 1 ainda ativo
  ClientError             exceção para falha do cliente (vira exit 3)
cfg: client (padrão pritunl-client), profile_id, address_prefix (opcional).
O PIN vai por stdin a partir de arquivo do cofre; nunca em argumento nem saída.
"""
from __future__ import annotations

import re
import subprocess
import time

ADDR = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


class ClientError(Exception):
    pass


def parse_list(out: str, profile: str) -> tuple[str | None, str | None]:
    """Devolve (estado, endereço) do perfil na saída de `pritunl-client list`."""
    for line in out.splitlines():
        if profile in line:
            state = "Active" if re.search(r"\bActive\b", line) else "Inactive" if re.search(r"\bInactive\b", line) else "Other"
            m = ADDR.search(line.split(profile, 1)[1])
            return state, (m.group(1) if m else None)
    return None, None


def _run(cfg: dict, *args: str, stdin: bytes | None = None) -> str:
    client = cfg.get("client") or "pritunl-client"
    try:
        r = subprocess.run([client, *args], input=stdin, capture_output=True, timeout=120)
    except FileNotFoundError:
        raise ClientError(f"pritunl-client não encontrado em '{client}'.")
    except subprocess.TimeoutExpired:
        raise ClientError("pritunl-client não respondeu a tempo.")
    return (r.stdout + r.stderr).decode("utf-8", "replace")


def status(cfg: dict) -> tuple[int, str]:
    profile = cfg["profile_id"]
    state, addr = parse_list(_run(cfg, "list"), profile)
    if state is None:
        return 3, f"perfil {profile} não encontrado em `pritunl-client list`"
    prefix = cfg.get("address_prefix") or ""
    ok = state == "Active" and (not prefix or (addr or "").startswith(prefix))
    msg = f"{profile}: {state}" + (f" {addr}" if addr else "")
    if state == "Active" and not ok:
        msg += f" (esperado prefixo {prefix})"
    return (0 if ok else 1), msg


def up(cfg: dict, pin_file: str, wait: int = 60) -> tuple[int, str]:
    with open(pin_file, "rb") as fh:
        pin = fh.read()
    _run(cfg, "start", cfg["profile_id"], "-r", stdin=pin)
    deadline = time.time() + wait
    while time.time() < deadline:
        code, msg = status(cfg)
        if code == 0:
            return 0, msg
        time.sleep(5)
    return 1, "VPN não ficou ativa a tempo; veja `pritunl-client logs` (AUTH_FAILED = PIN/perfil errado)."


def down(cfg: dict) -> tuple[int, str]:
    _run(cfg, "stop", cfg["profile_id"])
    time.sleep(2)
    state, _ = parse_list(_run(cfg, "list"), cfg["profile_id"])
    return (0 if state == "Inactive" else 1), f"{cfg['profile_id']}: {state}"
