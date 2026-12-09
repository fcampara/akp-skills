#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
HOOK_UNDER_TEST="$REPO_ROOT/hooks/session-start"
WRAPPER_UNDER_TEST="$REPO_ROOT/hooks/run-hook.cmd"

FAILURES=0
TEST_ROOT="$(mktemp -d)"

# O asserter usa node. Com fnm sem `fnm env` aplicado (shell não interativo,
# Windows) node não está no PATH: ativar o default antes de falhar.
if ! command -v node >/dev/null 2>&1 && command -v fnm >/dev/null 2>&1; then
    eval "$(fnm env 2>/dev/null)" || true
fi
if ! command -v node >/dev/null 2>&1; then
    echo "node ausente: instale via fnm (fnm install --lts) antes de rodar estes testes" >&2
    exit 1
fi

cleanup() {
    rm -rf "$TEST_ROOT"
}
trap cleanup EXIT

pass() { echo "  [PASS] $1"; }
fail() { echo "  [FAIL] $1"; FAILURES=$((FAILURES + 1)); }

make_home() {
    local home="$TEST_ROOT/$1/home"
    mkdir -p "$home"
    printf '%s\n' "$home"
}

assert_command_output() {
    local description="$1"
    local shape="$2"
    local contains="$3"
    local not_contains="$4"
    local home="$5"
    shift 5

    local output
    if ! output="$(env -i PATH="${PATH:-}" HOME="$home" "$@" 2>&1)"; then
        fail "$description"
        echo "    hook exited non-zero"
        echo "$output" | sed 's/^/      /'
        return
    fi

    if printf '%s' "$output" | \
        EXPECT_SHAPE="$shape" \
        EXPECT_CONTAINS="$contains" \
        EXPECT_NOT_CONTAINS="$not_contains" \
        node -e '
const fs = require("fs");
const input = fs.readFileSync(0, "utf8");
let payload;
try { payload = JSON.parse(input); }
catch (error) { console.error("invalid JSON: " + error.message); process.exit(1); }
function hasOwn(object, key) { return Object.prototype.hasOwnProperty.call(object, key); }
function fail(message) { console.error(message); process.exit(1); }
const shape = process.env.EXPECT_SHAPE;
let context;
if (shape === "nested") {
  if (!hasOwn(payload, "hookSpecificOutput")) fail("missing hookSpecificOutput");
  if (hasOwn(payload, "additional_context") || hasOwn(payload, "additionalContext")) {
    fail("nested output also included a top-level context field");
  }
  const hookOutput = payload.hookSpecificOutput;
  if (!hookOutput || hookOutput.hookEventName !== "SessionStart") fail("bad nested shape");
  context = hookOutput.additionalContext;
} else if (shape === "cursor") {
  if (hasOwn(payload, "hookSpecificOutput")) fail("cursor output included hookSpecificOutput");
  if (!hasOwn(payload, "additional_context")) fail("cursor output missing additional_context");
  if (hasOwn(payload, "additionalContext")) fail("cursor output included additionalContext");
  context = payload.additional_context;
} else if (shape === "sdk") {
  if (hasOwn(payload, "hookSpecificOutput")) fail("sdk output included hookSpecificOutput");
  if (!hasOwn(payload, "additionalContext")) fail("sdk output missing additionalContext");
  if (hasOwn(payload, "additional_context")) fail("sdk output included additional_context");
  context = payload.additionalContext;
} else { fail("unknown shape " + shape); }
if (typeof context !== "string" || context.trim() === "") fail("empty context");
const expectedText = process.env.EXPECT_CONTAINS || "";
if (expectedText && !context.includes(expectedText)) {
  fail("missing: " + expectedText);
}
const forbiddenTexts = (process.env.EXPECT_NOT_CONTAINS || "").split("\u001f").filter(Boolean);
for (const forbiddenText of forbiddenTexts) {
  if (context.includes(forbiddenText)) fail("forbidden: " + forbiddenText);
}
'; then
        pass "$description"
    else
        fail "$description"
        echo "    output:"
        echo "$output" | sed 's/^/      /'
    fi
}

echo "SessionStart hook output tests"

SEP=$'\037'
FORBIDDEN="You have superpowers${SEP}brainstorming${SEP}Let's make a react"

claude_home="$(make_home claude-code)"
assert_command_output \
    "Claude Code emits nested SessionStart additionalContext" \
    "nested" \
    "using-akp" \
    "$FORBIDDEN" \
    "$claude_home" \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"

wrapper_home="$(make_home run-hook-wrapper)"
assert_command_output \
    "run-hook.cmd wrapper dispatches to session-start" \
    "nested" \
    "akp-analyse" \
    "" \
    "$wrapper_home" \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$WRAPPER_UNDER_TEST" session-start

cursor_home="$(make_home cursor)"
assert_command_output \
    "Cursor emits top-level additional_context only" \
    "cursor" \
    "plugin_root=" \
    "" \
    "$cursor_home" \
    CURSOR_PLUGIN_ROOT="$REPO_ROOT" \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"

copilot_home="$(make_home copilot-cli)"
assert_command_output \
    "Copilot CLI emits top-level additionalContext only" \
    "sdk" \
    "using-akp" \
    "" \
    "$copilot_home" \
    COPILOT_CLI=1 \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"

stub_dir="$TEST_ROOT/stubs"
mkdir -p "$stub_dir"
printf '#!/usr/bin/env bash\nif [ "${1:-}" = current ]; then echo v20.0.0; fi\n' > "$stub_dir/fnm"
chmod +x "$stub_dir/fnm"

ok_home="$(make_home preflight-ok)"
assert_command_output \
    "Runtime completo não injeta aviso de runtime" \
    "nested" \
    "using-akp" \
    "AKP: runtime incompleto (" \
    "$ok_home" \
    AKP_PREFLIGHT_FNM="$stub_dir/fnm" \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"

for shape in nested cursor sdk; do
    py_home="$(make_home "no-python-$shape")"
    extra=()
    case "$shape" in
        cursor) extra=(CURSOR_PLUGIN_ROOT="$REPO_ROOT") ;;
        sdk) extra=(COPILOT_CLI=1) ;;
    esac
    assert_command_output \
        "Sem python3 avisa runtime incompleto ($shape)" \
        "$shape" \
        "AKP: runtime incompleto (python3" \
        "" \
        "$py_home" \
        AKP_PREFLIGHT_PYTHON=python3-nao-existe \
        AKP_PREFLIGHT_FNM="$stub_dir/fnm" \
        "${extra[@]}" \
        CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
        bash "$HOOK_UNDER_TEST"
done

fnm_home="$(make_home no-fnm)"
assert_command_output \
    "Sem fnm avisa runtime incompleto com akp-config check" \
    "nested" \
    "fnm). Rode akp-config check antes de skills akp-*." \
    "" \
    "$fnm_home" \
    AKP_PREFLIGHT_FNM=fnm-nao-existe \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"

weird_preflight="$TEST_ROOT/weird-preflight.sh"
printf '%s\n' '#!/usr/bin/env bash' 'printf "%s\n" "erro|py\"th\\on|x|"' > "$weird_preflight"
weird_home="$(make_home weird-preflight)"
assert_command_output \
    "Nome de item com aspas/barra vira JSON válido" \
    "nested" \
    'AKP: runtime incompleto (py"th\on)' \
    "" \
    "$weird_home" \
    AKP_PREFLIGHT_SCRIPT="$weird_preflight" \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"

hang_preflight="$TEST_ROOT/hang-preflight.sh"
printf '%s\n' '#!/usr/bin/env bash' 'sleep 30' 'echo "erro|nunca|x|"' > "$hang_preflight"
hang_home="$(make_home hang-preflight)"
hang_start=$SECONDS
assert_command_output \
    "Preflight travado não segura o hook" \
    "nested" \
    "using-akp" \
    "nunca" \
    "$hang_home" \
    AKP_PREFLIGHT_SCRIPT="$hang_preflight" \
    CLAUDE_PLUGIN_ROOT="$REPO_ROOT" \
    bash "$HOOK_UNDER_TEST"
if [ $((SECONDS - hang_start)) -le 10 ]; then
    pass "Preflight travado: hook termina em até 10s ($((SECONDS - hang_start))s)"
else
    fail "Preflight travado: hook levou $((SECONDS - hang_start))s"
fi

if [[ "$FAILURES" -gt 0 ]]; then
    echo "STATUS: FAILED ($FAILURES failure(s))"
    exit 1
fi
echo "STATUS: PASSED"
