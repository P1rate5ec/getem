"""Store, settings, provider selection, the service envelope, watch/history and the
CLI commands that sit on them. Fully offline: the only sockets are this file's own
loopback fake Ollama server.
"""

import csv
import io
import json
import socket
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from getem import service, watch as watch_mod
from getem.cli import main
from getem.core import env
from getem.core import llm as llm_mod
from getem.core.http import cache_dir
from getem.core.llm import LLMError, get_provider, ollama_reachable, resolve_auto
from getem.core.registry import Registry, registry
from getem import store as store_mod
from getem.store import MIGRATIONS, SCHEMA_VERSION, Store, iso_week, scrub, signal_id

ROOT = Path(__file__).resolve().parents[1]
RADAR = "pe-rollup-radar"
VALUE = "value-based-followup"
ENVELOPE_KEYS = {"ok", "status", "exit_code", "data", "errors", "warnings"}
EXIT = {"ok": 0, "error": 1, "usage": 2, "blocked": 3, "invalid": 4, "partial": 5}


def load(slug):
    return json.loads((ROOT / "examples" / f"{slug}.json").read_text(encoding="utf-8"))


def is_envelope(r):
    assert isinstance(r, dict) and set(r) == ENVELOPE_KEYS, r
    assert isinstance(r["ok"], bool) and isinstance(r["errors"], list) and isinstance(r["warnings"], list)
    assert r["status"] in EXIT and r["exit_code"] == EXIT[r["status"]]
    assert r["ok"] is (r["status"] in ("ok", "partial"))
    assert all(isinstance(x, str) for x in r["errors"] + r["warnings"])
    json.dumps(r)   # every envelope is plain JSON
    return r


def radar_input(*domains, day="2026-12-17", **extra):
    return {"acknowledge_not_advice": True, "domains": list(domains), "feed_date": day, **extra}


def run_rec(run_id="run_a", method="m", started="2026-12-17T10:00:00+00:00", **kw):
    return {"run_id": run_id, "method": method, "status": "ok", "exit_code": 0, "provider": "mock", "model": "mock",
            "offline": True, "dry_run": True, "surface": "python", "started_at": started, "finished_at": started,
            "input": {"a": 1}, "result": {"schema_version": 2, "steps": []}, "report_md": "# r", **kw}


def sig(key, trade="roofing", score=3, day="2026-12-17", **kw):
    return {"kind": "domain", "key": key, "trade": trade, "score": score, "first_seen": day, "last_seen": day,
            "reasons": [{"factor": "trade_suffix_match", "points": score, "detail": "base"}], "evidence": [], **kw}


def fake_secret(kind):
    """Secret-shaped strings, built in pieces so the repository secret scan never matches this file."""
    return {"anthropic": "sk-" + "ant-" + "a1B2c3D4" * 3, "github": "gh" + "p_" + "A1b2C3d4" * 3,
            "aws": "AKI" + "A" + "ABCDEFGH12345678", "pat": "github_" + "pat_" + "11ABCDEFG0abcdefghij"}[kind]


# -- schema and migrations ------------------------------------------------------------------

def test_fresh_store_is_at_the_current_schema_version(tmp_path):
    s = Store(tmp_path / "sub" / "dir" / "x.db")   # parent folders are created
    assert s.schema_version() == SCHEMA_VERSION == len(MIGRATIONS) >= 1
    assert s.counts() == {t: 0 for t in ("runs", "signals", "evidence", "trade_weekly", "approvals", "outcomes",
                                         "audit_log", "settings")}
    with sqlite3.connect(s.path) as con:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        triggers = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
    assert {"runs", "signals", "evidence", "trade_weekly", "approvals", "outcomes", "audit_log", "settings"} <= tables
    assert {"runs_no_update", "runs_no_delete"} <= triggers


def test_reopening_keeps_the_data_and_does_not_migrate_twice(tmp_path):
    p = tmp_path / "x.db"
    Store(p).add_run(run_rec())
    Store(p).set_setting("k", 1)
    s = Store(p)
    assert s.schema_version() == SCHEMA_VERSION and s.counts()["runs"] == 1 and s.get_setting("k") == 1


def test_migrations_apply_in_order_from_any_older_version(tmp_path, monkeypatch):
    """Add a pretend migration: an existing database moves up by exactly that step."""
    p = tmp_path / "x.db"
    Store(p).add_run(run_rec())
    extra = "CREATE TABLE extra_thing (id INTEGER PRIMARY KEY, note TEXT);"
    monkeypatch.setattr(store_mod, "MIGRATIONS", MIGRATIONS + (extra,))
    monkeypatch.setattr(store_mod, "SCHEMA_VERSION", SCHEMA_VERSION + 1)
    s = Store(p)
    assert s.schema_version() == SCHEMA_VERSION + 1 and s.counts()["runs"] == 1
    with sqlite3.connect(p) as con:
        con.execute("INSERT INTO extra_thing (note) VALUES ('x')")
    # and a brand-new database gets every step
    assert Store(tmp_path / "new.db").schema_version() == SCHEMA_VERSION + 1


def test_a_database_from_a_newer_getem_is_refused(tmp_path):
    p = tmp_path / "x.db"
    Store(p)
    with sqlite3.connect(p) as con:
        con.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 5}")
    with pytest.raises(RuntimeError, match="schema v"):
        Store(p)


def test_store_path_follows_getem_home_and_getem_db(tmp_path, monkeypatch):
    assert Store().path == Path(env.getenv("GETEM_HOME")) / "getem.db"
    monkeypatch.setenv("GETEM_DB", str(tmp_path / "other.db"))
    assert Store().path == tmp_path / "other.db" and (tmp_path / "other.db").is_file()


# -- runs are append-only -------------------------------------------------------------------

def test_runs_round_trip_and_cannot_be_changed_or_deleted(tmp_path):
    s = Store(tmp_path / "x.db")
    s.add_run(run_rec("run_a", offline=True, dry_run=False))
    got = s.get_run("run_a")
    assert got["input"] == {"a": 1} and got["result"]["schema_version"] == 2 and got["report_md"] == "# r"
    assert got["offline"] is True and got["dry_run"] is False and s.get_run("nope") is None
    for sql in ("UPDATE runs SET status = 'error' WHERE run_id = 'run_a'",
                "UPDATE runs SET report_md = ''",
                "DELETE FROM runs WHERE run_id = 'run_a'",
                "DELETE FROM runs"):
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            with sqlite3.connect(s.path) as con:
                con.execute(sql)
    with pytest.raises(sqlite3.IntegrityError):
        s.add_run(run_rec("run_a"))             # the same id cannot be written twice
    assert s.get_run("run_a") == got and s.counts()["runs"] == 1


@pytest.mark.parametrize("sql", [
    "INSERT OR REPLACE INTO runs (run_id, method, status, exit_code, started_at, finished_at, input_json, result_json, "
    "report_md) VALUES ('run_a', 'm', 'error', 1, 't', 't', '{}', '{}', 'tampered')",
    "REPLACE INTO runs SELECT * FROM runs",
])
def test_runs_cannot_be_overwritten_with_insert_or_replace(tmp_path, sql):
    """REPLACE is a delete plus an insert. SQLite does not fire the DELETE trigger for it
    (recursive_triggers is off by default), so the table needs its own guard."""
    s = Store(tmp_path / "x.db")
    s.add_run(run_rec("run_a"))
    before = s.get_run("run_a")
    with pytest.raises(sqlite3.DatabaseError):
        with sqlite3.connect(s.path) as con:
            con.execute(sql)
    assert s.get_run("run_a") == before


def test_list_runs_is_latest_first_filtered_and_limited(tmp_path):
    s = Store(tmp_path / "x.db")
    for i in range(5):
        s.add_run(run_rec(f"run_{i}", "a" if i % 2 else "b", started=f"2026-12-1{i}T00:00:00+00:00"))
    assert [r["run_id"] for r in s.list_runs()] == ["run_4", "run_3", "run_2", "run_1", "run_0"]
    assert [r["run_id"] for r in s.list_runs("a")] == ["run_3", "run_1"]
    assert [r["run_id"] for r in s.list_runs(limit=2)] == ["run_4", "run_3"]
    assert "result" not in s.list_runs()[0] and "report_md" not in s.list_runs()[0]


# -- signals ------------------------------------------------------------------------------------

def test_signal_upsert_keeps_first_seen_and_outcome_and_updates_the_rest(tmp_path):
    s = Store(tmp_path / "x.db")
    assert s.upsert_signals("m", [sig("TexasRoofingGroup.com ", score=3, day="2026-12-10")], "run_1") == 1
    sid = signal_id("m", "domain", "texasroofinggroup.com")
    assert sid.startswith("sig_") and len(sid) == 20
    first = s.get_signal(sid)
    assert first["key"] == "texasroofinggroup.com" and first["outcome"] == "pending"   # key is lower-cased
    assert s.record_outcome(sid, "confirmed", "press release")
    again = sig("texasroofinggroup.com", score=8, day="2026-12-17",
                reasons=[{"factor": "trade_suffix_match", "points": 3, "detail": "base"},
                         {"factor": "form_d", "points": 5, "detail": "x"}],
                evidence=[{"source": "edgar_form_d", "source_url": "https://sec.example/x",
                           "retrieved_at": "2026-12-18T00:00:00+00:00", "fact": "form_d", "data": {"entity": "X"}}])
    assert s.upsert_signals("m", [again], "run_2") == 1
    got = s.get_signal(sid)
    assert got["first_seen"] == "2026-12-10" and got["last_seen"] == "2026-12-17"
    assert got["outcome"] == "confirmed"                                   # a repeat sighting keeps the outcome
    assert got["score"] == 8 and len(got["reasons"]) == 2 and got["evidence"][0]["source"] == "edgar_form_d"
    assert s.counts()["signals"] == 1 and s.counts()["evidence"] == 1
    # an older sighting arriving late moves first_seen back, never last_seen
    s.upsert_signals("m", [sig("texasroofinggroup.com", day="2026-12-01")])
    got = s.get_signal(sid)
    assert (got["first_seen"], got["last_seen"], got["outcome"]) == ("2026-12-01", "2026-12-17", "confirmed")


def test_signal_scores_are_clamped_and_keyless_signals_are_skipped(tmp_path):
    s = Store(tmp_path / "x.db")
    n = s.upsert_signals("m", [sig("a.com", score=99), sig("b.com", score=-4), sig("c.com", score=6.6), sig("  ")])
    assert n == 3
    assert {x["key"]: x["score"] for x in s.search_signals("m")} == {"a.com": 10, "b.com": 1, "c.com": 7}


def test_the_same_key_under_another_method_or_kind_is_another_signal(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m1", [sig("a.com")])
    s.upsert_signals("m2", [sig("a.com")])
    s.upsert_signals("m1", [sig("a.com", kind="company")])
    assert s.counts()["signals"] == 3 and len({x["signal_id"] for x in s.search_signals()}) == 3


def test_search_signals_filters(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [sig("texasroofinggroup.com", "roofing", 7), sig("sunsetpoolpartners.com", "pool", 4),
                           sig("ohiohvacholdings.com", "hvac", 2)])
    s.record_outcome(signal_id("m", "domain", "ohiohvacholdings.com"), "false")
    keys = lambda **kw: [x["key"] for x in s.search_signals("m", **kw)]  # noqa: E731
    assert keys() == ["texasroofinggroup.com", "sunsetpoolpartners.com", "ohiohvacholdings.com"]   # score, high first
    assert keys(min_score=4) == ["texasroofinggroup.com", "sunsetpoolpartners.com"]
    assert keys(trade="pool") == ["sunsetpoolpartners.com"] and keys(q="ROOFING") == ["texasroofinggroup.com"]
    assert keys(outcome="false") == ["ohiohvacholdings.com"] and keys(limit=1) == ["texasroofinggroup.com"]
    assert s.search_signals("other") == []


# -- trade_weekly and ISO weeks ------------------------------------------------------------------

@pytest.mark.parametrize("day,week", [
    ("2026-12-17", "2026-W51"), ("2026-12-27", "2026-W52"),
    ("2026-12-28", "2026-W53"), ("2026-12-31", "2026-W53"),      # 2026 has 53 ISO weeks
    ("2027-01-01", "2026-W53"), ("2027-01-03", "2026-W53"),      # ...and the first days of 2027 still belong to it
    ("2027-01-04", "2027-W01"),
    ("2024-12-30", "2025-W01"),                                    # the other direction: late December in next year's week 1
    ("2021-01-03", "2020-W53"), ("2026-01-05", "2026-W02"),
    ("2026-12-17T23:59:59+00:00", "2026-W51"),                     # a full timestamp is accepted
])
def test_iso_week(day, week):
    assert iso_week(day) == week


def test_trade_weekly_is_rebuilt_from_first_seen_and_never_double_counts(tmp_path):
    s = Store(tmp_path / "x.db")
    week53 = [sig("aroofinggroup.com", day="2026-12-28"), sig("broofinggroup.com", day="2027-01-01"),
              sig("croofinggroup.com", day="2027-01-03"), sig("poolpartners.com", "pool", day="2026-12-31")]
    s.upsert_signals("m", week53)
    s.upsert_signals("m", [sig("droofinggroup.com", day="2027-01-04"), sig("notrade.com", trade=None, day="2027-01-04")])

    def trend():
        return {(t["trade"], t["iso_week"]): t["count"] for t in s.trade_trend("m")}
    want = {("roofing", "2026-W53"): 3, ("pool", "2026-W53"): 1, ("roofing", "2027-W01"): 1}
    assert trend() == want                                         # a signal with no trade is not counted
    s.upsert_signals("m", week53)                                  # the same feed again
    s.upsert_signals("m", [sig("aroofinggroup.com", day="2027-01-10")])   # seen again later: still counted in its first week
    assert trend() == want and s.counts()["trade_weekly"] == 3
    # an earlier sighting moves the signal to that earlier week
    s.upsert_signals("m", [sig("droofinggroup.com", day="2026-12-20")])
    assert trend() == {("roofing", "2026-W53"): 3, ("pool", "2026-W53"): 1, ("roofing", "2026-W51"): 1}
    # other methods are untouched by a rebuild
    s.upsert_signals("other", [sig("x.com", day="2026-12-28")])
    assert trend()[("roofing", "2026-W53")] == 3 and len(s.trade_trend()) == 4


def test_trade_trend_keeps_the_latest_weeks_with_data(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [sig(f"w{i}roofinggroup.com", day=d) for i, d in
                           enumerate(["2026-11-02", "2026-11-09", "2026-12-14", "2026-12-28", "2027-01-04"])])
    weeks = lambda n: sorted({t["iso_week"] for t in s.trade_trend("m", weeks=n)})  # noqa: E731
    assert weeks(8) == ["2026-W45", "2026-W46", "2026-W51", "2026-W53", "2027-W01"]
    assert weeks(2) == ["2026-W53", "2027-W01"] and weeks(1) == ["2027-W01"] and weeks(0) == ["2027-W01"]


# -- approvals ----------------------------------------------------------------------------------

def test_approval_lifecycle_and_double_decision(tmp_path):
    s = Store(tmp_path / "x.db")
    a = s.add_approval("outreach_draft", {"method": "m", "drafts": ["hi"]}, run_id="run_1")
    assert a["approval_id"].startswith("apr_") and a["status"] == "pending" and a["decided_at"] is None
    created, expires = datetime.fromisoformat(a["created_at"]), datetime.fromisoformat(a["expires_at"])
    assert expires - created == timedelta(days=store_mod.APPROVAL_TTL_DAYS) == timedelta(days=14)
    assert s.list_approvals("pending") == [a] and s.get_approval(a["approval_id"]) == a
    done = s.decide_approval(a["approval_id"], "approved", "ok by me")
    assert done["status"] == "approved" and done["note"] == "ok by me" and done["decided_at"]
    assert done["payload"] == {"method": "m", "drafts": ["hi"]}
    for second in ("approved", "rejected"):
        with pytest.raises(ValueError, match="approval is approved, not pending"):
            s.decide_approval(a["approval_id"], second)
    assert s.get_approval(a["approval_id"]) == done
    with pytest.raises(ValueError):
        s.decide_approval(a["approval_id"], "expired")      # only approved / rejected are decisions
    assert s.decide_approval("apr_nope", "approved") is None
    b = s.add_approval("outreach_draft", {})
    assert s.decide_approval(b["approval_id"], "rejected")["status"] == "rejected"
    assert [x["status"] for x in s.list_approvals()] == ["rejected", "approved"]   # newest first
    assert s.list_approvals("pending") == []


def test_expired_approval_cannot_be_approved(tmp_path):
    s = Store(tmp_path / "x.db")
    old = s.add_approval("outreach_draft", {"method": "m"}, ttl_days=-1)
    live = s.add_approval("outreach_draft", {"method": "m"})
    assert s.get_approval(old["approval_id"])["status"] == "expired"
    assert [a["approval_id"] for a in s.list_approvals("expired")] == [old["approval_id"]]
    assert [a["approval_id"] for a in s.list_approvals("pending")] == [live["approval_id"]]
    for verb in ("approved", "rejected"):
        with pytest.raises(ValueError, match="approval is expired, not pending"):
            s.decide_approval(old["approval_id"], verb)
    assert s.get_approval(old["approval_id"])["decided_at"] is None


def test_expiry_is_checked_at_decision_time_without_listing_first(tmp_path):
    s = Store(tmp_path / "x.db")
    a = s.add_approval("outreach_draft", {})
    past = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat(timespec="seconds")
    with sqlite3.connect(s.path) as con:
        con.execute("UPDATE approvals SET expires_at = ? WHERE approval_id = ?", (past, a["approval_id"]))
    with pytest.raises(ValueError, match="expired"):
        s.decide_approval(a["approval_id"], "approved")


def test_approvals_through_the_service():
    r = is_envelope(service.run_method(VALUE, load(VALUE), provider="mock", offline=True))
    [apr_id] = r["data"]["approvals_created"]
    assert any(apr_id in w for w in r["warnings"])
    listed = is_envelope(service.list_approvals("pending"))
    assert [a["approval_id"] for a in listed["data"]] == [apr_id]
    assert listed["data"][0]["payload"]["drafts"] and listed["data"][0]["payload"]["run_id"] == r["data"]["run_id"]
    bad = is_envelope(service.decide_approval(apr_id, "maybe"))
    assert bad["status"] == "usage" and service.list_approvals("pending")["data"]
    ok = is_envelope(service.decide_approval(apr_id, "reject", "not now", surface="cli"))
    assert ok["status"] == "ok" and ok["data"]["status"] == "rejected" and ok["data"]["note"] == "not now"
    assert ok["warnings"] == []
    twice = is_envelope(service.decide_approval(apr_id, "approve"))
    assert twice["status"] == "usage" and twice["exit_code"] == 2 and "rejected, not pending" in twice["errors"][0]
    assert twice["data"]["status"] == "rejected"          # the current record comes back with the refusal
    assert is_envelope(service.decide_approval("apr_missing", "approve"))["errors"] == ["unknown approval 'apr_missing'"]
    assert is_envelope(service.list_approvals("bogus"))["status"] == "usage"
    actions = [a["action"] for a in Store().audit_tail()]
    assert actions.count("approval_decided") == 1 and "approval_created" in actions


def test_expired_approval_through_the_service():
    a = Store().add_approval("outreach_draft", {"method": VALUE}, ttl_days=-0.001)
    r = is_envelope(service.decide_approval(a["approval_id"], "approve"))
    assert r["status"] == "usage" and "expired" in r["errors"][0] and r["data"]["status"] == "expired"
    assert is_envelope(service.list_approvals("expired"))["data"][0]["approval_id"] == a["approval_id"]


# -- outcomes -----------------------------------------------------------------------------------

def test_outcomes_are_recorded_and_update_the_signal(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [sig("a.com")])
    sid = signal_id("m", "domain", "a.com")
    assert s.record_outcome(sid, "false", "one shop") and s.record_outcome(sid, "confirmed")
    assert s.get_signal(sid)["outcome"] == "confirmed" and s.counts()["outcomes"] == 2   # history is kept
    with sqlite3.connect(s.path) as con:
        rows = con.execute("SELECT outcome, note FROM outcomes ORDER BY outcome_id").fetchall()
    assert rows == [("false", "one shop"), ("confirmed", None)]
    assert s.record_outcome("sig_missing", "confirmed") is False
    with pytest.raises(ValueError):
        s.record_outcome(sid, "maybe")


def test_outcome_through_the_service_and_cli(capsys):
    service.run_method(RADAR, radar_input("texasroofinggroup.com"), provider="mock", offline=True)
    [s] = service.search_signals(RADAR)["data"]
    r = is_envelope(service.record_outcome(s["signal_id"], "false", "a single shop"))
    assert r["ok"] and r["data"]["outcome"] == "false" and r["data"]["key"] == "texasroofinggroup.com"
    assert is_envelope(service.record_outcome(s["signal_id"], "maybe"))["status"] == "usage"
    assert is_envelope(service.record_outcome("sig_nope", "confirmed"))["errors"] == ["unknown signal 'sig_nope'"]
    assert main(["outcome", s["signal_id"], "confirmed", "--note", "announced"]) == 0
    assert "texasroofinggroup.com: outcome set to confirmed" in capsys.readouterr().out
    assert main(["outcome", "sig_nope", "confirmed"]) == 2
    assert "unknown signal" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(["outcome", s["signal_id"], "maybe"])
    capsys.readouterr()
    assert service.search_signals(RADAR, outcome="confirmed")["data"][0]["signal_id"] == s["signal_id"]
    # a later run of the same feed keeps the outcome
    service.run_method(RADAR, radar_input("texasroofinggroup.com", day="2026-12-18"), provider="mock", offline=True)
    [again] = service.search_signals(RADAR)["data"]
    assert (again["outcome"], again["first_seen"], again["last_seen"]) == ("confirmed", "2026-12-17", "2026-12-18")


# -- audit log and scrubbing ---------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["anthropic", "github", "aws", "pat"])
def test_scrub_removes_key_shaped_strings(kind):
    secret = fake_secret(kind)
    out = scrub(f"calling with {secret} now")
    assert secret not in out and "[redacted]" in out and out.startswith("calling with") and out.endswith("now")


@pytest.mark.parametrize("text,secret", [
    ("Authorization: Bearer abcdefgh12345678", "abcdefgh12345678"),
    ('{"api_key": "hunter2hunter2"}', "hunter2hunter2"),
    ('{"apiKey":"hunter2hunter2"}', "hunter2hunter2"),
    ("password=supersecret1", "supersecret1"),
    ("token: abcdef123456", "abcdef123456"),
    ("SECRET = topsecretvalue", "topsecretvalue"),
    ('{"detail": "{\\"token\\": \\"abcdef123456\\"}"}', "abcdef123456"),     # JSON inside JSON
])
def test_scrub_removes_labelled_secrets(text, secret):
    out = scrub(text)
    assert secret not in out and "[redacted]" in out


def test_scrub_leaves_ordinary_text_alone():
    for text in ("nothing secret here", '{"run_id": "run_0123456789abcdef", "method": "pe-rollup-radar"}',
                 "status ok, 3 signals", "https://www.sec.gov/edgar/search/"):
        assert scrub(text) == text


def test_audit_log_is_scrubbed_before_it_is_written(tmp_path):
    s = Store(tmp_path / "x.db")
    key, tok = fake_secret("anthropic"), fake_secret("github")
    s.audit("settings_change", {"api_key": key, "note": f"used {tok}", "headers": {"Authorization": "Bearer abcdefgh12345678"},
                                "method": "pe-rollup-radar"}, "cli")
    [row] = s.audit_tail()
    assert row["action"] == "settings_change" and row["surface"] == "cli" and row["detail"]["method"] == "pe-rollup-radar"
    raw = Path(s.path).read_bytes()
    for secret in (key, tok, "abcdefgh12345678"):
        assert secret not in json.dumps(row) and secret.encode() not in raw   # not in the file at all
    assert row["detail"]["api_key"] == "[redacted]"


def test_every_run_decision_outcome_and_watch_change_is_audited():
    r = service.run_method(RADAR, radar_input("texasroofinggroup.com"), provider="mock", offline=True, surface="cli")
    service.record_outcome(service.search_signals(RADAR)["data"][0]["signal_id"], "confirmed")
    service.set_watch_input(RADAR, radar_input("ohiohvacholdings.com"))
    v = service.run_method(VALUE, load(VALUE), provider="mock", offline=True)
    service.decide_approval(v["data"]["approvals_created"][0], "approve")
    tail = Store().audit_tail()
    assert [a["action"] for a in reversed(tail)] == ["run", "outcome", "set_watch_input", "approval_created", "run",
                                                     "approval_decided"]
    first = tail[-1]
    assert first["surface"] == "cli" and first["detail"]["run_id"] == r["data"]["run_id"] and first["detail"]["offline"] is True
    assert all(a["at"].endswith("+00:00") for a in tail)


# -- settings ------------------------------------------------------------------------------------

def test_settings_round_trip(tmp_path):
    s = Store(tmp_path / "x.db")
    assert s.get_setting("missing") is None and s.get_setting("missing", 5) == 5 and s.all_settings() == {}
    values = {"text": "héllo", "number": 3.5, "flag": False, "none": None, "list": [1, "a", {"b": 2}],
              "watch:pe-rollup-radar": {"acknowledge_not_advice": True, "domains": ["a.com"]}}
    for k, v in values.items():
        s.set_setting(k, v)
    assert s.all_settings() == values and Store(s.path).get_setting("list") == [1, "a", {"b": 2}]
    s.set_setting("text", "changed")
    assert s.get_setting("text") == "changed" and s.counts()["settings"] == len(values)
    assert s.get_setting("none", "default") is None      # a stored null is a value, not "missing"


# -- environment aliases ------------------------------------------------------------------------

def test_old_angus_names_still_work_and_getem_names_win(monkeypatch, tmp_path):
    monkeypatch.setenv("ANGUS_CONTACT", "Old Name old@example.com")
    assert env.getenv("GETEM_CONTACT") == "Old Name old@example.com"
    monkeypatch.setenv("GETEM_CONTACT", "New Name new@example.com")
    assert env.getenv("GETEM_CONTACT") == "New Name new@example.com"
    monkeypatch.setenv("GETEM_CONTACT", "")              # an empty new name falls back to the old one
    assert env.getenv("GETEM_CONTACT") == "Old Name old@example.com"

    monkeypatch.delenv("GETEM_CACHE_DIR")
    monkeypatch.setenv("ANGUS_CACHE_DIR", str(tmp_path / "old-cache"))
    assert cache_dir() == tmp_path / "old-cache"
    monkeypatch.setenv("GETEM_CACHE_DIR", str(tmp_path / "new-cache"))
    assert cache_dir() == tmp_path / "new-cache"

    monkeypatch.delenv("GETEM_HOME")
    monkeypatch.setenv("ANGUS_HOME", str(tmp_path / "old-home"))
    assert env.home() == tmp_path / "old-home" and env.db_path() == tmp_path / "old-home" / "getem.db"
    monkeypatch.setenv("GETEM_HOME", str(tmp_path / "new-home"))
    assert env.home() == tmp_path / "new-home"

    assert env.getenv("GETEM_NOT_SET_ANYWHERE") is None and env.getenv("GETEM_NOT_SET_ANYWHERE", "d") == "d"
    monkeypatch.setenv("ANGUS_OFFLINE", "1")
    assert env.flag("GETEM_OFFLINE") is True


PLUGIN = """
from getem import Tool, ToolSpec, InputField, Step
class P(Tool):
    spec = ToolSpec(slug="{slug}", title="Hello", method="m", summary="s",
        inputs=(InputField("name"),), steps=(Step("greet", "llm", prompt="Say hi to {{{{name}}}}"),),
        verdict="Solid", verdict_why="w", readability=5, research="r", critique="c", caveats=("none",))
"""


@pytest.mark.parametrize("old_name", ["ANGUS_METHODS_PLUGIN_PATH", "ANGUS_PLUGIN_PATH"])
def test_old_plugin_path_name_still_works_and_the_new_one_wins(monkeypatch, tmp_path, old_name):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "p_old.py").write_text(PLUGIN.format(slug="old-plugin"), encoding="utf-8")
    (new / "p_new.py").write_text(PLUGIN.format(slug="new-plugin"), encoding="utf-8")
    monkeypatch.delenv("GETEM_PLUGIN_PATH", raising=False)
    monkeypatch.setenv(old_name, str(old))
    slugs = Registry().discover().slugs()
    assert "old-plugin" in slugs and len(slugs) == 31
    monkeypatch.setenv("GETEM_PLUGIN_PATH", str(new))
    slugs = Registry().discover().slugs()
    assert "new-plugin" in slugs and "old-plugin" not in slugs and len(slugs) == 31


# -- network switches -----------------------------------------------------------------------------

LOOPBACK_URLS = ["http://localhost:11434/v1", "http://127.0.0.1:8765/api/health", "http://[::1]:5000/x",
                 "http://LOCALHOST:1/"]


def test_net_allowed_default_allows_everything():
    for url in LOOPBACK_URLS + ["https://www.sec.gov/x", "https://rdap.verisign.com/com/v1/domain/a.com"]:
        assert env.net_allowed(url) == (True, "")


def test_getem_offline_denies_everything_but_loopback(monkeypatch):
    monkeypatch.setenv("GETEM_OFFLINE", "1")
    ok, why = env.net_allowed("https://www.sec.gov/x")
    assert ok is False and "GETEM_OFFLINE" in why
    monkeypatch.setenv("GETEM_NET_ALLOW", "sec.gov")          # the allow list does not override the master switch
    assert env.net_allowed("https://www.sec.gov/x")[0] is False
    for url in LOOPBACK_URLS:
        assert env.net_allowed(url) == (True, "")
    for off in ("0", "false", "no", ""):
        monkeypatch.setenv("GETEM_OFFLINE", off)
        assert env.net_allowed("https://www.sec.gov/x")[0] is True
    for on in ("true", "YES", " on "):
        monkeypatch.setenv("GETEM_OFFLINE", on)
        assert env.net_allowed("https://www.sec.gov/x")[0] is False


def test_net_deny_switches_off_hosts_and_their_subdomains(monkeypatch):
    monkeypatch.setenv("GETEM_NET_DENY", " SEC.gov , whoisds.com,")
    for url in ("https://sec.gov/x", "https://efts.sec.gov/LATEST/search-index", "https://www.whoisds.com/a"):
        ok, why = env.net_allowed(url)
        assert ok is False and "GETEM_NET_DENY" in why, url
    for url in ("https://notsec.gov/x", "https://sec.gov.example.com/x", "https://rdap.verisign.com/x"):
        assert env.net_allowed(url)[0] is True, url
    monkeypatch.setenv("GETEM_NET_DENY", "localhost,127.0.0.1")      # loopback cannot be switched off
    for url in LOOPBACK_URLS:
        assert env.net_allowed(url) == (True, "")


def test_net_allow_is_an_allow_list(monkeypatch):
    monkeypatch.setenv("GETEM_NET_ALLOW", "sec.gov,rdap.verisign.com")
    assert env.net_allowed("https://efts.sec.gov/x")[0] and env.net_allowed("https://rdap.verisign.com/x")[0]
    ok, why = env.net_allowed("https://www.whoisds.com/x")
    assert ok is False and "not in GETEM_NET_ALLOW" in why
    assert env.net_allowed("https://verisign.com/x")[0] is False      # the parent of an allowed host is not allowed
    for url in LOOPBACK_URLS:
        assert env.net_allowed(url) == (True, "")
    monkeypatch.setenv("GETEM_NET_DENY", "efts.sec.gov")              # deny wins over allow
    assert env.net_allowed("https://efts.sec.gov/x")[0] is False and env.net_allowed("https://www.sec.gov/x")[0] is True


def test_the_http_client_obeys_the_switches(monkeypatch):
    from getem.core.http import HTTPError, request
    monkeypatch.setenv("GETEM_OFFLINE", "1")
    with pytest.raises(HTTPError, match="GETEM_OFFLINE"):
        request("https://www.sec.gov/x", retries=0)     # refused before any socket is opened (conftest would assert)


# -- provider selection ---------------------------------------------------------------------------

class FakeOllama:
    """A loopback stand-in for Ollama: GET /api/tags and POST /v1/chat/completions."""

    def __init__(self, reply="Local summary: one name was flagged; nothing here is advice.", tags_status=200):
        self.requests = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def _send(self, status, obj):
                raw = json.dumps(obj).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                outer.requests.append({"method": "GET", "path": self.path, "headers": dict(self.headers)})
                if self.path == "/api/tags":
                    return self._send(tags_status, {"models": [{"name": "qwen3:latest"}]})
                self._send(404, {"error": "not found"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                outer.requests.append({"method": "POST", "path": self.path, "headers": dict(self.headers), "body": body})
                if self.path == "/v1/chat/completions":
                    return self._send(200, {"model": body.get("model"), "choices": [
                        {"message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": 11, "completion_tokens": 7}})
                self._send(404, {"error": "not found"})

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}/v1"
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(5)

    def posts(self):
        return [r for r in self.requests if r["method"] == "POST"]


@pytest.fixture
def ollama(monkeypatch):
    f = FakeOllama()
    monkeypatch.delenv("GETEM_NO_OLLAMA")           # conftest switches the probe off; this test wants it
    monkeypatch.setenv("GETEM_OLLAMA_URL", f.url)
    try:
        yield f
    finally:
        f.close()


def closed_port_url():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{port}/v1"


def test_auto_is_mock_when_ollama_does_not_answer(monkeypatch):
    assert ollama_reachable() is False and resolve_auto() == "mock"            # switched off by GETEM_NO_OLLAMA
    monkeypatch.delenv("GETEM_NO_OLLAMA")
    monkeypatch.setenv("GETEM_OLLAMA_URL", closed_port_url())                  # a real probe of a closed loopback port
    assert ollama_reachable() is False and resolve_auto() == "mock" and get_provider("auto").name == "mock"
    r = is_envelope(service.run_method(RADAR, load(RADAR), offline=True))      # provider defaults to auto
    assert r["status"] == "ok" and r["data"]["provider"] == "mock" and r["data"]["dry_run"] is True
    assert any("Ollama is not reachable" in w and "mock dry run" in w for w in r["warnings"])
    assert "DRY RUN" in r["data"]["report_md"]


@pytest.mark.parametrize("key", ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"])
def test_a_cloud_key_alone_never_selects_a_cloud_provider(monkeypatch, key):
    monkeypatch.setenv(key, "https://cloud.example/v1" if key.endswith("URL") else "not-a-real-key")
    assert resolve_auto() == "mock" and get_provider("auto").name == "mock"
    r = service.run_method(RADAR, load(RADAR), offline=True)
    assert r["data"]["provider"] == "mock"
    d = service.doctor()["data"]["providers"]
    assert d["auto_resolves_to"] == "mock" and d["cloud"]["allowed_in_auto"] is False


def test_allow_cloud_switch_is_what_lets_auto_pick_a_cloud_provider(monkeypatch):
    monkeypatch.setenv("GETEM_ALLOW_CLOUD", "1")
    assert resolve_auto() == "mock"                                 # the switch with no key changes nothing
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    assert resolve_auto() == "openai"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    assert resolve_auto() == "anthropic" and get_provider("auto").name == "anthropic"   # constructing makes no call
    monkeypatch.setenv("GETEM_ALLOW_CLOUD", "0")
    assert resolve_auto() == "mock"
    monkeypatch.delenv("GETEM_ALLOW_CLOUD")
    monkeypatch.setenv("ANGUS_ALLOW_CLOUD", "1")                    # the old name is an alias here too
    assert resolve_auto() == "anthropic"


def test_explicit_cloud_provider_without_a_key_is_a_usage_error_not_a_crash():
    with pytest.raises(LLMError):
        get_provider("anthropic")
    r = is_envelope(service.run_method(RADAR, load(RADAR), provider="anthropic", offline=True))
    assert r["status"] == "usage" and r["exit_code"] == 2 and r["data"] is None
    assert Store().counts()["runs"] == 0
    r = is_envelope(service.run_method(RADAR, load(RADAR), provider="no-such-provider"))
    assert r["status"] == "usage" and "unknown provider" in r["errors"][0]


def test_dry_run_forces_mock_even_when_ollama_answers(ollama):
    r = service.run_method(RADAR, load(RADAR), provider="ollama", dry_run=True, offline=True)
    assert r["data"]["provider"] == "mock" and r["data"]["dry_run"] is True and ollama.posts() == []


def test_auto_picks_ollama_when_the_local_server_answers(ollama, monkeypatch):
    assert ollama_reachable() is True and resolve_auto() == "ollama"
    assert ollama.requests[0]["path"] == "/api/tags"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")       # local still wins, even with cloud allowed
    monkeypatch.setenv("GETEM_ALLOW_CLOUD", "1")
    assert resolve_auto() == "ollama"
    p = get_provider("auto")
    assert p.name == "ollama" and p.model == "qwen3" and p.api_key == "" and p.base_url == ollama.url
    d = service.doctor()["data"]["providers"]
    assert d["auto_resolves_to"] == "ollama" and d["ollama"] == {"url": ollama.url, "reachable": True, "model": "qwen3"}


def test_ollama_that_answers_with_an_error_is_not_reachable(monkeypatch):
    f = FakeOllama(tags_status=500)
    monkeypatch.delenv("GETEM_NO_OLLAMA")
    monkeypatch.setenv("GETEM_OLLAMA_URL", f.url)
    try:
        assert ollama_reachable() is False and resolve_auto() == "mock"
    finally:
        f.close()


def test_full_run_against_local_ollama_needs_no_key_and_sends_no_authorization(ollama, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")          # a cloud key in the environment must not travel
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    r = is_envelope(service.run_method(RADAR, load(RADAR), offline=True, surface="cli"))
    assert r["status"] == "ok", (r["errors"], r["warnings"])
    rec = r["data"]
    assert rec["provider"] == "ollama" and rec["model"] == "qwen3" and rec["dry_run"] is False
    assert "DRY RUN" not in rec["report_md"] and "Local summary: one name was flagged" in rec["report_md"]
    assert not any("mock" in w for w in r["warnings"])
    [post] = ollama.posts()
    assert post["path"] == "/v1/chat/completions" and post["body"]["model"] == "qwen3"
    headers = {k.lower(): v for k, v in post["headers"].items()}
    assert "authorization" not in headers and "x-api-key" not in headers
    assert "not-a-real-key" not in json.dumps(post)
    system, user = post["body"]["messages"]
    assert system["role"] == "system" and "Never contact anyone yourself" in system["content"]
    assert user["role"] == "user" and "fremontelectriciangroup.com" in user["content"]
    # the score came from code, not from the model
    [s] = service.search_signals(RADAR)["data"]
    assert s["score"] == 2                                             # base 3, -1 city-shaped name
    usage = rec["result"]["run"]["usage"]
    assert usage["llm_calls"] == 1 and usage["input_tokens"] == 11 and usage["output_tokens"] == 7
    assert usage["cost_usd_estimate"] is None                       # local: no price


def test_model_name_comes_from_getem_model(ollama, monkeypatch):
    monkeypatch.setenv("GETEM_MODEL", "llama3.2")
    service.run_method(RADAR, load(RADAR), offline=True)
    service.run_method(RADAR, radar_input("ohiohvacholdings.com"), offline=True, model="mistral")
    assert [p["body"]["model"] for p in ollama.posts()] == ["llama3.2", "mistral"]
    assert service.doctor()["data"]["providers"]["ollama"]["model"] == "llama3.2"


# -- service envelope ------------------------------------------------------------------------------

def test_every_public_service_function_returns_the_envelope():
    run = is_envelope(service.run_method(RADAR, load(RADAR), provider="mock", offline=True))
    run_id = run["data"]["run_id"]
    sid = is_envelope(service.search_signals(RADAR))["data"][0]["signal_id"]
    out = is_envelope(service.run_method(VALUE, load(VALUE), provider="mock", offline=True))
    calls = {
        "list_methods": service.list_methods(),
        "describe_method": service.describe_method(RADAR),
        "example_input": service.example_input(RADAR),
        "example_input(skeleton)": service.example_input(RADAR, skeleton=True),
        "get_playbook": service.get_playbook(RADAR),
        "get_run": service.get_run(run_id),
        "history": service.history(RADAR),
        "history(all)": service.history(),
        "search_signals": service.search_signals(q="fremont", min_score=1, limit=5),
        "signals_csv": service.signals_csv(RADAR),
        "record_outcome": service.record_outcome(sid, "confirmed", "note"),
        "signals_export": service.signals_export(RADAR),
        "signal_history": service.signal_history(sid),
        "scoreboard": service.scoreboard(RADAR),
        "weekly_brief": service.weekly_brief(RADAR),
        "set_watch_input": service.set_watch_input(RADAR, load(RADAR)),
        "watch": service.watch(RADAR, offline=True, provider="mock"),
        "feed_ledger": service.feed_ledger(RADAR),
        "replay": service.replay(RADAR, str(Path(service.__file__).parent / "data" / "nrd-2026-12-17-sample.txt"),
                                 provider="mock"),
        "recheck_form_d": service.recheck_form_d(RADAR, offline=True),
        "list_approvals": service.list_approvals(),
        "decide_approval": service.decide_approval(out["data"]["approvals_created"][0], "approve"),
        "doctor": service.doctor(),
    }
    for name, r in calls.items():
        is_envelope(r)
        assert r["ok"] and r["data"] is not None, (name, r["errors"])
    public = {n for n, f in vars(service).items()
              if callable(f) and not n.startswith("_") and getattr(f, "__module__", "") == service.__name__}
    helpers = {"envelope", "skills_dir", "stable_view", "signals_to_csv", "extras_status"}   # do not return an envelope
    assert public - helpers == {n.split("(")[0] for n in calls} | {"run_method"}, "a service function is not covered here"
    # shapes promised by docs/CONTRACTS.md section 9
    assert len(calls["list_methods"]["data"]) == 30
    assert {"slug", "title", "verdict", "risk", "tags", "fetches_data"} <= set(calls["list_methods"]["data"][0])
    assert calls["example_input"]["data"] == load(RADAR)
    assert set(calls["example_input(skeleton)"]["data"]) >= {"acknowledge_not_advice"}
    assert calls["get_playbook"]["data"]["slug"] == RADAR and calls["get_playbook"]["data"]["skill_md"].startswith("---\nname: pe-rollup-radar")
    assert set(calls["history"]["data"]) == {"method", "runs", "top_signals", "trade_trend", "trade_change"}
    assert calls["signals_csv"]["data"]["csv"].startswith("signal_id,method,kind,key,")
    assert {"version", "providers", "store", "connectors", "extras", "lint"} <= set(calls["doctor"]["data"])
    rec = run["data"]
    assert {"run_id", "method", "status", "exit_code", "provider", "model", "offline", "dry_run", "surface", "started_at",
            "finished_at", "input", "result", "report_md", "signals_stored", "approvals_created"} == set(rec)
    assert rec["run_id"].startswith("run_") and len(rec["run_id"]) == 20 and rec["result"]["schema_version"] == 2
    stored = calls["get_run"]["data"]
    assert {k: v for k, v in rec.items() if k not in ("signals_stored", "approvals_created")} == stored


@pytest.mark.parametrize("call", [
    lambda: service.describe_method("no-such-method"),
    lambda: service.example_input("no-such-method"),
    lambda: service.get_playbook("no-such-method"),
    lambda: service.run_method("no-such-method", {}),
    lambda: service.history("no-such-method"),
    lambda: service.watch("no-such-method"),
    lambda: service.set_watch_input("no-such-method", {}),
    lambda: service.describe_method(""),
    lambda: service.describe_method(None),
    lambda: service.run_method("../../etc/passwd", {}),
], ids=["describe", "example", "playbook", "run", "history", "watch", "set_watch_input", "empty", "none", "path"])
def test_unknown_method_is_a_usage_error_everywhere(call):
    r = is_envelope(call())
    assert (r["status"], r["exit_code"], r["ok"], r["data"]) == ("usage", 2, False, None)
    assert len(r["errors"]) == 1 and r["errors"][0].startswith("unknown ")
    assert Store().counts()["runs"] == 0


def test_other_usage_and_invalid_answers():
    for r in (service.get_run("run_missing"), service.search_signals(outcome="maybe"), service.search_signals(limit="many"),
              service.search_signals(min_score="high"), service.signals_csv(outcome="maybe")):
        assert is_envelope(r)["status"] == "usage"
    bad = is_envelope(service.run_method(RADAR, {"acknowledge_not_advice": True, "bogus": 1}, provider="mock"))
    assert bad["status"] == "invalid" and bad["exit_code"] == 4 and bad["data"]["result"]["steps"] == []
    for not_an_object in ([1, 2], "text", 5, None):
        r = is_envelope(service.run_method(RADAR, not_an_object, provider="mock"))
        assert r["status"] == "invalid", not_an_object


def test_persist_false_stores_nothing():
    r = is_envelope(service.run_method(RADAR, load(RADAR), provider="mock", offline=True, persist=False))
    assert r["ok"] and r["data"]["signals_stored"] == 0
    assert Store().counts() == {t: 0 for t in Store().counts()}


def test_a_broken_store_does_not_hide_the_result(monkeypatch):
    def broken():
        raise sqlite3.OperationalError("disk is full")
    monkeypatch.setattr(service, "_store", broken)
    r = is_envelope(service.run_method(RADAR, load(RADAR), provider="mock", offline=True))
    assert r["ok"] and r["data"]["report_md"] and any("run was not saved" in w for w in r["warnings"])


# -- stable_view --------------------------------------------------------------------------------------

def test_stable_view_drops_only_the_volatile_fields():
    rec = {"run_id": "run_1", "method": "m", "status": "ok", "exit_code": 0, "provider": "mock", "started_at": "t0",
           "result": {"run": {"started_at": "t0", "finished_at": "t1", "seconds": 1.2, "provider": "mock",
                              "usage": {"llm_calls": 1}},
                      "steps": [{"name": "a", "seconds": 0.3, "usage": {"latency_s": 0.2, "input_tokens": 4},
                                 "output": {"signals": [{"key": "a.com", "evidence": [
                                     {"source": "x", "retrieved_at": "t", "data": {"seconds": 5, "kept": 1}}]}]}}]}}
    snapshot = json.dumps(rec, sort_keys=True)
    v = service.stable_view(rec)
    assert json.dumps(rec, sort_keys=True) == snapshot              # the record itself is not changed
    assert set(v) == {"method", "status", "exit_code", "result"}
    assert v["result"]["run"] == {"provider": "mock", "usage": {"llm_calls": 1}}
    step = v["result"]["steps"][0]
    assert step["usage"] == {"input_tokens": 4} and "seconds" not in step
    assert step["output"]["signals"][0]["evidence"][0] == {"source": "x", "data": {"kept": 1}}


def test_stable_view_is_equal_for_equal_input_and_differs_otherwise():
    a = service.run_method(RADAR, load(RADAR), provider="mock", offline=True, surface="cli")["data"]
    b = service.run_method(RADAR, load(RADAR), provider="mock", offline=True, surface="api")["data"]
    c = service.run_method(RADAR, radar_input("texasroofinggroup.com"), provider="mock", offline=True)["data"]
    assert a["run_id"] != b["run_id"]
    assert service.stable_view(a) == service.stable_view(b) != service.stable_view(c)
    assert service.stable_view(service.get_run(a["run_id"])["data"]) == service.stable_view(a)   # survives storage


# -- watch ---------------------------------------------------------------------------------------------

def test_watch_uses_the_bundled_example_until_an_input_is_saved():
    assert watch_mod.watch_input(RADAR, offline=True) == load(RADAR)
    r = is_envelope(service.watch(RADAR, offline=True, provider="mock"))
    assert r["data"]["surface"] == "watch" and [s["key"] for s in service.search_signals(RADAR)["data"]] == [
        "fremontelectriciangroup.com"]
    mine = radar_input("texasroofinggroup.com", "sunsetpoolpartners.com")
    saved = is_envelope(service.set_watch_input(RADAR, mine, surface="cli"))
    assert saved["data"] == {"method": RADAR, "saved": True}
    assert watch_mod.watch_input(RADAR) == mine and Store().get_setting(f"watch:{RADAR}") == mine
    r = service.watch(RADAR, offline=True, provider="mock")
    assert r["data"]["signals_stored"] == 2 and r["data"]["input"]["domains"] == mine["domains"]
    # an explicit input wins for one run and does not replace the saved one
    r = service.watch(RADAR, offline=True, provider="mock", data=radar_input("ohiohvacholdings.com"))
    assert r["data"]["input"]["domains"] == ["ohiohvacholdings.com"] and watch_mod.watch_input(RADAR) == mine
    assert watch_mod.watch_input(VALUE) == load(VALUE)               # saved per method


def test_an_invalid_watch_input_is_not_saved():
    r = is_envelope(service.set_watch_input(RADAR, {"domains": ["a.com"], "bogus": 1}))
    assert r["status"] == "invalid" and r["exit_code"] == 4 and r["data"] is None and len(r["errors"]) == 2
    assert Store().get_setting(f"watch:{RADAR}") is None and watch_mod.watch_input(RADAR, offline=True) == load(RADAR)


def test_a_saved_watch_input_is_still_compliance_checked_on_every_run():
    service.set_watch_input(RADAR, {**load(RADAR), "acknowledge_not_advice": False})   # valid shape, not acknowledged
    r = service.watch(RADAR, offline=True, provider="mock")
    assert r["status"] == "blocked" and r["exit_code"] == 3 and r["data"]["signals_stored"] == 0


def test_run_forever_repeats_with_a_polite_interval_and_stops_at_max_runs():
    sleeps, seen = [], []
    code = watch_mod.run_forever(RADAR, 24, on_result=seen.append, max_runs=3, sleep=sleeps.append,
                                 offline=True, provider="mock")
    assert code == 0 and sleeps == [24 * 3600.0] * 2 and len(seen) == 3
    assert all(is_envelope(r)["data"]["surface"] == "watch" for r in seen)
    assert len({r["data"]["run_id"] for r in seen}) == 3 and Store().counts()["runs"] == 3
    assert Store().counts()["signals"] == 1                          # the same feed three times is still one signal
    assert [t["count"] for t in Store().trade_trend(RADAR)] == [1]


@pytest.mark.parametrize("asked", [0.01, 0, -5, 0.99])
def test_run_forever_never_runs_more_often_than_hourly(asked):
    sleeps = []
    watch_mod.run_forever(RADAR, asked, max_runs=2, sleep=sleeps.append, offline=True, provider="mock")
    assert sleeps == [3600.0] and watch_mod.MIN_INTERVAL_HOURS == 1.0


def test_run_forever_stops_at_once_on_a_usage_error_and_returns_the_last_exit_code():
    sleeps = []
    assert watch_mod.run_forever("no-such-method", 1, sleep=sleeps.append) == 2 and sleeps == []
    service.set_watch_input(RADAR, {**load(RADAR), "acknowledge_not_advice": False})
    assert watch_mod.run_forever(RADAR, 1, max_runs=2, sleep=sleeps.append, offline=True, provider="mock") == 3
    assert len(sleeps) == 1                                          # a blocked run is stored and the loop goes on


def test_cli_watch_save_and_every(tmp_path, capsys, monkeypatch):
    f = tmp_path / "mine.json"
    f.write_text(json.dumps(radar_input("texasroofinggroup.com")), encoding="utf-8")
    assert main(["watch", RADAR, "-i", str(f), "--save", "--offline", "--provider", "mock"]) == 0
    out, err = capsys.readouterr()
    assert "saved watch input for pe-rollup-radar" in err and "texasroofinggroup.com" in out and "1 signal(s) stored" in out
    assert main(["watch", RADAR, "--offline", "--dry-run"]) == 0     # now uses the saved input
    assert "texasroofinggroup.com" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert main(["watch", RADAR, "-i", str(bad), "--offline"]) == 4
    assert main(["watch", "no-such-method", "--offline"]) == 2
    capsys.readouterr()
    calls = []
    monkeypatch.setattr(watch_mod, "run_forever", lambda method, every, **kw: calls.append((method, every, kw)) or 0)
    assert main(["watch", RADAR, "--every", "6", "--offline", "--provider", "mock"]) == 0
    [(method, every, kw)] = calls
    assert (method, every, kw["offline"], kw["provider"]) == (RADAR, 6.0, True, "mock") and callable(kw["on_result"])


# -- history ---------------------------------------------------------------------------------------------

def seed_history():
    days = {"2026-12-10": ["texasroofinggroup.com"], "2026-12-17": ["ohioroofingpartners.com", "sunsetpoolpartners.com"],
            "2026-12-28": ["ohiohvacholdings.com"]}
    ids = []
    for day, names in days.items():
        ids.append(service.run_method(RADAR, radar_input(*names, day=day), provider="mock", offline=True)["data"]["run_id"])
    return ids


def test_history_returns_runs_signals_and_the_weekly_trend():
    ids = seed_history()
    service.run_method("review-tone-signal", load("review-tone-signal"), provider="mock", offline=True)
    h = is_envelope(service.history(RADAR))["data"]
    assert h["method"] == RADAR and [r["run_id"] for r in h["runs"]] == ids[::-1]      # latest first
    assert all("result" not in r and "report_md" not in r and "input" not in r for r in h["runs"])
    assert {s["key"] for s in h["top_signals"]} == {"texasroofinggroup.com", "ohioroofingpartners.com",
                                                    "sunsetpoolpartners.com", "ohiohvacholdings.com"}
    trend = {(t["trade"], t["iso_week"]): t["count"] for t in h["trade_trend"]}
    assert trend == {("roofing", "2026-W50"): 1, ("roofing", "2026-W51"): 1, ("pool", "2026-W51"): 1, ("hvac", "2026-W53"): 1}
    assert len(service.history(RADAR, limit=2)["data"]["runs"]) == 2
    assert {t["iso_week"] for t in service.history(RADAR, weeks=1)["data"]["trade_trend"]} == {"2026-W53"}
    everything = service.history()["data"]
    assert everything["method"] is None and len(everything["runs"]) == 4
    assert service.history("review-tone-signal")["data"]["top_signals"] == []


def test_cli_history(capsys):
    assert main(["history", RADAR]) == 0
    out = capsys.readouterr().out
    assert "no runs stored yet" in out and out.count("— none") == 2          # an empty store says so
    seed_history()
    assert main(["history", RADAR, "--weeks", "8"]) == 0
    out = capsys.readouterr().out
    assert "Runs for pe-rollup-radar (latest first)" in out and "Top signals" in out and "Trades by week" in out
    header = next(line for line in out.splitlines() if line.startswith("TRADE"))
    assert header.split() == ["TRADE", "2026-W50", "2026-W51", "2026-W53", "CHANGE"]
    roofing = next(line for line in out.splitlines() if line.startswith("roofing")).split()
    # CHANGE compares only with the ISO week right before. 2026-W52 has no data, so W53 against
    # W51 is not a week-over-week change: the cell is "—" (review finding 17).
    assert roofing == ["roofing", "1", "1", "0", "—"]
    hvac = next(line for line in out.splitlines() if line.startswith("hvac")).split()
    assert hvac == ["hvac", "0", "0", "1", "—"]
    assert main(["history", RADAR, "--json", "--limit", "1", "--weeks", "1"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert len(d["runs"]) == 1 and {t["iso_week"] for t in d["trade_trend"]} == {"2026-W53"}
    assert main(["history"]) == 0 and "Runs (latest first)" in capsys.readouterr().out
    assert main(["history", "no-such-method"]) == 2


# -- CSV ------------------------------------------------------------------------------------------------

def test_signals_csv_columns_and_content():
    service.run_method(RADAR, radar_input("texasroofinggroup.com", rdap_records=[
        {"domain": "texasroofinggroup.com", "registered": "2026-12-16", "registrar": "Example Registrar",
         "source_url": "https://rdap.example/domain/texasroofinggroup.com"}]), provider="mock", offline=True)
    text = service.signals_csv(RADAR)["data"]["csv"]
    rows = list(csv.DictReader(io.StringIO(text)))
    # export layout v2: the v1 columns are unchanged and still first; new columns are only appended
    assert list(rows[0]) == list(service.SIGNAL_CSV_COLUMNS)
    assert list(rows[0])[:11] == ["signal_id", "method", "kind", "key", "trade", "score",
                                  "first_seen", "last_seen", "outcome", "reasons", "sources"]
    [row] = rows
    assert (row["key"], row["trade"], row["score"], row["outcome"], row["method"], row["kind"]) == (
        "texasroofinggroup.com", "roofing", "3", "pending", RADAR, "domain")   # a fresh registration is expected: 0
    assert "trade_suffix_match (+3)" in row["reasons"] and "registration (+0)" in row["reasons"]
    assert row["sources"] == "https://rdap.example/domain/texasroofinggroup.com"
    assert service.signals_to_csv([]) == ",".join(service.SIGNAL_CSV_COLUMNS) + "\n"


@pytest.mark.parametrize("cell", ["=1+1", "+1+1", "-1+1", "@SUM(A1)", "=HYPERLINK(\"http://evil.example\",\"x\")",
                                  "=cmd|' /C calc'!A0"])
def test_csv_cells_that_look_like_formulas_are_neutralised(cell):
    signals = [{"signal_id": cell, "method": cell, "kind": cell, "key": cell, "trade": cell, "score": 5,
                "first_seen": cell, "last_seen": cell, "outcome": cell,
                "reasons": [{"factor": cell, "points": 1}], "evidence": [{"source_url": cell}],
                # the columns appended in export layout v2 get the same treatment
                "score_version": cell, "filter_version": cell, "registered_on": cell, "form_d_filed_on": cell,
                "origin": cell, "confirmed_on": cell, "proof_url": cell, "lead_days": cell, "unproven": cell}]
    [row] = list(csv.DictReader(io.StringIO(service.signals_to_csv(signals))))
    assert set(row) == set(service.SIGNAL_CSV_COLUMNS)
    for col, value in row.items():
        if col == "score":
            assert value == "5"
            continue
        if col == "unproven":
            assert value == "yes"                                   # a fixed word, never the outside text
            continue
        assert value.startswith("'" + cell[0]), (col, value)        # a leading quote makes a spreadsheet read it as text
        assert not value.startswith(("=", "+", "-", "@"))


def test_csv_leaves_ordinary_cells_and_numbers_alone():
    [row] = list(csv.DictReader(io.StringIO(service.signals_to_csv(
        [{"signal_id": "sig_1", "key": "a-b.com", "trade": "auto glass", "score": 7, "first_seen": "2026-12-17",
          "reasons": [{"factor": "site", "points": -1}, {"factor": "form_d", "points": 3}, {"factor": "bad"}],
          "evidence": [{"source_url": "https://b.example"}, {"source_url": "https://a.example"},
                       {"source_url": None}, "junk"]}]))))
    assert (row["key"], row["trade"], row["score"], row["method"]) == ("a-b.com", "auto glass", "7", "")
    assert row["reasons"] == "site (-1); form_d (+3)" and row["sources"] == "https://a.example https://b.example"


@pytest.mark.parametrize("cell", ["\t=1+1", "\r=1+1"])
def test_csv_formula_behind_leading_whitespace_known_gap(cell):
    [row] = list(csv.reader(io.StringIO(service.signals_to_csv([{"key": cell}]))))[1:]
    assert row[3].startswith("'")


# -- CLI ----------------------------------------------------------------------------------------------------

def test_cli_list_slugs_prints_30_lines_that_match_the_registry(capsys):
    assert main(["list", "--slugs"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 30 == len(set(lines)) and lines == registry.slugs() and RADAR in lines
    assert main(["list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [m["slug"] for m in rows] == lines and all(m["risk"] in ("low", "medium", "high") for m in rows)
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert "30 methods" in out and "pe-rollup-radar" in out and "[RISK: HIGH]" in out


@pytest.mark.parametrize("slug", [p.stem for p in sorted((ROOT / "examples").glob("*.json"))])
def test_cli_example_prints_the_bundled_example(slug, capsys):
    assert main(["example", slug]) == 0
    assert json.loads(capsys.readouterr().out) == load(slug)
    assert main(["example", slug, "--skeleton"]) == 0
    skeleton = json.loads(capsys.readouterr().out)
    assert isinstance(skeleton, dict) and set(skeleton) <= {f.name for f in registry.get(slug).spec.inputs}


def test_cli_example_unknown_method(capsys):
    assert main(["example", "no-such-method"]) == 2
    assert "unknown" in capsys.readouterr().err


def test_cli_signals_formats(capsys):
    assert main(["signals", RADAR]) == 0 and "— no signals" in capsys.readouterr().out
    seed_history()
    assert main(["signals", RADAR, "--format", "csv"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert len(rows) == 4 and {r["key"] for r in rows} >= {"texasroofinggroup.com", "ohiohvacholdings.com"}
    assert all(r["signal_id"].startswith("sig_") for r in rows)
    assert {r["key"]: r["score"] for r in rows} == {"texasroofinggroup.com": "3", "ohioroofingpartners.com": "4",
                                                    "sunsetpoolpartners.com": "4", "ohiohvacholdings.com": "4"}
    assert main(["signals", RADAR, "--format", "csv", "--trade", "roofing", "--limit", "1"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 2             # header + one row
    assert main(["signals", "--format", "json", "--query", "pool"]) == 0
    assert [s["key"] for s in json.loads(capsys.readouterr().out)] == ["sunsetpoolpartners.com"]
    assert main(["signals", RADAR, "--min-score", "9"]) == 0 and "— no signals" in capsys.readouterr().out
    assert main(["signals", RADAR]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].split() == ["SCORE", "KEY", "TRADE", "FIRST", "SEEN", "OUTCOME", "SIGNAL"]


def test_cli_run_csv_and_out_files(tmp_path, capsys):
    ex = str(ROOT / "examples" / f"{RADAR}.json")
    assert main(["run", RADAR, "-i", ex, "--offline", "--provider", "mock", "--format", "csv", "-q"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert [r["key"] for r in rows] == ["fremontelectriciangroup.com"]
    assert main(["run", RADAR, "-i", ex, "--offline", "--provider", "mock", "--out", str(tmp_path / "out")]) == 0
    capsys.readouterr()
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [f"{RADAR}.csv", f"{RADAR}.json", f"{RADAR}.md"]
    assert json.loads((tmp_path / "out" / f"{RADAR}.json").read_text(encoding="utf-8"))["schema_version"] == 2
    # a method with no signals writes no CSV
    ex2 = str(ROOT / "examples" / "review-tone-signal.json")
    assert main(["run", "review-tone-signal", "-i", ex2, "--offline", "--provider", "mock", "--out", str(tmp_path / "o2")]) == 0
    assert sorted(p.suffix for p in (tmp_path / "o2").iterdir()) == [".json", ".md"]


def test_cli_run_reads_stdin_and_reports_bad_files(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(load(RADAR))))
    assert main(["run", RADAR, "-i", "-", "--offline", "--dry-run", "--format", "json", "-q"]) == 0
    assert json.loads(capsys.readouterr().out)["tool"] == RADAR
    assert main(["run", RADAR, "-i", str(tmp_path / "missing.json"), "--offline"]) == 4
    assert "cannot read input file" in capsys.readouterr().err
    assert main(["run", RADAR, "--offline", "--provider", "no-such-provider"]) == 2
    assert main(["run", "no-such-method"]) == 2


def test_cli_approve_flow(tmp_path, capsys):
    assert main(["approve"]) == 0 and "nothing is waiting for approval" in capsys.readouterr().out
    assert main(["run", VALUE, "-i", str(ROOT / "examples" / f"{VALUE}.json"), "--offline", "--provider", "mock"]) in (0, 5)
    out, err = capsys.readouterr()
    assert "outbound drafts wait for your review: getem approve apr_" in err
    assert main(["approve", "--json"]) == 0
    [apr] = json.loads(capsys.readouterr().out)
    apr_id = apr["approval_id"]
    assert apr["status"] == "pending" and apr["payload"]["method"] == VALUE
    assert main(["approve"]) == 0
    listing = capsys.readouterr().out
    assert apr_id in listing and "pending" in listing and "outreach_draft" in listing
    assert main(["approve", apr_id, "--show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["approval_id"] == apr_id and shown["status"] == "pending" and shown["payload"]["drafts"]
    assert main(["approve", "apr_missing", "--show"]) == 2 and main(["approve", "apr_missing"]) == 2
    capsys.readouterr()
    assert main(["approve", apr_id, "--note", "fine"]) == 0
    out, err = capsys.readouterr()
    assert f"{apr_id}: approved" in out and "getem did not send anything" in err
    assert main(["approve", apr_id, "--reject"]) == 2                 # a second decision is refused
    assert "approved, not pending" in capsys.readouterr().err
    assert main(["approve"]) == 0 and "nothing is waiting" in capsys.readouterr().out
    assert main(["approve", "--all"]) == 0 and "approved" in capsys.readouterr().out
    # reject path
    main(["run", VALUE, "-i", str(ROOT / "examples" / f"{VALUE}.json"), "--offline", "--provider", "mock", "-q"])
    capsys.readouterr()
    main(["approve", "--json"])
    [second] = json.loads(capsys.readouterr().out)
    assert main(["approve", second["approval_id"], "--reject", "--note", "no"]) == 0
    out, err = capsys.readouterr()
    assert f"{second['approval_id']}: rejected" in out and "did not send" not in err
    assert {a["status"] for a in Store().list_approvals()} == {"approved", "rejected"}


def test_cli_approve_refuses_an_expired_draft(capsys):
    a = Store().add_approval("outreach_draft", {"method": VALUE}, ttl_days=-1)
    assert main(["approve", a["approval_id"]]) == 2
    assert "expired, not pending" in capsys.readouterr().err
    assert main(["approve"]) == 0 and "nothing is waiting" in capsys.readouterr().out
    assert main(["approve", "--all"]) == 0 and "expired" in capsys.readouterr().out


def test_cli_doctor_json(capsys):
    assert main(["doctor", "--json"]) == 0
    r = is_envelope(json.loads(capsys.readouterr().out))
    d = r["data"]
    assert r["status"] == "ok" and d["methods"] == 30 and d["lint"] == {"ok": True, "problems": []}
    assert d["providers"]["auto_resolves_to"] == "mock" and d["providers"]["ollama"]["reachable"] is False
    assert d["providers"]["ollama"]["model"] == "qwen3" and d["providers"]["mock"] == {"available": True}
    assert d["providers"]["cloud"] == {"allowed_in_auto": False, "explicit_only": ["anthropic", "openai"],
                                       "anthropic_key_set": False, "openai_key_set": False}
    assert d["store"]["ok"] and d["store"]["schema_version"] == SCHEMA_VERSION and d["store"]["path"] == str(env.db_path())
    assert {"nrd_feed", "rdap_lookup", "edgar_form_d", "cert_transparency", "site_status"} <= set(d["connectors"])
    assert set(d["extras"]) == {"scrapling", "docling"} and d["skills_dir"]["found"] is True
    assert d["env"]["GETEM_CONTACT"] is False and all(isinstance(v, bool) for v in d["env"].values())
    assert any("Ollama is not reachable" in w for w in r["warnings"]) and any("GETEM_CONTACT" in w for w in r["warnings"])
    assert "not-a-real" not in json.dumps(r)


def test_cli_doctor_shows_whether_keys_are_set_but_never_their_values(capsys, monkeypatch):
    secret = fake_secret("anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)
    monkeypatch.setenv("GETEM_CONTACT", "Jane Roe jane.roe@example.com")
    assert main(["doctor", "--json"]) == 0
    out = capsys.readouterr().out
    d = json.loads(out)["data"]
    assert d["providers"]["cloud"]["anthropic_key_set"] is True and d["env"]["GETEM_CONTACT"] is True
    assert d["providers"]["auto_resolves_to"] == "mock"
    assert main(["doctor"]) == 0
    text = capsys.readouterr().out
    assert secret not in out + text and "jane.roe@example.com" not in out + text


def test_cli_version_and_help(capsys):
    for argv in (["--version"], ["--help"], ["run", "--help"], ["watch", "--help"]):
        with pytest.raises(SystemExit) as e:
            main(argv)
        assert e.value.code == 0
    out = capsys.readouterr().out
    assert "getem 0." in out and "--every HOURS" in out and "--provider" in out


# -- examples ---------------------------------------------------------------------------------------------------

def test_every_example_is_byte_identical_to_its_bundled_copy():
    top = sorted(p.name for p in (ROOT / "examples").glob("*.json"))
    bundled = sorted(p.name for p in (ROOT / "getem" / "examples").glob("*.json"))
    assert top == bundled == [f"{s}.json" for s in sorted(registry.slugs())] and len(top) == 30
    for name in top:
        assert (ROOT / "examples" / name).read_bytes() == (ROOT / "getem" / "examples" / name).read_bytes(), name
