#!/usr/bin/env bash
# getem daily Roll-Up Radar job: one feed run (with catch-up of missed days) and then
# the Form D re-check of pending names. Safe to run more than once a day.
#
#   integrations/schedule/getem-daily.sh            # what cron, systemd and launchd call
#
# Settings come from the environment, or from ~/.config/getem/daily.env when it exists
# (copy daily.env.example there; it holds GETEM_CONTACT, which the SEC asks for).
#
# Exit code (the worst of the two steps):
#   0  healthy: the feed was read and every required source answered
#   5  partial: it ran, but a feed day is a GAP or a source was down (LIVE FEED FAILED,
#      SOURCES DOWN). The next run tries the missing days again. Look at the log.
#   1  error: something failed or could not be saved. Look at the log.
#   2  setup problem (getem not found, bad setting)
# Output goes to stdout/stderr and to <GETEM_HOME>/logs/daily-<UTC date>.log.

set -u
umask 077

CONFIG="${GETEM_DAILY_ENV:-$HOME/.config/getem/daily.env}"
if [ -f "$CONFIG" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$CONFIG"
  set +a
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -n "${GETEM_BIN:-}" ]; then
  BIN="$GETEM_BIN"
elif [ -x "$HERE/../../.venv/bin/getem" ]; then
  BIN="$HERE/../../.venv/bin/getem"          # the checkout's own virtualenv
elif command -v getem >/dev/null 2>&1; then
  BIN="$(command -v getem)"
else
  echo "getem-daily: cannot find the getem command; set GETEM_BIN in $CONFIG" >&2
  exit 2
fi

DATA="${GETEM_HOME:-${ANGUS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/getem}}"
LOGDIR="${GETEM_LOG_DIR:-$DATA/logs}"
mkdir -p "$LOGDIR" && chmod 700 "$LOGDIR" 2>/dev/null
LOG="$LOGDIR/daily-$(date -u +%Y-%m-%d).log"

run() {  # run one step, copy its output to the log, return its exit code
  echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) getem $*" | tee -a "$LOG"
  "$BIN" "$@" 2>&1 | tee -a "$LOG"
  local rc="${PIPESTATUS[0]}"
  echo "== exit $rc" | tee -a "$LOG"
  return "$rc"
}

if [ -z "${GETEM_CONTACT:-${ANGUS_CONTACT:-}}" ]; then
  echo "getem-daily: GETEM_CONTACT is not set: SEC Form D checks will be 'not checked' (set it in $CONFIG)" | tee -a "$LOG" >&2
fi

run watch pe-rollup-radar; w=$?
run recheck pe-rollup-radar; r=$?

worst=0
for rc in "$w" "$r"; do
  if [ "$rc" -ne 0 ] && [ "$rc" -ne 5 ]; then worst=1; break; fi
  [ "$rc" -eq 5 ] && worst=5
done
[ "$w" -eq 2 ] && worst=2
echo "== $(date -u +%Y-%m-%dT%H:%M:%SZ) daily job done: watch=$w recheck=$r -> exit $worst" | tee -a "$LOG"
exit "$worst"
