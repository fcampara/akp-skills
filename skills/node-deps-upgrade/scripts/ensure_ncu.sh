#!/usr/bin/env bash
# Portão mecânico: ncu está no PATH ou em node_modules/.bin?
# Nunca instala. status=ok (exit 0) | status=missing (exit 1).
set -euo pipefail

if command -v ncu >/dev/null 2>&1; then
  echo "status=ok"
  echo "via=path"
  echo "path=$(command -v ncu)"
  exit 0
fi

if [[ -x "${PWD}/node_modules/.bin/ncu" ]]; then
  echo "status=ok"
  echo "via=local"
  echo "path=${PWD}/node_modules/.bin/ncu"
  exit 0
fi

echo "status=missing"
exit 1
