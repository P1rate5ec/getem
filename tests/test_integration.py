"""Integration of the five gap-closing branches (signal quality, store, daily job, Form D,
security): the places where one worker's change meets another's. Fully offline."""

import json
import os
import stat
from datetime import date

import pytest

import getem.connectors.rollup as rollup
from getem import MockProvider, formd as F, radar_ops, registry, run_tool, service
from getem.core.pipeline import RunOptions
from getem.core.report import MAX_COLS, _table, to_markdown
from getem.methods import _rollup as R
from getem.store import Store, reason_checked

from test_form_d import CONTACT, _filing_first_fake, _hit, by_factor, no_sleep, steps  # noqa: F401 (fixture)

SLUG = "pe-rollup-radar"
DOMAIN = "texasroofinggroup.com"
RICH = {"acknowledge_not_advice": True, "domains": [DOMAIN], "feed_date": "2026-12-17",
        "rdap_records": [{"domain": DOMAIN, "registered": "2026-12-10", "registrar": "MarkMonitor Inc."}],
        "site_checks": [{"domain": DOMAIN, "status": 200}],
        "form_d_filings": [{"domain": DOMAIN, "entity": "Texas Roofing Group LLC", "filed": "2026-11-20",
                            "amount": 25_000_000, "url": "https://sec.example/filing-1"}]}


def stored(key):
    return next(s for s in service.search_signals(SLUG, limit=100)["data"] if s["key"] == key)


def stored_row(key):
    sid = stored(key)["signal_id"]
    with Store()._conn() as con:
        return dict(con.execute("SELECT * FROM signals WHERE signal_id = ?", (sid,)).fetchone())


# -- 1. every reason says whether it was checked ---------------------------------------------------

def test_every_radar_reason_carries_an_explicit_checked_flag():
    sig, = steps(run_tool(registry.get(SLUG), RICH, MockProvider(), RunOptions(offline=True)))["radar"].output["signals"]
    assert all(isinstance(r.get("checked"), bool) for r in sig["reasons"])
    f = by_factor(sig["reasons"])
    assert f["registration"]["checked"] and f["registrar"]["checked"] and f["site"]["checked"] and f["form_d"]["checked"]
    assert f["certificate"]["checked"] is False and f["pe_ib_signals"]["checked"] is False
    # the flag wins over the wording, both ways, so a reworded detail cannot flip the store's merge
    assert not reason_checked({"factor": "registration", "points": 0, "detail": "RDAP gave no usable registration date",
                               "checked": False})


def test_reasons_that_carry_no_information_are_unchecked_even_without_the_usual_wording():
    _, rs = R.score_candidate({"domain": DOMAIN, "reason": "x"},
                              {"rdap": {"found": True, "registered": None, "registrar": ""}}, "2026-12-17")
    f = by_factor(rs)
    assert f["registration"]["detail"] == "RDAP gave no usable registration date" and f["registration"]["checked"] is False
    assert f["registrar"]["checked"] is False
    _, rs = R.score_candidate({"domain": DOMAIN, "reason": "x"},
                              {"form_d": [{"entity": "Texas Roofing Group LLC", "filed": "2026-11-20", "matched_on": "name"}]},
                              "2026-12-17")
    f = by_factor(rs)
    assert f["form_d"]["checked"] and f["form_d_amount"]["detail"] == "amount not stated" and not f["form_d_amount"]["checked"]


def test_filing_signal_reasons_carry_the_flag_too():
    row = {"entity": "Apex Roofing Partners LLC", "filed": "2026-12-10", "reason": "x", "amount": None,
           "year_of_inc": None, "forms": ["D"], "domain_match": None,
           "domain_note": "no kept feed days to search (the daily radar keeps each day it downloads)"}
    _, rs = F.score_filing(row)
    f = by_factor(rs)
    assert all(isinstance(r["checked"], bool) for r in rs)
    assert not f["form_d_amount"]["checked"] and not f["entity_age"]["checked"] and not f["domain"]["checked"]
    _, rs = F.score_filing({**row, "domain_checked": True, "domain_note": "no matching new .com in the 3 kept feed day(s)"})
    assert by_factor(rs)["domain"]["checked"] is True


# -- 2. a replay / re-run / re-check never wipes richer evidence --------------------------------------

def test_a_bare_rerun_and_a_bad_rdap_answer_never_lower_the_stored_score_or_drop_evidence(monkeypatch):
    r = service.run_method(SLUG, RICH, provider="mock", offline=True)
    first = stored(DOMAIN)
    assert first["score"] == 9 and r["data"]["run_id"]
    # a re-run whose RDAP answer has no date and no registrar: the wording is not "not checked",
    # but the explicit flag says nothing was learned, so the stored registration stays
    weak = {"acknowledge_not_advice": True, "domains": [DOMAIN], "feed_date": "2026-12-18",
            "rdap_records": [{"domain": DOMAIN, "registered": None, "registrar": None}]}
    r2 = service.run_method(SLUG, weak, provider="mock", offline=True)
    assert r2["ok"]
    again = stored(DOMAIN)
    f = by_factor(again["reasons"])
    assert again["score"] == 9 and f["registration"]["detail"].startswith("registered 2026-12-10")
    assert f["registrar"]["points"] == 1 and f["form_d"]["points"] == 3 and f["form_d_amount"]["points"] == 1
    assert {e["fact"] for e in first["evidence"]} <= {e["fact"] for e in again["evidence"]}
    assert stored_row(DOMAIN)["run_id"] == r2["data"]["run_id"]        # a radar run does own the row now
    assert stored_row(DOMAIN)["registered_on"] == "2026-12-10"         # not nulled by the weaker run


def test_real_checked_negative_evidence_may_still_lower_the_score():
    service.run_method(SLUG, RICH, provider="mock", offline=True)
    parked = {"acknowledge_not_advice": True, "domains": [DOMAIN], "feed_date": "2026-12-18",
              "site_checks": [{"domain": DOMAIN, "status": 200, "parked": True}]}
    service.run_method(SLUG, parked, provider="mock", offline=True)
    f = by_factor(stored(DOMAIN)["reasons"])
    assert f["site"]["points"] == R.POINTS["site_parked"] and stored(DOMAIN)["score"] == 7


def test_recheck_keeps_the_run_id_and_never_lowers(monkeypatch):
    r = service.run_method(SLUG, {"acknowledge_not_advice": True, "feed_date": "2026-12-17",
                                  "domains": ["guildgaragegroup.com"]}, provider="mock", offline=True)
    run_id = r["data"]["run_id"]
    assert stored_row("guildgaragegroup.com")["run_id"] == run_id

    def search(queries, since, until):
        return [_hit("Guild Garage Group Holdings, LLC", "2027-01-06", "0009990100-27-000001")]
    out = F.recheck_signals(Store(), today=date(2027, 1, 20), search=search,
                            details=lambda urls: [{"source_url": urls[0], "found": True, "amount": 40_000_000}])
    assert out["updated"] and out["updated"][0]["score_after"] > out["updated"][0]["score_before"]
    row = stored_row("guildgaragegroup.com")
    assert row["run_id"] == run_id and row["form_d_filed_on"] == "2027-01-06"
    # a second re-check on a later day that finds nothing new changes nothing
    before = stored("guildgaragegroup.com")
    out = F.recheck_signals(Store(), today=date(2027, 1, 21), search=lambda q, s, u: [], details=lambda u: [])
    assert out["unchanged"] == 1 and stored("guildgaragegroup.com")["score"] == before["score"]
    assert stored_row("guildgaragegroup.com")["run_id"] == run_id


# -- 3. the shared-contract fields land in the store ----------------------------------------------------

def test_new_signal_fields_are_stored_for_domain_and_filing_signals(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    monkeypatch.setattr(rollup, "request", _filing_first_fake([]))
    arch = rollup.feed_archive_dir()
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "2026-12-12.txt").write_text("apexroofingpartners.com\n", encoding="utf-8")
    data = {**RICH, "check_limit": 0, "filing_first": "on"}
    r = service.run_method(SLUG, data, provider="mock", offline=False)
    assert r["ok"], r["errors"]
    dom = stored_row(DOMAIN)
    assert (dom["origin"], dom["score_version"], dom["filter_version"]) == ("domain", R.SCORE_VERSION, R.FILTER_VERSION)
    assert dom["registered_on"] == "2026-12-10" and dom["form_d_filed_on"] == "2026-11-20"
    fil = stored_row("cik:0009990001")
    assert (fil["kind"], fil["origin"]) == ("filing", "filing")
    assert (fil["score_version"], fil["filter_version"]) == (F.FILING_SCORE_VERSION, F.FILING_FILTER_VERSION) == ("filing-1", "filing-1")
    assert fil["form_d_filed_on"] == "2026-12-10" and fil["registered_on"] is None
    # the scoreboard never pools the two kinds
    groups = service.scoreboard()["data"]["by_version"]
    assert {(g["origin"], g["score_version"], g["total"]) for g in groups} == {("domain", R.SCORE_VERSION, 1),
                                                                               ("filing", "filing-1", 1)}


def test_names_from_form_d_filings_stay_out_of_every_surface_unless_asked_for(monkeypatch, no_sleep, capsys):
    from getem import mcp_server
    from getem.cli import main
    person = "Jordan Q Example"
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    monkeypatch.setattr(rollup, "request", _filing_first_fake([]))
    run = service.run_method(SLUG, {**RICH, "check_limit": 0, "filing_first": "on"}, provider="mock", offline=False)
    assert run["ok"], run["errors"]
    sid = stored("cik:0009990001")["signal_id"]
    row = Store().get_signal(sid)
    assert person in json.dumps(row)                       # kept in the local store, for the brief's own opt-in

    def clean(x):
        blob = x if isinstance(x, str) else json.dumps(x)
        assert "Apex Roofing Partners Holdings" in blob    # the filing itself is still there
        assert person not in blob and "related_persons" not in blob
    clean(run)
    clean(service.get_run(run["data"]["run_id"]))
    clean(service.history(SLUG))
    clean(service.search_signals(SLUG))
    clean(service.signals_export(SLUG))
    clean(service.signals_csv(SLUG)["data"]["csv"] + "Apex Roofing Partners Holdings")   # CSV has no entity column
    clean(service.signal_history(sid))
    clean(service.record_outcome(sid, "pending"))

    def mcp(tool, args):
        return mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": tool, "arguments": args}})
    clean(mcp("search_signals", {"method": SLUG}))
    clean(mcp("history", {"method": SLUG}))
    assert "error" in mcp("search_signals", {"method": SLUG, "include_people": True})    # MCP cannot ask
    for argv in (["signals", SLUG, "--format", "json"], ["signals", SLUG, "--export", "json"], ["signals", "--history", sid]):
        assert main(argv) == 0
        clean(capsys.readouterr().out)

    # the opt-in, same as the weekly brief's
    assert person in json.dumps(service.search_signals(SLUG, include_people=True))
    assert person in json.dumps(service.signals_export(SLUG, include_people=True))
    for argv in (["signals", SLUG, "--format", "json"], ["signals", SLUG, "--export", "json"]):
        assert main(argv + ["--include-people"]) == 0
        assert person in capsys.readouterr().out
    assert person in service.weekly_brief(SLUG, week="2026-W50", include_people=True)["data"]["markdown"]


# -- 4. the report keeps the signals table when a Form D matched -----------------------------------------

def test_report_signals_table_renders_with_a_form_d_match():
    res = run_tool(registry.get(SLUG), RICH, MockProvider(), RunOptions(offline=True))
    sig, = steps(res)["radar"].output["signals"]
    assert sig["form_d_filed_on"] == "2026-11-20"
    scalars = [k for k, v in sig.items() if not isinstance(v, (dict, list))]
    assert len(scalars) > MAX_COLS                       # the case that used to drop the table
    md = to_markdown(registry.get(SLUG), res)
    radar = md.split(". radar (analyze, ok)", 1)[1].split("\n### ", 1)[0]
    head = next(line for line in radar.splitlines() if line.startswith("| key |"))
    assert "form_d_filed_on" in head and "registered_on" in head and "score" in head
    assert f"| {DOMAIN} |" in radar and "2026-11-20" in radar
    assert "More fields in the JSON output:" in radar


def test_table_shows_the_first_ten_columns_and_names_the_rest():
    rows = [{f"c{i}": i for i in range(13)} | {"nested": {"x": 1}}]
    t = _table(rows)
    head = t.splitlines()[0]
    assert head.count("|") == MAX_COLS + 1 and "c9" in head and "c10" not in head
    assert t.endswith("_More fields in the JSON output: c10, c11, c12._")
    assert _table([{"a": 1, "b": "x|y"}]).splitlines()[2] == "| 1 | x/y |"


# -- 5. bounded, visible SEC queries ----------------------------------------------------------------------

def test_filing_queries_are_capped_rotated_and_together_cover_every_trade():
    plan = F.filing_queries()
    cap = rollup.EDGAR_SEARCH_MAX_QUERIES
    day = date(2026, 12, 17)
    run, skipped = F.queries_for_day(plan, day, cap)
    assert len(run) == min(cap, len(plan)) and len(run) + len(skipped) == len(plan)
    assert [q["trade"] for q in run] == [q["trade"] for q in plan if q in run]          # plan order kept
    assert F.queries_for_day(plan, day, cap) == (run, skipped)                         # a replay asks the same
    nxt, _ = F.queries_for_day(plan, date(2026, 12, 18), cap)
    assert {q["trade"] for q in run} | {q["trade"] for q in nxt} == {q["trade"] for q in plan}
    assert F.queries_for_day(plan[:3], day, cap) == (plan[:3], [])


def test_the_search_connector_reports_queries_over_its_cap(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    asked = []
    monkeypatch.setattr(rollup, "request", lambda url, **kw: asked.append(kw["params"]["q"]) or {"hits": {"hits": []}})
    rec, = rollup.edgar_form_d_search(queries=["a", "b", "c"], max_queries=2, since="2026-11-17", until="2026-12-17")
    assert asked == ["a", "b"] and rec["skipped"] == ["c"]


# -- 6. the daily job's files are owner-only ---------------------------------------------------------------

@pytest.mark.skipif(os.name != "posix", reason="file modes are POSIX")
def test_feed_archive_files_are_created_owner_only():
    rollup.archive_day("2026-12-17", ["texasroofinggroup.com", "plainshop.com"])
    with rollup.archive_lock():
        radar_ops._write_ledger({})
    folder = rollup.feed_archive_dir()
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    files = sorted(p.name for p in folder.iterdir())
    assert {"2026-12-17.txt.gz", "manifest.json", "ledger.json", ".lock"} <= set(files)
    for p in folder.iterdir():
        assert stat.S_IMODE(p.stat().st_mode) == 0o600, p.name
