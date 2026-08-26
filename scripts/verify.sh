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
CERC_BUILD="$CONTEXT/docs/tools/build_graph.py"

if [[ ! -d "$GOLDEN" ]]; then
  echo "FAIL golden ausente: $GOLDEN" >&2
  exit 1
fi

run_py() {
  env -u AKP_CONTEXT python3 "$@" --context "$CONTEXT"
}

TMP="$(mktemp -d)"
GRAPH_FULL="$TMP/graph-full"
GRAPH_RESTORE="$TMP/graph-restore"
mkdir -p "$GRAPH_FULL" "$GRAPH_RESTORE"
if [[ -d "$CONTEXT/graph" ]]; then
  cp -a "$CONTEXT/graph/." "$GRAPH_FULL/"
fi
for f in README.md metadata.json nodes.json search-index.json edges.json; do
  if [[ -f "$CONTEXT/graph/$f" ]]; then
    cp -a "$CONTEXT/graph/$f" "$GRAPH_RESTORE/$f"
  fi
done

restore_context_graph() {
  local f
  if [[ -d "$CONTEXT/graph" ]]; then
    for f in README.md metadata.json nodes.json search-index.json edges.json; do
      if [[ -f "$GRAPH_RESTORE/$f" ]]; then
        cp -a "$GRAPH_RESTORE/$f" "$CONTEXT/graph/$f"
      fi
    done
    if [[ -d "$GRAPH_FULL" ]]; then
      cp -a "$GRAPH_FULL/." "$CONTEXT/graph/"
    fi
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

set +e
run_py "$TOOLS/retrieve_knowledge.py" --mode flow --id svc:securities-api \
  >"$TMP/flow-svc-securities-api.json"
got_flow=$?
set -e
if [[ "$got_flow" -ne 0 ]]; then
  fail "retrieve-flow-svc:securities-api (exit ${got_flow})"
elif python3 "$COMPARE" flow "$TMP/flow-svc-securities-api.json" \
  "$GOLDEN/flow-svc-securities-api.json"; then
  pass "retrieve-flow-svc:securities-api"
else
  fail "retrieve-flow-svc:securities-api"
fi

set +e
run_py "$TOOLS/retrieve_knowledge.py" --mode search --query "PU" --limit 10 \
  >"$TMP/search-PU.json"
got_search=$?
set -e
if [[ "$got_search" -ne 0 ]]; then
  fail "retrieve-search-PU (exit ${got_search})"
elif python3 "$COMPARE" search "$TMP/search-PU.json" "$GOLDEN/search-PU.json"; then
  pass "retrieve-search-PU"
else
  fail "retrieve-search-PU"
fi

canonicalize_graph
cp "$CONTEXT/graph/nodes.json" "$TMP/akp-nodes.json"
cp "$CONTEXT/graph/edges.json" "$TMP/akp-edges.json"

if [[ ! -f "$CERC_BUILD" ]]; then
  fail "graph-nodes (docs/tools/build_graph.py ausente)"
  fail "graph-edges (docs/tools/build_graph.py ausente)"
else
  set +e
  (
    cd "$CONTEXT"
    python3 "$CERC_BUILD"
  ) >"$TMP/build_graph_cerc.out"
  got_cerc=$?
  set -e
  if [[ "$got_cerc" -ne 0 ]]; then
    fail "graph-nodes (CERC build_graph exit ${got_cerc})"
    fail "graph-edges (CERC build_graph exit ${got_cerc})"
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
