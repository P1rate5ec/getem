"""Data integrity of the signal store: review findings 7 and 17, schema v3, outcome details,
stable signal ids, the versioned export layout and the scoreboard. Fully offline.

tests/conftest.py pins the store's clock (getem.store.today) to 2027-06-30.
"""

import csv
import hashlib
import io
import json
import sqlite3

import pytest

from getem import service
from getem import store as store_mod
from getem.cli import main
from getem.store import MIGRATIONS, SCHEMA_VERSION, Store, merge_best, prev_iso_week, reason_checked, signal_id, valid_day

RADAR = "pe-rollup-radar"
TODAY = "2027-06-30"
DOMAIN = "texasroofinggroup.com"


def R(factor, points, detail="found"):
    return {"factor": factor, "points": points, "detail": detail}


def E(fact, url, at="2026-12-17T10:00:00+00:00", source="fixture", **data):
    return {"source": source, "source_url": url, "retrieved_at": at, "fact": fact, "data": data}


def full_sighting(day="2026-12-17", **kw):
    """Every source answered: 3 + 1 + 1 + 1 + 3 + 1 = 10."""
    return {"kind": "domain", "key": DOMAIN, "trade": "roofing", "score": 10, "first_seen": day, "last_seen": day,
            "reasons": [R("trade_suffix_match", 3, "base"), R("registration", 1, "registered 2026-12-10"),
                        R("registrar", 1, "MarkMonitor"), R("site", 1, "the site is live (HTTP 200)"),
                        R("certificate", 0, "2 TLS certificate(s) issued; already counted under the live site"),
                        R("form_d", 3, "Form D filed 2026-11-20 by 'Texas Roofing Group LLC'"),
                        R("form_d_amount", 1, "offering of $25,000,000"),
                        R("pe_ib_signals", 0, "none supplied (getem never looks people up)")],
            "evidence": [E("newly_registered", "https://feed.example/2026-12-17"),
                         E("registration", "https://rdap.example/d", registered="2026-12-10"),
                         E("site_status", "https://texasroofinggroup.com/", status=200),
                         E("form_d", "https://sec.example/filing-1", entity="Texas Roofing Group LLC")], **kw}


def bare_sighting(day="2026-12-18", **kw):
    """The same name on a day when every source was down: base points only."""
    return {"kind": "domain", "key": DOMAIN, "trade": "roofing", "score": 3, "first_seen": day, "last_seen": day,
            "reasons": [R("trade_suffix_match", 3, "base"),
                        R("registration", 0, "not checked (rdap_lookup unavailable: host blocked)"),
                        R("site", 0, "not checked (offline)"), R("certificate", 0, "not checked (offline)"),
                        R("form_d", 0, "not checked"),
                        R("pe_ib_signals", 0, "none supplied (getem never looks people up)")],
            "evidence": [E("newly_registered", "https://feed.example/2026-12-18", at="2026-12-18T10:00:00+00:00")], **kw}


SID = signal_id("m", "domain", DOMAIN)


# -- finding 7: a re-run with less evidence must not overwrite a good score ----------------------------

def test_source_downtime_does_not_lower_the_score_or_erase_reasons_and_evidence(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting()], "run_1")
    assert s.record_outcome(SID, "confirmed", "press release")
    before = s.get_signal(SID)
    assert before["score"] == 10

    s.upsert_signals("m", [bare_sighting()], "run_2")                     # the review's reproduction: 10 -> 3
    got = s.get_signal(SID)
    assert got["score"] == 10
    assert got["outcome"] == "confirmed"                                   # a re-run never changes the outcome
    by = {r["factor"]: r for r in got["reasons"]}
    assert by["form_d"]["points"] == 3 and by["form_d_amount"]["points"] == 1 and by["registrar"]["points"] == 1
    assert [r["factor"] for r in got["reasons"]] == [r["factor"] for r in before["reasons"]]   # same order, nothing lost
    assert sum(r["points"] for r in got["reasons"]) == got["score"]        # the reasons still explain the number
    facts = sorted(e["fact"] for e in got["evidence"])
    assert facts == ["form_d", "newly_registered", "newly_registered", "registration", "site_status"]
    assert (got["first_seen"], got["last_seen"]) == ("2026-12-17", "2026-12-18")


def test_real_negative_evidence_may_lower_the_score(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting()], "run_1")
    # the site was really checked and is now a parking page; EDGAR was really searched and has nothing;
    # RDAP was down
    rerun = bare_sighting()
    rerun["reasons"] = [R("trade_suffix_match", 3, "base"), R("registration", 0, "not checked (no RDAP answer)"),
                        R("site", -1, "the site is a parking or for-sale page"),
                        R("certificate", 0, "no TLS certificate issued yet"),
                        R("form_d", 0, "no Form D in the last 12 months matched texas roofing group"),
                        R("pe_ib_signals", 0, "none supplied")]
    rerun["score"] = 2
    rerun["evidence"].append(E("site_status", "https://texasroofinggroup.com/", at="2026-12-18T10:00:00+00:00",
                               status=200, parked=True))
    s.upsert_signals("m", [rerun], "run_2")
    got = s.get_signal(SID)
    by = {r["factor"]: r["points"] for r in got["reasons"]}
    # registration and registrar are kept from the day RDAP answered; site and Form D are the fresh, worse facts
    assert by == {"trade_suffix_match": 3, "registration": 1, "registrar": 1, "site": -1, "certificate": 0,
                  "form_d": 0, "pe_ib_signals": 0}
    assert got["score"] == 4 == sum(by.values())
    ev = {(e["fact"], e["source_url"]): e for e in got["evidence"]}
    assert ev[("site_status", "https://texasroofinggroup.com/")]["data"]["parked"] is True   # replaced, not duplicated
    assert not any(e["fact"] == "form_d" for e in got["evidence"])          # the dropped claim's evidence goes too
    assert ("registration", "https://rdap.example/d") in ev


def test_better_evidence_from_two_partial_runs_adds_up(tmp_path):
    s = Store(tmp_path / "x.db")
    monday = bare_sighting(day="2026-12-14")
    monday["reasons"][1:2] = [R("registration", 1, "registered 2026-12-10"), R("registrar", 0, "a general retail registrar")]
    monday["score"] = 4
    tuesday = bare_sighting(day="2026-12-15")
    tuesday["reasons"][4:5] = [R("form_d", 3, "Form D filed 2026-11-20"), R("form_d_amount", 0, "amount not stated")]
    tuesday["score"] = 6
    s.upsert_signals("m", [monday], "run_1")
    s.upsert_signals("m", [tuesday], "run_2")
    got = s.get_signal(SID)
    assert got["score"] == 7 == sum(r["points"] for r in got["reasons"])
    assert [r["factor"] for r in got["reasons"]] == ["trade_suffix_match", "registration", "registrar", "site",
                                                     "certificate", "form_d", "form_d_amount", "pe_ib_signals"]


def test_a_reasonless_resighting_can_raise_but_never_lower(tmp_path):
    s = Store(tmp_path / "x.db")
    plain = {"kind": "domain", "key": "a.com", "score": 6, "first_seen": "2026-12-10"}
    s.upsert_signals("m", [plain])
    sid = signal_id("m", "domain", "a.com")
    s.upsert_signals("m", [{**plain, "score": 2}])
    assert s.get_signal(sid)["score"] == 6
    s.upsert_signals("m", [{**plain, "score": 9}])
    assert s.get_signal(sid)["score"] == 9
    assert [(h["score"], h["incoming_score"], h["change"]) for h in s.score_history(sid)] == [
        (6, 6, "new"), (6, 2, "held"), (9, 9, "raised")]


def test_score_history_records_every_change_with_run_and_version(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting(score_version="s1", filter_version="f1")], "run_1")
    s.upsert_signals("m", [bare_sighting(score_version="s1", filter_version="f1")], "run_2")
    s.upsert_signals("m", [bare_sighting(day="2026-12-19", score_version="s1", filter_version="f1")], "run_3")
    parked = bare_sighting(day="2026-12-20", score_version="s2", filter_version="f1")
    parked["reasons"][2] = R("site", -1, "the site is a parking or for-sale page")
    parked["score"] = 2
    s.upsert_signals("m", [parked], "run_4")
    hist = s.score_history(SID)
    assert [(h["run_id"], h["score"], h["incoming_score"], h["score_version"], h["filter_version"], h["change"])
            for h in hist] == [("run_1", 10, 10, "s1", "f1", "new"),
                               ("run_2", 10, 3, "s1", "f1", "held"),      # a second down day adds no second row
                               ("run_4", 8, 2, "s2", "f1", "lowered")]
    assert all(h["at"].endswith("+00:00") and h["signal_id"] == SID for h in hist)
    # same score under new rules is still a traceable event
    s.upsert_signals("m", [{**parked, "score_version": "s3"}], "run_5")
    assert s.score_history(SID)[-1]["change"] == "rescored" and s.get_signal(SID)["score_version"] == "s3"


def test_reason_checked_reads_the_flag_then_the_points_then_the_wording():
    assert reason_checked(R("site", 0, "no response from the site (new names often have none yet)"))
    assert reason_checked(R("form_d", 0, "no Form D in the last 12 months matched x"))
    assert reason_checked(R("site", -1, "not checked"))                      # points were given, so it was checked
    for detail in ("not checked", "Not checked (offline)", "not checked (over check_limit of 5)",
                   "unavailable: host blocked", "skipped", "none supplied (getem never looks people up)"):
        assert not reason_checked(R("x", 0, detail)), detail
    assert not reason_checked({"factor": "x", "points": 0, "detail": "looks fine", "checked": False})
    assert reason_checked({"factor": "x", "points": 0, "detail": "not checked", "checked": True})
    assert not reason_checked("junk")


def test_merge_best_falls_back_to_the_higher_score_when_reasons_do_not_add_up():
    # a method whose score is not the sum of its reasons: nothing is recomputed, the better score stays
    old_r, new_r = [R("a", 1), R("b", 1)], [R("a", 1), R("b", 0, "not checked")]
    score, reasons, _, carried = merge_best(9, old_r, [], 4, new_r, [])
    assert (score, carried) == (9, True) and reasons == old_r


def test_radar_rerun_without_evidence_keeps_the_stored_score_end_to_end():
    good = {"acknowledge_not_advice": True, "domains": [DOMAIN], "feed_date": "2026-12-17",
            "rdap_records": [{"domain": DOMAIN, "registered": "2026-12-10", "registrar": "MarkMonitor Inc."}],
            "site_checks": [{"domain": DOMAIN, "status": 200}],
            "form_d_filings": [{"domain": DOMAIN, "entity": "Texas Roofing Group LLC", "filed": "2026-11-20",
                                "amount": 25000000, "url": "https://sec.example/filing-1"}]}
    r = service.run_method(RADAR, good, provider="mock", offline=True)
    assert r["ok"]
    [sig] = service.search_signals(RADAR)["data"]
    # score table 2026.12.19-2: base 3 + registrar 1 + live site 1 + Form D by name 3 + large 1;
    # a recent registration is 0 now (every feed name is recent), so 9, not 10
    assert sig["score"] == 9
    service.record_outcome(sig["signal_id"], "confirmed", confirmed_on="2027-03-01", proof_url="https://news.example/deal")
    bare = {"acknowledge_not_advice": True, "domains": [DOMAIN], "feed_date": "2026-12-18"}
    r = service.run_method(RADAR, bare, provider="mock", offline=True)
    assert r["ok"] and r["data"]["signals_stored"] == 1
    [again] = service.search_signals(RADAR)["data"]
    assert again["score"] == 9 and again["outcome"] == "confirmed" and again["proof_url"] == "https://news.example/deal"
    assert {r["factor"]: r["points"] for r in again["reasons"]}["form_d"] == 3
    assert any(e["fact"] == "form_d" for e in again["evidence"])
    h = service.signal_history(sig["signal_id"])["data"]
    assert [(x["score"], x["incoming_score"], x["change"]) for x in h["scores"]] == [(9, 9, "new"), (9, 3, "held")]
    assert [x["outcome"] for x in h["outcomes"]] == ["confirmed"]


# -- finding 17: dates, duplicate evidence, week-over-week change ----------------------------------------

@pytest.mark.parametrize("bad", ["2099-01-01", "1900-12-17", "2026-13-45", "17/12/2026", "soon", "20261217", 20261217,
                                 "2027-07-02"])
def test_impossible_dates_never_rewrite_first_seen_or_the_trend(tmp_path, bad):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting()], "run_1")
    out = s.upsert_signals_detailed("m", [bare_sighting(day=bad)], "run_2")
    got = s.get_signal(SID)
    assert got["first_seen"] == "2026-12-17"                # untouched
    assert got["last_seen"] == TODAY                        # seen again today; the bad date is not stored
    assert out["stored"] == 1 and len(out["notes"]) == 2 and "not a believable date" in out["notes"][0]
    assert [(t["iso_week"], t["count"]) for t in s.trade_trend("m")] == [("2026-W51", 1)]
    # and a brand-new signal with a bad date is dated today, with the same note
    s.upsert_signals("m", [{"kind": "domain", "key": "new.com", "trade": "roofing", "score": 3,
                            "first_seen": bad, "last_seen": bad}])
    new = s.get_signal(signal_id("m", "domain", "new.com"))
    assert (new["first_seen"], new["last_seen"]) == (TODAY, TODAY)


def test_date_bounds_and_first_seen_only_moves_back_on_a_dated_feed(tmp_path):
    assert valid_day("2026-12-17") == "2026-12-17" and valid_day("2026-12-17T08:00:00+00:00") == "2026-12-17"
    assert valid_day(TODAY) == TODAY and valid_day("2027-07-01") == "2027-07-01"      # tomorrow: time zones
    assert valid_day("2027-07-02") is None and valid_day("1999-12-31") is None and valid_day("2000-01-01")
    assert valid_day("1994-05-01") is None and valid_day("1994-05-01", store_mod.MIN_REGISTERED_DAY) == "1994-05-01"
    assert valid_day(None) is None and valid_day("") is None and valid_day("2026-02-30") is None
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting(day="2026-12-17")])
    s.upsert_signals("m", [{"kind": "domain", "key": DOMAIN, "score": 3}])            # no date at all: seen today
    assert (s.get_signal(SID)["first_seen"], s.get_signal(SID)["last_seen"]) == ("2026-12-17", TODAY)
    s.upsert_signals("m", [bare_sighting(day="2026-12-01")])                           # a real, older, dated feed
    assert s.get_signal(SID)["first_seen"] == "2026-12-01"
    # first_seen after last_seen in one record is put in order, not stored upside down
    s.upsert_signals("m", [{"kind": "domain", "key": "b.com", "score": 3, "first_seen": "2026-12-20", "last_seen": "2026-12-10"}])
    b = s.get_signal(signal_id("m", "domain", "b.com"))
    assert (b["first_seen"], b["last_seen"]) == ("2026-12-10", "2026-12-20")


def test_a_bad_stored_date_from_before_the_fix_heals_on_the_next_sighting(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting()])
    with sqlite3.connect(s.path) as con:
        con.execute("UPDATE signals SET first_seen = '1900-01-01', last_seen = '2099-01-01'")
    s.upsert_signals("m", [bare_sighting(day="2026-12-18")])
    got = s.get_signal(SID)
    assert (got["first_seen"], got["last_seen"]) == ("2026-12-18", "2026-12-18")


def test_a_bad_feed_date_shows_up_as_a_run_warning():
    r = service.run_method(RADAR, {"acknowledge_not_advice": True, "domains": [DOMAIN], "feed_date": "2099-01-01"},
                           provider="mock", offline=True)
    assert r["data"]["signals_stored"] == 1
    assert any("not a believable date" in w for w in r["warnings"])
    assert service.search_signals(RADAR)["data"][0]["first_seen"] == TODAY


def test_evidence_table_holds_one_row_per_signal_source_url_and_fact(tmp_path):
    s = Store(tmp_path / "x.db")
    for i, at in enumerate(["2026-12-17T10:00:00+00:00", "2026-12-18T10:00:00+00:00", "2026-12-19T10:00:00+00:00"]):
        sight = full_sighting()
        for e in sight["evidence"]:
            e["retrieved_at"] = at
        sight["evidence"].append(dict(sight["evidence"][0]))               # and a duplicate inside one run
        s.upsert_signals("m", [sight], f"run_{i}")
    assert s.counts()["evidence"] == 4
    with sqlite3.connect(s.path) as con:
        rows = con.execute("SELECT run_id, retrieved_at FROM evidence").fetchall()
    assert set(rows) == {("run_2", "2026-12-19T10:00:00+00:00")}           # refreshed, not repeated
    assert len(s.get_signal(SID)["evidence"]) == 4
    # a different URL or fact is a different row; the same evidence on another signal is its own row
    other = full_sighting()
    other["key"] = "ohioroofinggroup.com"
    other["evidence"].append(E("form_d", "https://sec.example/filing-2"))
    s.upsert_signals("m", [other], "run_9")
    assert s.counts()["evidence"] == 9
    with pytest.raises(sqlite3.IntegrityError):                            # and the database itself refuses a duplicate
        with sqlite3.connect(s.path) as con:
            con.execute("INSERT INTO evidence (signal_id, source, source_url, retrieved_at, fact) VALUES (?,?,?,?,?)",
                        (SID, "fixture", "https://rdap.example/d", "x", "registration"))


def _weeks(s, days, tag="n"):
    s.upsert_signals("m", [{"kind": "domain", "key": f"{tag}{i}roofinggroup.com", "trade": t, "score": 3,
                            "first_seen": d, "last_seen": d} for i, (t, d) in enumerate(days)])


def test_week_change_is_only_against_the_week_immediately_before(tmp_path):
    assert prev_iso_week("2026-W51") == "2026-W50" and prev_iso_week("2027-W01") == "2026-W53"
    assert prev_iso_week("2026-W01") == "2025-W52"
    s = Store(tmp_path / "x.db")
    assert s.trade_change("m") == []
    # roofing: 2 in W50, 1 in W51. pool: only W50. hvac: only W51.
    _weeks(s, [("roofing", "2026-12-07"), ("roofing", "2026-12-08"), ("pool", "2026-12-09"),
               ("roofing", "2026-12-14"), ("hvac", "2026-12-15")])
    ch = {c["trade"]: c for c in s.trade_change("m")}
    assert {t: (c["iso_week"], c["count"], c["previous_week"], c["previous_count"], c["change"]) for t, c in ch.items()} == {
        "roofing": ("2026-W51", 1, "2026-W50", 2, -1),
        "pool": ("2026-W51", 0, "2026-W50", 1, -1),
        "hvac": ("2026-W51", 1, "2026-W50", 0, 1)}
    # two years later one more sighting: the week before has no data, so there is no number
    _weeks(s, [("roofing", "2027-06-21")], tag="late")
    for c in s.trade_change("m"):
        assert (c["iso_week"], c["previous_week"], c["previous_count"], c["change"]) == ("2027-W25", "2027-W24", None, None)


def test_week_change_across_the_year_boundary_and_in_history(tmp_path, capsys):
    s = Store()
    s.upsert_signals(RADAR, [{"kind": "domain", "key": f"n{i}roofinggroup.com", "trade": "roofing", "score": 3,
                              "first_seen": d, "last_seen": d} for i, d in enumerate(["2026-12-29", "2027-01-05", "2027-01-06"])])
    h = service.history(RADAR)["data"]
    assert h["trade_change"] == [{"method": RADAR, "trade": "roofing", "iso_week": "2027-W01", "count": 2,
                                  "previous_week": "2026-W53", "previous_count": 1, "change": 1}]
    assert main(["history", RADAR]) == 0
    line = next(x for x in capsys.readouterr().out.splitlines() if x.startswith("roofing")).split()
    assert line == ["roofing", "1", "2", "+1"]
    # --weeks 1 hides the column for the week before, but the change is still computed against it
    assert main(["history", RADAR, "--weeks", "1"]) == 0
    assert next(x for x in capsys.readouterr().out.splitlines() if x.startswith("roofing")).split() == ["roofing", "2", "+1"]
    # a gap: years apart is "—"
    s.upsert_signals(RADAR, [{"kind": "domain", "key": "lateroofinggroup.com", "trade": "roofing", "score": 3,
                              "first_seen": "2027-06-21", "last_seen": "2027-06-21"}])
    assert main(["history", RADAR]) == 0
    assert next(x for x in capsys.readouterr().out.splitlines() if x.startswith("roofing")).split()[-1] == "—"


# -- A. schema v3 ------------------------------------------------------------------------------------------

def _v2_database(path):
    con = sqlite3.connect(path)
    con.executescript(MIGRATIONS[0])
    con.executescript(MIGRATIONS[1])
    con.execute("PRAGMA user_version = 2")
    con.execute("INSERT INTO runs VALUES ('run_old','m','ok',0,'mock','mock',1,1,'cli','2026-12-17T10:00:00+00:00',"
                "'2026-12-17T10:00:01+00:00','{\"a\": 1}','{\"steps\": []}','# report')")
    reasons = json.dumps([R("trade_suffix_match", 3, "base"), R("form_d", 3, "Form D filed")])
    evidence = json.dumps([E("form_d", "https://sec.example/filing-1")])
    con.execute("INSERT INTO signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (SID, "m", "domain", DOMAIN, "roofing", 6, reasons, evidence, "2026-12-10", "2026-12-17", "confirmed", "run_old"))
    con.execute("INSERT INTO signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                ("sig_other", "m", "domain", "other.com", None, 3, "[]", "[]", "2026-12-11", "2026-12-11", "pending", None))
    for i in range(3):                                      # the duplicate rows v2 wrote on every run
        con.execute("INSERT INTO evidence (run_id, signal_id, source, source_url, retrieved_at, fact, data_json) "
                    "VALUES (?,?,?,?,?,?,?)", (f"run_{i}", SID, "fixture", "https://sec.example/filing-1",
                                               f"2026-12-1{i}T00:00:00+00:00", "form_d", json.dumps({"n": i})))
    con.execute("INSERT INTO evidence (run_id, signal_id, source, source_url, retrieved_at, fact) "
                "VALUES ('run_0', ?, 'fixture', NULL, '2026-12-10T00:00:00+00:00', 'registration')", (SID,))
    con.execute("INSERT INTO outcomes (signal_id, outcome, note, recorded_at) VALUES (?,?,?,?)",
                (SID, "confirmed", "press release", "2026-12-18T09:00:00+00:00"))
    con.execute("INSERT INTO trade_weekly VALUES ('m','roofing','2026-W50',1)")
    con.execute("INSERT INTO approvals (approval_id, kind, payload_json, created_at, expires_at) "
                "VALUES ('apr_1','outreach_draft','{}','2026-12-17T10:00:00+00:00','2026-12-31T10:00:00+00:00')")
    con.execute("INSERT INTO audit_log (at, action) VALUES ('2026-12-17T10:00:00+00:00','run')")
    con.execute("INSERT INTO settings VALUES ('watch:m','{\"x\": 1}','2026-12-17T10:00:00+00:00')")
    con.commit()
    con.close()


def test_a_v2_database_migrates_to_v3_without_losing_anything(tmp_path):
    path = tmp_path / "old.db"
    _v2_database(path)
    s = Store(path)
    assert s.schema_version() == SCHEMA_VERSION == 3
    c = s.counts()
    assert (c["runs"], c["signals"], c["outcomes"], c["approvals"], c["audit_log"], c["settings"], c["trade_weekly"]) == \
        (1, 2, 1, 1, 1, 1, 1)
    assert s.get_run("run_old")["report_md"] == "# report" and s.get_setting("watch:m") == {"x": 1}
    got = s.get_signal(SID)
    assert (got["score"], got["first_seen"], got["last_seen"], got["outcome"], got["trade"]) == (6, "2026-12-10", "2026-12-17", "confirmed", "roofing")
    assert len(got["reasons"]) == 2 and got["evidence"][0]["source_url"] == "https://sec.example/filing-1"
    for k in ("score_version", "filter_version", "registered_on", "form_d_filed_on", "origin", "confirmed_on",
              "proof_url", "lead_days"):
        assert got[k] is None, k                                      # unknown stays unknown, never invented
    assert got["unproven"] is True                                    # confirmed before proof links existed
    assert s.outcome_history(SID) == [{"outcome_id": 1, "signal_id": SID, "outcome": "confirmed", "note": "press release",
                                       "recorded_at": "2026-12-18T09:00:00+00:00", "confirmed_on": None,
                                       "proof_url": None, "lead_days": None}]
    # every existing signal starts its score history
    assert [(h["score"], h["at"], h["run_id"], h["change"]) for h in s.score_history(SID)] == [(6, "2026-12-17", "run_old", "migrated")]
    assert len(s.score_history("sig_other")) == 1
    # duplicate evidence: the newest copy stays, the older copies are parked in a side table, not destroyed
    with sqlite3.connect(path) as con:
        live = con.execute("SELECT fact, run_id, data_json FROM evidence ORDER BY fact").fetchall()
        parked = con.execute("SELECT run_id FROM evidence_v2_duplicates ORDER BY run_id").fetchall()
    assert live == [("form_d", "run_2", '{"n": 2}'), ("registration", "run_0", "{}")]
    assert parked == [("run_0",), ("run_1",)]
    # the migrated database behaves like a fresh one, and opening it again is a no-op
    s.upsert_signals("m", [full_sighting(score_version="s1", origin="domain")], "run_new")
    assert Store(path).get_signal(SID)["score"] == 10 and Store(path).schema_version() == 3
    assert [h["change"] for h in s.score_history(SID)] == ["migrated", "raised"]


def test_a_failed_v3_migration_leaves_the_v2_database_untouched(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    _v2_database(path)
    broken = MIGRATIONS[2].replace("PRAGMA user_version = 3;", "INSERT INTO no_such_table VALUES (1);")
    monkeypatch.setattr(store_mod, "MIGRATIONS", MIGRATIONS[:2] + (broken,))
    with pytest.raises(sqlite3.Error):
        Store(path)
    with sqlite3.connect(path) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == 2
        assert [r[1] for r in con.execute("PRAGMA table_info(signals)")][-1] == "run_id"       # no half-added columns
        assert con.execute("SELECT COUNT(*) FROM evidence").fetchone()[0] == 4
    monkeypatch.undo()
    assert Store(path).schema_version() == 3


def test_fresh_v3_schema_and_new_signal_keys_are_copied_when_present(tmp_path):
    s = Store(tmp_path / "x.db")
    with sqlite3.connect(s.path) as con:
        cols = {t: [r[1] for r in con.execute(f"PRAGMA table_info({t})")] for t in ("signals", "outcomes", "signal_scores")}
    assert cols["signals"][-8:] == ["score_version", "filter_version", "registered_on", "form_d_filed_on", "origin",
                                    "confirmed_on", "proof_url", "lead_days"]
    assert cols["outcomes"][-3:] == ["confirmed_on", "proof_url", "lead_days"]
    assert cols["signal_scores"] == ["score_id", "signal_id", "at", "run_id", "score", "score_version", "filter_version",
                                     "incoming_score", "change"]
    got = s.upsert_signal("m", full_sighting(score_version="score-1", filter_version="filter-1", registered_on="1994-05-01",
                                             form_d_filed_on="2026-11-20T00:00:00", origin="filing"), "run_1")
    assert (got["score_version"], got["filter_version"], got["registered_on"], got["form_d_filed_on"], got["origin"]) == \
        ("score-1", "filter-1", "1994-05-01", "2026-11-20", "filing")
    assert s.upsert_signal("m", {"key": " "}) is None
    # absent or empty keys keep what is stored; bad dates are refused with a note; origin is how it was FIRST found
    out = s.upsert_signals_detailed("m", [bare_sighting(score_version="score-2", registered_on="1066-10-14",
                                                        form_d_filed_on="", origin="domain")], "run_2")
    got = s.get_signal(SID)
    assert (got["score_version"], got["filter_version"], got["registered_on"], got["form_d_filed_on"], got["origin"]) == \
        ("score-2", "filter-1", "1994-05-01", "2026-11-20", "filing")
    assert out["notes"] == [f"{DOMAIN}: registered_on '1066-10-14' is not a believable date; left as it was"]


def test_outcomes_are_append_only_in_the_database(tmp_path):
    s = Store(tmp_path / "x.db")
    s.upsert_signals("m", [full_sighting()])
    s.record_outcome(SID, "false", "one shop")
    s.record_outcome(SID, "confirmed", confirmed_on="2027-01-16", proof_url="https://news.example/x")
    for sql in ("UPDATE outcomes SET outcome = 'confirmed'", "DELETE FROM outcomes"):
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            with sqlite3.connect(s.path) as con:
                con.execute(sql)
    assert [(o["outcome"], o["note"], o["confirmed_on"], o["proof_url"], o["lead_days"]) for o in s.outcome_history(SID)] == [
        ("false", "one shop", None, None, None), ("confirmed", None, "2027-01-16", "https://news.example/x", 30)]


# -- B. outcome details ---------------------------------------------------------------------------------------

@pytest.fixture
def stored():
    Store().upsert_signals(RADAR, [full_sighting()], "run_1")
    return signal_id(RADAR, "domain", DOMAIN)


def test_record_outcome_with_date_and_proof_computes_lead_days(stored):
    r = service.record_outcome(stored, "confirmed", "press release", confirmed_on="2027-03-17",
                               proof_url="https://news.example/texas-roofing-deal")
    assert r["ok"] and r["warnings"] == []
    d = r["data"]
    assert (d["outcome"], d["confirmed_on"], d["proof_url"], d["lead_days"], d["unproven"]) == (
        "confirmed", "2027-03-17", "https://news.example/texas-roofing-deal", 90, False)
    assert service.search_signals(RADAR)["data"][0]["lead_days"] == 90       # the signal carries the latest
    audit = Store().audit_tail(1)[0]
    assert audit["action"] == "outcome" and audit["detail"]["confirmed_on"] == "2027-03-17"


def test_confirmed_without_proof_is_allowed_but_flagged_unproven(stored):
    r = service.record_outcome(stored, "confirmed")                          # the old call still works
    assert r["ok"] and r["data"]["outcome"] == "confirmed"
    assert r["data"]["unproven"] is True and r["data"]["lead_days"] is None and r["data"]["confirmed_on"] is None
    assert any("unproven" in w for w in r["warnings"]) and any("lead time is unknown" in w for w in r["warnings"])
    r = service.record_outcome(stored, "confirmed", "note", "cli")           # surface, positional as before
    assert r["ok"] and Store().audit_tail(1)[0]["surface"] == "cli"
    assert service.record_outcome(stored, "false")["data"]["unproven"] is False
    assert service.record_outcome(stored, "pending")["data"]["unproven"] is False


def test_the_signal_carries_the_latest_outcome_and_history_keeps_all(stored):
    service.record_outcome(stored, "confirmed", confirmed_on="2027-03-17", proof_url="https://news.example/a")
    r = service.record_outcome(stored, "false", "it was a rebrand", proof_url="https://news.example/b")
    d = r["data"]
    assert (d["outcome"], d["confirmed_on"], d["lead_days"], d["proof_url"]) == ("false", None, None, "https://news.example/b")
    h = service.signal_history(stored)["data"]
    assert [(o["outcome"], o["lead_days"]) for o in h["outcomes"]] == [("confirmed", 90), ("false", None)]
    assert h["signal"] == d and [x["change"] for x in h["scores"]] == ["new"]
    assert service.signal_history("sig_nope")["status"] == "usage"


def test_lead_days_follow_first_seen_and_may_be_negative(stored):
    r = service.record_outcome(stored, "confirmed", confirmed_on="2026-12-10", proof_url="https://news.example/a")
    assert r["data"]["lead_days"] == -7 and any("before getem first saw" in w for w in r["warnings"])
    service.record_outcome(stored, "confirmed", confirmed_on="2027-01-16", proof_url="https://news.example/a")
    Store().upsert_signals(RADAR, [bare_sighting(day="2026-12-07")])         # an older dated feed arrives late
    got = Store().get_signal(stored)
    assert (got["first_seen"], got["lead_days"], got["outcome"]) == ("2026-12-07", 40, "confirmed")


@pytest.mark.parametrize("kw, word", [
    ({"confirmed_on": "2099-01-01"}, "confirmed_on"), ({"confirmed_on": "1900-01-01"}, "confirmed_on"),
    ({"confirmed_on": "17/03/2027"}, "confirmed_on"), ({"confirmed_on": "2027-03-17T10:00:00"}, "confirmed_on"),
    ({"confirmed_on": "2027-02-30"}, "confirmed_on"),
    ({"proof_url": "javascript:alert(1)"}, "proof_url"), ({"proof_url": "ftp://x.example/a"}, "proof_url"),
    ({"proof_url": "news.example/a"}, "proof_url"), ({"proof_url": "https://"}, "proof_url"),
    ({"proof_url": "file:///etc/passwd"}, "proof_url"), ({"proof_url": "https://a.example/x y"}, "proof_url"),
    ({"proof_url": "=HYPERLINK(\"http://evil.example\")"}, "proof_url"),
])
def test_bad_outcome_details_are_refused_and_nothing_is_written(stored, kw, word):
    r = service.record_outcome(stored, "confirmed", **kw)
    assert r["status"] == "usage" and word in r["errors"][0]
    assert Store().get_signal(stored)["outcome"] == "pending" and Store().outcome_history(stored) == []


def test_outcome_details_only_go_with_the_outcomes_they_describe(stored):
    assert service.record_outcome(stored, "false", confirmed_on="2027-03-17")["status"] == "usage"
    assert service.record_outcome(stored, "pending", proof_url="https://news.example/a")["status"] == "usage"
    assert service.record_outcome(stored, "maybe", confirmed_on="2027-03-17")["status"] == "usage"
    assert service.record_outcome("sig_nope", "confirmed", confirmed_on="2027-03-17")["errors"] == ["unknown signal 'sig_nope'"]
    with pytest.raises(ValueError):                                          # the store checks too
        Store().record_outcome(stored, "confirmed", confirmed_on="2099-01-01")
    assert Store().outcome_history(stored) == []


def test_cli_outcome_with_date_proof_and_note(stored, capsys):
    assert main(["outcome", stored, "confirmed", "--date", "2027-03-17", "--proof", "https://news.example/deal",
                 "--note", "press release"]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == (f"{DOMAIN}: outcome set to confirmed; announced 2027-03-17, lead time 90 day(s), "
                           "proof https://news.example/deal") and err == ""
    assert Store().outcome_history(stored)[0]["note"] == "press release"
    assert Store().audit_tail(1)[0]["surface"] == "cli"
    assert main(["outcome", stored, "confirmed"]) == 0                       # the short form still works
    out, err = capsys.readouterr()
    assert "lead time —, proof —" in out and "unproven" in err
    assert main(["outcome", stored, "confirmed", "--date", "2099-01-01"]) == 2
    assert "confirmed_on" in capsys.readouterr().err
    assert main(["outcome", stored, "confirmed", "--proof", "javascript:alert(1)"]) == 2
    capsys.readouterr()
    assert main(["outcome", stored, "false"]) == 0 and capsys.readouterr().out.strip() == f"{DOMAIN}: outcome set to false"
    # the history view is the same data the service returns
    assert main(["signals", "--history", stored]) == 0
    assert json.loads(capsys.readouterr().out) == service.signal_history(stored)["data"]
    assert main(["signals", "--history", "sig_nope"]) == 2


# -- C. stable ids and the export layout -------------------------------------------------------------------------

def test_signal_id_is_pinned():
    assert signal_id(RADAR, "domain", DOMAIN) == "sig_1c6dc19c4f412ade"
    assert signal_id("m", "k", "x") == "sig_" + hashlib.sha256(b"m|k|x").hexdigest()[:16]
    s_id = signal_id(RADAR, "domain", DOMAIN)
    assert len(s_id) == 20 and s_id == signal_id(RADAR, "domain", DOMAIN)


def test_signal_id_does_not_depend_on_case_spacing_or_the_new_fields(tmp_path):
    s = Store(tmp_path / "x.db")
    a = s.upsert_signal(RADAR, {"kind": "domain", "key": "  TexasRoofingGroup.COM ", "score": 3})
    b = s.upsert_signal(RADAR, full_sighting(score_version="s9", filter_version="f9", origin="filing"))
    assert a["signal_id"] == b["signal_id"] == "sig_1c6dc19c4f412ade" and s.counts()["signals"] == 1


def test_export_layout_is_versioned_and_append_only(stored):
    assert service.EXPORT_LAYOUT_VERSION == 2
    # Pinned on purpose. To add a column: append it at the END of both tuples, raise EXPORT_LAYOUT_VERSION,
    # document it in docs/CONTRACTS.md section 3.4, and extend these lists. Never reorder, rename or remove.
    assert service.SIGNAL_CSV_COLUMNS == (
        "signal_id", "method", "kind", "key", "trade", "score", "first_seen", "last_seen", "outcome", "reasons", "sources",
        "score_version", "filter_version", "registered_on", "form_d_filed_on", "origin",
        "confirmed_on", "proof_url", "lead_days", "unproven")
    assert service.SIGNAL_JSON_FIELDS == (
        "signal_id", "method", "kind", "key", "trade", "score", "reasons", "evidence", "first_seen", "last_seen", "outcome",
        "score_version", "filter_version", "registered_on", "form_d_filed_on", "origin",
        "confirmed_on", "proof_url", "lead_days", "unproven")
    [sig] = service.search_signals(RADAR)["data"]
    assert tuple(sig) == service.SIGNAL_JSON_FIELDS                       # every surface returns exactly this
    exp = service.signals_export(RADAR)["data"]
    assert exp == {"layout_version": 2, "fields": list(service.SIGNAL_JSON_FIELDS), "signals": [sig]}
    assert service.signals_export(RADAR, outcome="maybe")["status"] == "usage"


def test_csv_export_carries_the_new_columns_and_outcome_details(stored):
    Store().upsert_signals(RADAR, [full_sighting(score_version="score-1", filter_version="filter-1",
                                                 registered_on="2026-12-10", form_d_filed_on="2026-11-20", origin="domain")])
    service.record_outcome(stored, "confirmed", confirmed_on="2027-03-17", proof_url="https://news.example/deal")
    text = service.signals_csv(RADAR)["data"]["csv"]
    assert text.splitlines()[0] == ",".join(service.SIGNAL_CSV_COLUMNS)
    [row] = list(csv.DictReader(io.StringIO(text)))
    assert (row["score_version"], row["filter_version"], row["registered_on"], row["form_d_filed_on"], row["origin"],
            row["confirmed_on"], row["proof_url"], row["lead_days"], row["unproven"]) == (
        "score-1", "filter-1", "2026-12-10", "2026-11-20", "domain", "2027-03-17", "https://news.example/deal", "90", "no")
    assert (row["signal_id"], row["key"], row["score"], row["outcome"]) == (stored, DOMAIN, "10", "confirmed")
    # unknown is empty, never invented; a run's own (unstored) signals have no outcome details at all
    [bare] = list(csv.DictReader(io.StringIO(service.signals_to_csv([{"key": "a.com", "score": 3}]))))
    assert all(bare[c] == "" for c in service.SIGNAL_CSV_COLUMNS[11:])
    service.record_outcome(stored, "confirmed")
    assert list(csv.DictReader(io.StringIO(service.signals_csv(RADAR)["data"]["csv"])))[0]["unproven"] == "yes"


@pytest.mark.parametrize("cell", ["=1+1", "+1", "-1", "@SUM(A1)", "\t=1+1"])
def test_formula_neutralising_covers_the_new_columns(cell):
    row = {c: cell for c in service.SIGNAL_CSV_COLUMNS if c not in ("reasons", "sources", "unproven", "score")}
    [out] = list(csv.DictReader(io.StringIO(service.signals_to_csv([row]))))
    for col in ("score_version", "filter_version", "registered_on", "form_d_filed_on", "origin", "confirmed_on",
                "proof_url", "lead_days"):
        assert out[col] == "'" + cell, col


# -- D. scoreboard ------------------------------------------------------------------------------------------------

def _decide(n_confirmed, n_false, n_pending=0, version=("score-1", "filter-1"), leads=(), start=0, proof=True):
    s = Store()
    sigs = [{"kind": "domain", "key": f"n{start + i}roofinggroup.com", "trade": "roofing", "score": 5,
             "first_seen": "2026-12-01", "last_seen": "2026-12-01", "score_version": version[0],
             "filter_version": version[1]} for i in range(n_confirmed + n_false + n_pending)]
    s.upsert_signals(RADAR, sigs)
    ids = [signal_id(RADAR, "domain", x["key"]) for x in sigs]
    for i, sid in enumerate(ids[:n_confirmed]):
        lead = leads[i] if i < len(leads) else None
        day = (store_mod.date(2026, 12, 1) + store_mod.timedelta(days=lead)).isoformat() if lead is not None else None
        assert service.record_outcome(sid, "confirmed", confirmed_on=day,
                                      proof_url="https://news.example/x" if proof else None)["ok"]
    for sid in ids[n_confirmed:n_confirmed + n_false]:
        assert service.record_outcome(sid, "false")["ok"]


def test_scoreboard_on_an_empty_store_shows_nothing_invented():
    r = service.scoreboard()
    assert r["ok"] and r["data"] == {
        "method": RADAR, "min_decided": 20, "total": 0, "pending": 0, "confirmed": 0, "false": 0, "decided": 0,
        "confirmed_unproven": 0, "sample_too_small": True, "hit_rate": None,
        "lead_days": {"n": 0, "median": None, "min": None, "max": None}, "by_version": []}
    assert service.SCOREBOARD_MIN_DECIDED == 20
    assert service.scoreboard("no-such-method")["status"] == "usage"


def test_scoreboard_withholds_the_hit_rate_from_a_small_sample():
    _decide(3, 1, n_pending=2, leads=(10, 30, 50))
    r = service.scoreboard(RADAR)
    d = r["data"]
    assert (d["total"], d["pending"], d["confirmed"], d["false"], d["decided"]) == (6, 2, 3, 1, 4)
    assert d["sample_too_small"] is True and d["hit_rate"] is None           # 3 of 4 is not a 75% hit rate
    assert d["lead_days"] == {"n": 3, "median": 30, "min": 10, "max": 50}
    assert any("only 4 decided" in w for w in r["warnings"])
    assert "0.75" not in json.dumps(r)


def test_scoreboard_shows_the_rate_at_the_minimum_and_breaks_it_down_by_version():
    _decide(15, 5, n_pending=3, leads=(10, 20, 30, 40), version=("score-1", "filter-1"))
    _decide(2, 1, version=("score-2", "filter-1"), start=100, leads=(5,), proof=False)
    Store().upsert_signals(RADAR, [{"kind": "domain", "key": "oldroofinggroup.com", "score": 4}])   # stored before versions
    Store().upsert_signals("other-method", [{"kind": "domain", "key": "x.com", "score": 4}])
    r = service.scoreboard()
    d = r["data"]
    assert (d["total"], d["pending"], d["confirmed"], d["false"], d["decided"]) == (27, 4, 17, 6, 23)
    assert d["sample_too_small"] is False and d["hit_rate"] == round(17 / 23, 4)
    assert d["confirmed_unproven"] == 2 and any("no proof link" in w for w in r["warnings"])
    assert d["lead_days"] == {"n": 5, "median": 20, "min": 5, "max": 40}
    v = {(g["score_version"], g["filter_version"]): g for g in d["by_version"]}
    assert list(v) == [(None, None), ("score-1", "filter-1"), ("score-2", "filter-1")]
    one, two, none = v[("score-1", "filter-1")], v[("score-2", "filter-1")], v[(None, None)]
    assert (one["decided"], one["sample_too_small"], one["hit_rate"]) == (20, False, 0.75)
    assert one["lead_days"] == {"n": 4, "median": 25.0, "min": 10, "max": 40}
    assert (two["decided"], two["sample_too_small"], two["hit_rate"], two["confirmed_unproven"]) == (3, True, None, 2)
    assert (none["total"], none["pending"], none["decided"], none["hit_rate"]) == (1, 1, 0, None)
    assert set(one) == set(two) == set(none) == {"score_version", "filter_version", "origin", "total", "pending", "confirmed",
                                                 "false", "decided", "confirmed_unproven", "sample_too_small",
                                                 "hit_rate", "lead_days"}
    # one below the minimum and the rate is gone again
    assert service.scoreboard(None)["data"]["total"] == 28                    # None = every method
    all_one = _decide_one_back()
    assert all_one["decided"] == 19 and all_one["sample_too_small"] and all_one["hit_rate"] is None


def _decide_one_back():
    sid = signal_id(RADAR, "domain", "n0roofinggroup.com")
    service.record_outcome(sid, "pending")
    return {(g["score_version"], g["filter_version"]): g for g in service.scoreboard()["data"]["by_version"]}[("score-1", "filter-1")]


def test_a_rerun_never_changes_the_scoreboard():
    _decide(2, 1)
    before = service.scoreboard()["data"]
    Store().upsert_signals(RADAR, [{"kind": "domain", "key": f"n{i}roofinggroup.com", "trade": "roofing", "score": 1,
                                    "first_seen": "2026-12-05", "last_seen": "2026-12-05", "outcome": "false",
                                    "confirmed_on": "2020-01-01", "proof_url": "https://x.example", "lead_days": 999,
                                    "score_version": "score-1", "filter_version": "filter-1"} for i in range(3)])
    assert service.scoreboard()["data"] == before                             # outcome fields in a signal dict are ignored
