#!/usr/bin/env python3
"""gcp_ro — executa gcloud/kubectl apenas em modo leitura.

  gcp_ro.py gcloud --project P <args...>
  gcp_ro.py kubectl --context C [-n NS] <args...>
  gcp_ro.py --selftest

Recusa (exit 2) tudo que não for leitura conhecida, exige --project/--context
explícito e nunca lê valor de segredo. Não liga VPN.
Exit: 0 ok, 2 recusado, 3 erro.
"""
from __future__ import annotations

import subprocess
import sys

G_READ = {"list", "describe", "read", "get-iam-policy", "get-value", "get-credentials-info"}
G_DENY_WORDS = {"create", "delete", "update", "add-iam-policy-binding", "remove-iam-policy-binding",
                "set-iam-policy", "import", "export", "deploy", "ssh", "scp", "reset", "resize",
                "patch", "start", "stop", "restart", "enable", "disable", "set", "submit", "cancel",
                "versions", "access"}
K_READ = {"get", "describe", "logs", "top", "version", "events", "api-resources", "cluster-info"}
K_ROLLOUT_OK = {"status", "history"}


def check_gcloud(args: list[str]) -> str | None:
    if "--project" not in args and not any(a.startswith("--project=") for a in args):
        return "gcloud exige --project explícito"
    words = [a for a in args if not a.startswith("-")]
    if "secrets" in words and ({"access", "versions"} & set(words)):
        return "valor de segredo não pode ser lido"
    if G_DENY_WORDS & set(words) - {"set"} and not (G_READ & set(words)):
        return "verbo de escrita recusado"
    if not (G_READ & set(words)):
        return "só list/describe/read são permitidos"
    if {"add-iam-policy-binding", "remove-iam-policy-binding", "set-iam-policy"} & set(words):
        return "IAM só por IaC"
    return None


def check_kubectl(args: list[str]) -> str | None:
    if "--context" not in args and not any(a.startswith("--context=") for a in args):
        return "kubectl exige --context explícito"
    words = [a for a in args if not a.startswith("-")]
    verb = next((w for w in words if w in K_READ | {"rollout", "apply", "delete", "exec", "edit", "patch",
                                                    "scale", "create", "replace", "cp", "port-forward",
                                                    "drain", "cordon", "label", "annotate", "run"}), None)
    if verb is None:
        return "verbo desconhecido"
    if verb == "rollout":
        return None if set(words) & K_ROLLOUT_OK else "rollout só status/history"
    if verb not in K_READ:
        return f"'{verb}' não é leitura"
    if verb in ("get", "describe") and any(w in ("secret", "secrets") for w in words):
        return "valor de segredo não pode ser lido"
    if "-o" in args or any(a.startswith(("-o=", "--output")) for a in args):
        out = " ".join(args)
        if "secret" in out:
            return "saída de segredo recusada"
    return None


def selftest() -> int:
    cases = [
        (check_gcloud, ["compute", "instances", "list", "--project", "p"], True),
        (check_gcloud, ["compute", "instances", "list"], False),
        (check_gcloud, ["projects", "add-iam-policy-binding", "p", "--project", "p"], False),
        (check_gcloud, ["secrets", "versions", "access", "1", "--secret", "s", "--project", "p"], False),
        (check_gcloud, ["run", "services", "delete", "x", "--project", "p"], False),
        (check_kubectl, ["--context", "c", "get", "pods"], True),
        (check_kubectl, ["--context", "c", "get", "secret", "x"], False),
        (check_kubectl, ["--context", "c", "delete", "pod", "x"], False),
        (check_kubectl, ["--context", "c", "rollout", "status", "deploy/x"], True),
        (check_kubectl, ["--context", "c", "rollout", "restart", "deploy/x"], False),
        (check_kubectl, ["get", "pods"], False),
    ]
    bad = [c for c in cases if (c[0](c[1]) is None) != c[2]]
    print("selftest ok" if not bad else f"selftest FALHOU: {bad}")
    return 0 if not bad else 3


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if len(a) < 2 or a[0] not in ("gcloud", "kubectl"):
        print(__doc__, file=sys.stderr)
        return 3
    tool, rest = a[0], a[1:]
    err = (check_gcloud if tool == "gcloud" else check_kubectl)(rest)
    if err:
        print(f"RECUSADO: {err}", file=sys.stderr)
        return 2
    try:
        return subprocess.run([tool, *rest]).returncode
    except FileNotFoundError:
        print(f"{tool} não encontrado", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
