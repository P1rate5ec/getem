"""SQLite store: runs, signals, evidence, trade_weekly, approvals, outcomes, audit_log
and settings. Standard library only. Shapes are defined in docs/CONTRACTS.md.

Runs are append-only (triggers reject UPDATE and DELETE). The schema is versioned:
MIGRATIONS[i] takes the database from version i to i + 1.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from .core import env as _env
from .core.env import db_path

MIGRATIONS: tuple[str, ...] = (
    """
    CREATE TABLE runs (
        run_id TEXT PRIMARY KEY, method TEXT NOT NULL, status TEXT NOT NULL,
        exit_code INTEGER NOT NULL, provider TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
        offline INTEGER NOT NULL DEFAULT 0, dry_run INTEGER NOT NULL DEFAULT 0,
        surface TEXT NOT NULL DEFAULT 'python', started_at TEXT NOT NULL, finished_at TEXT NOT NULL,
        input_json TEXT NOT NULL, result_json TEXT NOT NULL, report_md TEXT NOT NULL DEFAULT '');
    CREATE INDEX runs_method_started ON runs(method, started_at);
    CREATE TRIGGER runs_no_update BEFORE UPDATE ON runs
        BEGIN SELECT RAISE(ABORT, 'runs are append-only'); END;
    CREATE TRIGGER runs_no_delete BEFORE DELETE ON runs
        BEGIN SELECT RAISE(ABORT, 'runs are append-only'); END;
    CREATE TABLE signals (
        signal_id TEXT PRIMARY KEY, method TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL,
        trade TEXT, score INTEGER NOT NULL, reasons_json TEXT NOT NULL DEFAULT '[]',
        evidence_json TEXT NOT NULL DEFAULT '[]', first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
        outcome TEXT NOT NULL DEFAULT 'pending', run_id TEXT,
        UNIQUE(method, kind, key));
    CREATE INDEX signals_method_score ON signals(method, score);
    CREATE TABLE evidence (
        evidence_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, signal_id TEXT,
        source TEXT NOT NULL, source_url TEXT, retrieved_at TEXT NOT NULL,
        fact TEXT, data_json TEXT NOT NULL DEFAULT '{}');
    CREATE INDEX evidence_signal ON evidence(signal_id);
    CREATE TABLE trade_weekly (
        method TEXT NOT NULL, trade TEXT NOT NULL, iso_week TEXT NOT NULL, count INTEGER NOT NULL,
        PRIMARY KEY (method, trade, iso_week));
    CREATE TABLE approvals (
        approval_id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload_json TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
        decided_at TEXT, note TEXT, run_id TEXT);
    CREATE TABLE outcomes (
        outcome_id INTEGER PRIMARY KEY AUTOINCREMENT, signal_id TEXT NOT NULL, outcome TEXT NOT NULL,
        note TEXT, recorded_at TEXT NOT NULL);
    CREATE TABLE audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, surface TEXT NOT NULL DEFAULT '',
        action TEXT NOT NULL, detail_json TEXT NOT NULL DEFAULT '{}');
    CREATE TABLE settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL, updated_at TEXT NOT NULL);
    """,
    # v2: REPLACE INTO does not fire the DELETE trigger, so guard inserts as well.
    """
    CREATE TRIGGER runs_no_replace BEFORE INSERT ON runs
        WHEN EXISTS (SELECT 1 FROM runs WHERE run_id = NEW.run_id)
        BEGIN SELECT RAISE(ABORT, 'runs are append-only'); END;
    """,
    # v3: versions and dates on the signal, outcome details, a score history, one evidence row
    # per (signal, source, source_url, fact), append-only outcomes. One transaction, so a
    # failure leaves the v2 database untouched. Nothing is dropped: duplicate evidence rows
    # are moved to evidence_v2_duplicates before the newest copy is kept.
    """
    BEGIN;
    ALTER TABLE signals ADD COLUMN score_version TEXT;
    ALTER TABLE signals ADD COLUMN filter_version TEXT;
    ALTER TABLE signals ADD COLUMN registered_on TEXT;
    ALTER TABLE signals ADD COLUMN form_d_filed_on TEXT;
    ALTER TABLE signals ADD COLUMN origin TEXT;
    ALTER TABLE signals ADD COLUMN confirmed_on TEXT;
    ALTER TABLE signals ADD COLUMN proof_url TEXT;
    ALTER TABLE signals ADD COLUMN lead_days INTEGER;
    ALTER TABLE outcomes ADD COLUMN confirmed_on TEXT;
    ALTER TABLE outcomes ADD COLUMN proof_url TEXT;
    ALTER TABLE outcomes ADD COLUMN lead_days INTEGER;
    CREATE TRIGGER outcomes_no_update BEFORE UPDATE ON outcomes
        BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;
    CREATE TRIGGER outcomes_no_delete BEFORE DELETE ON outcomes
        BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;
    CREATE TABLE signal_scores (
        score_id INTEGER PRIMARY KEY AUTOINCREMENT, signal_id TEXT NOT NULL, at TEXT NOT NULL,
        run_id TEXT, score INTEGER NOT NULL, score_version TEXT, filter_version TEXT,
        incoming_score INTEGER, change TEXT NOT NULL);
    CREATE INDEX signal_scores_signal ON signal_scores(signal_id, score_id);
    INSERT INTO signal_scores (signal_id, at, run_id, score, incoming_score, change)
        SELECT signal_id, last_seen, run_id, score, score, 'migrated' FROM signals ORDER BY rowid;
    CREATE TABLE evidence_v2_duplicates AS
        SELECT * FROM evidence WHERE evidence_id NOT IN (
            SELECT MAX(evidence_id) FROM evidence
            GROUP BY COALESCE(signal_id, ''), source, COALESCE(source_url, ''), COALESCE(fact, ''));
    DELETE FROM evidence WHERE evidence_id IN (SELECT evidence_id FROM evidence_v2_duplicates);
    CREATE UNIQUE INDEX evidence_unique
        ON evidence(COALESCE(signal_id, ''), source, COALESCE(source_url, ''), COALESCE(fact, ''));
    PRAGMA user_version = 3;
    COMMIT;
    """,
)
SCHEMA_VERSION = len(MIGRATIONS)
RUN_STATUSES = ("ok", "partial", "blocked", "invalid", "error")
OUTCOMES = ("pending", "confirmed", "false")
APPROVAL_STATUSES = ("pending", "approved", "rejected", "expired")
APPROVAL_TTL_DAYS = 14

_SECRET = re.compile(r"sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|github_" r"pat_\w+|AKIA[0-9A-Z]{12,}"
                     r"|Bearer\s+[A-Za-z0-9._~+/=-]{8,}")
_SECRET_KV = re.compile(r'(?i)((?:api[_-]?key|token|secret|password|authorization)\\?"?\s*[:=]\s*\\?"?)[^\s",}\\]{6,}')


def scrub(text: str) -> str:
    """Remove things that look like secrets before they reach a log."""
    return _SECRET_KV.sub(lambda m: m.group(1) + "[redacted]", _SECRET.sub("[redacted]", text))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def signal_id(method: str, kind: str, key: str) -> str:
    return "sig_" + hashlib.sha256(f"{method}|{kind}|{key}".encode()).hexdigest()[:16]


def iso_week(day: str) -> str:
    """'2026-12-17' -> '2026-W51'. Accepts a date or a full timestamp."""
    y, w, _ = date.fromisoformat(str(day)[:10]).isocalendar()
    return f"{y}-W{w:02d}"


def prev_iso_week(week: str) -> str:
    """'2027-W01' -> '2026-W53': the ISO week immediately before."""
    y, w = str(week).split("-W")
    return iso_week((date.fromisocalendar(int(y), int(w), 1) - timedelta(days=7)).isoformat())


# -- dates: nothing from outside is trusted ------------------------------------------------------
MIN_DAY = date(2000, 1, 1)             # earliest believable sighting / filing / announcement date
MIN_REGISTERED_DAY = date(1985, 1, 1)  # the first .com was registered in 1985
FUTURE_SLACK_DAYS = 1                  # a feed dated "tomorrow" in another time zone is still fine
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}(?![0-9])")


def today() -> date:
    return datetime.now(timezone.utc).date()


def valid_day(v: Any, lo: date = MIN_DAY) -> str | None:
    """'YYYY-MM-DD' when v is a real calendar date between lo and tomorrow (UTC), else None.
    Accepts a date or a full timestamp. A far-future or year-1900 typo comes back as None."""
    s = str(v if v is not None else "").strip()
    if not _DAY.match(s):
        return None
    try:
        d = date.fromisoformat(s[:10])
    except ValueError:
        return None
    return d.isoformat() if lo <= d <= today() + timedelta(days=FUTURE_SLACK_DAYS) else None


def lead_days(first_seen: Any, confirmed_on: Any) -> int | None:
    """confirmed_on minus first_seen in days; None when either date is missing or unreadable."""
    try:
        return (date.fromisoformat(str(confirmed_on)[:10]) - date.fromisoformat(str(first_seen)[:10])).days
    except ValueError:
        return None


# -- best evidence per signal ----------------------------------------------------------------------
# A reason is "unchecked" when the run could not look (source down, offline, over the limit,
# nothing supplied). Emitters may say so outright with "checked": false; otherwise the detail
# text decides. An unchecked reason never replaces a checked one from an earlier run.
SIGNAL_EXTRA_KEYS = ("score_version", "filter_version", "registered_on", "form_d_filed_on", "origin")
_UNCHECKED = re.compile(r"^\s*(not checked|not run|unavailable|skipped|none supplied)", re.I)


def reason_checked(r: Any) -> bool:
    if not isinstance(r, dict):
        return False
    if isinstance(r.get("checked"), bool):
        return r["checked"]
    if isinstance(r.get("points"), (int, float)) and r["points"] != 0:
        return True
    return not _UNCHECKED.match(str(r.get("detail") or ""))


def _ev_key(e: dict[str, Any]) -> tuple[str, str, str]:
    return (str(e.get("source") or "unknown"), str(e.get("source_url") or ""), str(e.get("fact") or ""))


def _related(fact: str, factor: str) -> bool:
    """evidence fact 'site_status' belongs to reason factor 'site', 'form_d' to 'form_d_amount', ..."""
    return bool(fact and factor) and (fact.startswith(factor) or factor.startswith(fact))


def merge_best(old_score: int, old_reasons: list, old_evidence: list, new_score: int, new_reasons: list,
               new_evidence: list) -> tuple[int, list, list, bool]:
    """Keep the best evidence per signal. Returns (score, reasons, evidence, carried).

    Factor by factor: a factor the new run actually checked wins (so real negative evidence
    can lower the score); a factor the new run could not check keeps the earlier checked
    reason. A follow-on factor that is absent from the new run (e.g. form_d_amount) travels
    with the factor before it. When anything was carried, the score is recomputed from the
    merged reasons, so the reasons still explain the number."""
    def dedupe(items: list) -> list:
        seen: dict[tuple, dict] = {}
        for e in items:
            if isinstance(e, dict):
                seen[_ev_key(e)] = e
        return list(seen.values())

    def clamp_sum(rs: list) -> int:
        return max(1, min(10, int(round(sum(r["points"] for r in rs if isinstance(r.get("points"), (int, float)))))))

    old_r = [r for r in old_reasons if isinstance(r, dict)]
    new_r = [r for r in new_reasons if isinstance(r, dict)]
    new_ev, old_ev = dedupe(new_evidence), dedupe(old_evidence)
    keys = {_ev_key(e) for e in new_ev}
    if not new_r:
        # a bare re-sighting: no reasons, so nothing here can argue the score down
        evidence = [e for e in old_ev if _ev_key(e) not in keys] + new_ev
        if new_score > old_score:
            return new_score, new_r, evidence, False
        return old_score, old_r, evidence, new_score < old_score
    old_by = {str(r.get("factor")): r for r in old_r}
    new_factors = {str(r.get("factor")) for r in new_r}
    carried: set[str] = set()
    merged: list[dict] = []
    for r in new_r:
        f = str(r.get("factor"))
        if not reason_checked(r) and f in old_by and reason_checked(old_by[f]):
            merged.append(old_by[f])
            carried.add(f)
        else:
            merged.append(r)
    # follow-on factors missing from the new run travel with the old factor before them
    follow: dict[str, list] = {}
    prev = None
    for r in old_r:
        f = str(r.get("factor"))
        if f in new_factors:
            prev = f
        elif prev in carried and reason_checked(r):
            follow.setdefault(prev, []).append(r)
    reasons: list[dict] = []
    for m in merged:
        reasons.append(m)
        reasons += follow.get(str(m.get("factor")), [])
    carried |= {str(r.get("factor")) for rs in follow.values() for r in rs}
    all_factors = set(old_by) | new_factors
    kept = []
    for e in old_ev:
        if _ev_key(e) in keys:
            continue
        fact = str(e.get("fact") or "")
        rel = [f for f in all_factors if _related(fact, f)]
        if not rel or any(f in carried for f in rel):   # unrelated facts (a feed sighting) are always kept
            kept.append(e)
    if not carried:
        return new_score, reasons, kept + new_ev, False
    if clamp_sum(old_r) == old_score and clamp_sum(new_r) == new_score:
        return clamp_sum(reasons), reasons, kept + new_ev, True      # the reasons explain the number
    return max(old_score, new_score), reasons, kept + new_ev, True


def _j(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


class Store:
    """One SQLite file. Safe to share between threads (one connection per call)."""

    _init_lock = threading.Lock()

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else db_path()
        if str(self.path) != ":memory:":
            # owner-only: the folder 700, the database 600 (SQLite gives -wal/-shm the same mode)
            _env.make_private_dir(self.path.parent)
            _env.make_private_file(self.path)
            _env.harden_home_once()
        with self._init_lock:
            self._migrate()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def _migrate(self) -> None:
        with self._conn() as con:
            cur = con.execute("PRAGMA user_version").fetchone()[0]
            if cur > SCHEMA_VERSION:
                raise RuntimeError(f"database {self.path} is schema v{cur}; this getem knows v{SCHEMA_VERSION}")
            for v in range(cur, SCHEMA_VERSION):
                con.executescript(MIGRATIONS[v])
                con.execute(f"PRAGMA user_version = {v + 1}")

    def schema_version(self) -> int:
        with self._conn() as con:
            return con.execute("PRAGMA user_version").fetchone()[0]

    def counts(self) -> dict[str, int]:
        with self._conn() as con:
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("runs", "signals", "evidence", "trade_weekly", "approvals",
                              "outcomes", "audit_log", "settings")}

    # -- runs -----------------------------------------------------------------
    def add_run(self, rec: dict[str, Any]) -> None:
        with self._conn() as con:
            con.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rec["run_id"], rec["method"], rec["status"], rec["exit_code"], rec.get("provider", ""),
                 rec.get("model", ""), int(bool(rec.get("offline"))), int(bool(rec.get("dry_run"))),
                 rec.get("surface", "python"), rec["started_at"], rec["finished_at"],
                 _j(rec.get("input")), _j(rec.get("result")), rec.get("report_md", "")))

    @staticmethod
    def _run(row: sqlite3.Row, full: bool) -> dict[str, Any]:
        d = {k: row[k] for k in ("run_id", "method", "status", "exit_code", "provider", "model",
                                 "surface", "started_at", "finished_at")}
        d["offline"], d["dry_run"] = bool(row["offline"]), bool(row["dry_run"])
        if full:
            d["input"] = json.loads(row["input_json"])
            d["result"] = json.loads(row["result_json"])
            d["report_md"] = row["report_md"]
        return d

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return self._run(row, True) if row else None

    def list_runs(self, method: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        q, args = "SELECT * FROM runs", []
        if method:
            q, args = q + " WHERE method = ?", [method]
        with self._conn() as con:
            rows = con.execute(q + " ORDER BY started_at DESC, rowid DESC LIMIT ?", (*args, int(limit))).fetchall()
        return [self._run(r, False) for r in rows]

    # -- signals, evidence, trade counts ----------------------------------------
    def upsert_signals(self, method: str, signals: list[dict[str, Any]], run_id: str | None = None) -> int:
        """Insert or refresh signals, mirror their evidence, and rebuild the weekly trade
        counts for this method. Returns how many signals were stored."""
        return self.upsert_signals_detailed(method, signals, run_id)["stored"]

    def upsert_signal(self, method: str, signal: dict[str, Any], run_id: str | None = None) -> dict[str, Any] | None:
        """Store one signal and return it as stored (None when it has no key)."""
        key = str(signal.get("key") or "").strip().lower()
        if not self.upsert_signals_detailed(method, [signal], run_id)["stored"]:
            return None
        return self.get_signal(signal_id(method, str(signal.get("kind") or "item"), key))

    def upsert_signals_detailed(self, method: str, signals: list[dict[str, Any]],
                                run_id: str | None = None) -> dict[str, Any]:
        """upsert_signals plus what it refused: {"stored": int, "notes": [str]}.

        Rules (docs/CONTRACTS.md section 3): dates from outside are validated; the best
        evidence per signal is kept (merge_best); every score change lands in signal_scores;
        evidence is one row per (signal, source, source_url, fact); outcome is never touched."""
        n, notes = 0, []
        with self._conn() as con:
            for s in signals:
                kind, key = str(s.get("kind") or "item"), str(s.get("key") or "").strip().lower()
                if not key:
                    continue
                sid = signal_id(method, kind, key)
                d_first, d_last = valid_day(s.get("first_seen")), valid_day(s.get("last_seen"))
                for label, ok in (("first_seen", d_first), ("last_seen", d_last)):
                    if s.get(label) not in (None, "") and ok is None:
                        notes.append(f"{key}: {label} '{str(s.get(label))[:40]}' is not a believable date "
                                     f"({MIN_DAY} to tomorrow); today's date was used instead")
                dated = bool(d_first or d_last)          # a real dated feed, not just "seen today"
                day = today().isoformat()
                first, seen = d_first or d_last or day, d_last or d_first or day
                first, seen = min(first, seen), max(first, seen)
                try:
                    score = max(1, min(10, int(round(float(s.get("score") or 1)))))
                except (TypeError, ValueError, OverflowError):
                    score = 1
                    notes.append(f"{key}: score '{str(s.get('score'))[:40]}' is not a number; stored as 1")
                incoming = score
                reasons = s.get("reasons") if isinstance(s.get("reasons"), list) else []
                evidence = s.get("evidence") if isinstance(s.get("evidence"), list) else []
                extra: dict[str, Any] = {}
                for k in ("score_version", "filter_version", "origin"):
                    if s.get(k) not in (None, ""):
                        extra[k] = str(s[k])[:64]
                for k, lo in (("registered_on", MIN_REGISTERED_DAY), ("form_d_filed_on", MIN_DAY)):
                    if s.get(k) not in (None, ""):
                        d = valid_day(s[k], lo)
                        if d:
                            extra[k] = d
                        else:
                            notes.append(f"{key}: {k} '{str(s[k])[:40]}' is not a believable date; left as it was")
                old = con.execute("SELECT * FROM signals WHERE signal_id = ?", (sid,)).fetchone()
                if old:
                    score, reasons, evidence, carried = merge_best(
                        old["score"], json.loads(old["reasons_json"]), json.loads(old["evidence_json"]),
                        score, reasons, evidence)
                    old_first, old_last = valid_day(old["first_seen"]), valid_day(old["last_seen"])
                    new_first = (min(old_first, first) if dated else old_first) if old_first else first
                    new_last = max(old_last, seen) if old_last else seen
                    new_last = max(new_last, new_first)
                    if old["origin"]:
                        extra.pop("origin", None)        # how a signal was first found does not change
                    sets = {"trade": s.get("trade") if s.get("trade") is not None else old["trade"], "score": score,
                            "reasons_json": _j(reasons), "evidence_json": _j(evidence), "first_seen": new_first,
                            "last_seen": new_last, "run_id": run_id or old["run_id"], **extra}   # a write with no run (re-check) keeps the last run
                    if old["confirmed_on"]:
                        sets["lead_days"] = lead_days(new_first, old["confirmed_on"])
                    con.execute(f"UPDATE signals SET {', '.join(k + '=?' for k in sets)} WHERE signal_id=?",
                                (*sets.values(), sid))
                    version = extra.get("score_version", old["score_version"])
                    change = ("raised" if score > old["score"] else "lowered" if score < old["score"]
                              else "rescored" if version != old["score_version"]
                              else "held" if carried and incoming != score else None)
                else:
                    evidence = merge_best(score, [], [], score, [], evidence)[2]      # de-duplicated
                    cols = {"signal_id": sid, "method": method, "kind": kind, "key": key, "trade": s.get("trade"),
                            "score": score, "reasons_json": _j(reasons), "evidence_json": _j(evidence),
                            "first_seen": first, "last_seen": seen, "outcome": "pending", "run_id": run_id, **extra}
                    con.execute(f"INSERT INTO signals ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                                tuple(cols.values()))
                    version, change = extra.get("score_version"), "new"
                if change:
                    row = (sid, score, version, incoming, change)
                    last = con.execute("SELECT signal_id, score, score_version, incoming_score, change FROM signal_scores "
                                       "WHERE signal_id = ? ORDER BY score_id DESC LIMIT 1", (sid,)).fetchone()
                    if not last or tuple(last) != row:       # a source that stays down logs 'held' once, not daily
                        con.execute(
                            "INSERT INTO signal_scores (signal_id, at, run_id, score, score_version, filter_version, "
                            "incoming_score, change) VALUES (?,?,?,?,?,?,?,?)",
                            (sid, now(), run_id, score, version,
                             extra.get("filter_version", old["filter_version"] if old else None), incoming, change))
                for e in (s.get("evidence") if isinstance(s.get("evidence"), list) else []):
                    if isinstance(e, dict):
                        src, url, fact = str(e.get("source") or "unknown"), e.get("source_url"), e.get("fact")
                        got = str(e.get("retrieved_at") or now())
                        dup = con.execute(
                            "SELECT evidence_id FROM evidence WHERE signal_id = ? AND source = ? AND "
                            "COALESCE(source_url, '') = COALESCE(?, '') AND COALESCE(fact, '') = COALESCE(?, '')",
                            (sid, src, url, fact)).fetchone()
                        if dup:
                            con.execute("UPDATE evidence SET run_id = ?, retrieved_at = ?, data_json = ? "
                                        "WHERE evidence_id = ?", (run_id, got, _j(e.get("data") or {}), dup[0]))
                        else:
                            con.execute(
                                "INSERT INTO evidence (run_id, signal_id, source, source_url, retrieved_at, fact, data_json) "
                                "VALUES (?,?,?,?,?,?,?)", (run_id, sid, src, url, got, fact, _j(e.get("data") or {})))
                n += 1
            self._rebuild_trade_weekly(con, method)
        return {"stored": n, "notes": notes}

    @staticmethod
    def _rebuild_trade_weekly(con: sqlite3.Connection, method: str) -> None:
        counts: dict[tuple[str, str], int] = {}
        for r in con.execute("SELECT trade, first_seen FROM signals WHERE method = ? AND trade IS NOT NULL", (method,)):
            k = (r["trade"], iso_week(r["first_seen"]))
            counts[k] = counts.get(k, 0) + 1
        con.execute("DELETE FROM trade_weekly WHERE method = ?", (method,))
        con.executemany("INSERT INTO trade_weekly VALUES (?,?,?,?)",
                        [(method, t, w, c) for (t, w), c in sorted(counts.items())])

    @staticmethod
    def _signal(row: sqlite3.Row) -> dict[str, Any]:
        return {"signal_id": row["signal_id"], "method": row["method"], "kind": row["kind"], "key": row["key"],
                "trade": row["trade"], "score": row["score"], "reasons": json.loads(row["reasons_json"]),
                "evidence": json.loads(row["evidence_json"]), "first_seen": row["first_seen"],
                "last_seen": row["last_seen"], "outcome": row["outcome"],
                # layout v2 (appended; see service.SIGNAL_JSON_FIELDS)
                "score_version": row["score_version"], "filter_version": row["filter_version"],
                "registered_on": row["registered_on"], "form_d_filed_on": row["form_d_filed_on"],
                "origin": row["origin"], "confirmed_on": row["confirmed_on"], "proof_url": row["proof_url"],
                "lead_days": row["lead_days"],
                "unproven": row["outcome"] == "confirmed" and not row["proof_url"]}

    def search_signals(self, method: str | None = None, *, q: str | None = None, trade: str | None = None,
                       min_score: int | None = None, outcome: str | None = None,
                       limit: int = 50) -> list[dict[str, Any]]:
        where, args = [], []
        for col, val in (("method", method), ("trade", trade), ("outcome", outcome)):
            if val:
                where.append(f"{col} = ?")
                args.append(val)
        if q:
            where.append("(key LIKE ? OR trade LIKE ?)")
            args += [f"%{q.lower()}%"] * 2
        if min_score is not None:
            where.append("score >= ?")
            args.append(int(min_score))
        sql = "SELECT * FROM signals" + (" WHERE " + " AND ".join(where) if where else "")
        with self._conn() as con:
            rows = con.execute(sql + " ORDER BY score DESC, last_seen DESC, key LIMIT ?", (*args, int(limit))).fetchall()
        return [self._signal(r) for r in rows]

    def get_signal(self, sid: str) -> dict[str, Any] | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM signals WHERE signal_id = ?", (sid,)).fetchone()
        return self._signal(row) if row else None

    def trade_trend(self, method: str | None = None, weeks: int = 8) -> list[dict[str, Any]]:
        q, args = "SELECT method, trade, iso_week, count FROM trade_weekly", []
        if method:
            q, args = q + " WHERE method = ?", [method]
        with self._conn() as con:
            rows = [dict(r) for r in con.execute(q + " ORDER BY iso_week DESC, count DESC, trade", args)]
        keep = sorted({r["iso_week"] for r in rows}, reverse=True)[:max(1, int(weeks))]
        return [r for r in rows if r["iso_week"] in keep]

    def trade_change(self, method: str | None = None) -> list[dict[str, Any]]:
        """Week-over-week change per trade: the latest ISO week with data against the ISO week
        immediately before it, and only that week. When the week before has no data at all
        for the method, previous_count and change are None ("—"), never a number computed
        across a gap. A trade with no signal in a week that has data counts as 0."""
        q, args = "SELECT method, trade, iso_week, count FROM trade_weekly", []
        if method:
            q, args = q + " WHERE method = ?", [method]
        with self._conn() as con:
            rows = [dict(r) for r in con.execute(q, args)]
        out = []
        for m in sorted({r["method"] for r in rows}):
            mine = [r for r in rows if r["method"] == m]
            weeks = {r["iso_week"] for r in mine}
            latest = max(weeks)
            prev = prev_iso_week(latest)
            cell = {(r["trade"], r["iso_week"]): r["count"] for r in mine}
            for trade in sorted({r["trade"] for r in mine}):
                count = cell.get((trade, latest), 0)
                before = cell.get((trade, prev), 0) if prev in weeks else None
                out.append({"method": m, "trade": trade, "iso_week": latest, "count": count, "previous_week": prev,
                            "previous_count": before, "change": None if before is None else count - before})
        return out

    def record_outcome(self, sid: str, outcome: str, note: str | None = None, *,
                       confirmed_on: str | None = None, proof_url: str | None = None) -> bool:
        """Append one outcome row and copy the latest values onto the signal. lead_days is
        confirmed_on minus the signal's first_seen (None without a confirmed_on)."""
        if outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {list(OUTCOMES)}")
        if confirmed_on is not None and valid_day(confirmed_on) != str(confirmed_on):
            raise ValueError(f"confirmed_on must be a real date (YYYY-MM-DD) between {MIN_DAY} and tomorrow")
        with self._conn() as con:
            row = con.execute("SELECT first_seen FROM signals WHERE signal_id = ?", (sid,)).fetchone()
            if not row:
                return False
            lead = lead_days(row["first_seen"], confirmed_on) if confirmed_on else None
            con.execute("INSERT INTO outcomes (signal_id, outcome, note, recorded_at, confirmed_on, proof_url, lead_days) "
                        "VALUES (?,?,?,?,?,?,?)", (sid, outcome, note, now(), confirmed_on, proof_url, lead))
            con.execute("UPDATE signals SET outcome = ?, confirmed_on = ?, proof_url = ?, lead_days = ? "
                        "WHERE signal_id = ?", (outcome, confirmed_on, proof_url, lead, sid))
        return True

    def outcome_history(self, sid: str) -> list[dict[str, Any]]:
        """Every outcome ever recorded for a signal, oldest first (append-only)."""
        with self._conn() as con:
            return [dict(r) for r in con.execute(
                "SELECT outcome_id, signal_id, outcome, note, recorded_at, confirmed_on, proof_url, lead_days "
                "FROM outcomes WHERE signal_id = ? ORDER BY outcome_id", (sid,))]

    def score_history(self, sid: str) -> list[dict[str, Any]]:
        """Every score change for a signal, oldest first."""
        with self._conn() as con:
            return [dict(r) for r in con.execute(
                "SELECT score_id, signal_id, at, run_id, score, score_version, filter_version, incoming_score, change "
                "FROM signal_scores WHERE signal_id = ? ORDER BY score_id", (sid,))]

    def outcome_rows(self, method: str | None = None) -> list[dict[str, Any]]:
        """The few columns the scoreboard needs, for every signal (no limit)."""
        q, args = "SELECT outcome, score_version, filter_version, origin, lead_days, proof_url FROM signals", []
        if method:
            q, args = q + " WHERE method = ?", [method]
        with self._conn() as con:
            return [dict(r) for r in con.execute(q, args)]

    # -- approvals ----------------------------------------------------------------
    def add_approval(self, kind: str, payload: dict[str, Any], run_id: str | None = None,
                     ttl_days: float = APPROVAL_TTL_DAYS) -> dict[str, Any]:
        t = datetime.now(timezone.utc)
        rec = {"approval_id": new_id("apr"), "kind": kind, "payload": payload, "status": "pending",
               "created_at": t.isoformat(timespec="seconds"),
               "expires_at": (t + timedelta(days=ttl_days)).isoformat(timespec="seconds"),
               "decided_at": None, "note": None}
        with self._conn() as con:
            con.execute("INSERT INTO approvals (approval_id, kind, payload_json, status, created_at, expires_at, run_id) "
                        "VALUES (?,?,?,?,?,?,?)", (rec["approval_id"], kind, _j(payload), "pending",
                                                   rec["created_at"], rec["expires_at"], run_id))
        return rec

    def _expire(self, con: sqlite3.Connection) -> None:
        con.execute("UPDATE approvals SET status = 'expired' WHERE status = 'pending' AND expires_at <= ?", (now(),))

    @staticmethod
    def _approval(row: sqlite3.Row) -> dict[str, Any]:
        return {"approval_id": row["approval_id"], "kind": row["kind"], "payload": json.loads(row["payload_json"]),
                "status": row["status"], "created_at": row["created_at"], "expires_at": row["expires_at"],
                "decided_at": row["decided_at"], "note": row["note"]}

    def list_approvals(self, status: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        with self._conn() as con:
            self._expire(con)
            q, args = "SELECT * FROM approvals", []
            if status:
                q, args = q + " WHERE status = ?", [status]
            rows = con.execute(q + " ORDER BY created_at DESC, rowid DESC LIMIT ?", (*args, int(limit))).fetchall()
        return [self._approval(r) for r in rows]

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        with self._conn() as con:
            self._expire(con)
            row = con.execute("SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)).fetchone()
        return self._approval(row) if row else None

    def decide_approval(self, approval_id: str, status: str, note: str | None = None) -> dict[str, Any] | None:
        """Move a pending approval to approved or rejected. Returns the record, or None if
        it does not exist. Raises ValueError when it is no longer pending."""
        if status not in ("approved", "rejected"):
            raise ValueError("decision must be approve or reject")
        with self._conn() as con:
            self._expire(con)
            row = con.execute("SELECT status FROM approvals WHERE approval_id = ?", (approval_id,)).fetchone()
            if not row:
                return None
            if row["status"] != "pending":
                raise ValueError(f"approval is {row['status']}, not pending")
            con.execute("UPDATE approvals SET status = ?, decided_at = ?, note = ? WHERE approval_id = ?",
                        (status, now(), note, approval_id))
        return self.get_approval(approval_id)

    # -- audit log and settings -------------------------------------------------------
    def audit(self, action: str, detail: dict[str, Any] | None = None, surface: str = "") -> None:
        with self._conn() as con:
            con.execute("INSERT INTO audit_log (at, surface, action, detail_json) VALUES (?,?,?,?)",
                        (now(), surface, action, scrub(_j(detail or {}))))

    def audit_tail(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
        return [{"id": r["id"], "at": r["at"], "surface": r["surface"], "action": r["action"],
                 "detail": json.loads(r["detail_json"])} for r in rows]

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._conn() as con:
            row = con.execute("SELECT value_json FROM settings WHERE key = ?", (key,)).fetchone()
        return json.loads(row["value_json"]) if row else default

    def set_setting(self, key: str, value: Any) -> None:
        with self._conn() as con:
            con.execute("INSERT INTO settings VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET "
                        "value_json = excluded.value_json, updated_at = excluded.updated_at", (key, _j(value), now()))

    def all_settings(self) -> dict[str, Any]:
        with self._conn() as con:
            return {r["key"]: json.loads(r["value_json"]) for r in con.execute("SELECT * FROM settings")}


def open_store(path: str | Path | None = None) -> Store:
    return Store(path)
