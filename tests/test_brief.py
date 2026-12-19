"""The weekly brief, the scoreboard and the export surfaces (CLI, API, MCP, web).

Fully offline. The store is seeded with pinned dates and a pinned clock, so the brief for
2026-W51 is compared byte for byte with tests/golden/brief-2026-W51.md. To regenerate it
after a deliberate change: GETEM_UPDATE_GOLDEN=1 python3 -m pytest tests/test_brief.py
"""

import csv
import datetime
import gzip
import io
import json
import os
import re
from pathlib import Path

import pytest

import getem.store as store_mod
from getem import api, brief, mcp_server, radar_ops, service
from getem.cli import main as cli_main
from getem.connectors import rollup
from getem.core.compliance import scan_output
from getem.methods import _rollup as R
from getem.store import Store, signal_id
from getem.web import STATIC_DIR, facets

from test_surfaces import client, mcp_call  # noqa: F401  (client is a fixture)

RADAR = "pe-rollup-radar"
GOLDEN = Path(__file__).parent / "golden" / "brief-2026-W51.md"
EVIL = '=hyperlink("http://evil.example")<img src=x onerror=alert(1)>**[x](javascript:alert(1))**|#.com'
PERSON = "Jane Q Public"
REGISTRANT_EMAIL = "registrant@example.org"


# -- a seeded store with a pinned clock -------------------------------------------------------

class Clock:
    def __init__(self, monkeypatch):
        self.at = "2026-12-01T09:00:00+00:00"
        monkeypatch.setattr(store_mod, "now", lambda: self.at)


@pytest.fixture
def pinned(monkeypatch):
    """Today is Tuesday 2026-12-22 (so 2026-W51 is a whole past week); versions are fixed so a
    rules bump elsewhere does not change the golden file."""
    monkeypatch.setattr(store_mod, "today", lambda: datetime.date(2026, 12, 22))
    monkeypatch.setattr(R, "SCORE_VERSION", "test-score-1")
    monkeypatch.setattr(R, "FILTER_VERSION", "test-filter-1")
    return Clock(monkeypatch)


def ev(fact, source, url, day, **data):
    return {"source": source, "source_url": url, "retrieved_at": f"{day}T06:00:00+00:00", "fact": fact, "data": data}


def domain_signal(key, trade, score, day, reasons, evidence=(), **extra):
    return {"kind": "domain", "key": key, "trade": trade, "score": score, "first_seen": day, "last_seen": day,
            "origin": "domain", "score_version": "test-score-1", "filter_version": "test-filter-1",
            "reasons": list(reasons), "evidence": [ev("newly_registered", "whoisds", "https://www.whoisds.com/newly-registered-domains",
                                                      day, domain=key)] + list(evidence), **extra}


def r(factor, points, detail, checked=True):
    return {"factor": factor, "points": points, "detail": detail, "checked": checked}


def write_ledger(days):
    """days: {date: status or (status, reason)}; captured/recovered days also get a kept list."""
    folder = rollup.feed_archive_dir()
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for day, st in days.items():
        status, reason = st if isinstance(st, tuple) else (st, None)
        e = {"status": status, "attempts": 1, "count": 1000 if status != "gap" else None}
        if status == "gap":
            e["reason"] = reason
        if status == "recovered":
            e["gap_reason"] = reason
        if status in ("captured", "recovered"):
            with gzip.open(folder / f"{day}.txt.gz", "wt") as f:
                f.write("example.com\n")
        out[day] = e
    radar_ops._write_ledger(out)


def seed(clock):
    s = Store()
    # the week before (2026-W50): two names and three captured feed days
    clock.at = "2026-12-08T07:00:00+00:00"
    s.upsert_signals(RADAR, [
        domain_signal("oldroofinggroup.com", "roofing", 4, "2026-12-08",
                      [r("trade_suffix_match", 3, "base: trade word 'roofing' followed by 'group'"),
                       r("name_shape", 1, "platform-shaped name: +1 'old' is a test cue")]),
        domain_signal("olddentalpartners.com", "dental", 5, "2026-12-09",
                      [r("trade_suffix_match", 3, "base: trade word 'dental' followed by 'partners'"),
                       r("name_shape", 2, "platform-shaped name: +2 'dental partners' is the usual name of a practice-management company")]),
    ], "run_w50")
    # 2026-W51: new names
    clock.at = "2026-12-15T07:00:00+00:00"
    s.upsert_signals(RADAR, [
        domain_signal("acmeplumbingholdings.com", "plumbing", 8, "2026-12-15",
                      [r("trade_suffix_match", 3, "base: trade word 'plumbing' followed by 'holdings'"),
                       r("name_shape", 2, "platform-shaped name: +2 'holdings' is the name of a multi-brand platform"),
                       r("registration", 1, "registered 2 days before the feed day"),
                       r("form_d", 2, "Form D filed 2026-12-10 by Acme Plumbing Holdings LLC (full-name match)"),
                       r("site", 0, "not checked (offline)", checked=False)],
                      [ev("registration", "rdap.verisign.com", "https://rdap.verisign.com/com/v1/domain/acmeplumbingholdings.com",
                          "2026-12-15", registered="2026-12-13", registrar="Example Registrar",
                          registrant={"name": "Hidden Person", "email": REGISTRANT_EMAIL}),
                       ev("form_d", "edgar_form_d", "https://www.sec.gov/Archives/edgar/data/1/000000000126000001.txt",
                          "2026-12-15", entity="Acme Plumbing Holdings LLC", filed="2026-12-10", match_kind="full_name",
                          match_confidence="strong")],
                      registered_on="2026-12-13", form_d_filed_on="2026-12-10"),
        domain_signal("bobsroofinggroup.com", "roofing", 3, "2026-12-17",
                      [r("trade_suffix_match", 3, "base: trade word 'roofing' followed by 'group'"),
                       r("name_shape", -1, "shop-shaped name: -1 'bob' is a personal name in front of the trade"),
                       r("form_d", 0, "no Form D found for the name"),
                       r("registration", 0, "not checked (offline)", checked=False)]),
        domain_signal(EVIL, "roofing", 2, "2026-12-18",
                      [r("trade_suffix_match", 2, "base: <b>bold</b> [link](javascript:alert(1)) | pipe")],
                      [ev("site_status", "site", "javascript:alert(1)", "2026-12-18")]),
    ], "run_w51")
    # 2026-W51: one filing-first find with a related person on the public Form D
    s.upsert_signals(RADAR, [{
        "kind": "filing", "key": "cik:0000123456", "trade": "roofing", "score": 6, "origin": "filing",
        "first_seen": "2026-12-16", "last_seen": "2026-12-16", "form_d_filed_on": "2026-12-16",
        "score_version": "filing-1", "filter_version": "filing-1",
        "reasons": [r("form_d_new_issuer", 4, "new issuer: first Form D for this filer"),
                    r("trade_in_name", 2, "the filer's name holds the trade word 'roofing'")],
        "evidence": [ev("form_d", "edgar_form_d", "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000123456",
                        "2026-12-16", entity="Summit Roofing Holdings LLC", filed="2026-12-16", found_by="filing_first",
                        related_persons=[{"name": PERSON, "relationships": ["Executive Officer"]}])]}], "run_w51")
    # 2026-W51: an older name re-scored higher, another confirmed with proof
    clock.at = "2026-12-16T07:00:00+00:00"
    s.upsert_signals(RADAR, [domain_signal(
        "oldroofinggroup.com", "roofing", 7, "2026-12-08",
        [r("trade_suffix_match", 3, "base: trade word 'roofing' followed by 'group'"),
         r("name_shape", 1, "platform-shaped name: +1 'old' is a test cue"),
         r("form_d", 3, "Form D filed 2026-12-16 by Old Roofing Group LLC (full-name match)")],
        [ev("form_d", "edgar_form_d", "https://www.sec.gov/Archives/edgar/data/2/000000000226000002.txt", "2026-12-16",
            entity="Old Roofing Group LLC", filed="2026-12-16", match_kind="full_name", match_confidence="strong")],
        form_d_filed_on="2026-12-16")], "run_w51b")
    clock.at = "2026-12-18T12:00:00+00:00"
    s.record_outcome(signal_id(RADAR, "domain", "olddentalpartners.com"), "confirmed", "press release",
                     confirmed_on="2026-12-17", proof_url="https://news.example.com/dental-platform-launch")
    clock.at = "2026-12-22T08:00:00+00:00"
    write_ledger({
        "2026-12-07": "captured", "2026-12-08": "captured", "2026-12-09": "captured",
        "2026-12-14": "captured", "2026-12-15": "captured", "2026-12-16": ("gap", "HTTP 503 from the feed"),
        "2026-12-17": ("recovered", "timed out"), "2026-12-18": "captured", "2026-12-20": "captured",
    })
    return s


# -- the brief ------------------------------------------------------------------------------

def test_golden_brief_for_a_seeded_week(pinned):
    seed(pinned)
    r = service.weekly_brief(RADAR, week="2026-W51")
    assert r["ok"] and r["status"] == "ok", r["errors"]
    md = r["data"]["markdown"]
    if os.environ.get("GETEM_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(md, encoding="utf-8")
    assert md == GOLDEN.read_text(encoding="utf-8")
    # built twice, the same bytes
    assert service.weekly_brief(RADAR, week="2026-W51")["data"]["markdown"] == md
    d = r["data"]
    assert [i["key"] for i in d["new"]["items"]] == ["acmeplumbingholdings.com", "bobsroofinggroup.com", EVIL]
    assert d["new"]["total"] == 3 and d["filing_first"]["total"] == 1
    assert [c["key"] for c in d["changed"]] == ["oldroofinggroup.com", "olddentalpartners.com"]
    roof = d["changed"][0]
    assert roof["score"] == 7 and roof["score_change"] == {"from": 4, "to": 7, "direction": "raised", "on": "2026-12-16", "score_version": "test-score-1"}
    assert roof["form_d"]["filed_on"] == "2026-12-16" and roof["form_d"]["match_strength"] == "strong"
    dental = d["changed"][1]["outcome"]
    assert dental == {"outcome": "confirmed", "recorded_on": "2026-12-18", "confirmed_on": "2026-12-17",
                      "proof_url": "https://news.example.com/dental-platform-launch", "lead_days": 8}
    acme = d["new"]["items"][0]
    assert acme["name_shape"] == "platform" and acme["registered_on"] == "2026-12-13"
    assert acme["form_d"] == {"status": "filed", "filed_on": "2026-12-10", "match_kind": "full_name",
                              "match_strength": "strong", "entity": "Acme Plumbing Holdings LLC"}
    assert acme["not_checked"] == ["site"]
    assert d["new"]["items"][1]["form_d"]["status"] == "none found"
    trades = {t["trade"]: t for t in d["trades"]["rows"]}
    # roofing: 3 first seen in W51 (bobs, the crafted name, the filer) against 1 in W50
    assert trades["roofing"] == {"trade": "roofing", "count": 3, "previous_count": 1, "change": 2}
    assert trades["dental"]["change"] == -1 and d["trades"]["heating_up"] == ["roofing", "plumbing"]
    # the page passes the output scan and says it is not advice
    assert scan_output(md, financial=True) == [] and d["output_scan"] == []
    assert brief.NOT_ADVICE in md and "test-score-1" in md and "test-filter-1" in md


def test_coverage_line_shows_gaps_and_missing_days(pinned):
    seed(pinned)
    d = service.weekly_brief(RADAR, week="2026-W51")
    cov = d["data"]["coverage"]
    assert [x["status"] for x in cov["days"]] == ["captured", "captured", "gap", "recovered", "captured",
                                                  "not recorded", "captured"]
    assert cov["gaps"] == ["2026-12-16"] and cov["not_recorded"] == ["2026-12-19"] and not cov["complete"]
    first = d["data"]["markdown"].splitlines()[2]
    assert first.startswith("**Coverage 2026-W51** (2026-12-14 to 2026-12-20): 5 of 7 due feed day(s) captured "
                            "(1 recovered late); gaps: 2026-12-16; not recorded: 2026-12-19.")
    assert "This week is incomplete" in first
    assert "HTTP 503 from the feed" in d["data"]["markdown"]
    assert any("missing feed days: 2026-12-16, 2026-12-19" in w for w in d["warnings"])


def test_coverage_marks_days_not_due_yet(pinned, monkeypatch):
    monkeypatch.setattr(store_mod, "today", lambda: datetime.date(2026, 12, 17))   # a Thursday
    d = service.weekly_brief(RADAR)["data"]
    assert d["week"] == "2026-W51"   # default: the week of yesterday
    assert [x["status"] for x in d["coverage"]["days"]][3:] == ["not due"] * 4
    assert "not due yet: 2026-12-17, 2026-12-18, 2026-12-19, 2026-12-20" in d["markdown"]


def test_empty_week_is_an_honest_brief_not_an_error(pinned):
    r = service.weekly_brief(RADAR, week="2026-W51")
    assert r["ok"] and r["exit_code"] == 0
    md = r["data"]["markdown"]
    assert "## New names this week (0)" in md and "Nothing flagged" in md
    assert "0 of 7 due feed day(s) captured" in md
    assert "too few decided signals to show a rate (0 of 20)" in md
    assert "No signals with a trade in either week." in md and brief.NOT_ADVICE in md
    assert r["data"]["new"] == {"total": 0, "items": []} and r["data"]["changed"] == []


def test_too_small_sample_wording_and_the_rate_once_there_are_enough(pinned):
    s = Store()
    sigs = [domain_signal(f"n{i:02d}roofinggroup.com", "roofing", 5, "2026-12-15", []) for i in range(20)]
    s.upsert_signals(RADAR, sigs, "run")
    ids = [signal_id(RADAR, "domain", x["key"]) for x in sigs]
    for sid in ids[:15]:
        s.record_outcome(sid, "confirmed", confirmed_on="2026-12-20", proof_url="https://example.com/p")
    for sid in ids[15:19]:
        s.record_outcome(sid, "false")
    md = service.weekly_brief(RADAR, week="2026-W51")["data"]["markdown"]
    assert "- Hit rate: too few decided signals to show a rate (19 of 20)" in md
    assert "%" not in md.split("## Scoreboard")[1].split("##")[0]
    s.record_outcome(ids[19], "false")
    d = service.weekly_brief(RADAR, week="2026-W51")["data"]
    assert d["scoreboard"]["hit_rate"] == 0.75
    assert "- Hit rate: 75.0% (15 confirmed of 20 decided)" in d["markdown"]
    assert "median 5 day(s), range 5 to 5" in d["markdown"]


def test_week_argument_is_checked(pinned):
    for bad in ("2026-W60", "2026-51", "W51", "2027-W10", "1999-W01", "2026-W51; DROP TABLE"):
        r = service.weekly_brief(RADAR, week=bad)
        assert r["status"] == "usage" and r["exit_code"] == 2, bad
    assert service.weekly_brief(RADAR, week="2026-w51")["data"]["week"] == "2026-W51"
    assert service.weekly_brief(RADAR, top=0)["status"] == "usage"
    assert service.weekly_brief(RADAR, top="many")["status"] == "usage"
    assert service.weekly_brief("no-such-method")["status"] == "usage"


def test_crafted_names_cannot_inject_markdown_html_or_formulas(pinned):
    seed(pinned)
    md = service.weekly_brief(RADAR, week="2026-W51")["data"]["markdown"]
    # no raw HTML, no script link, no unescaped emphasis or link from the crafted name
    assert not re.search(r"(?<!\\)<", md)                      # every '<' is escaped: no raw HTML
    assert not re.search(r"(?<!\\)\]\((?!https?://)", md)        # every live link target is http(s)
    # every link in the page is http(s)
    for url in re.findall(r"\]\(([^)]*)\)", md):
        assert url.startswith(("https://", "http://")), url
    # every heading is one of ours; the crafted name's '#' is escaped
    for line in md.splitlines():
        if line.startswith("#"):
            assert re.match(r"#{1,3} (Weekly brief|New names|What changed|Filing-first|Trades heating|Scoreboard|"
                            r"Methods and limits|\d+\. )", line), line
    # table rows keep their column count: a '|' from data is escaped
    for line in md.splitlines():
        if line.startswith("| ") and "---" not in line:
            assert len(re.findall(r"(?<!\\)\|", line)) in (5, 7), line
    # the crafted name is shown, escaped, and a leading '=' is neutralised for spreadsheets
    assert "### 3. '=hyperlink\\(\"http://evil.example\"\\)\\<img src=x onerror=alert\\(1\\)\\>" in md
    assert "\\*\\*\\[x\\]\\(javascript:alert\\(1\\)\\)\\*\\*\\|\\#.com" in md
    # the crafted evidence link (javascript:) is shown as a source name only
    assert "site (no link)" in md


def test_md_escape_and_links_directly():
    assert brief.md(None) == brief.md("") == brief.md("   ") == "—"
    assert brief.md("=1+1") == "'=1+1" and brief.md("+x") == "'+x" and brief.md("@SUM(A1)") == "'@SUM\\(A1\\)"
    assert brief.md("-2") == "'-2" and brief.md("a-b") == "a-b"
    assert brief.md("a\nb\r\n# c\u202e d\u200b") == "a b \\# c d"
    assert brief.md("<script>") == "\\<script\\>" and brief.md("a|b") == "a\\|b" and brief.md("x&lt;") == "x\\&lt;"
    assert brief.safe_url("javascript:alert(1)") is None and brief.safe_url("ftp://x") is None
    assert brief.safe_url("https://a.example/x y") is None
    assert brief.safe_url("https://a.example/p(1)'\"<>|`") == "https://a.example/p%281%29%27%22%3C%3E%7C%60"
    assert brief.md_link("https://a.example/)](javascript:x)", "a") == "[a](https://a.example/%29%5D%28javascript:x%29)"


def test_related_persons_and_registrant_details_stay_out_by_default(pinned):
    seed(pinned)
    plain = service.weekly_brief(RADAR, week="2026-W51")
    blob = json.dumps(plain)
    assert PERSON not in blob and REGISTRANT_EMAIL not in blob and "Hidden Person" not in blob
    assert "Related-person names from public Form D filings are left out." in plain["data"]["markdown"]
    wide = service.weekly_brief(RADAR, week="2026-W51", include_people=True)
    assert f"{PERSON} \\(Executive Officer\\)" in wide["data"]["markdown"]
    assert REGISTRANT_EMAIL not in json.dumps(wide) and "Hidden Person" not in json.dumps(wide)
    assert any("related-person names" in w for w in wide["warnings"])
    # MCP cannot ask for them at all
    reply = mcp_call("weekly_brief", {"week": "2026-W51", "include_people": True})
    assert "error" in reply
    got = mcp_call("weekly_brief", {"week": "2026-W51"})["result"]["structuredContent"]
    assert PERSON not in json.dumps(got)


# -- CLI ------------------------------------------------------------------------------------

def test_cli_brief_scoreboard_and_exports(pinned, tmp_path, capsys):
    seed(pinned)
    out = tmp_path / "brief.md"
    assert cli_main(["brief", "--week", "2026-W51", "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == GOLDEN.read_text(encoding="utf-8")
    capsys.readouterr()
    assert cli_main(["brief", "--week", "2026-W51", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["week"] == "2026-W51"
    assert cli_main(["brief", "--week", "nope"]) == 2

    capsys.readouterr()
    assert cli_main(["scoreboard"]) == 0
    text = capsys.readouterr().out
    assert "too few decided signals to show a rate (1 of 20)" in text and "\\" not in text
    assert cli_main(["scoreboard", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == service.scoreboard(RADAR)["data"]

    # CSV export: the fixed layout, formulas neutralised
    f = tmp_path / "s.csv"
    assert cli_main(["signals", RADAR, "--export", "csv", "-o", str(f)]) == 0
    rows = list(csv.reader(io.StringIO(f.read_text(encoding="utf-8"))))
    assert tuple(rows[0]) == service.SIGNAL_CSV_COLUMNS and len(rows) == 7
    evil = next(x for x in rows[1:] if "hyperlink" in x[3])
    assert evil[3].startswith("'=")
    # JSON export: {layout_version, fields, signals} with exactly the fields, in order
    j = tmp_path / "s.json"
    assert cli_main(["signals", RADAR, "--export", "json", "-o", str(j)]) == 0
    doc = json.loads(j.read_text(encoding="utf-8"))
    assert doc["layout_version"] == service.EXPORT_LAYOUT_VERSION and tuple(doc["fields"]) == service.SIGNAL_JSON_FIELDS
    assert len(doc["signals"]) == 6 and all(tuple(s) == service.SIGNAL_JSON_FIELDS for s in doc["signals"])
    capsys.readouterr()
    assert cli_main(["signals", RADAR, "--export", "csv", "--limit", "1"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 2
    assert cli_main(["signals", RADAR, "-o", str(j)]) == 2


# -- API ------------------------------------------------------------------------------------

def test_api_brief_scoreboard_ledger_export_and_history(pinned, client):  # noqa: F811
    seed(pinned)
    status, r = client.get("/api/brief?week=2026-W51")
    assert status == 200 and r["data"] == service.weekly_brief(RADAR, week="2026-W51")["data"]
    status, headers, body = client.request("GET", "/api/brief?week=2026-W51&format=md")
    assert status == 200 and headers["content-type"].startswith("text/markdown")
    assert headers["content-disposition"] == 'attachment; filename="getem-brief-2026-W51.md"'
    assert body.decode("utf-8") == GOLDEN.read_text(encoding="utf-8")
    assert client.get("/api/brief?week=2026-W99")[0] == 422
    assert client.get("/api/brief?format=html")[0] == 422
    assert client.get("/api/brief?top=0")[0] == 422
    assert PERSON not in json.dumps(client.get("/api/brief?week=2026-W51")[1])
    assert PERSON in json.dumps(client.get("/api/brief?week=2026-W51&people=1")[1])
    assert client.get("/api/brief", token=False)[0] == 401

    status, r = client.get("/api/scoreboard")
    assert status == 200 and r["data"] == service.scoreboard(RADAR)["data"]
    status, r = client.get("/api/ledger")
    assert status == 200 and r["data"]["method"] == RADAR and isinstance(r["data"]["days"], list)
    assert client.get("/api/ledger?lookback=99")[0] == 422

    status, r = client.get(f"/api/signals/export?method={RADAR}")
    assert status == 200 and r["data"]["layout_version"] == service.EXPORT_LAYOUT_VERSION
    assert len(r["data"]["signals"]) == 6
    status, headers, body = client.request("GET", f"/api/signals/export?method={RADAR}&format=csv")
    assert status == 200 and headers["content-type"].startswith("text/csv")
    assert body.decode().splitlines()[0] == ",".join(service.SIGNAL_CSV_COLUMNS)
    assert client.get("/api/signals/export?format=xml")[0] == 422

    sid = signal_id(RADAR, "domain", "oldroofinggroup.com")
    status, r = client.get(f"/api/signals/{sid}/history")
    assert status == 200 and [x["score"] for x in r["data"]["scores"]] == [4, 7]
    assert client.get("/api/signals/sig_0000000000000000/history")[0] == 404


def test_api_outcome_takes_date_and_proof(pinned, client):  # noqa: F811
    seed(pinned)
    sid = signal_id(RADAR, "domain", "acmeplumbingholdings.com")
    status, r = client.post("/api/outcome", {"signal_id": sid, "outcome": "confirmed", "confirmed_on": "2026-12-21",
                                             "proof_url": "https://news.example.com/acme"})
    assert status == 200 and r["data"]["confirmed_on"] == "2026-12-21" and r["data"]["lead_days"] == 6
    assert r["data"]["proof_url"] == "https://news.example.com/acme" and r["data"]["unproven"] is False
    assert client.post("/api/outcome", {"signal_id": sid, "outcome": "confirmed",
                                        "proof_url": "javascript:alert(1)"})[0] == 422
    assert client.post("/api/outcome", {"signal_id": sid, "outcome": "confirmed", "confirmed_on": "2030-01-01"})[0] == 422
    assert client.post("/api/outcome", {"signal_id": sid, "outcome": "false", "confirmed_on": "2026-12-20"})[0] == 422
    assert client.post("/api/outcome", {"signal_id": sid, "outcome": "false", "confirmed_on": 5})[0] == 422
    assert client.post("/api/outcome", {"signal_id": sid, "outcome": "false", "extra": 1})[0] == 422
    # a browser session needs its CSRF token for the write
    cookie = client.login()
    status, _ = client.post("/api/outcome", {"signal_id": sid, "outcome": "false"}, token=False, headers={"Cookie": cookie})
    assert status == 403


def test_api_recheck_and_replay_fit_the_auth_model(pinned, client):  # noqa: F811
    assert client.post("/api/recheck", {"offline": True}, token=False)[0] == 401
    status, r = client.post("/api/recheck", {"offline": True, "limit": 5})
    assert status == 200 and r["data"]["method"] == RADAR
    assert client.post("/api/recheck", {"limit": 0})[0] == 422
    assert client.post("/api/recheck", {"limit": True})[0] == 422
    assert client.post("/api/replay", {"source": "all"}, token=False)[0] == 401
    # a file path is never taken over HTTP
    for src in ("/etc/passwd", "../x.txt", "fixtures/rollup-radar/nrd-2026-12-17-sample.txt", "2026-12-17;x"):
        assert client.post("/api/replay", {"source": src})[0] == 422, src
    status, r = client.post("/api/replay", {"source": "2026-12-17", "dry_run": True})
    assert status == 422 and "no kept feed day" in r["errors"][0]
    assert client.post("/api/replay", {"source": "all", "provider": "anthropic"}, headers={"X-Getem-Surface": "web"})[0] == 422


def test_api_replay_of_a_kept_day(pinned, client):  # noqa: F811
    day = "2026-12-17"
    names = (Path(service.__file__).parent / "data" / "nrd-2026-12-17-sample.txt").read_text(encoding="utf-8")
    rollup.feed_archive_dir().mkdir(parents=True, exist_ok=True)
    with gzip.open(rollup.archive_file(day), "wt", encoding="utf-8") as f:
        f.write(names)
    status, r = client.post("/api/replay", {"source": day, "dry_run": True})
    assert status == 200 and r["ok"], r["errors"]
    assert r["data"]["replay"]["days"][0]["feed_date"] == day


# -- MCP ------------------------------------------------------------------------------------

def test_mcp_tools_for_brief_scoreboard_and_ledger(pinned):
    seed(pinned)
    tools = {t["name"]: t for t in mcp_server.tool_list()}
    for name in ("weekly_brief", "scoreboard", "feed_ledger"):
        assert tools[name]["annotations"]["readOnlyHint"] is True and tools[name]["annotations"]["openWorldHint"] is False
    assert "include_people" not in tools["weekly_brief"]["inputSchema"]["properties"]
    r = mcp_call("feed_ledger")["result"]
    assert r["structuredContent"]["data"]["method"] == RADAR
    assert "error" in mcp_call("weekly_brief", {"top": 500})


# -- the same answer on every surface ----------------------------------------------------------

def test_brief_and_scoreboard_are_the_same_on_every_surface(pinned, client, capsys):  # noqa: F811
    seed(pinned)
    direct = service.weekly_brief(RADAR, week="2026-W51", top=2)
    capsys.readouterr()
    assert cli_main(["brief", RADAR, "--week", "2026-W51", "--top", "2", "--format", "json"]) == 0
    over_cli = json.loads(capsys.readouterr().out)
    _, over_api = client.get(f"/api/brief?method={RADAR}&week=2026-W51&top=2")
    over_mcp = mcp_call("weekly_brief", {"method": RADAR, "week": "2026-W51", "top": 2})["result"]["structuredContent"]
    assert over_cli == over_api["data"] == over_mcp["data"] == direct["data"]
    assert (over_api["status"], over_api["warnings"]) == (over_mcp["status"], over_mcp["warnings"]) \
        == (direct["status"], direct["warnings"])
    assert len(direct["data"]["new"]["items"]) == 2

    sb = service.scoreboard(RADAR)
    capsys.readouterr()
    assert cli_main(["scoreboard", RADAR, "--json"]) == 0
    sb_cli = json.loads(capsys.readouterr().out)
    _, sb_api = client.get(f"/api/scoreboard?method={RADAR}")
    sb_mcp = mcp_call("scoreboard", {"method": RADAR})["result"]["structuredContent"]
    assert sb_cli == sb_api["data"] == sb_mcp["data"] == sb["data"]
    assert sb["data"]["sample_too_small"] is True and sb["data"]["hit_rate"] is None

    led = service.feed_ledger(RADAR)
    _, led_api = client.get(f"/api/ledger?method={RADAR}")
    led_mcp = mcp_call("feed_ledger", {"method": RADAR})["result"]["structuredContent"]
    assert led_api["data"]["days"] == led_mcp["data"]["days"] == led["data"]["days"]


# -- web ------------------------------------------------------------------------------------

def test_web_pages_for_brief_scoreboard_and_signal(client):  # noqa: F811
    for path, facet in (("/brief", "brief"), ("/scoreboard", "scoreboard"), ("/signals/sig_abc", "signal")):
        assert facets.facet_for(path)["id"] == facet
        status, headers, body = client.page(path)
        assert status == 200 and headers["content-type"].startswith("text/html"), path
    nav = [f["id"] for f in facets.FACETS if f["nav"] and f["group"] == "Radar"]
    assert nav == ["radar", "brief", "scoreboard"]
    js = {p.name: p.read_text(encoding="utf-8") for p in STATIC_DIR.glob("*.js")}
    # the views only talk to the JSON API
    assert '"/api/brief"' in js["view-brief.js"] and "markdown(d.markdown)" in js["view-brief.js"]
    assert '"/api/scoreboard"' in js["view-scoreboard.js"]
    assert "/api/outcome" in js["view-signal.js"] and "confirmed_on" in js["view-signal.js"] and "proof_url" in js["view-signal.js"]
    assert "/api/ledger" in js["radar-gaps.js"] and "gapsBlock(method)" in js["view-radar.js"]
    for name in ("view-brief.js", "view-scoreboard.js", "view-signal.js", "radar-gaps.js"):
        assert "innerHTML" not in js[name] and "fetch(" not in js[name], name
    # the Markdown renderer understands backslash escapes, so escaped names read as plain text
    assert "m[8]" in js["markdown.js"]


NODE_RENDER = r"""
class Node { constructor(tag) { this.tag = tag; this.kids = []; this.attrs = {}; }
  append(...c) { this.kids.push(...c); } setAttribute(k, v) { this.attrs[k] = v; }
  set textContent(t) { this.kids = [String(t)]; } set className(c) { this.attrs.class = c; } addEventListener() {} }
globalThis.Node = Node;
globalThis.document = { createElement: (t) => new Node(t), createTextNode: (t) => String(t), querySelector: () => null };
const { markdown } = await import("./markdown.mjs");
const fs = await import("fs");
const tags = new Set(), links = [], text = [];
function walk(n) { if (typeof n === "string") { text.push(n); return; } tags.add(n.tag);
  if (n.tag === "a") links.push(n.attrs.href); n.kids.forEach(walk); }
walk(markdown(fs.readFileSync(process.argv[2], "utf8")));
console.log(JSON.stringify({ tags: [...tags].sort(), links, text: text.join("") }));
"""


def test_web_renderer_shows_crafted_names_as_plain_text(pinned, tmp_path):
    """Render the brief with the page's own markdown.js (under a tiny DOM stand-in): the crafted
    name comes out as literal text, no element but the renderer's own, links http(s) only."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    seed(pinned)
    md = service.weekly_brief(RADAR, week="2026-W51")["data"]["markdown"]
    src = (STATIC_DIR / "markdown.js").read_text(encoding="utf-8").replace('"/static/core.js"', '"./core.mjs"')
    (tmp_path / "markdown.mjs").write_text(src, encoding="utf-8")
    (tmp_path / "core.mjs").write_text((STATIC_DIR / "core.js").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "render.mjs").write_text(NODE_RENDER, encoding="utf-8")
    (tmp_path / "brief.md").write_text(md, encoding="utf-8")
    out = subprocess.run([node, str(tmp_path / "render.mjs"), str(tmp_path / "brief.md")], cwd=tmp_path,
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert set(got["tags"]) <= {"div", "h2", "h3", "h4", "p", "ul", "li", "strong", "a", "table", "thead", "tbody",
                                "tr", "th", "td", "code", "em", "pre"}
    assert "img" not in got["tags"] and "b" not in got["tags"]
    assert got["links"] and all(u.startswith(("https://", "http://")) for u in got["links"])
    assert EVIL.replace("=", "'=", 1) in got["text"]          # shown literally, formula-neutralised
    assert "<b>bold</b> [link](javascript:alert(1)) | pipe" in got["text"]
