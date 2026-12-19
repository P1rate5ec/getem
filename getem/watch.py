"""Scheduled radar runs.

'getem watch <method>' does one run and stores it (put it in cron or a systemd timer
for a daily radar). '--every HOURS' keeps the process running and repeats the run.
The input comes from, in order: --input, the saved watch input
('getem watch <method> --input f.json --save'), the method's bundled example.
"""

from __future__ import annotations

import time
from typing import Any, Callable

from .store import Store

MIN_INTERVAL_HOURS = 1.0  # be polite: daily feeds do not need more than this


def watch_input(slug: str, store: Store | None = None) -> Any:
    """The input a scheduled run of this method uses."""
    saved = (store or Store()).get_setting(f"watch:{slug}")
    if saved is not None:
        return saved
    from .service import example_input
    return example_input(slug)["data"]


def run_forever(method: str, every_hours: float, *, on_result: Callable[[dict[str, Any]], None] | None = None,
                max_runs: int | None = None, sleep: Callable[[float], None] = time.sleep,
                **kwargs: Any) -> int:
    """Repeat service.watch every 'every_hours' (at least MIN_INTERVAL_HOURS). Returns
    the last exit code. max_runs and sleep exist so tests can drive the loop."""
    from . import service
    interval = max(MIN_INTERVAL_HOURS, float(every_hours)) * 3600
    code, n = 0, 0
    while True:
        r = service.watch(method, **kwargs)
        code = r["exit_code"]
        n += 1
        if on_result:
            on_result(r)
        if r["status"] == "usage" or (max_runs is not None and n >= max_runs):
            return code
        sleep(interval)
