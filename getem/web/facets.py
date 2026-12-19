"""The single nav/facet registry for the web UI.

One list drives three things: the sidebar, which URL paths serve the page shell
(getem/api.py asks is_ui_path), and which view module the browser loads for a
path (static/main.js reads this list from GET /api/facets).

To add a facet (Phase 2: a new theme, Markets, Media, a launcher, ...), add one
entry here and drop its view module into web/static/. No backend logic changes.

Entry fields:
  id      unique name
  label   sidebar text
  group   sidebar section heading
  path    where the sidebar link goes
  routes  URL paths this facet owns; a trailing "/*" owns one more path segment
  module  file in web/static/ that exports `render(ctx)`
  nav     False hides it from the sidebar (detail pages); `parent` names the
          sidebar entry to highlight instead
"""

from __future__ import annotations

from typing import Any

GROUPS: list[str] = ["Workbench", "Radar", "Review", "System"]

FACETS: list[dict[str, Any]] = [
    {"id": "catalog", "label": "Methods", "group": "Workbench", "path": "/",
     "routes": ["/", "/methods"], "module": "view-catalog.js", "nav": True},
    {"id": "method", "label": "Run a method", "group": "Workbench", "path": "/methods",
     "routes": ["/methods/*"], "module": "view-method.js", "nav": False, "parent": "catalog"},
    {"id": "runs", "label": "Runs & history", "group": "Workbench", "path": "/runs",
     "routes": ["/runs"], "module": "view-runs.js", "nav": True},
    {"id": "run", "label": "Run", "group": "Workbench", "path": "/runs",
     "routes": ["/runs/*"], "module": "view-run.js", "nav": False, "parent": "runs"},
    {"id": "radar", "label": "Roll-Up Radar", "group": "Radar", "path": "/radar",
     "routes": ["/radar"], "module": "view-radar.js", "nav": True,
     "options": {"method": "pe-rollup-radar"}},
    {"id": "brief", "label": "Weekly brief", "group": "Radar", "path": "/brief",
     "routes": ["/brief"], "module": "view-brief.js", "nav": True, "options": {"method": "pe-rollup-radar"}},
    {"id": "scoreboard", "label": "Scoreboard", "group": "Radar", "path": "/scoreboard",
     "routes": ["/scoreboard"], "module": "view-scoreboard.js", "nav": True, "options": {"method": "pe-rollup-radar"}},
    {"id": "signal", "label": "Signal", "group": "Radar", "path": "/radar",
     "routes": ["/signals/*"], "module": "view-signal.js", "nav": False, "parent": "radar"},
    {"id": "approvals", "label": "Approvals", "group": "Review", "path": "/approvals",
     "routes": ["/approvals"], "module": "view-approvals.js", "nav": True},
    {"id": "doctor", "label": "Doctor", "group": "System", "path": "/doctor",
     "routes": ["/doctor"], "module": "view-doctor.js", "nav": True},
]


def _matches(route: str, path: str) -> bool:
    if route.endswith("/*"):
        base = route[:-1]
        rest = path[len(base):]
        return path.startswith(base) and bool(rest) and "/" not in rest
    return path == route


def facet_for(path: str) -> dict[str, Any] | None:
    """The facet that owns a URL path, or None."""
    path = path if path == "/" else path.rstrip("/")
    for f in FACETS:
        if any(_matches(r, path) for r in f["routes"]):
            return f
    return None


def is_ui_path(path: str) -> bool:
    return facet_for(path) is not None


def payload() -> dict[str, Any]:
    """What GET /api/facets returns."""
    return {"groups": list(GROUPS), "facets": [dict(f) for f in FACETS]}
