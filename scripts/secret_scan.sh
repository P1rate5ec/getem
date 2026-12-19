#!/usr/bin/env bash
# Secret scan for the getem repository (the gate in CLAUDE_ORCHESTRATOR_PROMPT.md section 7).
#
#   bash scripts/secret_scan.sh [folder]      default: the repository this script lives in
#
# Prints nothing and exits 0 when the tree is clean. Otherwise prints each finding
# (file:line:text for a key-shaped string, or the path of a .env file) and exits 1.
# Exit 2 means the scan itself could not run.
#
# The patterns are split with '' so that this file does not match itself.
# .venv and .git are skipped. integrations/env.example is a template with empty
# values; its name does not start with ".env", so the file check ignores it.
set -u

root="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
cd "$root" || { echo "secret_scan: cannot open $root" >&2; exit 2; }

pattern='sk-an''t-[A-Za-z0-9_-]{10,}|s''k-[A-Za-z0-9]{32,}|gh''p_[A-Za-z0-9]{20,}|github_p''at_|AKI''A[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KE''Y'

hits="$(grep -rInE "$pattern" --exclude-dir=.venv --exclude-dir=.git . 2>/dev/null)"
grep_status=$?
if [ "$grep_status" -gt 1 ]; then
    echo "secret_scan: grep failed with status $grep_status" >&2
    exit 2
fi

env_files="$(find . -name '.env*' -not -path './.venv/*' -not -path './.git/*' 2>/dev/null)"

status=0
if [ -n "$hits" ]; then
    printf '%s\n' "$hits"
    status=1
fi
if [ -n "$env_files" ]; then
    printf '%s\n' "$env_files"
    status=1
fi
exit "$status"
