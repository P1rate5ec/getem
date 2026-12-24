"""The single command layer. The CLI, web UI, HTTP API, webhooks, MCP server and the
scheduler all call these functions and nothing else. None of them re-implements the
pipeline: run_method validates through the registry and calls core.pipeline.run_tool.

Every function returns the envelope from docs/CONTRACTS.md:
    {"ok", "status", "exit_code", "data", "errors", "warnings"}
"""

from __future__ import annotations

import copy
import csv
import importlib.util
import io
import json
import os
import sys
from importlib import resources
from pathlib import Path
from typing import Any

from . import __version__
from .core import env
from .core.llm import CLOUD_PROVIDERS, LLMError, get_provider, ollama_reachable, ollama_url, resolve_auto
from .core.pipeline import RunOptions, run_tool
from .core.registry import UnknownToolError, registry
from .core.report import to_markdown
from . import store as store_mod
from .store import OUTCOMES, Store, new_id

EXIT = {"ok": 0, "error": 1, "usage": 2, "blocked": 3, "invalid": 4, "partial": 5}
SURFACES = ("cli", "api", "web", "webhook", "mcp", "watch", "python")
OPTIONAL_EXTRAS = {"scrapling": "fetch", "docling": "docs"}
FLAGSHIP = "pe-rollup-radar"  # shown first and marked in `getem list` and the web catalog; ids/order unchanged


def envelope(status: str, data: Any = None, errors: list[str] | None = None,
             warnings: list[str] | None = None) -> dict[str, Any]:
    return {"ok": status in ("ok", "partial"), "status": status, "exit_code": EXIT.get(status, 1),
            "data": data, "errors": list(errors or []), "warnings": list(warnings or [])}


def _usage(msg: str) -> dict[str, Any]:
    return envelope("usage", None, [msg])


def _store() -> Store:
    return Store()


def _tool(slug: str):
    return registry.get(str(slug or ""))


# -- catalogue ----------------------------------------------------------------------

def list_methods() -> dict[str, Any]:
    rows = [{"slug": t.slug, "title": t.spec.title, "verdict": t.spec.verdict, "risk": t.spec.risk_level,
             "tags": list(t.spec.tags), "summary": t.spec.summary,
             "fetches_data": any(s.connector for s in t.spec.steps),
             "flagship": t.slug == FLAGSHIP} for t in registry.all()]
    return envelope("ok", rows, warnings=[f"plugin failed to load: {f}" for f in registry.failures])


def describe_method(slug: str) -> dict[str, Any]:
    try:
        return envelope("ok", _tool(slug).describe())
    except UnknownToolError as e:
        return _usage(str(e.args[0]))


def _bundled_example(slug: str) -> Any:
    try:
        p = resources.files("getem") / "examples" / f"{slug}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    except (FileNotFoundError, ModuleNotFoundError, ValueError):
        return None


def example_input(slug: str, skeleton: bool = False) -> dict[str, Any]:
    try:
        tool = _tool(slug)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    data = None if skeleton else _bundled_example(tool.slug)
    return envelope("ok", data if data is not None else tool.example_input())


def skills_dir() -> Path:
    return Path(env.getenv("GETEM_SKILLS_DIR") or env.repo_root() / "skills")


def get_playbook(slug: str) -> dict[str, Any]:
    """The Agent Skill (SKILL.md) for a method: the human playbook."""
    try:
        tool = _tool(slug)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    p = skills_dir() / tool.slug / "SKILL.md"
    if not p.is_file():
        return envelope("partial", {"slug": tool.slug, "skill_md": None},
                        warnings=[f"no playbook found at {p} (set GETEM_SKILLS_DIR)"])
    return envelope("ok", {"slug": tool.slug, "skill_md": p.read_text(encoding="utf-8")})


# -- runs -----------------------------------------------------------------------------

def _is_outbound(tool) -> bool:
    s = tool.spec
    return "outreach" in s.tags or any(c.check == "consent_required" for c in s.compliance)


def _signals_from(result: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for st in result.get("steps", []):
        o = st.get("output")
        if isinstance(o, dict) and isinstance(o.get("signals"), list):
            out += [s for s in o["signals"] if isinstance(s, dict) and s.get("key")]
    return out


def _drafts_from(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"step": st["name"], "output": st.get("output")} for st in result.get("steps", [])
            if st.get("kind") == "llm" and st.get("status") in ("ok", "degraded") and st.get("output")]


def run_method(slug: str, data: Any, *, provider: str | None = None, model: str | None = None,
               offline: bool = False, dry_run: bool = False, surface: str = "python",
               persist: bool = True, concurrency: int = 4, mask_emails: bool = True,
               cache: bool = True, max_tokens: int | None = None,
               timeout: float | None = None) -> dict[str, Any]:
    """Run one method through the shared pipeline and store the run."""
    try:
        tool = _tool(slug)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    name = "mock" if dry_run else (provider or env.getenv("GETEM_PROVIDER") or "auto")
    warnings: list[str] = []
    try:
        llm = get_provider(name, model=model, cache=cache, max_tokens=max_tokens, timeout=timeout)
    except LLMError as e:
        return _usage(str(e))
    if name == "auto" and llm.name == "mock":
        warnings.append("Ollama is not reachable, so this is a mock dry run (start it with: ollama serve)")
    opts = RunOptions(offline=bool(offline), concurrency=int(concurrency), mask_emails=bool(mask_emails))
    res = run_tool(tool, data, llm, opts)
    result = json.loads(json.dumps(res.to_dict(), default=str, ensure_ascii=False))
    record: dict[str, Any] = {
        "run_id": new_id("run"), "method": tool.slug, "status": res.status,
        "exit_code": EXIT.get(res.status, 1), "provider": res.provider, "model": res.model,
        "offline": bool(offline), "dry_run": llm.name == "mock", "surface": surface,
        "started_at": res.started_at, "finished_at": res.finished_at,
        "input": result["input"], "result": result, "report_md": to_markdown(tool, res),
        "signals_stored": 0, "approvals_created": [],
    }
    if persist:
        try:
            store = _store()
            store.add_run(record)
            signals = _signals_from(result)
            if signals:
                up = store.upsert_signals_detailed(tool.slug, signals, record["run_id"])
                record["signals_stored"] = up["stored"]
                warnings += up["notes"][:5] + ([f"... and {len(up['notes']) - 5} more date/score notes"]
                                               if len(up["notes"]) > 5 else [])
            if res.status in ("ok", "partial") and _is_outbound(tool):
                from . import approvals
                apr = approvals.queue_run_drafts(store, tool, record, _drafts_from(result))
                if apr:
                    record["approvals_created"].append(apr["approval_id"])
                    warnings.append(f"outbound drafts wait for your review: getem approve {apr['approval_id']}")
            store.audit("run", {"run_id": record["run_id"], "method": tool.slug, "status": res.status,
                                "provider": res.provider, "offline": bool(offline)}, surface)
        except Exception as e:  # a broken store must not hide the result
            warnings.append(f"run was not saved: {type(e).__name__}: {e}")
    return envelope(res.status, _without_people(record), res.errors, warnings + list(res.warnings))


_VOLATILE = {"started_at", "finished_at", "seconds", "retrieved_at", "latency_s"}


def stable_view(record: dict[str, Any]) -> dict[str, Any]:
    """The part of a run record that must match across surfaces for the same input."""
    def strip(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: strip(x) for k, x in v.items() if k not in _VOLATILE}
        if isinstance(v, list):
            return [strip(x) for x in v]
        return v
    return {"method": record.get("method"), "status": record.get("status"),
            "exit_code": record.get("exit_code"), "result": strip(copy.deepcopy(record.get("result")))}


def _without_people(v: Any) -> Any:
    """A copy of v with every 'related_persons' list (names and roles of natural persons, as
    listed in public Form D filings) taken out, at any depth. The store keeps them for the
    brief's own opt-in; every function here that returns signals or runs leaves them out
    unless the caller asks with include_people=True."""
    if isinstance(v, dict):
        return {k: _without_people(x) for k, x in v.items() if k != "related_persons"}
    if isinstance(v, list):
        return [_without_people(x) for x in v]
    return v


def get_run(run_id: str) -> dict[str, Any]:
    rec = _store().get_run(str(run_id))
    return envelope("ok", _without_people(rec)) if rec else _usage(f"unknown run '{run_id}'")


def history(method: str | None = None, *, limit: int = 20, weeks: int = 8) -> dict[str, Any]:
    if method:
        try:
            method = _tool(method).slug
        except UnknownToolError as e:
            return _usage(str(e.args[0]))
    store = _store()
    return envelope("ok", {
        "method": method,
        "runs": store.list_runs(method, limit=limit),
        "top_signals": _without_people(store.search_signals(method, limit=10)),
        "trade_trend": store.trade_trend(method, weeks=weeks),
        "trade_change": store.trade_change(method),
    })


def search_signals(method: str | None = None, *, q: str | None = None, trade: str | None = None,
                   min_score: int | None = None, outcome: str | None = None, limit: int = 50,
                   include_people: bool = False) -> dict[str, Any]:
    """Stored signals. Names of people listed in Form D filings are left out unless include_people."""
    if outcome and outcome not in OUTCOMES:
        return _usage(f"outcome must be one of {list(OUTCOMES)}")
    try:
        ms = int(min_score) if min_score not in (None, "") else None
        lim = max(1, min(1000, int(limit)))
    except (TypeError, ValueError):
        return _usage("min_score and limit must be whole numbers")
    rows = _store().search_signals(method or None, q=q or None, trade=trade or None,
                                   min_score=ms, outcome=outcome or None, limit=lim)
    return envelope("ok", rows if include_people else _without_people(rows))


# Signal export layout. Versioned: columns and fields are only ever APPENDED, never renamed,
# removed or reordered, so a spreadsheet or script built on an older layout keeps working.
#   v1: signal_id .. sources (the first 11 CSV columns; JSON had no reasons/sources text)
#   v2: + score_version, filter_version, registered_on, form_d_filed_on, origin,
#         confirmed_on, proof_url, lead_days, unproven
EXPORT_LAYOUT_VERSION = 2
SIGNAL_CSV_COLUMNS = ("signal_id", "method", "kind", "key", "trade", "score", "first_seen", "last_seen",
                      "outcome", "reasons", "sources",
                      "score_version", "filter_version", "registered_on", "form_d_filed_on", "origin",
                      "confirmed_on", "proof_url", "lead_days", "unproven")
# JSON export: a stored signal has exactly these fields, in this order.
SIGNAL_JSON_FIELDS = ("signal_id", "method", "kind", "key", "trade", "score", "reasons", "evidence",
                      "first_seen", "last_seen", "outcome",
                      "score_version", "filter_version", "registered_on", "form_d_filed_on", "origin",
                      "confirmed_on", "proof_url", "lead_days", "unproven")


def signals_to_csv(signals: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(SIGNAL_CSV_COLUMNS)
    for s in signals:
        reasons = "; ".join(f"{r.get('factor')} ({r.get('points'):+g})" for r in s.get("reasons") or []
                            if isinstance(r, dict) and isinstance(r.get("points"), (int, float)))
        sources = " ".join(sorted({str(e.get("source_url")) for e in s.get("evidence") or []
                                   if isinstance(e, dict) and e.get("source_url")}))
        row = [reasons if c == "reasons" else sources if c == "sources" else
               ("yes" if s.get(c) else "no" if s.get(c) is False else None) if c == "unproven" else s.get(c)
               for c in SIGNAL_CSV_COLUMNS]
        # neutralise spreadsheet formulas in cells that came from outside data
        w.writerow(["" if c is None else ("'" + c if isinstance(c, str) and c.lstrip()[:1] in ("=", "+", "-", "@") else c) for c in row])
    return buf.getvalue()


def signals_csv(method: str | None = None, **filters: Any) -> dict[str, Any]:
    r = search_signals(method, **filters)
    return envelope("ok", {"csv": signals_to_csv(r["data"])}) if r["ok"] else r


def signals_export(method: str | None = None, **filters: Any) -> dict[str, Any]:
    """The versioned JSON export: {layout_version, fields, signals}. The search_signals filters
    apply, include_people among them (default: names of people are left out)."""
    r = search_signals(method, **filters)
    if not r["ok"]:
        return r
    return envelope("ok", {"layout_version": EXPORT_LAYOUT_VERSION, "fields": list(SIGNAL_JSON_FIELDS),
                           "signals": [{k: s.get(k) for k in SIGNAL_JSON_FIELDS} for s in r["data"]]})


def signal_history(signal_id: str) -> dict[str, Any]:
    """One signal with its score history and its outcome history (both oldest first)."""
    store = _store()
    sig = store.get_signal(str(signal_id))
    if not sig:
        return _usage(f"unknown signal '{signal_id}'")
    return envelope("ok", {"signal": _without_people(sig), "scores": store.score_history(sig["signal_id"]),
                           "outcomes": store.outcome_history(sig["signal_id"])})


def record_outcome(signal_id: str, outcome: str, note: str | None = None, surface: str = "python", *,
                   confirmed_on: str | None = None, proof_url: str | None = None) -> dict[str, Any]:
    """Record what happened to a signal. Outcomes are append-only; the signal carries the latest.

    confirmed_on (YYYY-MM-DD, the first public announcement) and proof_url (http/https) are
    optional. lead_days = confirmed_on - first_seen. A 'confirmed' without proof_url is stored
    but comes back with unproven=true and a warning."""
    if outcome not in OUTCOMES:
        return _usage(f"outcome must be one of {list(OUTCOMES)}")
    confirmed_on = str(confirmed_on).strip() if confirmed_on not in (None, "") else None
    proof_url = str(proof_url).strip() if proof_url not in (None, "") else None
    if confirmed_on is not None:
        if outcome != "confirmed":
            return _usage("a confirmation date only goes with the outcome 'confirmed'")
        if store_mod.valid_day(confirmed_on) != confirmed_on:
            return _usage(f"confirmed_on must be a real date as YYYY-MM-DD, from {store_mod.MIN_DAY} "
                          "and not in the future")
    if proof_url is not None:
        if outcome == "pending":
            return _usage("a proof link only goes with the outcome 'confirmed' or 'false'")
        from urllib.parse import urlsplit
        try:
            u = urlsplit(proof_url)
            ok_url = u.scheme in ("http", "https") and bool(u.hostname)
        except ValueError:
            ok_url = False
        if not ok_url or len(proof_url) > 2000 or any(c.isspace() or ord(c) < 32 for c in proof_url):
            return _usage("proof_url must be an http:// or https:// link")
    store = _store()
    if not store.record_outcome(str(signal_id), outcome, note, confirmed_on=confirmed_on, proof_url=proof_url):
        return _usage(f"unknown signal '{signal_id}'")
    store.audit("outcome", {"signal_id": signal_id, "outcome": outcome, "confirmed_on": confirmed_on,
                            "proof_url": proof_url}, surface)
    sig = store.get_signal(str(signal_id))
    warnings = []
    if sig["unproven"]:
        warnings.append("confirmed without a proof link: counted, but flagged unproven (add --proof URL)")
    if sig["outcome"] == "confirmed" and not sig["confirmed_on"]:
        warnings.append("no confirmation date given, so lead time is unknown (add --date YYYY-MM-DD)")
    if isinstance(sig["lead_days"], int) and sig["lead_days"] < 0:
        warnings.append(f"the announcement came {-sig['lead_days']} day(s) before getem first saw this signal")
    return envelope("ok", _without_people(sig), warnings=warnings)


# -- scoreboard -----------------------------------------------------------------------------------
# Fewer decided signals than this and no hit rate is shown at all: a rate from a handful of
# outcomes looks like knowledge and is not.
SCOREBOARD_MIN_DECIDED = 20


def _tally(rows: list[dict[str, Any]]) -> dict[str, Any]:
    confirmed = [r for r in rows if r["outcome"] == "confirmed"]
    false = sum(1 for r in rows if r["outcome"] == "false")
    decided = len(confirmed) + false
    small = decided < SCOREBOARD_MIN_DECIDED
    leads = sorted(r["lead_days"] for r in confirmed if isinstance(r["lead_days"], int))
    mid = len(leads) // 2
    median = None if not leads else leads[mid] if len(leads) % 2 else (leads[mid - 1] + leads[mid]) / 2
    return {"total": len(rows), "pending": sum(1 for r in rows if r["outcome"] == "pending"),
            "confirmed": len(confirmed), "false": false, "decided": decided,
            "confirmed_unproven": sum(1 for r in confirmed if not r["proof_url"]),
            "sample_too_small": small,
            "hit_rate": None if small else round(len(confirmed) / decided, 4),
            "lead_days": {"n": len(leads), "median": median,
                          "min": leads[0] if leads else None, "max": leads[-1] if leads else None}}


def scoreboard(method: str | None = "pe-rollup-radar") -> dict[str, Any]:
    """How the radar's calls turned out. hit_rate = confirmed / (confirmed + false), and it is
    null (sample_too_small=true) until SCOREBOARD_MIN_DECIDED signals have been decided, overall
    and per version. Shape: docs/CONTRACTS.md section 7a."""
    if method:
        try:
            method = _tool(method).slug
        except UnknownToolError as e:
            return _usage(str(e.args[0]))
    rows = _store().outcome_rows(method or None)
    # grouped by origin too: domain and filing-first signals are scored by different tables,
    # so their hit rates are never pooled, even if two version strings ever matched
    groups: dict[tuple[Any, Any, Any], list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault((r["score_version"], r["filter_version"], r.get("origin")), []).append(r)
    data = {"method": method or None, "min_decided": SCOREBOARD_MIN_DECIDED, **_tally(rows),
            "by_version": [{"score_version": sv, "filter_version": fv, "origin": og, **_tally(g)}
                           for (sv, fv, og), g in sorted(groups.items(), key=lambda kv: tuple(str(x or "") for x in kv[0]))]}
    warnings = []
    if data["sample_too_small"]:
        warnings.append(f"only {data['decided']} decided signal(s): no hit rate is shown below {SCOREBOARD_MIN_DECIDED}")
    if data["confirmed_unproven"]:
        warnings.append(f"{data['confirmed_unproven']} confirmed signal(s) have no proof link")
    return envelope("ok", data, warnings=warnings)


# -- weekly brief -------------------------------------------------------------------------------

def weekly_brief(method: str = "pe-rollup-radar", *, week: str | None = None, top: int = 10,
                 include_people: bool = False) -> dict[str, Any]:
    """The one-page weekly brief (getem/brief.py), built in code from the store: data plus
    data["markdown"]. week is an ISO week like '2026-W51' (default: the week of yesterday,
    UTC). Related-person names from public Form Ds are left out unless include_people.
    An empty week is an ok brief that says nothing was flagged."""
    from . import brief
    from .core.compliance import scan_output
    try:
        method = _tool(method).slug
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    try:
        top = int(top)
    except (TypeError, ValueError):
        return _usage("top must be a whole number")
    if not 1 <= top <= brief.MAX_TOP:
        return _usage(f"top must be between 1 and {brief.MAX_TOP}")
    try:
        data = brief.build(_store(), method, week, top=top, include_people=bool(include_people),
                           scoreboard=scoreboard(method)["data"])
    except ValueError as e:
        return _usage(str(e))
    data["markdown"] = brief.to_markdown(data)
    data["output_scan"] = scan_output(data["markdown"], financial=True)
    warnings = [f"output check: {f}" for f in data["output_scan"]]
    cov = data["coverage"]
    if cov["gaps"] or cov["not_recorded"]:
        warnings.append(f"{data['week']} is missing feed days: "
                        + ", ".join(sorted(cov["gaps"] + cov["not_recorded"])))
    if include_people:
        warnings.append("related-person names from public Form D filings are included: handle the brief with care")
    return envelope("ok", data, warnings=warnings)


# -- watch ------------------------------------------------------------------------------

def watch(method: str, *, offline: bool = False, data: Any = None, provider: str | None = None,
          model: str | None = None, dry_run: bool = False, surface: str = "watch",
          lookback: int | None = None) -> dict[str, Any]:
    """One scheduled radar run: resolve the saved watch input, run, store.
    The Roll-Up Radar following the live feed also catches up on missed feed days (at most
    'lookback' days back, default 7 or GETEM_NRD_LOOKBACK_DAYS), one stored run per day, and
    keeps the gap ledger; data is then the latest day's run plus a 'catch_up' summary."""
    from . import radar_ops
    from . import watch as watch_mod
    try:
        tool = _tool(method)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    notes: list[str] = []
    if data is None:
        data, origin = watch_mod.resolve_input(tool.slug, _store(), offline=bool(offline))
        if origin == "example":
            notes.append("SAMPLE DATA: no watch input is saved, so this run used the method's bundled example, "
                         "not live data" + (" (run without --offline to follow the live feed)" if offline else ""))
    if isinstance(data, dict) and data.get("feed_date"):
        notes.append(f"the watch input pins feed_date={data['feed_date']}: every run scans that same day. "
                     "Remove feed_date to follow the daily feed")
    if radar_ops.follows_feed(tool.slug, data, bool(offline)):
        return radar_ops.daily(tool.slug, data, lookback=lookback, notes=notes, provider=provider,
                               model=model, dry_run=dry_run, surface=surface)
    r = run_method(tool.slug, data, provider=provider, model=model, offline=offline,
                   dry_run=dry_run, surface=surface)
    r["warnings"] = notes + r["warnings"]
    unsaved = [w for w in r["warnings"] if w.startswith("run was not saved")]
    if unsaved and r["ok"]:
        # a scheduled run that left no record did not do its job
        return envelope("error", r["data"], unsaved, [w for w in r["warnings"] if w not in unsaved])
    return r


def feed_ledger(method: str = "pe-rollup-radar", *, lookback: int | None = None) -> dict[str, Any]:
    """The Roll-Up Radar's gap ledger: every expected feed day as captured, gap (reason, when
    tried, attempts), recovered or pending. Partial (exit 5) when a day in the look-back
    window is an unrecovered gap, or more than the latest day is still waiting to be fetched."""
    from . import radar_ops
    try:
        tool = _tool(method)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    if tool.slug != radar_ops.RADAR:
        return _usage(f"only {radar_ops.RADAR} keeps a feed ledger")
    view = radar_ops.ledger_view(lookback)
    warnings = []
    if view["gaps_in_window"]:
        warnings.append(f"UNRECOVERED GAPS in the last {view['lookback_days']} feed day(s): "
                        + ", ".join(sorted(view["gaps_in_window"])))
    if len(view["pending"]) > 1:
        warnings.append(f"{len(view['pending'])} feed day(s) are waiting to be fetched: is the daily job running? "
                        f"(getem watch {tool.slug})")
    older = len(view["gaps"]) - len(view["gaps_in_window"])
    if older:
        warnings.append(f"{older} older feed day(s) are permanent gaps in the record")
    warnings += [f"archive check: {p}" for p in view["archive_problems"]]
    bad = view["gaps_in_window"] or len(view["pending"]) > 1 or view["archive_problems"]
    return envelope("partial" if bad else "ok", view, warnings=warnings)


def replay(method: str, source: Any, *, feed_date: str | None = None, keep: bool = False,
           provider: str | None = None, model: str | None = None, dry_run: bool = False,
           surface: str = "watch") -> dict[str, Any]:
    """Scan a kept feed day, a range of kept days ('2026-12-01..2026-12-07' or 'all') or any
    dated domain file (text, .gz, .zip; feed_date says which day it is) again, fully offline.
    Each day is its own stored run dated with its feed day and labelled as a replay."""
    from . import radar_ops
    from . import watch as watch_mod
    try:
        tool = _tool(method)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    if tool.slug != radar_ops.RADAR:
        return _usage(f"only {radar_ops.RADAR} can replay feed days")
    base, _origin = watch_mod.resolve_input(tool.slug, _store(), offline=False)
    if not isinstance(base, dict):
        return _usage("the saved watch input is not a JSON object")
    return radar_ops.replay(tool.slug, base, source, feed_date=feed_date, keep=bool(keep), provider=provider,
                            model=model, dry_run=dry_run, surface=surface)


def set_watch_input(method: str, data: Any, surface: str = "python") -> dict[str, Any]:
    """Save the input used by 'getem watch <method>' (validated first)."""
    try:
        tool = _tool(method)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    _, errors = tool.validate(data)
    if errors:
        return envelope("invalid", None, errors)
    store = _store()
    store.set_setting(f"watch:{tool.slug}", data)
    store.audit("set_watch_input", {"method": tool.slug}, surface)
    return envelope("ok", {"method": tool.slug, "saved": True})


# -- re-check stored signals for a Form D filed later ---------------------------------------

def recheck_form_d(method: str = "pe-rollup-radar", *, limit: int = 25, offline: bool = False,
                   surface: str = "python") -> dict[str, Any]:
    """Walk the stored pending Roll-Up Radar signals and look for a Form D filed since each
    was first seen (getem.formd.recheck_signals). A match adds dated evidence, sets
    form_d_filed_on and raises the score through the normal upsert; nothing is ever lowered.
    Safe to run daily. 'partial' when the SEC could not be asked about every due signal."""
    from . import formd
    try:
        tool = _tool(method)
    except UnknownToolError as e:
        return _usage(str(e.args[0]))
    if tool.slug != formd.SLUG:
        return _usage(f"the Form D re-check only exists for '{formd.SLUG}'")
    try:
        lim = int(limit)
    except (TypeError, ValueError):
        return _usage("limit must be a whole number")
    if lim < 1:
        return _usage("limit must be 1 or more")
    store = _store()
    data = formd.recheck_signals(store, tool.slug, limit=lim, offline=bool(offline or env.flag("GETEM_OFFLINE")))
    store.audit("recheck_form_d", {"method": tool.slug, "status": data["status"], "checked": data["checked"],
                                   "updated": [u["signal_id"] for u in data["updated"]],
                                   "remaining": data["remaining"], "sources_down": data["sources_down"]}, surface)
    return envelope(data["status"], data, warnings=[data["note"]] if data["note"] else [])


# -- approvals ----------------------------------------------------------------------------

def list_approvals(status: str | None = None) -> dict[str, Any]:
    from .store import APPROVAL_STATUSES
    if status and status not in APPROVAL_STATUSES:
        return _usage(f"status must be one of {list(APPROVAL_STATUSES)}")
    return envelope("ok", _store().list_approvals(status or None))


def decide_approval(approval_id: str, decision: str, note: str | None = None,
                    surface: str = "python") -> dict[str, Any]:
    from . import approvals
    return approvals.decide(_store(), str(approval_id), str(decision or ""), note, surface)


# -- doctor ---------------------------------------------------------------------------------

def extras_status() -> dict[str, dict[str, Any]]:
    out = {}
    for mod, extra in OPTIONAL_EXTRAS.items():
        try:
            found = importlib.util.find_spec(mod) is not None
        except (ImportError, ValueError):
            found = False
        out[mod] = {"installed": found, "extra": extra, "install": f'pip install "getem[{extra}]"'}
    return out


def doctor() -> dict[str, Any]:
    from .analyzers import ANALYZERS
    from .connectors import CONNECTORS
    from .core.http import cache_dir
    problems: list[str] = []
    for t in registry.all():
        problems += [f"{t.slug}: {e}" for e in t.spec.lint(set(ANALYZERS), t.hooks(), set(CONNECTORS))]
    reachable = ollama_reachable()
    auto = "ollama" if reachable else resolve_auto()
    store_info: dict[str, Any] = {"path": str(env.db_path())}
    from .connectors import CONNECTOR_FAILURES
    errors = ([f"spec lint: {p}" for p in problems] + [f"plugin failure: {f}" for f in registry.failures]
              + [f"connector module failed to load: {f}" for f in CONNECTOR_FAILURES])
    try:
        s = _store()
        store_info.update(ok=True, schema_version=s.schema_version(), counts=s.counts())
    except Exception as e:
        store_info.update(ok=False, error=f"{type(e).__name__}: {e}")
        errors.append(f"store: {store_info['error']}")
    data = {
        "version": __version__, "python": sys.version.split()[0], "home": str(env.home()),
        "methods": len(registry.slugs()), "plugin_files": list(registry.plugin_files),
        "plugin_failures": list(registry.failures),
        "providers": {
            "auto_resolves_to": auto,
            "ollama": {"url": ollama_url(), "reachable": reachable,
                       "model": env.getenv("GETEM_OLLAMA_MODEL") or env.getenv("GETEM_MODEL") or "qwen3"},
            "mock": {"available": True},
            "cloud": {"allowed_in_auto": env.flag("GETEM_ALLOW_CLOUD"), "explicit_only": sorted(CLOUD_PROVIDERS),
                      "anthropic_key_set": bool(os.environ.get("ANTHROPIC_API_KEY")),
                      "openai_key_set": bool(os.environ.get("OPENAI_API_KEY"))},
        },
        "env": {k: bool(env.getenv(k) if k.startswith("GETEM_") else os.environ.get(k))
                for k in ("GETEM_CONTACT", "GETEM_MODEL", "GETEM_OFFLINE", "GETEM_NET_DENY", "GETEM_NET_ALLOW",
                          "YOUTUBE_API_KEY", "SAM_API_KEY", "GETEM_CHANGEDETECTION_URL",
                          "GETEM_CHANGEDETECTION_KEY", "GETEM_CHANGEDETECTION_ALLOW_REMOTE", "GETEM_DOCS_ROOT")},
        "store": store_info,
        "cache": {"dir": str(cache_dir()), "enabled": not env.flag("GETEM_NO_CACHE")},
        "permissions": {"loose": env.loose_permissions(), "fixed": list(env.PERMISSION_FIXES)},
        "connectors": sorted(CONNECTORS),
        "extras": extras_status(),
        "skills_dir": {"path": str(skills_dir()), "found": skills_dir().is_dir()},
        "lint": {"ok": not problems, "problems": problems},
    }
    warnings = []
    if not reachable:
        warnings.append("Ollama is not reachable: --provider auto falls back to the mock dry run")
    for item in data["permissions"]["loose"]:
        warnings.append(f"{item['path']} is mode {item['mode']}, readable by others (want {item['want']}; "
                        "getem tightens it on the next start, or run: chmod go-rwx <path>)")
    if not env.getenv("GETEM_CONTACT"):
        warnings.append('GETEM_CONTACT is not set: SEC EDGAR asks for a name and email (sent to sec.gov only) '
                        '(export GETEM_CONTACT="Your Name you@example.com")')
    return envelope("error" if errors else "ok", data, errors, warnings)
