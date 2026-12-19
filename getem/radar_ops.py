"""Daily operations for the Roll-Up Radar (pe-rollup-radar): catch-up, the gap ledger,
the near-miss archive and replays. Standard library only.

A track record is only worth something when it has no silent holes. So the daily job:

  catch-up   works out which feed days since the last captured day are missing (within a
             bounded look-back) and fetches and scans each one, oldest first, each as its
             own stored run dated with its own feed day
  ledger     <GETEM_HOME>/feeds/nrd/ledger.json lists every expected day as captured,
             gap (why, when tried, how often) or recovered (a gap that was filled later)
  archive    next to each day's kept list (<date>.txt.gz, see connectors/rollup.py) the
             day's full near-miss list with reasons is kept as <date>.near.json.gz
  replay     any kept day, or any dated domain file, can be scanned again offline as that
             day; such runs are labelled as replays

Every file is written to a temp name and renamed, so a killed run leaves the old file or
the new one. The order is: kept list, manifest, stored run, ledger. A run killed part-way
leaves a day that the next run simply does again without a second download.
"""

from __future__ import annotations

import gzip
import json
import re
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from .connectors import ConnectorUnavailable
from .connectors import rollup
from .core.env import flag, getenv, make_private_dir, make_private_file
from .methods import _rollup as R

RADAR = "pe-rollup-radar"
DEFAULT_LOOKBACK_DAYS = 7     # WhoisDS keeps only a few days of free lists; older days cannot be fetched
MAX_LOOKBACK_DAYS = 30
DEFAULT_PAUSE_S = 2.0         # between two feed downloads in one job
MAX_REPLAY_DAYS = 400
CAPTURED, GAP, RECOVERED, PENDING = "captured", "gap", "recovered", "pending"
_RANK = {"ok": 0, "partial": 1, "error": 2}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _today() -> date:
    """Today in UTC (the feed is dated in UTC). Tests replace this."""
    return datetime.now(timezone.utc).date()


def lookback_days(value: Any = None) -> int:
    """How many feed days back the job looks for missed days: the flag, else
    GETEM_NRD_LOOKBACK_DAYS, else 7; kept between 1 and 30."""
    for v in (value, getenv("GETEM_NRD_LOOKBACK_DAYS")):
        try:
            if v not in (None, ""):
                return max(1, min(MAX_LOOKBACK_DAYS, int(v)))
        except (TypeError, ValueError):
            continue
    return DEFAULT_LOOKBACK_DAYS


def _pause_s() -> float:
    try:
        return max(0.0, float(getenv("GETEM_NRD_PAUSE_S") or DEFAULT_PAUSE_S))
    except ValueError:
        return DEFAULT_PAUSE_S


def _span(first: date, last: date) -> list[str]:
    return [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


# -- near misses ---------------------------------------------------------------------------

def full_near_misses(domains: list[Any], trades: Any = None, suffixes: Any = None) -> dict[str, Any]:
    """Every near miss of a day with its reason (the report keeps only the closest few).
    Uses the same classify() as the radar's filter, so the two always agree."""
    kws, sfx = R.trade_keywords(trades), R.suffix_words(suffixes)
    near: list[dict[str, Any]] = []
    flagged: list[str] = []
    seen: set[str] = set()
    for raw in domains:
        d = R.clean_domain(raw)
        if not d or d in seen:
            continue
        seen.add(d)
        flat = d.replace("-", "")
        if not any(w in flat for w in sfx) and not any(k in flat for k, _ in kws):
            continue
        c = R.classify(d, kws, sfx)
        if c["status"] == "flagged":
            flagged.append(c["domain"])
        elif c["status"] == "near_miss":
            near.append({"domain": c["domain"], "reason_code": c["reason_code"], "trade": c["trade"],
                         "why_not_flagged": c["reason"]})
    counts: dict[str, int] = {}
    for n in near:
        counts[n["reason_code"]] = counts.get(n["reason_code"], 0) + 1
    order = {code: i for i, code in enumerate(R.NEAR_MISS_ORDER)}
    near.sort(key=lambda n: order.get(n["reason_code"], len(order)))   # stable: closest misses first
    return {"scanned": len(seen), "flagged": flagged, "near_miss_total": len(near),
            "near_miss_counts": dict(sorted(counts.items())), "near_misses": near}


def near_file(day: str) -> Path:
    return rollup.archive_file(day).with_name(f"{day}.near.json.gz")


def keep_near_misses(day: str, domains: list[Any], trades: Any = None, suffixes: Any = None) -> dict[str, Any]:
    """Keep the day's full near-miss list in the archive. Idempotent: the same list and the
    same filter give the same bytes, and then nothing is written."""
    res = full_near_misses(domains, trades, suffixes)
    doc = {"feed_date": day, "filter_version": getattr(R, "FILTER_VERSION", None),
           "custom_filter": bool(trades or suffixes), **res}
    blob = gzip.compress(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode("utf-8"), mtime=0)
    path, sha = near_file(day), rollup._sha(blob)
    try:
        same = path.read_bytes() == blob
    except OSError:
        same = False
    if not same:
        rollup.atomic_write(path, blob)
    if not same or rollup.read_manifest().get(day, {}).get("near_sha256") != sha:
        rollup.update_manifest(day, near_file=path.name, near_sha256=sha, near_count=res["near_miss_total"],
                               near_kept_at=_now(), filter_version=doc["filter_version"])
    return {"path": str(path), "count": res["near_miss_total"], "sha256": sha, "written": not same}


def load_near_misses(day: str) -> dict[str, Any] | None:
    """The kept near-miss document for a day, or None."""
    try:
        return json.loads(rollup._gunzip_capped(near_file(day).read_bytes()).decode("utf-8"))
    except (OSError, ValueError, ConnectorUnavailable):
        return None


# -- the gap ledger --------------------------------------------------------------------------

def ledger_path() -> Path:
    return rollup.feed_archive_dir() / "ledger.json"


def read_ledger() -> dict[str, dict[str, Any]]:
    """{date: entry}. An unreadable ledger is set aside (never deleted) and rebuilt from the
    archive manifest, so kept days are not forgotten."""
    path = ledger_path()
    doc = rollup.read_json_file(path)
    days = doc.get("days") if isinstance(doc, dict) else None
    if isinstance(days, dict):
        return {k: v for k, v in days.items() if isinstance(v, dict) and R.parse_day(k)}
    out: dict[str, dict[str, Any]] = {}
    if path.is_file():   # there, but not readable as a ledger
        try:
            path.replace(path.with_name(f"ledger.json.unreadable-{_now().replace(':', '')}"))
        except OSError:
            pass
        for day, m in rollup.read_manifest().items():
            out[day] = {"status": CAPTURED, "attempts": 0, "captured_at": m.get("archived_at"),
                        "count": m.get("count"), "sha256": m.get("sha256"), "run_id": None,
                        "note": "rebuilt from the archive manifest after the ledger could not be read"}
    return out


def _write_ledger(days: dict[str, dict[str, Any]]) -> None:
    rollup.write_json_file(ledger_path(), {
        "version": 1,
        "about": "Roll-Up Radar feed days. captured = list kept; gap = could not be fetched (reason, attempts); "
                 "recovered = a gap that was filled later. Written by getem; see 'getem watch pe-rollup-radar --gaps'.",
        "days": dict(sorted(days.items()))})


def record_day(day: str, *, captured: bool, fetched: bool = True, reason: str | None = None,
               count: int | None = None, sha256: str | None = None, run_id: str | None = None,
               run_status: str | None = None, via: str = "feed", tried: bool = True) -> dict[str, Any]:
    """Write one day's outcome into the ledger and return its entry.
    captured: the list is in the archive. fetched: a download was made for it (False when
    the kept list was used). tried=False records a day nobody could try (job was not running)."""
    with rollup.archive_lock():
        days = read_ledger()
        e = dict(days.get(day) or {"status": None, "attempts": 0})
        now = _now()
        if tried and (fetched or not captured):
            e["attempts"] = int(e.get("attempts") or 0) + 1
            e.setdefault("first_tried_at", now)
            e["last_tried_at"] = now
        if captured:
            if e.get("status") == GAP:
                e.update(status=RECOVERED, recovered_at=now, gap_reason=e.pop("reason", None))
            elif e.get("status") not in (CAPTURED, RECOVERED):
                e.update(status=CAPTURED, captured_at=now)
            e.update(count=count, sha256=sha256, via=via)
            e.pop("last_error", None)
            if run_id:
                e.update(run_id=run_id, run_status=run_status, scanned_at=now)
            else:
                e.setdefault("run_id", None)
        elif e.get("status") in (CAPTURED, RECOVERED):
            e["last_error"] = (reason or "")[:400]      # a kept day is never downgraded
        else:
            e.update(status=GAP, reason=(reason or "no reason given")[:400])
            e.setdefault("noted_at", now)
        days[day] = e
        _write_ledger(days)
    return e


def ledger_view(lookback: Any = None) -> dict[str, Any]:
    """The ledger for people and other surfaces: one row per expected day from the first
    known day to yesterday (UTC), newest first. Days nobody recorded show as 'pending' while
    they can still be caught up (inside the look-back window) and as 'gap' after that."""
    n = lookback_days(lookback)
    latest = _today() - timedelta(days=1)
    start = latest - timedelta(days=n - 1)
    ledger, manifest = read_ledger(), rollup.read_manifest()
    kept = set(rollup.archived_days())
    known = sorted(d for d in set(ledger) | kept if R.parse_day(d))
    first = min(R.parse_day(known[0]), latest) if known else latest
    rows = []
    for day in sorted(set(_span(first, latest)) | set(known)):
        e, d = ledger.get(day), R.parse_day(day)
        in_window = start <= d <= latest
        row: dict[str, Any] = {"feed_date": day, "status": None, "reason": None, "attempts": 0,
                               "first_tried_at": None, "last_tried_at": None, "captured_at": None,
                               "recovered_at": None, "count": None, "sha256": None, "run_id": None,
                               "run_status": None, "via": None, "in_window": in_window, "recorded": bool(e)}
        if e:
            row.update({k: e.get(k) for k in row if k in e})
            if e.get("status") in (CAPTURED, RECOVERED) and day not in kept:
                row["reason"] = "the ledger says kept, but the list is missing from the archive"
            elif e.get("status") == RECOVERED:
                row["reason"] = f"earlier gap: {e.get('gap_reason')}" if e.get("gap_reason") else None
        elif day in kept:
            row.update(status=CAPTURED, count=(manifest.get(day) or {}).get("count"),
                       sha256=(manifest.get(day) or {}).get("sha256"),
                       captured_at=(manifest.get(day) or {}).get("archived_at"),
                       reason="list kept; the scan was not recorded (it is done again on the next run)")
        elif in_window:
            row.update(status=PENDING, reason="not tried yet: the next 'getem watch pe-rollup-radar' fetches it")
        else:
            row.update(status=GAP, reason="never tried: the job did not run while the free list was available")
        rows.append(row)
    rows.reverse()
    gaps = [r for r in rows if r["status"] == GAP]
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in (CAPTURED, RECOVERED, GAP, PENDING)}
    return {"method": RADAR, "lookback_days": n, "latest_expected": latest.isoformat(),
            "window_start": start.isoformat(), "first_day": first.isoformat() if known else None,
            "counts": counts, "days": rows,
            "gaps": [r["feed_date"] for r in gaps],
            "gaps_in_window": [r["feed_date"] for r in gaps if r["in_window"]],
            "pending": [r["feed_date"] for r in rows if r["status"] == PENDING],
            "archive_dir": str(rollup.feed_archive_dir()), "ledger_file": str(ledger_path()),
            "archive_problems": rollup.verify_archive()}


def sweep_stale_temp_files(max_age_s: float = 3600.0) -> int:
    """Remove temp files (.<name>.<pid>.<hex>.tmp) that a killed run left in the archive
    folder. Only old ones: a younger file may belong to a run that is writing right now."""
    n, cutoff = 0, datetime.now(timezone.utc).timestamp() - max_age_s
    try:
        for p in rollup.feed_archive_dir().iterdir():
            if p.name.startswith(".") and p.name.endswith(".tmp") and p.stat().st_mtime < cutoff:
                p.unlink()
                n += 1
    except OSError:
        pass
    return n


# -- the daily job -----------------------------------------------------------------------------

def follows_feed(slug: str, data: Any, offline: bool) -> bool:
    """True when a watch run is the Roll-Up Radar following the live daily feed (no pinned
    day, no supplied names, not a replay): the case that gets catch-up and the ledger."""
    return (slug == RADAR and not offline and isinstance(data, dict) and not data.get("feed_date")
            and not data.get("domains") and not data.get("replay")
            and (data.get("source") or "auto") in ("auto", "feed"))


def _feed_output(rec: dict[str, Any] | None) -> dict[str, Any]:
    for st in ((rec or {}).get("result") or {}).get("steps", []):
        if st.get("name") == "feed" and isinstance(st.get("output"), dict):
            return st["output"]
    return {}


def due_days(lookback: Any = None) -> tuple[list[str], list[str]]:
    """(days to fetch or scan now, oldest first; days that were missed and are already
    outside the look-back window). The latest feed day (yesterday, UTC) is always due."""
    n = lookback_days(lookback)
    latest = _today() - timedelta(days=1)
    start = latest - timedelta(days=n - 1)
    ledger = read_ledger()
    kept = set(rollup.archived_days())
    done = {d for d, e in ledger.items() if e.get("status") in (CAPTURED, RECOVERED) and e.get("run_id") and d in kept}
    known = sorted(d for d in set(ledger) | kept if R.parse_day(d))
    first = min(R.parse_day(known[0]), latest) if known else latest   # first run ever: start with the latest day
    due, lost = set(), []
    for day in _span(first, latest):
        if R.parse_day(day) >= start:
            if day not in done:      # never tried, a gap to try again, or kept but its scan was not stored
                due.add(day)
        elif day not in ledger and day not in kept:
            lost.append(day)
    due.add(latest.isoformat())
    return sorted(due), lost


@contextmanager
def job_lock() -> Iterator[None]:
    """One daily job at a time per GETEM_HOME (a cron run overlapping an '--every' loop, or
    two started at once). The second waits for the first, then finds the days already kept,
    so a day is never downloaded twice. flock is dropped by the OS when a process dies, so a
    killed job never leaves a stale lock. Where flock is missing, or the folder cannot be
    written (the job then fails and says why), it is a no-op."""
    fh = None
    try:
        import fcntl
        path = rollup.feed_archive_dir() / ".job.lock"
        make_private_dir(path.parent)
        make_private_file(path)
        fh = open(path, "a+")
        fcntl.flock(fh, fcntl.LOCK_EX)
    except (ImportError, OSError):
        if fh is not None:
            fh.close()
            fh = None
    try:
        yield
    finally:
        if fh is not None:
            fh.close()   # closing drops the lock


def daily(slug: str, data: dict[str, Any], *, lookback: Any = None, notes: list[str] | None = None,
          **run_kwargs: Any) -> dict[str, Any]:
    """One daily job (see _daily), never two at once for one GETEM_HOME (see job_lock)."""
    with job_lock():
        return _daily(slug, data, lookback=lookback, notes=notes, **run_kwargs)


def _daily(slug: str, data: dict[str, Any], *, lookback: Any = None, notes: list[str] | None = None,
           **run_kwargs: Any) -> dict[str, Any]:
    """One daily job: catch up on missed feed days (oldest first, one download per day with a
    pause between downloads), scan each as its own stored run, update the ledger. The
    envelope's data is the latest day's run record plus a 'catch_up' summary. The job is
    never plain ok while a day in the look-back window is an unrecovered gap."""
    from . import service
    n = lookback_days(lookback)
    sweep_stale_temp_files()
    try:
        due, lost = due_days(n)
        for day in lost:
            record_day(day, captured=False, tried=False,
                       reason=f"never tried: the job did not run for this day and it is now outside the {n}-day look-back")
    except OSError as e:
        return service.envelope("error", None, [f"the feed ledger could not be read or written: {type(e).__name__}: {e}"])
    latest = due[-1]
    warnings, errors, rows = list(notes or []), [], []
    worst, last, fetched_before = "ok", None, False
    for day in due:
        will_fetch = flag("GETEM_NO_CACHE") or rollup.load_archived_day(day) is None
        if will_fetch and fetched_before:
            rollup._sleep(_pause_s())       # be polite: never two downloads back to back
        fetched_before = fetched_before or will_fetch
        r = service.run_method(slug, {**data, "feed_date": day}, offline=False, **run_kwargs)
        rec = r["data"]
        if rec is None or r["status"] in ("usage", "invalid", "blocked"):
            return r                        # the input itself is wrong: nothing was tried
        feed = _feed_output(rec)
        captured = (feed.get("source") == "nrd_feed" and feed.get("status") in ("ok", "degraded")
                    and feed.get("archived") is not False)
        unsaved = [w for w in r["warnings"] if w.startswith("run was not saved")]
        status = "error" if unsaved or r["status"] not in ("ok", "partial") else r["status"]
        try:
            entry = record_day(day, captured=captured, fetched=not feed.get("cached"),
                               reason=feed.get("note") or "the feed step gave no reason",
                               count=feed.get("total"), sha256=(rollup.read_manifest().get(day) or {}).get("sha256"),
                               run_id=None if unsaved else rec.get("run_id"), run_status=rec.get("status"))
        except OSError as e:
            entry, status = {"status": None, "attempts": None}, "error"
            errors.append(f"[{day}] the feed ledger could not be written: {type(e).__name__}: {e}")
        tag = "" if day == latest else f"[{day}] "
        errors += [tag + x for x in r["errors"] + unsaved]
        warnings += [tag + w for w in r["warnings"] if w not in unsaved]
        worst = max(worst, status, key=_RANK.get)
        rows.append({"feed_date": day, "run_id": None if unsaved else rec.get("run_id"), "run_status": rec.get("status"),
                     "signals_stored": rec.get("signals_stored", 0), "ledger_status": entry.get("status"),
                     "attempts": entry.get("attempts"), "downloaded": captured and not feed.get("cached"),
                     "reason": None if captured else feed.get("note")})
        last = rec
    view = ledger_view(n)
    by_day = {r["feed_date"]: r for r in view["days"]}
    caught = [r["feed_date"] for r in rows if r["feed_date"] != latest and r["downloaded"]]
    if caught:
        warnings.append(f"CAUGHT UP: {len(caught)} missed feed day(s) fetched and scanned: {', '.join(caught)}")
    if view["gaps_in_window"]:
        worst = max(worst, "partial", key=_RANK.get)
        warnings.append(f"UNRECOVERED GAPS in the last {n} feed day(s): " + "; ".join(
            f"{d} ({str(by_day[d].get('reason'))[:160]}; tried {by_day[d].get('attempts') or 0}x)"
            for d in sorted(view["gaps_in_window"])) + ". They are tried again on every run while the free list may "
            "still hold them: getem watch pe-rollup-radar --gaps")
    older = [d for d in view["gaps"] if d not in view["gaps_in_window"]]
    if older:
        warnings.append(f"{len(older)} older feed day(s) are permanent gaps in the record "
                        "(outside the look-back window): getem watch pe-rollup-radar --gaps")
    out = dict(last or {})
    out["catch_up"] = {"lookback_days": n, "latest_expected": latest, "days": rows, "caught_up": caught,
                       "gaps_in_window": sorted(view["gaps_in_window"]), "older_gaps": len(older),
                       "ledger_file": view["ledger_file"]}
    return service.envelope(worst, out, errors, warnings)


# -- replay ----------------------------------------------------------------------------------------

def replay_targets(source: Any, feed_date: Any = None) -> tuple[list[tuple[str, str, str]], list[str]]:
    """What a replay request means: ([(feed day, file path, 'archive' | 'file')], [days asked
    for that are not kept]). 'source' is a kept day (YYYY-MM-DD), a range of kept days
    (YYYY-MM-DD..YYYY-MM-DD), 'all', or a path to a dated domain file (text, .gz or .zip).
    Raises ValueError with a message for the user."""
    src = str(source or "").strip()
    if not src:
        raise ValueError("replay needs a kept day (YYYY-MM-DD), a range (YYYY-MM-DD..YYYY-MM-DD), 'all' or a file")
    asked = None
    if feed_date not in (None, ""):
        asked = R.parse_day(feed_date)
        if asked is None or asked.isoformat() != str(feed_date).strip():
            raise ValueError(f"feed date must be YYYY-MM-DD, got '{str(feed_date)[:40]}'")
        if asked > _today():
            raise ValueError(f"feed date {asked} is in the future")
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:\.\.(\d{4}-\d{2}-\d{2}))?", src)
    if m or src.lower() == "all":
        if asked is not None:
            raise ValueError("--feed-date goes with a file; a kept day is replayed as its own date")
        if m:
            a, b = R.parse_day(m.group(1)), R.parse_day(m.group(2) or m.group(1))
            if a is None or b is None or a > b:
                raise ValueError(f"'{src}' is not a date or a range of dates (first..last)")
            if (b - a).days >= MAX_REPLAY_DAYS:
                raise ValueError(f"a replay range can hold at most {MAX_REPLAY_DAYS} days")
            days = _span(a, b)
        else:
            days = rollup.archived_days()
        found, missing = [], []
        for day in days:   # the date is validated, so the path cannot leave the archive folder
            if rollup.load_archived_day(day):
                found.append((day, str(rollup.archive_file(day)), "archive"))
            else:
                missing.append(day)
        if not found:
            raise ValueError(f"no kept feed day for '{src}' in {rollup.feed_archive_dir()}")
        return found, missing
    path = Path(src).expanduser()
    if not path.is_file():
        raise ValueError(f"'{src}' is not a kept day, a range, 'all' or an existing file")
    if asked is None:
        fm = re.search(r"\d{4}-\d{2}-\d{2}", path.name)
        asked = R.parse_day(fm.group(0)) if fm else None
        if asked is None:
            raise ValueError(f"'{path.name}' has no date in its name: say which day it is with --feed-date YYYY-MM-DD")
        if asked > _today():
            raise ValueError(f"feed date {asked} is in the future")
    return [(asked.isoformat(), str(path.resolve()), "file")], []


def replay(slug: str, base: dict[str, Any], source: Any, *, feed_date: Any = None, keep: bool = False,
           **run_kwargs: Any) -> dict[str, Any]:
    """Scan kept days or a dated file again, fully offline, each as its own stored run dated
    with its feed day and labelled as a replay. keep=True (file only) also puts the file in
    the archive and marks that day captured (or recovered) in the ledger, as an import."""
    from . import service
    try:
        targets, missing = replay_targets(source, feed_date)
    except ValueError as e:
        return service.envelope("usage", None, [str(e)])
    data = {k: v for k, v in base.items() if k not in ("domains", "feed_date", "nrd_file")}
    warnings, errors, rows = [], [], []
    worst, last = "ok", None
    for day, path, origin in targets:
        r = service.run_method(slug, {**data, "source": "file", "nrd_file": path, "feed_date": day, "replay": True},
                               offline=True, **run_kwargs)
        rec = r["data"]
        if rec is None or r["status"] in ("usage", "invalid", "blocked"):
            return r
        feed = _feed_output(rec)
        unsaved = [w for w in r["warnings"] if w.startswith("run was not saved")]
        status = "error" if unsaved or r["status"] not in ("ok", "partial") else r["status"]
        kept = None
        if keep and origin == "file" and feed.get("replay") and not unsaved:
            try:
                names = rollup.read_domain_file(path)
                a = rollup.archive_day(day, names, source="import", source_url=Path(path).name,
                                       source_sha256=rollup._sha(Path(path).read_bytes()))
                keep_near_misses(day, a["domains"], data.get("trades"), data.get("suffixes"))
                kept = record_day(day, captured=True, fetched=False, count=a["count"], sha256=a["sha256"],
                                  run_id=rec.get("run_id"), run_status=rec.get("status"), via="import")["status"]
            except (OSError, ConnectorUnavailable) as e:
                status = max(status, "partial", key=_RANK.get)
                warnings.append(f"[{day}] the file was scanned but could not be kept: {type(e).__name__}: {e}")
        tag = "" if len(targets) == 1 else f"[{day}] "
        errors += [tag + x for x in r["errors"] + unsaved]
        warnings += [tag + w for w in r["warnings"] if w not in unsaved]
        worst = max(worst, status, key=_RANK.get)
        rows.append({"feed_date": day, "from": origin, "file": path, "run_id": None if unsaved else rec.get("run_id"),
                     "run_status": rec.get("status"), "scanned": feed.get("total", 0),
                     "signals_stored": rec.get("signals_stored", 0), "replayed": bool(feed.get("replay")),
                     "kept_as": kept})
        last = rec
    if missing:
        worst = max(worst, "partial", key=_RANK.get)
        warnings.append(f"NOT KEPT, so not replayed: {len(missing)} day(s) in the range have no list in the archive: "
                        + ", ".join(missing[:20]) + (" ..." if len(missing) > 20 else ""))
    warnings.insert(0, f"REPLAY: {len(rows)} day(s) scanned again offline from kept or supplied lists. These runs are "
                       "labelled as replays; evidence look-ups were not made (offline).")
    out = dict(last or {})
    out["replay"] = {"days": rows, "not_kept": missing}
    return service.envelope(worst, out, errors, warnings)
