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
        n = 0
        with self._conn() as con:
            for s in signals:
                kind, key = str(s.get("kind") or "item"), str(s.get("key") or "").strip().lower()
                if not key:
                    continue
                sid = signal_id(method, kind, key)
                seen = str(s.get("last_seen") or s.get("first_seen") or now())[:10]
                first = str(s.get("first_seen") or seen)[:10]
                score = max(1, min(10, int(round(float(s.get("score") or 1)))))
                reasons, evidence = s.get("reasons") or [], s.get("evidence") or []
                old = con.execute("SELECT first_seen, last_seen FROM signals WHERE signal_id = ?", (sid,)).fetchone()
                if old:
                    con.execute(
                        "UPDATE signals SET trade=?, score=?, reasons_json=?, evidence_json=?, first_seen=?, "
                        "last_seen=?, run_id=? WHERE signal_id=?",
                        (s.get("trade"), score, _j(reasons), _j(evidence), min(old["first_seen"], first),
                         max(old["last_seen"], seen), run_id, sid))
                else:
                    con.execute(
                        "INSERT INTO signals (signal_id, method, kind, key, trade, score, reasons_json, "
                        "evidence_json, first_seen, last_seen, outcome, run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (sid, method, kind, key, s.get("trade"), score, _j(reasons), _j(evidence), first, seen,
                         "pending", run_id))
                for e in evidence:
                    if isinstance(e, dict):
                        con.execute(
                            "INSERT INTO evidence (run_id, signal_id, source, source_url, retrieved_at, fact, data_json) "
                            "VALUES (?,?,?,?,?,?,?)",
                            (run_id, sid, str(e.get("source") or "unknown"), e.get("source_url"),
                             str(e.get("retrieved_at") or now()), e.get("fact"), _j(e.get("data") or {})))
                n += 1
            self._rebuild_trade_weekly(con, method)
        return n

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
                "last_seen": row["last_seen"], "outcome": row["outcome"]}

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

    def record_outcome(self, sid: str, outcome: str, note: str | None = None) -> bool:
        if outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {list(OUTCOMES)}")
        with self._conn() as con:
            if not con.execute("SELECT 1 FROM signals WHERE signal_id = ?", (sid,)).fetchone():
                return False
            con.execute("INSERT INTO outcomes (signal_id, outcome, note, recorded_at) VALUES (?,?,?,?)",
                        (sid, outcome, note, now()))
            con.execute("UPDATE signals SET outcome = ? WHERE signal_id = ?", (outcome, sid))
        return True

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
