#!/usr/bin/env bash
# Preflight do runtime do engine AKP. Bash puro: roda mesmo sem Python.
# Saída: uma linha por item -> <nivel>|<item>|<mensagem>|<correcao>
# nivel: ok | aviso | erro. Exit 1 se houver erro.
# Overrides (testes): AKP_PREFLIGHT_PYTHON, AKP_PREFLIGHT_FNM, AKP_PREFLIGHT_GIT, AKP_PREFLIGHT_NPX.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ENGINE_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
REQUIREMENTS="${ENGINE_ROOT}/skills/akp-knowledge/scripts/requirements.txt"

PY="${AKP_PREFLIGHT_PYTHON:-python3}"
# Windows (instalador python.org, choco): só existe `python`, sem `python3`.
# Aceitar `python` se for 3.x; o item continua chamado python3.
if [ -z "${AKP_PREFLIGHT_PYTHON:-}" ] && ! command -v python3 >/dev/null 2>&1 \
   && command -v python >/dev/null 2>&1 \
   && python -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
  PY=python
fi
FNM="${AKP_PREFLIGHT_FNM:-fnm}"
GIT="${AKP_PREFLIGHT_GIT:-git}"
NPX="${AKP_PREFLIGHT_NPX:-npx}"

HAS_ERROR=0

emit() {
  # emit <nivel> <item> <mensagem> [correcao]
  printf '%s|%s|%s|%s\n' "$1" "$2" "$3" "${4:-}"
  if [ "$1" = "erro" ]; then HAS_ERROR=1; fi
}

# python3 + libs
if command -v "$PY" >/dev/null 2>&1; then
  emit ok python3 "$(command -v "$PY")"
  for mod in yaml jsonschema; do
    item="$mod"
    [ "$mod" = "yaml" ] && item="pyyaml"
    if "$PY" -c "import ${mod}" >/dev/null 2>&1; then
      emit ok "$item" "import ${mod}"
    else
      emit erro "$item" "import ${mod} falhou" "pip install -r ${REQUIREMENTS}"
    fi
  done
else
  emit erro python3 "python3 ausente" "instale Python 3"
  emit erro pyyaml "python3 ausente" "instale Python 3"
  emit erro jsonschema "python3 ausente" "instale Python 3"
fi

# fnm (gerencia node/npx). Hook não carrega o shell interativo: procurar em HOME também.
fnm_bin=""
if command -v "$FNM" >/dev/null 2>&1; then
  fnm_bin="$(command -v "$FNM")"
else
  for candidate in "${HOME:-}/.local/share/fnm/fnm" "${HOME:-}/.fnm/fnm"; do
    if [ -x "$candidate" ]; then fnm_bin="$candidate"; break; fi
  done
fi

if [ -n "$fnm_bin" ]; then
  emit ok fnm "$fnm_bin"
  # Sem `fnm env` aplicado (hook, shell não interativo) `fnm current` falha; cair para `fnm default`.
  current="$("$fnm_bin" current 2>/dev/null || true)"
  if [ -z "$current" ] || [ "$current" = "none" ]; then
    current="$("$fnm_bin" default 2>/dev/null || true)"
  fi
  if [ -z "$current" ] || [ "$current" = "none" ]; then
    emit aviso node "fnm sem Node ativo" "fnm install --lts && fnm default lts-latest"
  else
    emit ok node "$current"
  fi
else
  emit erro fnm "fnm ausente" "curl -fsSL https://fnm.vercel.app/install | bash"
  emit aviso node "fnm ausente" ""
fi

# git
if command -v "$GIT" >/dev/null 2>&1; then
  emit ok git "$(command -v "$GIT")"
else
  emit erro git "git ausente" "instale git"
fi

# npx
if command -v "$NPX" >/dev/null 2>&1; then
  emit ok npx "$(command -v "$NPX")"
else
  emit aviso npx "npx ausente" "afeta só o install multi-harness"
fi

exit "$HAS_ERROR"
