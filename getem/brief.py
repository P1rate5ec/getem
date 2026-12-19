"""The weekly brief: one page a buyer reads on Monday, built only from the store.

Deterministic. No model is called and nothing here fetches anything: every fact and
number comes from the stored signals, their score and outcome history, the trade
counts, the scoreboard and the Roll-Up Radar feed ledger. The same store and the same
week give the same brief, byte for byte.

Sections, in order:
  coverage        which feed days of the week were captured, recovered late, gaps, not
                  recorded or not due yet (from the feed ledger), so a thin week looks thin
  new names       first seen this week, ranked by score: reasons in plain words, name shape,
                  registration date, Form D status and match strength, evidence links
  what changed    older names whose score moved this week, a Form D filed this week, or an
                  outcome recorded this week
  filing-first    filers found by the Form D search this week (origin 'filing')
  trades          signals first seen per trade, this ISO week against the ISO week right
                  before it only (never across a gap)
  scoreboard      counts, lead times, and a hit rate only from SCOREBOARD_MIN_DECIDED
                  decided signals on
  methods/limits  what the radar is and is not, not-financial-advice, score/filter versions

Privacy: nothing about registrants is ever stored, so nothing can be printed. Related-person
names from public Form D filings are NOT printed unless include_people=True (CLI
--include-people, API people=1). The MCP tool never includes them.

Every string from outside (domain names, filer names, reasons, sources) is escaped for
Markdown before it goes in the page, and links are http(s) only and percent-encoded, so a
crafted name cannot add a heading, a link, a table cell or HTML. A value that would start a
spreadsheet formula (= + - @) is prefixed with an apostrophe, as in the CSV export.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote, urlsplit

from . import store as store_mod
from .store import Store

BRIEF_LAYOUT_VERSION = 1
DEFAULT_TOP = 10
MAX_TOP = 100
TRADE_ROWS = 12
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DASH = "—"
NOT_ADVICE = ("Not financial or investment advice. A newly registered name or a Form D filing is a lead "
              "to research by hand, not a deal, and nothing here says to buy or sell anything.")

# plain words for reason factors in the "not checked" line
FACTOR_WORDS = {"registration": "registration date", "site": "website", "certificate": "certificates",
                "form_d": "Form D", "form_d_amount": "Form D amount", "name_shape": "name shape"}

_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")


# -- weeks ------------------------------------------------------------------------------------

def parse_week(week: Any, today: date | None = None) -> tuple[str, date, date]:
    """'2026-W51' (or None = the ISO week of yesterday, UTC: on a Monday that is the week
    that just ended; the feed for a day comes out the day after) -> (week, monday, sunday).
    Raises ValueError for anything else."""
    today = today or store_mod.today()
    if week in (None, ""):
        y, w, _ = (today - timedelta(days=1)).isocalendar()
    else:
        m = _WEEK.match(str(week).strip().upper())
        if not m:
            raise ValueError("week must look like 2026-W51 (ISO year and week)")
        y, w = int(m.group(1)), int(m.group(2))
    try:
        monday = date.fromisocalendar(y, w, 1)
    except ValueError:
        raise ValueError(f"{week} is not a real ISO week") from None
    if monday < store_mod.MIN_DAY or monday > today:
        raise ValueError(f"week must start between {store_mod.MIN_DAY} and today ({today})")
    return f"{y}-W{w:02d}", monday, monday + timedelta(days=6)


def _in(day: Any, lo: date, hi: date) -> bool:
    d = store_mod.valid_day(day)
    return bool(d) and lo.isoformat() <= d <= hi.isoformat()


# -- Markdown safety ------------------------------------------------------------------------

_MD_SPECIAL = set("\\`*_[]()<>#!|~&{}")
_INVISIBLE = {"Cc", "Cf", "Zl", "Zp"}   # control, format (bidi overrides, zero-width), line/para separators


def md(value: Any, limit: int = 300) -> str:
    """Untrusted text -> one line of literal Markdown. '—' for missing."""
    if value is None or value == "":
        return DASH
    s = "".join(" " if unicodedata.category(c) in _INVISIBLE or c.isspace() else c for c in str(value))
    s = re.sub(r" +", " ", s).strip()
    if len(s) > limit:
        s = s[:limit - 1].rstrip() + "…"
    if not s:
        return DASH
    if s[0] in "=+-@":      # a cell pasted into a spreadsheet must not become a formula
        s = "'" + s
    return "".join("\\" + c if c in _MD_SPECIAL else c for c in s)


def safe_url(url: Any) -> str | None:
    """An http(s) URL, percent-encoded so it cannot end a Markdown link early; else None."""
    if not isinstance(url, str):
        return None
    u = url.strip()
    if len(u) > 2000 or any(c.isspace() or ord(c) < 32 for c in u):
        return None
    try:
        parts = urlsplit(u)
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return None
    return quote(u, safe="/:?#@!$&*+,;=%~-._")


def md_link(url: Any, label: Any) -> str:
    u = safe_url(url)
    return f"[{md(label, 80)}]({u})" if u else md(label, 80)


# -- reading one stored signal ----------------------------------------------------------------

def _host(url: Any) -> str | None:
    try:
        return urlsplit(url).hostname if safe_url(url) else None
    except ValueError:
        return None


def name_shape(sig: dict[str, Any]) -> str | None:
    """'platform', 'neutral' or 'shop' from the name_shape reason; None when not recorded."""
    for r in sig.get("reasons") or []:
        if isinstance(r, dict) and r.get("factor") == "name_shape":
            m = re.match(r"\s*(platform|neutral|shop)\b", str(r.get("detail") or ""), re.I)
            return m.group(1).lower() if m else None
    return None


def top_reasons(sig: dict[str, Any], n: int = 3) -> list[dict[str, Any]]:
    rs = [r for r in sig.get("reasons") or [] if isinstance(r, dict) and store_mod.reason_checked(r)
          and isinstance(r.get("points"), (int, float)) and r["points"] != 0]
    order = sorted(range(len(rs)), key=lambda i: (-abs(rs[i]["points"]), i))
    return [{"factor": rs[i].get("factor"), "points": rs[i]["points"], "detail": rs[i].get("detail")} for i in order[:n]]


def not_checked(sig: dict[str, Any]) -> list[str]:
    return [str(r.get("factor")) for r in sig.get("reasons") or []
            if isinstance(r, dict) and not store_mod.reason_checked(r) and r.get("factor") != "pe_ib_signals"]


def _form_d_rows(sig: dict[str, Any]) -> list[dict[str, Any]]:
    return [e["data"] for e in sig.get("evidence") or [] if isinstance(e, dict)
            and e.get("fact") in ("form_d", "form_d_filed_later") and isinstance(e.get("data"), dict)]


def form_d_status(sig: dict[str, Any]) -> dict[str, Any]:
    """{status: filed | none found | not checked | —, filed_on, match_kind, match_strength, entity}."""
    filed = sig.get("form_d_filed_on")
    out: dict[str, Any] = {"status": None, "filed_on": filed, "match_kind": None, "match_strength": None,
                           "entity": None}
    if filed:
        rows = [d for d in _form_d_rows(sig) if str(d.get("filed") or "")[:10] == filed] or _form_d_rows(sig)
        best = sorted(rows, key=lambda d: (str(d.get("match_kind") or d.get("matched_on") or "") not in
                                           ("full_name", "name", "supplied"), str(d.get("entity") or "")))
        d = best[0] if best else {}
        kind = d.get("match_kind") or {"name": "full_name"}.get(str(d.get("matched_on") or ""), d.get("matched_on"))
        if sig.get("origin") == "filing" or sig.get("kind") == "filing":
            kind = kind or "filer"
        strength = d.get("match_confidence") or {"full_name": "strong", "supplied": "strong", "filer": "the filer itself",
                                                 "initials": "weak"}.get(str(kind or ""))
        out.update(status="filed", match_kind=kind, match_strength=strength, entity=d.get("entity"))
        return out
    reason = next((r for r in sig.get("reasons") or [] if isinstance(r, dict) and r.get("factor") == "form_d"), None)
    if reason is not None:
        out["status"] = "none found" if store_mod.reason_checked(reason) else "not checked"
    return out


def evidence_links(sig: dict[str, Any], n: int = 4) -> list[dict[str, Any]]:
    """Distinct (source, link) pairs with the date each was retrieved, newest first. A source
    with no http(s) link (a local file, the feed archive) is listed without one."""
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for e in sig.get("evidence") or []:
        if not isinstance(e, dict):
            continue
        url = safe_url(e.get("source_url"))
        k = (str(e.get("source") or "unknown"), url or "")
        got = store_mod.valid_day(e.get("retrieved_at"))
        if k not in seen or (got or "") > (seen[k]["retrieved_on"] or ""):
            seen[k] = {"source": k[0], "url": url, "fact": e.get("fact"), "retrieved_on": got}
    rows = sorted(seen.values(), key=lambda x: (x["url"] is None, -(int((x["retrieved_on"] or "0000-00-00").replace("-", ""))),
                                                x["source"], x["url"] or ""))
    return rows[:n]


def _people(sig: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for d in _form_d_rows(sig):
        for p in d.get("related_persons") or []:
            if isinstance(p, dict) and p.get("name"):
                roles = ", ".join(str(r) for r in p.get("relationships") or [] if r)
                txt = str(p["name"]) + (f" ({roles})" if roles else "")
            elif isinstance(p, str) and p.strip():
                txt = p.strip()
            else:
                continue
            if txt not in out:
                out.append(txt)
    return out


def _item(sig: dict[str, Any], include_people: bool) -> dict[str, Any]:
    item = {"signal_id": sig["signal_id"], "key": sig["key"], "kind": sig.get("kind"), "origin": sig.get("origin"),
            "trade": sig.get("trade"), "score": sig.get("score"), "first_seen": sig.get("first_seen"),
            "name_shape": name_shape(sig), "reasons": top_reasons(sig), "not_checked": not_checked(sig),
            "registered_on": sig.get("registered_on"), "form_d": form_d_status(sig),
            "evidence": evidence_links(sig), "outcome": sig.get("outcome"),
            "score_version": sig.get("score_version"), "filter_version": sig.get("filter_version")}
    if include_people:
        item["related_persons"] = _people(sig)
    return item


# -- the week's data ---------------------------------------------------------------------------

def _coverage(monday: date, sunday: date, today: date, flagged: dict[str, int]) -> dict[str, Any]:
    from . import radar_ops
    from .connectors import rollup
    try:
        ledger = radar_ops.read_ledger()
    except Exception:     # an unreadable ledger is shown as "not recorded", never as captured
        ledger = {}
    try:
        kept = set(rollup.archived_days())
    except Exception:
        kept = set()
    latest_due = today - timedelta(days=1)
    days = []
    for i in range(7):
        d = monday + timedelta(days=i)
        day = d.isoformat()
        e = ledger.get(day) or {}
        row = {"feed_date": day, "weekday": WEEKDAYS[i], "status": None, "reason": None,
               "names_in_feed": e.get("count"), "flagged": flagged.get(day, 0)}
        st = e.get("status")
        if d > latest_due:
            row.update(status="not due", reason="the feed for this day is not out yet")
        elif st in (radar_ops.CAPTURED, radar_ops.RECOVERED):
            row["status"] = st
            if day not in kept:
                row["reason"] = "the ledger says kept, but the list is missing from the archive"
            elif st == radar_ops.RECOVERED and e.get("gap_reason"):
                row["reason"] = f"earlier gap: {e.get('gap_reason')}"
        elif st == radar_ops.GAP:
            row.update(status="gap", reason=e.get("reason") or "no reason recorded")
        elif day in kept:
            row.update(status=radar_ops.CAPTURED, reason="list kept; the scan was not recorded in the ledger")
        else:
            row.update(status="not recorded",
                       reason="no feed list was kept and the ledger has no entry for this day")
        days.append(row)
    by = {s: [r["feed_date"] for r in days if r["status"] == s]
          for s in ("captured", "recovered", "gap", "not recorded", "not due")}
    due = 7 - len(by["not due"])
    return {"days": days, "due": due, "captured": len(by["captured"]) + len(by["recovered"]),
            "recovered": by["recovered"], "gaps": by["gap"], "not_recorded": by["not recorded"],
            "not_due": by["not due"], "complete": due == 7 and not by["gap"] and not by["not recorded"]}


def _events(store: Store, method: str, lo: date, hi: date) -> tuple[dict[str, list], dict[str, list]]:
    """Score changes and outcomes recorded between lo and hi (UTC dates), per signal id.
    Read-only SQL on the store's own tables."""
    start, end = lo.isoformat(), (hi + timedelta(days=1)).isoformat()
    with store._conn() as con:
        scores = con.execute(
            "SELECT s.signal_id, s.at, s.score, s.score_version, s.change FROM signal_scores s "
            "JOIN signals g ON g.signal_id = s.signal_id WHERE g.method = ? AND s.at < ? "
            "ORDER BY s.signal_id, s.score_id", (method, end)).fetchall()
        outs = con.execute(
            "SELECT o.signal_id, o.outcome, o.recorded_at, o.confirmed_on, o.proof_url, o.lead_days FROM outcomes o "
            "JOIN signals g ON g.signal_id = o.signal_id WHERE g.method = ? AND o.recorded_at >= ? AND o.recorded_at < ? "
            "ORDER BY o.signal_id, o.outcome_id", (method, start, end)).fetchall()
    sc: dict[str, list] = {}
    for r in scores:
        sc.setdefault(r["signal_id"], []).append(dict(r))
    oc: dict[str, list] = {}
    for r in outs:
        oc.setdefault(r["signal_id"], []).append(dict(r))
    return sc, oc


def _score_change(history: list[dict[str, Any]], lo: date) -> dict[str, Any] | None:
    start = lo.isoformat()
    before = [h for h in history if str(h["at"])[:10] < start]
    during = [h for h in history if str(h["at"])[:10] >= start]
    if not before or not during:
        return None
    a, b = before[-1], during[-1]
    if a["score"] == b["score"] and a.get("score_version") == b.get("score_version"):
        return None
    return {"from": a["score"], "to": b["score"],
            "direction": "raised" if b["score"] > a["score"] else "lowered" if b["score"] < a["score"] else "rescored",
            "on": str(b["at"])[:10], "score_version": b.get("score_version")}


def build(store: Store, method: str, week: Any = None, *, top: int = DEFAULT_TOP, include_people: bool = False,
          scoreboard: dict[str, Any] | None = None, today: date | None = None) -> dict[str, Any]:
    """The brief's data (no Markdown). Raises ValueError for a bad week."""
    from .methods import _rollup as R
    from . import formd
    today = today or store_mod.today()
    wk, monday, sunday = parse_week(week, today)
    prev_wk, prev_mon = store_mod.prev_iso_week(wk), monday - timedelta(days=7)
    top = max(1, min(MAX_TOP, int(top)))
    every = store.search_signals(method, limit=10 ** 9)
    every.sort(key=lambda s: (-int(s.get("score") or 0), str(s.get("key"))))

    def is_filing(s: dict[str, Any]) -> bool:
        return s.get("origin") == "filing" or s.get("kind") == "filing"

    this_week = [s for s in every if _in(s.get("first_seen"), monday, sunday)]
    new = [s for s in this_week if not is_filing(s)]
    filings = [s for s in this_week if is_filing(s)]
    flagged: dict[str, int] = {}
    for s in new:
        flagged[s["first_seen"]] = flagged.get(s["first_seen"], 0) + 1

    coverage = _coverage(monday, sunday, today, flagged)
    prev_cov = _coverage(prev_mon, prev_mon + timedelta(days=6), today, {})

    # what changed on names first seen before this week
    scores, outcomes = _events(store, method, monday, sunday)
    changed = []
    for s in every:
        first = store_mod.valid_day(s.get("first_seen"))
        if not first or first >= monday.isoformat():
            continue
        notes: dict[str, Any] = {}
        ch = _score_change(scores.get(s["signal_id"], []), monday)
        if ch:
            notes["score_change"] = ch
        if _in(s.get("form_d_filed_on"), monday, sunday):
            notes["form_d"] = form_d_status(s)
        if outcomes.get(s["signal_id"]):
            o = outcomes[s["signal_id"]][-1]
            notes["outcome"] = {"outcome": o["outcome"], "recorded_on": str(o["recorded_at"])[:10],
                                "confirmed_on": o["confirmed_on"], "proof_url": safe_url(o["proof_url"]),
                                "lead_days": o["lead_days"]}
        if notes:
            changed.append({"signal_id": s["signal_id"], "key": s["key"], "trade": s.get("trade"),
                            "score": s.get("score"), "first_seen": first, "origin": s.get("origin"), **notes})

    # trades: this ISO week against the ISO week right before it, never across a gap
    trend = [t for t in store.trade_trend(method, weeks=10 ** 6) if t["iso_week"] in (wk, prev_wk)]
    cur = {t["trade"]: t["count"] for t in trend if t["iso_week"] == wk}
    prev = {t["trade"]: t["count"] for t in trend if t["iso_week"] == prev_wk}
    prev_has_data = bool(prev)
    rows = []
    for tr in sorted(set(cur) | set(prev)):
        c, p = cur.get(tr, 0), (prev.get(tr, 0) if prev_has_data else None)
        rows.append({"trade": tr, "count": c, "previous_count": p, "change": None if p is None else c - p})
    rows.sort(key=lambda r: (r["change"] is None, -(r["change"] or 0), -r["count"], r["trade"]))

    versions: dict[tuple[Any, Any, Any], int] = {}
    for s in this_week:
        k = (s.get("score_version"), s.get("filter_version"), s.get("origin"))
        versions[k] = versions.get(k, 0) + 1

    return {
        "layout_version": BRIEF_LAYOUT_VERSION, "method": method, "week": wk,
        "week_start": monday.isoformat(), "week_end": sunday.isoformat(), "previous_week": prev_wk,
        "as_of": today.isoformat(), "top": top, "include_people": bool(include_people),
        "coverage": coverage,
        "new": {"total": len(new), "items": [_item(s, include_people) for s in new[:top]]},
        "changed": changed,
        "filing_first": {"total": len(filings), "items": [_item(s, include_people) for s in filings[:top]]},
        "trades": {"week": wk, "previous_week": prev_wk, "previous_week_has_data": prev_has_data,
                   "captured_days": coverage["captured"], "previous_captured_days": prev_cov["captured"],
                   "rows": rows, "heating_up": [r["trade"] for r in rows if (r["change"] or 0) > 0]},
        "scoreboard": scoreboard,
        "versions": {"current_score_version": R.SCORE_VERSION, "current_filter_version": R.FILTER_VERSION,
                     "filing_score_version": formd.FILING_SCORE_VERSION,
                     "filing_filter_version": formd.FILING_FILTER_VERSION,
                     "this_week": [{"score_version": sv, "filter_version": fv, "origin": og, "signals": n}
                                   for (sv, fv, og), n in sorted(versions.items(),
                                                                 key=lambda kv: tuple(str(x or "") for x in kv[0]))]},
    }


# -- Markdown -------------------------------------------------------------------------------

def _pts(p: Any) -> str:
    return f"{p:+g}" if isinstance(p, (int, float)) else DASH


def _form_d_text(f: dict[str, Any]) -> str:
    if f.get("status") == "filed" and f.get("match_kind") == "filer":
        return f"filed {md(f.get('filed_on'))} (found by the filing-first search: this is the filer)"
    if f.get("status") == "filed":
        kind = {"full_name": "full-name match", "initials": "initials match", "supplied": "supplied by you",
                "filer": "the filer itself"}.get(str(f.get("match_kind") or ""), f"{md(f.get('match_kind'))} match")
        return f"filed {md(f.get('filed_on'))}, {kind}, match strength {md(f.get('match_strength'))}"
    return md(f.get("status"))


def _coverage_line(c: dict[str, Any], wk: str, monday: str, sunday: str) -> str:
    def days(xs: list[str]) -> str:
        return ", ".join(xs) if xs else DASH
    line = (f"**Coverage {wk}** ({monday} to {sunday}): {c['captured']} of {c['due']} due feed day(s) captured"
            + (f" ({len(c['recovered'])} recovered late)" if c["recovered"] else ""))
    line += f"; gaps: {days(c['gaps'])}; not recorded: {days(c['not_recorded'])}"
    if c["not_due"]:
        line += f"; not due yet: {days(c['not_due'])}"
    line += "."
    if not c["complete"]:
        line += " **This week is incomplete: counts below cover only the captured days.**"
    return line


def to_markdown(d: dict[str, Any]) -> str:
    L: list[str] = []
    add = L.append
    title_method = md(d["method"])
    add(f"# Weekly brief: {title_method}, {d['week']}")
    add("")
    add(_coverage_line(d["coverage"], d["week"], d["week_start"], d["week_end"]))
    add("")
    add("| Day | Feed day | Status | Names in feed | Flagged | Note |")
    add("|---|---|---|---|---|---|")
    for r in d["coverage"]["days"]:
        add(f"| {r['weekday']} | {r['feed_date']} | {md(r['status'])} | {md(r['names_in_feed'])} | {r['flagged']} | "
            f"{md(r['reason'], 160)} |")
    add("")

    # -- new names
    new = d["new"]
    add(f"## New names this week ({new['total']})")
    add("")
    if not new["items"]:
        add("Nothing flagged: no new name was first seen in this week"
            + (" (and some feed days are missing, see coverage)." if not d["coverage"]["complete"] else "."))
        add("")
    else:
        if new["total"] > len(new["items"]):
            add(f"Top {len(new['items'])} of {new['total']} by score; the rest: `getem signals {d['method']}`.")
            add("")
        for i, it in enumerate(new["items"], 1):
            L.extend(_item_md(i, it, d["include_people"]))

    # -- what changed
    add(f"## What changed on older names ({len(d['changed'])})")
    add("")
    if not d["changed"]:
        add("Nothing changed this week on names first seen earlier.")
    for c in d["changed"]:
        bits = []
        if c.get("score_change"):
            s = c["score_change"]
            bits.append(f"score {s['direction']} {md(s['from'])} → {md(s['to'])} on {md(s['on'])}"
                        + (f" (rules {md(s['score_version'])})" if s["direction"] == "rescored" else ""))
        if c.get("form_d"):
            bits.append("Form D " + _form_d_text(c["form_d"]))
        if c.get("outcome"):
            o = c["outcome"]
            txt = f"outcome recorded {md(o['recorded_on'])}: **{md(o['outcome'])}**"
            if o["outcome"] == "confirmed":
                txt += (f", announced {md(o['confirmed_on'])}, lead time "
                        + (f"{o['lead_days']} day(s)" if isinstance(o["lead_days"], int) else DASH)
                        + ", proof " + (md_link(o["proof_url"], _host(o["proof_url"]) or "link")
                                        if o["proof_url"] else "none (unproven)"))
            elif o["proof_url"]:
                txt += ", proof " + md_link(o["proof_url"], _host(o["proof_url"]) or "link")
            bits.append(txt)
        add(f"- **{md(c['key'])}** ({md(c['trade'])}, first seen {md(c['first_seen'])}, score now {md(c['score'])}): "
            + "; ".join(bits))
    add("")

    # -- filing-first
    ff = d["filing_first"]
    add(f"## Filing-first finds ({ff['total']})")
    add("")
    if not ff["items"]:
        add("None this week. (Filing-first search runs only on live runs with `GETEM_CONTACT` set.)")
        add("")
    else:
        if ff["total"] > len(ff["items"]):
            add(f"Top {len(ff['items'])} of {ff['total']} by score.")
            add("")
        for i, it in enumerate(ff["items"], 1):
            L.extend(_item_md(i, it, d["include_people"]))

    # -- trades
    t = d["trades"]
    add(f"## Trades heating up ({t['week']} against {t['previous_week']})")
    add("")
    if not t["rows"]:
        add("No signals with a trade in either week.")
    else:
        if not t["previous_week_has_data"]:
            add(f"No signals were recorded in {t['previous_week']}, so there is no week-over-week change (—), "
                "and no change is ever computed across a gap.")
            add("")
        elif t["captured_days"] != t["previous_captured_days"]:
            add(f"Captured feed days differ: {t['captured_days']} this week, {t['previous_captured_days']} the week "
                "before. Counts are not adjusted for that.")
            add("")
        heat = t["heating_up"]
        add("Heating up: " + (", ".join(md(x) for x in heat) if heat else "none") + ".")
        add("")
        add(f"| Trade | {t['week']} | {t['previous_week']} | Change |")
        add("|---|---|---|---|")
        for r in t["rows"][:TRADE_ROWS]:
            ch = DASH if r["change"] is None else f"{r['change']:+d}"
            add(f"| {md(r['trade'])} | {r['count']} | {md(r['previous_count'])} | {ch} |")
        if len(t["rows"]) > TRADE_ROWS:
            add("")
            add(f"And {len(t['rows']) - TRADE_ROWS} more trade(s): `getem history {d['method']}`.")
    add("")

    # -- scoreboard
    add("## Scoreboard (all signals so far)")
    add("")
    L.extend(scoreboard_md(d.get("scoreboard")))
    add("")

    # -- methods and limits
    v = d["versions"]
    add("## Methods and limits")
    add("")
    add("- Built from the local store only, by code, with no model: every number above is counted, not written.")
    add("- New names come from the daily list of newly registered .com domains (WhoisDS free list). A name is "
        "flagged by keyword rules and scored 1-10 by fixed points; the reasons above are those points.")
    add("- A Form D match on initials is weak and needs corroboration; investment funds never match.")
    add("- Registrant identities and contact details are never kept or shown. "
        + ("Related-person names from public Form D filings are included on request."
           if d["include_people"] else "Related-person names from public Form D filings are left out."))
    add(f"- Score rules {md(v['current_score_version'])}, keyword filters {md(v['current_filter_version'])}; "
        f"filing-first rules {md(v['filing_score_version'])}.")
    if v["this_week"]:
        add("- Versions behind this week's signals: " + "; ".join(
            f"{md(x['origin'])}: score {md(x['score_version'])}, filters {md(x['filter_version'])} ({x['signals']})"
            for x in v["this_week"]) + ".")
    add(f"- {NOT_ADVICE}")
    add("")
    return "\n".join(L)


def _item_md(i: int, it: dict[str, Any], include_people: bool) -> list[str]:
    head = f"### {i}. {md(it['key'])}"
    out = [head, ""]
    out.append(f"- Score **{md(it['score'])}** of 10 · trade {md(it['trade'])} · name shape {md(it['name_shape'])} · "
               f"first seen {md(it['first_seen'])} · outcome {md(it['outcome'])}")
    if it.get("kind") == "filing" or it.get("origin") == "filing":
        out.append(f"- Filer: {md(it['form_d'].get('entity'))}")
    out.append(f"- Registered: {md(it['registered_on'])} · Form D: {_form_d_text(it['form_d'])}")
    if it["reasons"]:
        out.append("- Why: " + "; ".join(f"{md(r['detail'], 200)} ({_pts(r['points'])})" for r in it["reasons"]))
    else:
        out.append(f"- Why: {DASH}")
    if it["not_checked"]:
        out.append("- Not checked: " + ", ".join(md(FACTOR_WORDS.get(x, x)) for x in it["not_checked"]))
    ev = it["evidence"]
    out.append("- Evidence: " + ("; ".join(
        (md_link(e["url"], e["source"]) if e["url"] else f"{md(e['source'])} (no link)")
        + f", retrieved {md(e['retrieved_on'])}" for e in ev) if ev else DASH))
    if include_people and it.get("related_persons") is not None:
        out.append("- Related persons (public Form D): " + (", ".join(md(p) for p in it["related_persons"])
                                                            if it["related_persons"] else DASH))
    out.append("")
    return out


def scoreboard_md(sb: dict[str, Any] | None) -> list[str]:
    """The scoreboard block, shared by the brief and 'getem scoreboard'."""
    if not sb:
        return [f"Scoreboard not available ({DASH})."]
    L = [f"- Signals: {sb['total']} · pending {sb['pending']} · confirmed {sb['confirmed']} "
         f"(without a proof link: {sb['confirmed_unproven']}) · false {sb['false']} · decided {sb['decided']}"]
    L.append("- Hit rate: " + (f"too few decided signals to show a rate ({sb['decided']} of {sb['min_decided']})"
                               if sb["sample_too_small"] or sb.get("hit_rate") is None
                               else f"{sb['hit_rate'] * 100:.1f}% ({sb['confirmed']} confirmed of {sb['decided']} decided)"))
    ld = sb.get("lead_days") or {}
    L.append(f"- Lead time (announcement minus first seen), {ld.get('n', 0)} dated confirmation(s): median "
             f"{md(ld.get('median'))} day(s), range {md(ld.get('min'))} to {md(ld.get('max'))}")
    groups = sb.get("by_version") or []
    if len(groups) > 1:
        L.append("")
        L.append("| Origin | Score rules | Filters | Signals | Decided | Hit rate |")
        L.append("|---|---|---|---|---|---|")
        for g in groups:
            rate = (f"too few ({g['decided']} of {sb['min_decided']})" if g["sample_too_small"] or g.get("hit_rate") is None
                    else f"{g['hit_rate'] * 100:.1f}%")
            L.append(f"| {md(g['origin'])} | {md(g['score_version'])} | {md(g['filter_version'])} | {g['total']} | "
                     f"{g['decided']} | {rate} |")
    return L
