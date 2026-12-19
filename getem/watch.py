"""Scheduled radar runs.

'getem watch <method>' does one run and stores it (put it in cron or a systemd timer
for a daily radar). '--every HOURS' keeps the process running and repeats the run.
For the Roll-Up Radar each run also catches up on missed feed days and keeps the gap
ledger and the feed archive (see radar_ops.py).
The input comes from, in order: --input, the saved watch input
('getem watch <method> --input f.json --save'), the method's own live default (the
Roll-Up Radar follows the daily feed), the method's bundled example.

A scheduled run that could not do its job never reports ok: a feed that failed, a
source that was down or a run that could not be saved ends with a non-zero exit code.
"""

from __future__ import annotations

import sys
import time
from typing import Any, Callable

from .store import Store

MIN_INTERVAL_HOURS = 1.0  # be polite: daily feeds do not need more than this


def resolve_input(slug: str, store: Store | None = None, offline: bool = False) -> tuple[Any, str]:
    """The input a scheduled run uses, and where it came from: 'saved' (the user's
    saved watch input), 'method' (the method's own live default) or 'example' (the
    bundled example, i.e. sample data)."""
    saved = (store or Store()).get_setting(f"watch:{slug}")
    if saved is not None:
        return saved, "saved"
    from .core.registry import registry
    from .service import example_input
    own = registry.get(slug).watch_input(offline)
    if own is not None:
        return own, "method"
    return example_input(slug)["data"], "example"


def watch_input(slug: str, store: Store | None = None, offline: bool = False) -> Any:
    """The input a scheduled run of this method uses."""
    return resolve_input(slug, store, offline)[0]


def run_forever(method: str, every_hours: float, *, on_result: Callable[[dict[str, Any]], None] | None = None,
                max_runs: int | None = None, sleep: Callable[[float], None] = time.sleep,
                **kwargs: Any) -> int:
    """Repeat service.watch every 'every_hours' (at least MIN_INTERVAL_HOURS). Returns
    the last exit code. max_runs and sleep exist so tests can drive the loop."""
    from . import service
    interval = max(MIN_INTERVAL_HOURS, float(every_hours)) * 3600
    code, n = 0, 0
    while True:
        try:
            r = service.watch(method, **kwargs)
        except Exception as e:  # one bad day must not end the schedule
            r = service.envelope("error", None, [f"watch run crashed: {type(e).__name__}: {e}"])
        code = r["exit_code"]
        n += 1
        if on_result:
            try:
                on_result(r)
            except Exception as e:  # a failure to show one result must not end the schedule either
                print(f"watch: could not show the run result: {type(e).__name__}: {e}", file=sys.stderr)
        if r["status"] == "usage" or (max_runs is not None and n >= max_runs):
            return code
        sleep(interval)
