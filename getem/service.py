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
from .store import OUTCOMES, Store, new_id

EXIT = {"ok": 0, "error": 1, "usage": 2, "blocked": 3, "invalid": 4, "partial": 5}
SURFACES = ("cli", "api", "web", "webhook", "mcp", "watch", "python")
OPTIONAL_EXTRAS = {"scrapling": "fetch", "docling": "docs"}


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
             "fetches_data": any(s.connector for s in t.spec.steps)} for t in registry.all()]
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
                record["signals_stored"] = store.upsert_signals(tool.slug, signals, record["run_id"])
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
    return envelope(res.status, record, res.errors, warnings + list(res.warnings))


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


def get_run(run_id: str) -> dict[str, Any]:
    rec = _store().get_run(str(run_id))
    return envelope("ok", rec) if rec else _usage(f"unknown run '{run_id}'")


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
        "top_signals": store.search_signals(method, limit=10),
        "trade_trend": store.trade_trend(method, weeks=weeks),
    })


def search_signals(method: str | None = None, *, q: str | None = None, trade: str | None = None,
                   min_score: int | None = None, outcome: str | None = None, limit: int = 50) -> dict[str, Any]:
    if outcome and outcome not in OUTCOMES:
        return _usage(f"outcome must be one of {list(OUTCOMES)}")
    try:
        ms = int(min_score) if min_score not in (None, "") else None
        lim = max(1, min(1000, int(limit)))
    except (TypeError, ValueError):
        return _usage("min_score and limit must be whole numbers")
    return envelope("ok", _store().search_signals(method or None, q=q or None, trade=trade or None,
                                                  min_score=ms, outcome=outcome or None, limit=lim))


SIGNAL_CSV_COLUMNS = ("signal_id", "method", "kind", "key", "trade", "score", "first_seen", "last_seen",
                      "outcome", "reasons", "sources")


def signals_to_csv(signals: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(SIGNAL_CSV_COLUMNS)
    for s in signals:
        reasons = "; ".join(f"{r.get('factor')} ({r.get('points'):+g})" for r in s.get("reasons") or []
                            if isinstance(r, dict) and isinstance(r.get("points"), (int, float)))
        sources = " ".join(sorted({str(e.get("source_url")) for e in s.get("evidence") or []
                                   if isinstance(e, dict) and e.get("source_url")}))
        row = [s.get("signal_id"), s.get("method"), s.get("kind"), s.get("key"), s.get("trade"), s.get("score"),
               s.get("first_seen"), s.get("last_seen"), s.get("outcome"), reasons, sources]
        # neutralise spreadsheet formulas in cells that came from outside data
        w.writerow(["" if c is None else ("'" + c if isinstance(c, str) and c.lstrip()[:1] in ("=", "+", "-", "@") else c) for c in row])
    return buf.getvalue()


def signals_csv(method: str | None = None, **filters: Any) -> dict[str, Any]:
    r = search_signals(method, **filters)
    return envelope("ok", {"csv": signals_to_csv(r["data"])}) if r["ok"] else r


def record_outcome(signal_id: str, outcome: str, note: str | None = None, surface: str = "python") -> dict[str, Any]:
    if outcome not in OUTCOMES:
        return _usage(f"outcome must be one of {list(OUTCOMES)}")
    store = _store()
    if not store.record_outcome(str(signal_id), outcome, note):
        return _usage(f"unknown signal '{signal_id}'")
    store.audit("outcome", {"signal_id": signal_id, "outcome": outcome}, surface)
    return envelope("ok", store.get_signal(str(signal_id)))


# -- watch ------------------------------------------------------------------------------

def watch(method: str, *, offline: bool = False, data: Any = None, provider: str | None = None,
          model: str | None = None, dry_run: bool = False, surface: str = "watch") -> dict[str, Any]:
    """One scheduled radar run: resolve the saved watch input, run, store."""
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
    r = run_method(tool.slug, data, provider=provider, model=model, offline=offline,
                   dry_run=dry_run, surface=surface)
    r["warnings"] = notes + r["warnings"]
    unsaved = [w for w in r["warnings"] if w.startswith("run was not saved")]
    if unsaved and r["ok"]:
        # a scheduled run that left no record did not do its job
        return envelope("error", r["data"], unsaved, [w for w in r["warnings"] if w not in unsaved])
    return r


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
        "connectors": sorted(CONNECTORS),
        "extras": extras_status(),
        "skills_dir": {"path": str(skills_dir()), "found": skills_dir().is_dir()},
        "lint": {"ok": not problems, "problems": problems},
    }
    warnings = []
    if not reachable:
        warnings.append("Ollama is not reachable: --provider auto falls back to the mock dry run")
    if not env.getenv("GETEM_CONTACT"):
        warnings.append('GETEM_CONTACT is not set: SEC EDGAR and OpenStreetMap ask for a name and email '
                        '(export GETEM_CONTACT="Your Name you@example.com")')
    return envelope("error" if errors else "ok", data, errors, warnings)
