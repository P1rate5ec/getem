"""SEC Form D evidence for the Roll-Up Radar: strict entity matching, as-of filtering,
filing-first search and the re-check of stored signals. Fully offline: hand-written
fixtures shaped like the public EDGAR full-text search JSON and the Form D XML; the HTTP
layer is replaced and conftest blocks every non-loopback connection."""

import json
from datetime import date
from pathlib import Path

import pytest

import getem.connectors.rollup as rollup
from getem import MockProvider, formd as F, registry, run_tool, service
from getem.cli import main
from getem.connectors import ConnectorUnavailable
from getem.core.http import HTTPError
from getem.core.pipeline import RunOptions
from getem.core.report import to_markdown
from getem.methods import _rollup as R
from getem.store import Store

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures" / "rollup-radar"
SLUG = "pe-rollup-radar"
CONTACT = "Jane Roe jane.roe@example.com"


def fixture_json(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def steps(res):
    return {s.name: s for s in res.steps}


def by_factor(reasons):
    return {r["factor"]: r for r in reasons}


@pytest.fixture
def no_sleep(monkeypatch):
    naps = []
    monkeypatch.setattr(rollup, "_sleep", naps.append)
    monkeypatch.setattr(rollup, "_last_call", {})
    return naps


SDG = R.classify("smithdentalgroup.com")
GGG = R.classify("guildgaragegroup.com")


# ---------- Finding 9: strict, explainable matching ------------------------------------------

def test_candidates_are_what_the_tests_assume():
    assert SDG["status"] == "flagged" and SDG["initials"] == "SDG" and SDG["words"] == ["smith", "dental", "group"]
    assert GGG["status"] == "flagged" and GGG["initials"] == "GGG"


@pytest.mark.parametrize("entity", ["SDG Fund II LP", "SDG Fund II, L.P.", "SDG Capital Partners LLC", "SDG Management LLC",
                                    "SDG Co-Invest LP", "SDG Credit Opportunities Fund", "SDG LLC", "SDG"])
def test_sdg_fund_and_asset_manager_names_do_not_match_smith_dental_group(entity):
    m = R.explain_match(entity, SDG)
    assert m["matched_on"] is None and m["match_kind"] is None and R.match_entity(entity, SDG) is None
    assert m["match_reason"]          # every rejection says why


def test_sdg_fund_rejection_names_the_fund_word():
    assert "'fund'" in R.explain_match("SDG Fund II LP", SDG)["match_reason"]
    assert "on their own are not enough" in R.explain_match("SDG LLC", SDG)["match_reason"]


@pytest.mark.parametrize("entity", ["Guild Garage Group LLC", "Guild Garage Group Holdings, LLC", "Guild Garage Group, Inc.",
                                    "The Guild Garage Group LP", "Guild Garage Group II LLC", "GUILD GARAGE GROUP HOLDINGS"])
def test_full_name_match_is_strong(entity):
    m = R.explain_match(entity, GGG)
    assert (m["matched_on"], m["match_kind"], m["match_confidence"], m["needs_corroboration"]) == \
        ("name", "full_name", "strong", False)
    assert "Guild Garage Group" in m["match_reason"]


@pytest.mark.parametrize("entity,needle", [
    ("North Guild Garage Group LLC", "only part of a longer"),
    ("Guild Garage Group Fund I LP", "goes on with other words ('fund')"),
    ("Guild Garage Group Realty LLC", "goes on with other words"),
])
def test_full_name_with_more_words_is_a_different_business(entity, needle):
    m = R.explain_match(entity, GGG)
    assert m["matched_on"] is None and needle in m["match_reason"]


def test_ggg_i_llc_is_an_initials_match_surfaced_as_weak_evidence():
    """The famous example from the reel IS an initials match: it is kept, but labelled
    weak, and says it needs a corroborating fact."""
    m = R.explain_match("GGG I LLC", GGG)
    assert (m["matched_on"], m["match_kind"], m["match_confidence"], m["needs_corroboration"]) == \
        ("initials", "initials", "weak", True)
    assert "initials only" in m["match_reason"] and "corroborating" in m["match_reason"]
    assert R.match_entity("GGG Holdings LLC", GGG) == "initials"
    assert R.match_entity("GGG Fund I LP", GGG) is None
    # two letters are never enough, and they are not even searched for
    vp = {"name": "Vet Partners", "words": ["vet", "partners"], "initials": "VP"}
    assert R.match_entity("VP I LLC", vp) is None and R.form_d_queries(vp) == ['"Vet Partners"']
    assert R.form_d_queries(GGG) == ['"Guild Garage Group"', '"GGG I LLC"', '"GGG Holdings"']


def test_initials_match_scores_less_than_full_name_and_reads_as_weak_in_the_signal():
    data = {"acknowledge_not_advice": True, "feed_date": "2026-12-17", "domains": ["guildgaragegroup.com"],
            "form_d_filings": [{"entity": "GGG I LLC", "filed": "2026-03-06", "amount": 40_000_000,
                                "url": "https://www.sec.gov/example"}]}
    res = run_tool(registry.get(SLUG), data, MockProvider(), RunOptions(offline=True))
    sig, = steps(res)["radar"].output["signals"]
    assert by_factor(sig["reasons"])["form_d"]["points"] == R.POINTS["form_d_initials"] < R.POINTS["form_d_name"]
    ev = next(e for e in sig["evidence"] if e["fact"] == "form_d")["data"]
    assert ev["match_kind"] == "initials" and ev["match_confidence"] == "weak" and ev["needs_corroboration"] is True
    assert sig["form_d_filed_on"] == "2026-03-06"
    assert sig["form_d_match"]["match_kind"] == "initials" and sig["form_d_match"]["needs_corroboration"] is True


def test_sdg_fund_does_not_reach_smith_dental_group_in_a_run():
    data = {"acknowledge_not_advice": True, "feed_date": "2026-12-17", "domains": ["smithdentalgroup.com"],
            "form_d_filings": [{"entity": "SDG Fund II LP", "filed": "2026-06-01", "amount": 90_000_000}]}
    sig, = steps(run_tool(registry.get(SLUG), data, MockProvider(), RunOptions(offline=True)))["radar"].output["signals"]
    assert by_factor(sig["reasons"])["form_d"]["points"] == 0
    assert not [e for e in sig["evidence"] if e["fact"].startswith("form_d")] and "form_d_filed_on" not in sig


def test_live_lookup_rejects_collisions_and_says_why(monkeypatch, no_sleep):
    """Online, the EDGAR answer holds a fund with the same initials: it is listed as
    rejected with the reason, never scored."""
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    fts = fixture_json("edgar-fts-form-d.json")
    src = fts["hits"]["hits"][0]["_source"]
    src.update(display_names=["SDG Fund II LP  (CIK 0009999901)"], file_date="2026-11-20")
    fts["hits"]["hits"] = fts["hits"]["hits"][:1]

    def fake(url, **kw):
        if url == rollup.EDGAR_FTS_URL:
            return fts
        raise HTTPError("down")
    monkeypatch.setattr(rollup, "request", fake)
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": None, "error": "down"})
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "domains": ["smithdentalgroup.com"],
                                        "feed_date": "2026-12-17", "filing_first": "off"},
                   MockProvider(), RunOptions(offline=False))
    rec, = steps(res)["evidence"].output["records"]
    assert rec["form_d"] == [] and rec["form_d_rejected"][0]["entity"] == "SDG Fund II LP"
    assert "'fund'" in rec["form_d_rejected"][0]["why_not"]
    sig, = steps(res)["radar"].output["signals"]
    # the search ran and nothing matched once the collision was rejected: a checked negative
    # (score table 2026.12.19-2: form_d_none), never a match
    fd = by_factor(sig["reasons"])["form_d"]
    assert fd["points"] == R.POINTS["form_d_none"] and fd["detail"].startswith("checked: no Form D")
    assert fd["checked"] is True and "form_d_amount" not in by_factor(sig["reasons"])


# ---------- Finding 9: as-of (replays never count later filings) -------------------------------

def test_split_as_of():
    rows = [{"entity": "a", "filed": "2026-12-17"}, {"entity": "b", "filed": "2027-01-06"}, {"entity": "c", "filed": None}]
    then, later = R.split_as_of(rows, date(2026, 12, 17))
    assert [r["entity"] for r in then] == ["a"]
    assert [(r["entity"], r["days_after"]) for r in later] == [("b", 20), ("c", None)]
    assert R.split_as_of(rows, None) == (rows, [])


def test_replay_of_an_old_day_does_not_count_a_filing_made_after_it():
    data = {"acknowledge_not_advice": True, "feed_date": "2026-12-17", "domains": ["guildgaragegroup.com"],
            "form_d_filings": [{"entity": "Guild Garage Group Holdings, LLC", "filed": "2027-01-06", "amount": 40_000_000,
                                "url": "https://www.sec.gov/later"}]}
    res = run_tool(registry.get(SLUG), data, MockProvider(), RunOptions(offline=True))
    rec, = steps(res)["evidence"].output["records"]
    assert rec["form_d"] == [] and rec["form_d_later"][0]["days_after"] == 20
    assert "filed later" in rec["form_d_note"]
    sig, = steps(res)["radar"].output["signals"]
    f = by_factor(sig["reasons"])
    # as of the feed day there was no Form D: scored like a live run on that day would have
    # scored it (checked, none found), never with the later filing's points
    assert f["form_d"]["points"] == R.POINTS["form_d_none"] and "form_d_amount" not in f
    assert sig["score"] == R.BASE_POINTS + R.POINTS["form_d_none"]
    assert "filed later" in f["form_d"]["detail"]
    later = next(e for e in sig["evidence"] if e["fact"] == "form_d_filed_later")
    assert later["data"]["days_after"] == 20 and later["data"]["match_kind"] == "full_name"
    assert not [e for e in sig["evidence"] if e["fact"] == "form_d"]
    assert sig["form_d_match"]["timing"] == "filed_later" and sig["form_d_match"]["filed_later"][0]["days_after"] == 20
    # the same filing, with the replay moved past it, is counted
    data["feed_date"] = "2027-01-10"
    sig, = steps(run_tool(registry.get(SLUG), data, MockProvider(), RunOptions(offline=True)))["radar"].output["signals"]
    assert by_factor(sig["reasons"])["form_d"]["points"] == R.POINTS["form_d_name"]
    assert sig["form_d_filed_on"] == "2027-01-06" and sig["form_d_match"]["timing"] == "as_of"


# ---------- Form D XML -----------------------------------------------------------------------

def test_parse_form_d_xml_reads_public_fields_and_no_addresses():
    d = rollup.parse_form_d_xml((FIX / "form-d-apex-roofing.xml").read_text(encoding="utf-8"))
    assert d["entity_name"] == "Apex Roofing Partners Holdings, LLC" and d["state"] == "TX"
    assert d["amount"] == 42_000_000 and d["amount_sold"] == 30_000_000 and d["year_of_inc"] == 2026
    assert d["is_amendment"] is False and d["date_of_first_sale"] == "2026-12-01" and d["industry_group"] == "Other"
    assert d["related_persons"] == [{"name": "Jordan Q Example", "relationships": ["Executive Officer", "Director"]},
                                    {"name": "Sam Placeholder & Co", "relationships": ["Director"]}]
    flat = json.dumps(d)
    assert "Private Lane" not in flat and "555-010" not in flat and "78702" not in flat
    fund = rollup.parse_form_d_xml((FIX / "form-d-pooled-fund.xml").read_text(encoding="utf-8"))
    assert fund["industry_group"] == "Pooled Investment Fund" and F.industry_exclusion(fund["industry_group"])
    empty = rollup.parse_form_d_xml("")
    assert empty["amount"] is None and empty["related_persons"] == [] and empty["entity_name"] is None


def test_details_connector_only_reads_sec_archive_xml(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    calls = []

    def fake(url, **kw):
        calls.append((url, kw["headers"]["User-Agent"]))
        if "9990001" in url:
            return (FIX / "form-d-apex-roofing.xml").read_text(encoding="utf-8")
        raise HTTPError("HTTP 404", 404)
    monkeypatch.setattr(rollup, "request", fake)
    good = "https://www.sec.gov/Archives/edgar/data/9990001/000999000026000001/primary_doc.xml"
    gone = "https://www.sec.gov/Archives/edgar/data/9990002/000999000026000002/primary_doc.xml"
    out = rollup.edgar_form_d_details(urls=[good, gone, "https://evil.example/primary_doc.xml"])
    assert [(r["found"], r.get("amount")) for r in out] == [(True, 42_000_000), (False, None), (False, None)]
    assert "not a Form D XML link" in out[2]["error"] and [c[0] for c in calls] == [good, gone]
    assert all(ua == CONTACT for _, ua in calls)


# ---------- filing-first ----------------------------------------------------------------------

def test_filing_queries_pair_every_trade_with_platform_words():
    qs = F.filing_queries()
    assert [q["trade"] for q in qs] == [str(t).lower() for t in R.DEFAULT_TRADES]
    roof = next(q for q in qs if q["trade"] == "roofing")
    assert '"roofing group"' in roof["query"] and '"roofing companies"' in roof["query"] and " OR " in roof["query"]
    assert F.filing_queries({"pest": ["pest control"]}, ["group"]) == \
        [{"trade": "pest", "query": '"pest control group" OR "pest control companies"', "phrases": 2}]


@pytest.mark.parametrize("entity,status,needle", [
    ("Apex Roofing Partners Holdings, LLC", "kept", "followed by 'partners'"),
    ("Granite Plumbing Group LLC", "kept", "followed by 'group'"),
    ("Coastal Pool Brands, Inc.", "kept", "followed by 'brands'"),
    ("Summit Dental Group Fund II, L.P.", "excluded", "fund or investment vehicle: the name has 'fund'"),
    ("Lone Star HVAC Group Co-Invest LP", "excluded", "'co invest'"),
    ("Bitcoin Plumbing Group Inc", "excluded", "crypto"),
    ("Evergreen Landscape Partners Real Estate LLC", "excluded", "real estate"),
    ("Pine Roofing Group REIT Inc", "excluded", "real estate"),
    ("Alliance Roofing LLC", "ignored", "reads like one shop"),
    ("Blue Harbor Capital LLC", "ignored", "no trade keyword"),
])
def test_classify_filer(entity, status, needle):
    c = F.classify_filer(entity)
    assert c["status"] == status and needle in c["reason"], c


def test_screen_filings_groups_by_filer_and_sets_aside_later_filings():
    found = rollup.parse_edgar_hits(fixture_json("edgar-fts-filing-first.json"), "q")
    assert "Unrelated Public Co" not in [f["entity"] for f in found]           # an 8-K is not a Form D
    res = F.screen_filings(found, as_of=date(2026, 12, 17))
    kept = {r["entity"]: r for r in res["kept"]}
    assert set(kept) == {"Apex Roofing Partners Holdings, LLC", "Granite Plumbing Group LLC"}
    apex = kept["Apex Roofing Partners Holdings, LLC"]
    assert apex["forms"] == ["D", "D/A"] and apex["first_filed"] == "2026-12-10" and F.filing_key(apex) == "cik:0009990001"
    assert [(r["entity"], r["days_after"]) for r in res["filed_later"]] == [("Coastal Pool Brands, Inc.", 3)]
    assert {r["entity"] for r in res["excluded"]} == {"Summit Dental Group Fund II, L.P.", "Lone Star HVAC Group Co-Invest LP",
                                                      "Bitcoin Plumbing Group Inc", "Evergreen Landscape Partners Real Estate LLC"}
    assert all(r["why_excluded"] for r in res["excluded"])
    assert res["ignored_counts"] == {"no_platform_word": 1}


def _filing_first_fake(calls):
    fts = fixture_json("edgar-fts-filing-first.json")

    def fake(url, **kw):
        calls.append(url)
        assert kw["headers"]["User-Agent"] == CONTACT
        if url == rollup.EDGAR_FTS_URL:
            return fts
        if "/9990001/" in url:
            return (FIX / "form-d-apex-roofing.xml").read_text(encoding="utf-8")
        if "/9990008/" in url:
            return (FIX / "form-d-pooled-fund.xml").read_text(encoding="utf-8")
        raise AssertionError(url)
    return fake


def test_filing_first_run_publishes_filing_signals(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    calls = []
    monkeypatch.setattr(rollup, "request", _filing_first_fake(calls))
    arch = rollup.feed_archive_dir()
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "2026-12-12.txt").write_text("foo.com\napexroofingpartners.com\n", encoding="utf-8")
    (arch / "2026-12-19.txt").write_text("granitePlumbingGroup.com\n", encoding="utf-8")   # after the as-of day: not read
    data = {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"], "feed_date": "2026-12-17",
            "check_limit": 0, "filing_first": "on"}
    res = run_tool(registry.get(SLUG), data, MockProvider(), RunOptions(offline=False))
    st = steps(res)["filings"]
    assert st.status == "ok", st.note
    out = st.output
    assert out["ran"] and out["since"] == "2026-11-17" and out["until"] == "2026-12-17"
    sig, = out["signals"]
    assert (sig["kind"], sig["origin"], sig["key"]) == ("filing", "filing", "cik:0009990001")
    assert sig["entity"] == "Apex Roofing Partners Holdings, LLC" and sig["form_d_filed_on"] == "2026-12-10"
    assert sig["amount"] == 42_000_000 and sig["state"] == "TX" and sig["domain"] == "apexroofingpartners.com"
    assert sig["related_persons"][0] == {"name": "Jordan Q Example", "relationships": ["Executive Officer", "Director"]}
    f = by_factor(sig["reasons"])
    assert f["form_d_filer_name"]["points"] == 4 and f["form_d_amount"]["points"] == 1 and f["entity_age"]["points"] == 1
    assert f["domain"]["points"] == 2 and f["filing_type"]["points"] == 0
    assert sig["score"] == 8 == sum(r["points"] for r in sig["reasons"])
    assert sig["score_version"] and sig["filter_version"]
    # Granite: the filing's own industry box says pooled fund, so it is excluded with that reason
    granite = next(x for x in out["excluded"] if x["entity"] == "Granite Plumbing Group LLC")
    assert "Pooled Investment Fund" in granite["why_excluded"]
    assert [x["entity"] for x in out["filed_later"]] == ["Coastal Pool Brands, Inc."]
    # politeness: one search per trade, at most EDGAR_SEARCH_MAX_QUERIES a run, all paced;
    # the trades left out are named in the output and the note; XML only for kept filers
    fts = [u for u in calls if u == rollup.EDGAR_FTS_URL]
    planned = len(F.filing_queries())
    assert len(fts) == out["queries"] == min(planned, rollup.EDGAR_SEARCH_MAX_QUERIES) and out["queries_planned"] == planned
    assert len(out["trades_not_searched"]) == planned - len(fts)
    if out["trades_not_searched"]:
        assert f"{planned - len(fts)} of {planned} trade queries not run" in out["note"]
    assert len([u for u in calls if u.endswith(".xml")]) == 2
    assert len(no_sleep) <= len(calls) and all(0 < n <= rollup.EDGAR_DELAY_S for n in no_sleep)
    # no personal contact fields anywhere in the output
    flat = json.dumps(out)
    assert "Private Lane" not in flat and "555-010" not in flat and "@" not in flat
    # its own report section, and the signal is stored next to the domain signals
    md = to_markdown(registry.get(SLUG), res)
    assert "filings" in md and "Apex Roofing Partners Holdings" in md


def test_find_domains_reads_the_archive_the_daily_run_really_writes(monkeypatch, no_sleep):
    """archive_day() keeps <date>.txt.gz: the filing-first search must find names in it."""
    rollup.archive_day("2026-12-11", ["bar.com", "apexroofingpartners.com"])
    rollup.archive_day("2026-12-12", ["foo.com", "apexroofingpartners.com"])
    rollup.archive_day("2026-12-19", ["granite-plumbing-group.com"])
    folder = rollup.feed_archive_dir()
    assert not list(folder.glob("*.txt")) and len(list(folder.glob("*.txt.gz"))) == 3
    wanted = {"apex": ["apex", "roofing", "partners"], "granite": ["granite", "plumbing", "group"]}
    found, info = F.find_domains(wanted, date(2026, 12, 17))
    assert found == {"apex": {"domain": "apexroofingpartners.com", "feed_date": "2026-12-11"}}   # first sighting
    assert (info["days_searched"], info["first_day"], info["last_day"], info["note"]) == (2, "2026-12-11", "2026-12-12", "")
    assert F.find_domains(wanted, date(2026, 12, 19))[0]["granite"]["domain"] == "granite-plumbing-group.com"
    # an unreadable day is not reported as searched
    (folder / "2026-12-11.txt.gz").write_bytes(b"not gzip")
    found, info = F.find_domains(wanted, date(2026, 12, 17))
    assert found["apex"]["feed_date"] == "2026-12-12" and info["days_searched"] == 1
    (folder / "2026-12-12.txt.gz").write_bytes(b"not gzip")
    found, info = F.find_domains(wanted, date(2026, 12, 17))
    assert not found and info["days_searched"] == 0 and "could be read" in info["note"]
    # end to end: the match is worth its two points and lifts the filing into the top band
    rollup.archive_day("2026-12-12", ["foo.com", "apexroofingpartners.com"])
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    monkeypatch.setattr(rollup, "request", _filing_first_fake([]))
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"],
                                        "feed_date": "2026-12-17", "check_limit": 0, "filing_first": "on"},
                   MockProvider(), RunOptions(offline=False))
    sig = next(s for s in steps(res)["filings"].output["signals"] if s["key"] == "cik:0009990001")
    assert sig["domain"] == "apexroofingpartners.com" and by_factor(sig["reasons"])["domain"]["points"] == 2
    assert sig["score"] == 8 == R.TOP_BAND


def test_filing_first_signals_are_stored(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    monkeypatch.setattr(rollup, "request", _filing_first_fake([]))
    data = {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"], "feed_date": "2026-12-17",
            "check_limit": 0, "filing_first": "on"}
    r = service.run_method(SLUG, data, provider="mock", offline=False)
    assert r["ok"], r["errors"]
    kinds = {(s["kind"], s["key"]) for s in service.search_signals(SLUG)["data"]}
    assert ("filing", "cik:0009990001") in kinds and ("domain", "fremontelectriciangroup.com") in kinds


def test_filing_first_default_and_switch():
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"],
                                        "feed_date": "2026-12-17"}, MockProvider(), RunOptions(offline=True))
    out = steps(res)["filings"].output
    assert out["ran"] is False and out["mode"] == "auto" and "offline" in out["note"] and res.status == "ok"
    field = next(f for f in registry.get(SLUG).spec.inputs if f.name == "filing_first")
    assert field.default == "auto" and tuple(field.choices) == ("auto", "on", "off")


def test_filing_first_auto_needs_the_live_feed_and_a_contact(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("no SEC call expected")
    monkeypatch.setattr(rollup, "request", boom)
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": None, "error": "down"})
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"],
                                        "feed_date": "2026-12-17", "check_limit": 0}, MockProvider(), RunOptions(offline=False))
    out = steps(res)["filings"].output
    assert out["ran"] is False and "only with the live feed" in out["note"]


def test_filing_first_source_down_is_partial(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)

    def down(url, **kw):
        raise HTTPError("HTTP 503: unavailable", 503)
    monkeypatch.setattr(rollup, "request", down)
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"],
                                        "feed_date": "2026-12-17", "check_limit": 0, "filing_first": "on"},
                   MockProvider(), RunOptions(offline=False))
    st = steps(res)["filings"]
    assert st.status == "degraded" and res.status == "partial"
    assert "SOURCE DOWN" in st.output["note"] and "edgar_form_d_search" in st.output["sources_down"]
    assert st.output["signals"] == []


def test_filing_first_without_contact_is_reported_missing_when_on(monkeypatch):
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"],
                                        "feed_date": "2026-12-17", "check_limit": 0, "filing_first": "on"},
                   MockProvider(), RunOptions(offline=False))
    st = steps(res)["filings"]
    assert st.status == "degraded" and "GETEM_CONTACT" in st.output["note"]


def test_filing_search_connector_reports_failed_queries(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    n = {"i": 0}

    def flaky(url, **kw):
        n["i"] += 1
        if n["i"] == 2:
            raise HTTPError("HTTP 500", 500)
        return fixture_json("edgar-fts-filing-first.json")
    monkeypatch.setattr(rollup, "request", flaky)
    rec, = rollup.edgar_form_d_search(queries=["a", "b", "c"], since="2026-11-17", until="2026-12-17")
    assert [q["error"] is None for q in rec["queries"]] == [True, False, True]
    assert rec["queries"][0]["total"] == 10 and len(rec["filings"]) == 9           # deduplicated by accession
    with pytest.raises(ConnectorUnavailable):
        monkeypatch.delenv("GETEM_CONTACT")
        rollup.edgar_form_d_search(queries=["a"])


# ---------- Finding 6: re-check stored signals ----------------------------------------------------

def _store_signal(domain="guildgaragegroup.com", day="2026-12-17", **extra):
    data = {"acknowledge_not_advice": True, "feed_date": day, "domains": [domain], **extra}
    r = service.run_method(SLUG, data, provider="mock", offline=True)
    assert r["ok"], r["errors"]
    return next(s for s in service.search_signals(SLUG, limit=50)["data"] if s["key"] == domain)


def _hit(entity, filed, acc, amount=None):
    return {"entity": entity, "cik": "0009990100", "form": "D", "filed": filed, "accession": acc, "amount": amount,
            "location": "Austin, TX", "source": "edgar_form_d", "retrieved_at": "2027-01-20T00:00:00+00:00",
            "source_url": f"https://www.sec.gov/Archives/edgar/data/9990100/{acc.replace('-', '')}/primary_doc.xml"}


def test_recheck_adds_dated_evidence_and_sets_form_d_filed_on(monkeypatch):
    before = _store_signal()
    assert before["score"] == R.BASE_POINTS
    asked = []

    def search(queries, since, until):
        asked.append((queries, since, until))
        return [_hit("Guild Garage Group Holdings, LLC", "2027-01-06", "0009990100-27-000001"),
                _hit("SDG Fund II LP", "2027-01-07", "0009990100-27-000002")]

    def details(urls):
        return [{"source_url": urls[0], "found": True, "amount": 40_000_000, "amount_sold": None}]
    upserts = []
    real = Store.upsert_signals
    monkeypatch.setattr(Store, "upsert_signals", lambda self, m, sigs, run_id=None: (upserts.extend(sigs), real(self, m, sigs, run_id))[1])
    store = Store()
    out = F.recheck_signals(store, today=date(2027, 1, 20), search=search, details=details)
    assert out["status"] == "ok" and out["checked"] == 1 and out["remaining"] == 0
    assert asked == [(R.form_d_queries(GGG), "2025-12-17", "2027-01-20")]
    u, = out["updated"]
    assert u["form_d_filed_on"] == "2027-01-06" and u["match_kind"] == "full_name"
    assert u["filings"][0]["days_after_first_seen"] == 20 and u["filings"][0]["amount"] == 40_000_000
    assert u["score_before"] == 3 and u["score_after"] == 3 + R.POINTS["form_d_name"] + R.POINTS["form_d_large"]
    assert upserts[-1]["form_d_filed_on"] == "2027-01-06"          # through the normal store upsert path
    sig = store.get_signal(before["signal_id"])
    assert sig["score"] == u["score_after"] == sum(r["points"] for r in sig["reasons"])
    assert sig["first_seen"] == "2026-12-17" and sig["outcome"] == "pending"
    ev, = [e for e in sig["evidence"] if e["fact"] == "form_d"]
    assert ev["data"]["found_by"] == "recheck" and ev["data"]["found_on"] == "2027-01-20"
    assert ev["data"]["timing"] == "filed_later" and ev["data"]["match_kind"] == "full_name"
    assert "SDG" not in json.dumps(sig["evidence"])
    # the same day again: nothing due; the next day: nothing new, nothing changes
    again = F.recheck_signals(store, today=date(2027, 1, 20), search=search, details=details)
    assert again["due"] == 0 and again["checked"] == 0
    nxt = F.recheck_signals(store, today=date(2027, 1, 21), search=search, details=details)
    assert nxt["checked"] == 1 and nxt["updated"] == [] and nxt["unchanged"] == 1
    assert asked[-1][1] == "2027-01-13"                              # from the last check, a week of overlap
    assert store.get_signal(before["signal_id"])["score"] == u["score_after"]


def test_recheck_never_downgrades():
    before = _store_signal(form_d_filings=[{"entity": "Guild Garage Group LLC", "filed": "2026-11-01",
                                            "amount": 50_000_000, "url": "https://www.sec.gov/x"}])
    assert by_factor(before["reasons"])["form_d"]["points"] == R.POINTS["form_d_name"]
    store = Store()
    out = F.recheck_signals(store, today=date(2027, 1, 20), details=lambda urls: [],
                            search=lambda q, s, u: [_hit("GGG I LLC", "2027-01-10", "0009990100-27-000009")])
    u, = out["updated"]
    assert u["score_after"] == u["score_before"] == before["score"]
    sig = store.get_signal(before["signal_id"])
    assert sig["score"] == before["score"] and by_factor(sig["reasons"])["form_d"]["points"] == R.POINTS["form_d_name"]
    assert {e["data"]["entity"] for e in sig["evidence"] if e["fact"] == "form_d"} == {"Guild Garage Group LLC", "GGG I LLC"}
    weak = next(e for e in sig["evidence"] if e["fact"] == "form_d" and e["data"]["entity"] == "GGG I LLC")["data"]
    assert weak["match_confidence"] == "weak" and weak["needs_corroboration"] is True
    assert u["form_d_filed_on"] == "2026-11-01"                    # the full-name filing stays the anchor


def test_recheck_is_bounded_and_resumable():
    _store_signal("guildgaragegroup.com")
    _store_signal("smithdentalgroup.com")
    store = Store()
    seen = []

    def search(q, s, u):
        seen.append(q[0])
        return []
    first = F.recheck_signals(store, limit=1, today=date(2027, 1, 20), search=search)
    assert first["due"] == 2 and first["checked"] == 1 and first["remaining"] == 1 and "next in line" in first["note"]
    second = F.recheck_signals(store, limit=1, today=date(2027, 1, 20), search=search)
    assert second["due"] == 1 and second["checked"] == 1 and second["remaining"] == 0
    assert sorted(seen) == ['"Guild Garage Group"', '"Smith Dental Group"']


def test_recheck_sources_down_is_partial_and_leaves_signals_due():
    _store_signal()
    store = Store()

    def down(q, s, u):
        raise HTTPError("HTTP 503", 503)
    out = F.recheck_signals(store, today=date(2027, 1, 20), search=down)
    assert out["status"] == "partial" and out["checked"] == 0 and "edgar_form_d" in out["sources_down"]
    assert "SOURCES DOWN" in out["note"] and out["remaining"] == 1
    # it is still due on the next try
    ok = F.recheck_signals(store, today=date(2027, 1, 20), search=lambda q, s, u: [])
    assert ok["status"] == "ok" and ok["checked"] == 1
    off = F.recheck_signals(store, today=date(2027, 1, 21), offline=True)
    assert off["status"] == "partial" and off["checked"] == 0 and off["not_checked"] == 1


def test_recheck_ignores_signals_with_an_outcome():
    sig = _store_signal()
    service.record_outcome(sig["signal_id"], "confirmed", "announced")
    out = F.recheck_signals(Store(), today=date(2027, 1, 20), search=lambda q, s, u: pytest.fail("not pending"))
    assert out["pending"] == 0 and out["checked"] == 0


def test_service_and_cli_recheck_without_contact_is_partial(capsys):
    _store_signal()
    r = service.recheck_form_d(SLUG)
    assert r["ok"] and r["status"] == "partial" and r["exit_code"] == 5
    assert "GETEM_CONTACT" in r["data"]["sources_down"]["edgar_form_d"]
    assert service.recheck_form_d("no-such-method")["status"] == "usage"
    assert service.recheck_form_d(SLUG, limit=0)["status"] == "usage"
    assert main(["recheck", SLUG, "--offline"]) == 5
    text = capsys.readouterr().out
    assert "Form D re-check" in text and "SOURCE DOWN" in text


def test_service_recheck_finds_a_later_filing_through_the_connector(monkeypatch, no_sleep):
    sig = _store_signal()
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    fts = fixture_json("edgar-fts-form-d.json")
    src = fts["hits"]["hits"][0]["_source"]
    src.update(display_names=["Guild Garage Group Holdings, LLC  (CIK 0009999901)"],
               file_date=date.today().isoformat())
    fts["hits"]["hits"] = fts["hits"]["hits"][:1]

    def fake(url, **kw):
        if url == rollup.EDGAR_FTS_URL:
            return fts
        if url.endswith(".xml"):
            return (FIX / "form-d-primary-doc.xml").read_text(encoding="utf-8")
        raise AssertionError(url)
    monkeypatch.setattr(rollup, "request", fake)
    r = service.recheck_form_d(SLUG)
    assert r["status"] == "ok", r
    u, = r["data"]["updated"]
    assert u["signal_id"] == sig["signal_id"] and u["score_after"] > u["score_before"]
    assert service.search_signals(SLUG)["data"][0]["score"] == u["score_after"]
