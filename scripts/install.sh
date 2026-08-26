#!/usr/bin/env bash
# Instala fallback (npx skills) se o harness não carregar o plugin do clone.
# Primário: Cursor/Claude apontam para ESTE diretório (.cursor-plugin / .claude-plugin).
# Fonte: este clone. Sem marketplace.
set -euo pipefail
ENGINE_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

install_cursor_fallback() {
  local dest="${HOME}/.cursor/skills"
  mkdir -p "$dest"
  local d name
  for d in "$ENGINE_ROOT"/skills/akp-*; do
    [[ -d "$d" ]] || continue
    name="$(basename "$d")"
    ln -sfn "$d" "$dest/$name"
  done
  echo "fallback: symlink akp-* -> $dest (só Cursor; instale Node para npx skills)"
}

if ! command -v npx >/dev/null 2>&1; then
  echo "npx ausente — install só Cursor" >&2
  install_cursor_fallback
  exit 0
fi

IFS=',' read -r -a agents <<< "${AKP_SKILLS_AGENTS:-cursor,claude-code,github-copilot}"
args=(add "$ENGINE_ROOT" -g --skill '*' -y)
for a in "${agents[@]}"; do
  a="${a#"${a%%[![:space:]]*}"}"
  a="${a%"${a##*[![:space:]]}"}"
  [[ -n "$a" ]] || continue
  args+=(--agent "$a")
done

npx --yes skills "${args[@]}"

# npx skills copia para ~/.agents/skills. No clone local, forçar symlink
# para o engine — senão o install congela um snapshot e o próximo edit some.
if [[ -d "${HOME}/.agents/skills" ]]; then
  mkdir -p "${HOME}/.cursor/skills"
  for d in "$ENGINE_ROOT"/skills/akp-*; do
    [[ -d "$d" ]] || continue
    name="$(basename "$d")"
    rm -rf "${HOME}/.agents/skills/${name}"
    ln -sfn "$d" "${HOME}/.agents/skills/${name}"
    ln -sfn "$d" "${HOME}/.cursor/skills/${name}"
  done
  echo "symlink engine → ~/.agents/skills e ~/.cursor/skills"
fi
