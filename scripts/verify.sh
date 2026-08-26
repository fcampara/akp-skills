#!/usr/bin/env bash
# Portão mecânico da fase 1: tools do engine vs golden pré-migração do contexto.
set -euo pipefail

usage() {
  echo "usage: verify.sh --context <path>" >&2
  exit 2
}

CONTEXT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --context)
      [[ $# -ge 2 ]] || usage
      CONTEXT="$2"
      shift 2
      ;;
    --context=*)
      CONTEXT="${1#--context=}"
      shift
      ;;
    -h|--help)
      usage
      ;;
    *)
      echo "unknown arg: $1" >&2
      usage
      ;;
  esac
done

[[ -n "$CONTEXT" ]] || usage

CONTEXT="${CONTEXT/#\~/${HOME}}"
if [[ ! -d "$CONTEXT" ]]; then
  echo "FAIL context inexistente: $CONTEXT" >&2
  exit 2
fi
CONTEXT="$(cd "$CONTEXT" && pwd)"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS="$(cd "$SCRIPT_DIR/../skills/akp-knowledge/scripts" && pwd)"
COMPARE="$SCRIPT_DIR/compare_retrieve.py"
GOLDEN="$CONTEXT/docs/superpowers/golden/pre-akp"
LEGACY_BUILD="$CONTEXT/docs/tools/build_graph.py"

if [[ ! -d "$GOLDEN" ]]; then
  echo "FAIL golden ausente: $GOLDEN" >&2
  exit 1
fi

run_py() {
  env -u AKP_CONTEXT python3 "$@" --context "$CONTEXT"
}

TMP="$(mktemp -d)"
SNAP="$TMP/snap"
mkdir -p "$SNAP"
if [[ -d "$CONTEXT/graph" ]]; then
  cp -a "$CONTEXT/graph" "$SNAP/graph"
fi

restore_context_graph() {
  if [[ -d "$SNAP/graph" ]]; then
    rm -rf "$CONTEXT/graph" && cp -a "$SNAP/graph" "$CONTEXT/graph"
  else
    rm -rf "$CONTEXT/graph"
  fi
  rm -rf "$TMP"
}
trap restore_context_graph EXIT

failed=0

pass() {
  echo "PASS $1"
}

fail() {
  echo "FAIL $1"
  failed=1
}

VIEWER_DIR="$(cd "$SCRIPT_DIR/../packages/viewer" && pwd)"
if [[ -d "$VIEWER_DIR" ]]; then
  if command -v rg >/dev/null 2>&1; then
    rg_paths=("$VIEWER_DIR/src" "$VIEWER_DIR/index.html" "$VIEWER_DIR/vite.config.ts")
    if [[ -d "$VIEWER_DIR/scripts" ]]; then
      rg_paths+=("$VIEWER_DIR/scripts")
    fi
    hits="$(rg -i 'cerc|depositaria|cerc2-' \
      --glob '!node_modules/**' --glob '!dist/**' --glob '!package-lock.json' \
      "${rg_paths[@]}" 2>/dev/null || true)"
    if [[ -n "$hits" ]]; then
      fail "viewer-no-company"
      echo "$hits" >&2
    else
      pass "viewer-no-company"
    fi
  else
    fail "viewer-no-company (rg ausente)"
  fi
fi

canonicalize_graph() {
  python3 "$COMPARE" canonicalize "$CONTEXT/graph/nodes.json"
  python3 "$COMPARE" canonicalize "$CONTEXT/graph/edges.json"
}

set +e
run_py "$TOOLS/validate_knowledge.py" --forbid-related >"$TMP/validate.out"
got_validate=$?
set -e
expected_validate="$(tr -d '[:space:]' < "$GOLDEN/validate-forbid-related.exit")"
if [[ "$got_validate" == "$expected_validate" ]]; then
  pass "validate-forbid-related"
else
  fail "validate-forbid-related (exit ${got_validate}, expected ${expected_validate})"
fi

set +e
run_py "$TOOLS/build_graph.py" >"$TMP/build_graph_akp.out"
got_build=$?
set -e
if [[ "$got_build" -eq 0 ]]; then
  pass "build_graph"
else
  fail "build_graph (exit ${got_build})"
fi

shopt -s nullglob
for golden in "$GOLDEN"/flow-*.json; do
  name="$(basename "$golden")"
  id="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["root"])' "$golden")"
  set +e
  run_py "$TOOLS/retrieve_knowledge.py" --mode flow --id "$id" \
    >"$TMP/$name"
  got_flow=$?
  set -e
  if [[ "$got_flow" -ne 0 ]]; then
    fail "retrieve-$name (exit ${got_flow})"
  elif python3 "$COMPARE" flow "$TMP/$name" "$golden"; then
    pass "retrieve-$name"
  else
    fail "retrieve-$name"
  fi
done

for golden in "$GOLDEN"/search-*.json; do
  name="$(basename "$golden")"
  query="${name#search-}"
  query="${query%.json}"
  set +e
  run_py "$TOOLS/retrieve_knowledge.py" --mode search --query "$query" --limit 10 \
    >"$TMP/$name"
  got_search=$?
  set -e
  if [[ "$got_search" -ne 0 ]]; then
    fail "retrieve-$name (exit ${got_search})"
  elif python3 "$COMPARE" search "$TMP/$name" "$golden"; then
    pass "retrieve-$name"
  else
    fail "retrieve-$name"
  fi
done

canonicalize_graph
cp "$CONTEXT/graph/nodes.json" "$TMP/akp-nodes.json"
cp "$CONTEXT/graph/edges.json" "$TMP/akp-edges.json"

if [[ ! -f "$LEGACY_BUILD" ]]; then
  fail "graph-nodes (docs/tools/build_graph.py ausente)"
  fail "graph-edges (docs/tools/build_graph.py ausente)"
else
  set +e
  (
    cd "$CONTEXT"
    python3 "$LEGACY_BUILD"
  ) >"$TMP/build_graph_legacy.out"
  got_legacy=$?
  set -e
  if [[ "$got_legacy" -ne 0 ]]; then
    fail "graph-nodes (legacy build_graph exit ${got_legacy})"
    fail "graph-edges (legacy build_graph exit ${got_legacy})"
  else
    canonicalize_graph
    if python3 "$COMPARE" graph-nodes "$TMP/akp-nodes.json" "$CONTEXT/graph/nodes.json"; then
      pass "graph-nodes"
    else
      fail "graph-nodes"
    fi
    if python3 "$COMPARE" graph-edges "$TMP/akp-edges.json" "$CONTEXT/graph/edges.json"; then
      pass "graph-edges"
    else
      fail "graph-edges"
    fi
  fi
fi

if [[ "$failed" -ne 0 ]]; then
  exit 1
fi
exit 0
