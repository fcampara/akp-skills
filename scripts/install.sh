#!/usr/bin/env bash
set -euo pipefail
ENGINE_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${HOME}/.cursor/skills"
mkdir -p "$DEST"
for d in "$ENGINE_ROOT"/skills/akp-*; do
  name="$(basename "$d")"
  ln -sfn "$d" "$DEST/$name"
done
echo "symlinked akp-* -> $DEST"
