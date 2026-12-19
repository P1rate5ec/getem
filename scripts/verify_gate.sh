#!/usr/bin/env bash
# The getem verification gate (CLAUDE_ORCHESTRATOR_PROMPT.md section 7), from a clean clone,
# in a fresh virtual environment, with a temporary GETEM_HOME and no API keys.
#
#   bash scripts/verify_gate.sh [repository]     default: the repository this script lives in
#
# Prints one "PASS" or "FAIL" line per item and exits 1 if any item failed (0 when all pass,
# 2 when the gate itself could not start). Only committed work is checked: the clone is made
# from the repository's HEAD.
#
# Environment:
#   GATE_KEEP=1      keep the temporary folder (clone, venv, home, logs) and print its path
#   GATE_PORT=N      port for 'getem serve' (default: a free port picked at start)
#
# Actual commands and flags (where they differ from the text of section 7):
#   * 'getem serve' needs auth for everything except /api/health: '/' answers a logged-out
#     client with the "please log in" page (HTTP 401), and /api/* needs the bearer token in
#     <GETEM_HOME>/api_token. The gate checks exactly that.
#   * 'pip install -e ".[dev]"' needs PyPI (setuptools for the build, pytest). If it cannot
#     reach it, that item FAILS and the gate goes on with a venv that can see the system's
#     setuptools and pytest (--system-site-packages, --no-build-isolation), so the other
#     items are still checked; the overall result stays FAIL.
#   * new items: 'getem recheck pe-rollup-radar --offline' (exit 5 by design: nothing was
#     checked), 'getem watch pe-rollup-radar --gaps [--json]', a replay of the bundled sample
#     day, and 'python3 scripts/rollup_eval.py'.
#
# Only the server this script starts is stopped, by its PID. Nothing is sent anywhere: every
# run is --offline, and the secret scan only reads the clone.
set -u

SRC="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
SRC="$(git -C "$SRC" rev-parse --show-toplevel 2>/dev/null)" || { echo "verify_gate: $1 is not a git repository" >&2; exit 2; }
TMP="$(mktemp -d "${TMPDIR:-/tmp}/getem-gate.XXXXXX")" || exit 2
LOG="$TMP/logs"
mkdir -p "$LOG"
SERVER_PID=""
FAILS=0
ITEMS=0

cleanup() {
    if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
        kill "$SERVER_PID" 2>/dev/null
        wait "$SERVER_PID" 2>/dev/null
    fi
    if [ "${GATE_KEEP:-}" = "1" ]; then
        echo "kept: $TMP"
    else
        rm -rf "$TMP"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

pass() { ITEMS=$((ITEMS + 1)); printf 'PASS  %-46s %s\n' "$1" "${2:-}"; }
fail() { ITEMS=$((ITEMS + 1)); FAILS=$((FAILS + 1)); printf 'FAIL  %-46s %s\n' "$1" "${2:-}"; }
no_traceback() { ! grep -q "Traceback (most recent call last)" "$@"; }
# check NAME "allowed exit codes" command...: runs the command, output to $LOG/<n>.log
N=0
check() {
    local name="$1" allowed="$2"
    shift 2
    N=$((N + 1))
    local log="$LOG/$N.log"
    "$@" >"$log" 2>&1
    local code=$?
    if [[ " $allowed " == *" $code "* ]] && no_traceback "$log"; then
        pass "$name" "(exit $code)"
    else
        fail "$name" "(exit $code; allowed: $allowed; log: $log)"
        tail -n 15 "$log" | sed 's/^/      | /'
    fi
    return 0
}

# -- a clean clone, offline, no keys -------------------------------------------------------------
for v in ANTHROPIC_API_KEY OPENAI_API_KEY OPENAI_BASE_URL YOUTUBE_API_KEY SAM_API_KEY GETEM_ALLOW_CLOUD \
         GETEM_CONTACT GETEM_PROVIDER GETEM_MODEL GETEM_DB GETEM_NET_ALLOW_LOCAL ANGUS_HOME ANGUS_CONTACT; do
    unset "$v"
done
export GETEM_HOME="$TMP/home" GETEM_CACHE_DIR="$TMP/cache" PIP_DISABLE_PIP_VERSION_CHECK=1
echo "getem verification gate: $SRC @ $(git -C "$SRC" rev-parse --short HEAD) -> $TMP"

if git clone --quiet --no-hardlinks "$SRC" "$TMP/clone" >"$LOG/clone.log" 2>&1; then
    pass "clean clone" "($(git -C "$TMP/clone" rev-parse --short HEAD))"
else
    fail "clean clone" "(log: $LOG/clone.log)"
    exit 1
fi
cd "$TMP/clone" || exit 2

# -- python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" ----------------------
check "python3 -m venv .venv" "0" python3 -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate || { fail "activate .venv"; exit 1; }
N=$((N + 1))
if timeout 600 pip install -q -e ".[dev]" >"$LOG/pip.log" 2>&1; then
    pass 'pip install -e ".[dev]"'
else
    fail 'pip install -e ".[dev]"' "(no PyPI? log: $LOG/pip.log; going on with the system's setuptools and pytest)"
    deactivate 2>/dev/null
    rm -rf .venv
    python3 -m venv --system-site-packages .venv && . .venv/bin/activate \
        && pip install -q --no-build-isolation --no-deps --no-index -e . >>"$LOG/pip.log" 2>&1 \
        || { fail "fallback editable install"; exit 1; }
fi
command -v getem >/dev/null && [ "$(command -v getem)" = "$PWD/.venv/bin/getem" ] \
    && pass "getem is the venv's own command" "($(command -v getem))" || fail "getem is the venv's own command"

# -- the commands of section 7 ------------------------------------------------------------------------
N=$((N + 1))
python3 -m pytest -q -p no:cacheprovider >"$LOG/pytest.log" 2>&1
code=$?
summary="$(tail -n 1 "$LOG/pytest.log")"
if [ $code -eq 0 ] && ! grep -qE '[0-9]+ (failed|error)' <<<"$summary"; then pass "pytest -q" "($summary)"
else
    fail "pytest -q" "(exit $code: $summary; log: $LOG/pytest.log)"
    grep -E '^(FAILED|ERROR) ' "$LOG/pytest.log" | head -n 10 | sed 's/^/      | /'
fi

check "getem doctor" "0 5" getem doctor
N=$((N + 1))
slugs="$(getem list --slugs 2>"$LOG/list.err")"
count="$(printf '%s\n' "$slugs" | grep -c .)"
if getem list >"$LOG/list.log" 2>&1 && [ "$count" -eq 30 ] && grep -qx "pe-rollup-radar" <<<"$slugs"; then
    pass "getem list" "(30 methods, pe-rollup-radar among them)"
else fail "getem list" "($count slugs)"; fi
N=$((N + 1))
if getem example pe-rollup-radar >"$TMP/rr.json" 2>"$LOG/example.err" && python3 -m json.tool "$TMP/rr.json" >/dev/null; then
    pass "getem example pe-rollup-radar > rr.json" "(valid JSON)"
else fail "getem example pe-rollup-radar > rr.json"; fi
check "getem run pe-rollup-radar --offline (mock)" "0 5" \
    getem run pe-rollup-radar -i examples/pe-rollup-radar.json --offline --provider mock
check "getem watch pe-rollup-radar --offline" "0 5" getem watch pe-rollup-radar --offline
N=$((N + 1))
if getem history pe-rollup-radar >"$LOG/history.log" 2>&1 && no_traceback "$LOG/history.log" \
        && getem history pe-rollup-radar --json | python3 -c "import json,sys; d=json.load(sys.stdin); d=d.get('data',d); assert len(d['runs'])>=2, d['runs']"; then
    pass "getem history pe-rollup-radar" "(runs stored)"
else fail "getem history pe-rollup-radar" "(log: $LOG/history.log)"; fi

N=$((N + 1))
bad=""
for m in $slugs; do
    getem run "$m" -i "examples/$m.json" --offline --provider mock >"$LOG/m-$m.log" 2>&1
    c=$?
    case " 0 3 5 " in *" $c "*) no_traceback "$LOG/m-$m.log" || bad="$bad $m(traceback)";; *) bad="$bad $m(exit $c)";; esac
done
if [ -z "$bad" ]; then pass "every method runs (exit 0, 3 or 5)" "($count methods)"; else fail "every method runs" "($bad)"; fi

# -- the server, started and stopped by this script only ---------------------------------------------
PORT="${GATE_PORT:-$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')}"
getem serve --port "$PORT" --quiet >"$LOG/serve.log" 2>&1 &
SERVER_PID=$!
up=""
for _ in $(seq 1 100); do
    if curl -fsS -o /dev/null "http://127.0.0.1:$PORT/api/health" 2>/dev/null; then up=1; break; fi
    kill -0 "$SERVER_PID" 2>/dev/null || break
    sleep 0.1
done
if [ -n "$up" ]; then pass "getem serve --port $PORT" "(pid $SERVER_PID)"; else fail "getem serve --port $PORT" "(log: $LOG/serve.log)"; fi
N=$((N + 1))
ui_code="$(curl -sS -o "$LOG/ui.html" -w '%{http_code}' "http://127.0.0.1:$PORT/" 2>>"$LOG/ui.err")"
if { [ "$ui_code" = 200 ] || [ "$ui_code" = 401 ]; } && grep -qi "<html" "$LOG/ui.html" && grep -qi "getem" "$LOG/ui.html"; then
    pass "UI loads: GET /" "(HTTP $ui_code: $( [ "$ui_code" = 401 ] && echo 'the log-in page, as designed' || echo 'page'))"
else fail "UI loads: GET /" "(HTTP $ui_code)"; fi
N=$((N + 1))
if curl -fsS "http://127.0.0.1:$PORT/api/health" >"$LOG/health.json" 2>&1 && python3 -m json.tool "$LOG/health.json" >/dev/null; then
    pass "GET /api/health without a token" "(HTTP 200)"
else fail "GET /api/health without a token" "(log: $LOG/health.json)"; fi
N=$((N + 1))
noauth="$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/api/methods" 2>/dev/null)"
if [ "$noauth" = 401 ]; then pass "GET /api/methods without a token is refused" "(HTTP 401)"
else fail "GET /api/methods without a token is refused" "(HTTP $noauth)"; fi
N=$((N + 1))
if [ -r "$GETEM_HOME/api_token" ] && curl -fsS -H "Authorization: Bearer $(tr -d '\n' <"$GETEM_HOME/api_token")" \
        "http://127.0.0.1:$PORT/api/methods" 2>"$LOG/methods.err" \
        | python3 -c "import json,sys; d=json.load(sys.stdin); n=len(d['data'] if isinstance(d,dict) else d); assert n==30, n" \
        2>>"$LOG/methods.err"; then
    pass "GET /api/methods with the bearer token" "(30 methods)"
else fail "GET /api/methods with the bearer token" "(log: $LOG/methods.err)"; fi
kill "$SERVER_PID" 2>/dev/null
wait "$SERVER_PID" 2>/dev/null
if kill -0 "$SERVER_PID" 2>/dev/null; then fail "server stopped" "(pid $SERVER_PID)"; else pass "server stopped" "(pid $SERVER_PID)"; fi
SERVER_PID=""

N=$((N + 1))
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"gate","version":"0"}}}' \
    '{"jsonrpc":"2.0","method":"notifications/initialized"}' '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
    | timeout 60 getem mcp >"$LOG/mcp.log" 2>"$LOG/mcp.err"
if python3 - "$LOG/mcp.log" <<'PY'
import json, sys
lines = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8") if x.strip()]
tools = next(r["result"]["tools"] for r in lines if r.get("id") == 2)
assert len(tools) > 0
print(len(tools), "tools", file=sys.stderr)
PY
then pass "getem mcp: initialize + tools/list" "($(python3 -c "import json,sys; print(len(next(json.loads(l)['result']['tools'] for l in open(sys.argv[1]) if l.strip() and json.loads(l).get('id')==2)))" "$LOG/mcp.log") tools)"
else fail "getem mcp: initialize + tools/list" "(log: $LOG/mcp.log)"; fi

# the literal secret scan of section 7: must print nothing
N=$((N + 1))
found="$(grep -rInE 'sk-an''t-[A-Za-z0-9_-]{10,}|s''k-[A-Za-z0-9]{32,}|gh''p_[A-Za-z0-9]{20,}|github_p''at_|AKI''A[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KE''Y' --exclude-dir=.venv --exclude-dir=.git . ; find . -name '.env*' -not -path './.venv/*')"
if [ -z "$found" ]; then pass "secret scan" "(nothing found)"; else fail "secret scan" "($(wc -l <<<"$found") finding(s))"; printf '%s\n' "$found" | head -n 10 | sed 's/^/      | /'; fi

# -- the new commands ---------------------------------------------------------------------------------
check "getem recheck pe-rollup-radar --offline" "5" getem recheck pe-rollup-radar --offline
check "getem watch pe-rollup-radar --gaps" "0 5" getem watch pe-rollup-radar --gaps
N=$((N + 1))
getem watch pe-rollup-radar --gaps --json >"$LOG/gaps.json" 2>"$LOG/gaps.err"
code=$?
if { [ $code -eq 0 ] || [ $code -eq 5 ]; } && python3 -c "import json,sys; d=json.load(open(sys.argv[1])); d=d.get('data',d); assert 'days' in d and 'gaps' in d" "$LOG/gaps.json"; then
    pass "getem watch pe-rollup-radar --gaps --json" "(exit $code, valid ledger JSON)"
else fail "getem watch pe-rollup-radar --gaps --json" "(exit $code)"; fi
N=$((N + 1))
getem watch pe-rollup-radar --replay getem/data/nrd-2026-12-17-sample.txt --provider mock >"$LOG/replay.log" 2>&1
code=$?
if { [ $code -eq 0 ] || [ $code -eq 5 ]; } && grep -q "REPLAY" "$LOG/replay.log" && grep -q "2026-12-17" "$LOG/replay.log" && no_traceback "$LOG/replay.log"; then
    pass "replay of the bundled sample day" "(exit $code, dated 2026-12-17)"
else fail "replay of the bundled sample day" "(exit $code; log: $LOG/replay.log)"; fi
check "python3 scripts/rollup_eval.py" "0" python3 scripts/rollup_eval.py

echo "----"
if [ "$FAILS" -eq 0 ]; then
    echo "GATE PASSED: $ITEMS items"
    exit 0
fi
echo "GATE FAILED: $FAILS of $ITEMS items failed"
exit 1
