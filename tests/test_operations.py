"""Whole-system operation over time, and process-level robustness, for the Roll-Up Radar.

Review finding 19: "None cover a missed day, a killed run or failing sources." This file
runs getem the way an owner does, day after day, against fake loopback servers for every
live source (WhoisDS feed, Verisign RDAP, the sites themselves, Cert Spotter, SEC EDGAR
full-text search and the filings' XML). Clocks are pinned; nothing reads the wall clock
for a date that matters, and nothing leaves loopback (conftest guards that).

  1. two weeks in the life: daily runs, a feed outage that is caught up, a day lost for
     good, a day with RDAP and EDGAR down, a Form D found later by the re-check, outcomes
     with proof and lead time, and a replay of the whole archive after a keyword change
  2. real processes killed with SIGKILL at several points, two jobs started at once, and a
     full disk / read-only GETEM_HOME
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import types
import urllib.parse
import zipfile
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

import getem.connectors as con
import getem.connectors.rollup as rollup
import getem.core.http as http_mod
from getem import formd, radar_ops, service
from getem.cli import main
from getem.core.env import home
from getem.methods import _rollup as R
from getem.store import Store, iso_week

ROOT = Path(__file__).resolve().parents[1]
RADAR = "pe-rollup-radar"
CONTACT = "Pat Example pat.example@example.org"


def nrd_zip(names):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("domain-names.txt", "\n".join(names) + "\n")
    return buf.getvalue()


def rdap_doc(domain, registered):
    """An RDAP answer in the shape of RFC 9083, registrant redacted (RFC 9537)."""
    return {
        "objectClassName": "domain", "ldhName": domain.upper(), "rdapConformance": ["rdap_level_0", "redacted"],
        "status": ["client transfer prohibited"],
        "entities": [
            {"objectClassName": "entity", "roles": ["registrar"],
             "publicIds": [{"type": "IANA Registrar ID", "identifier": "9999"}],
             "vcardArray": ["vcard", [["version", {}, "text", "4.0"], ["fn", {}, "text", "Example Registrar, LLC"]]]},
            {"objectClassName": "entity", "roles": ["registrant"],
             "vcardArray": ["vcard", [["version", {}, "text", "4.0"], ["fn", {}, "text", ""]]]},
        ],
        "events": [{"eventAction": "registration", "eventDate": f"{registered}T10:00:00Z"},
                   {"eventAction": "expiration", "eventDate": f"{int(registered[:4]) + 1}{registered[4:]}T10:00:00Z"}],
        "redacted": [{"name": {"type": "Registrant Name"}, "prePath": "$.entities[?(@.roles[0]=='registrant')]."
                      "vcardArray[1][?(@[0]=='fn')][3]", "method": "emptyValue"}],
        "nameservers": [{"objectClassName": "nameserver", "ldhName": "NS1.EXAMPLE-DNS.NET"}],
    }


class World:
    """Every live source the radar talks to, on one loopback port, with a simulated date.

    /nrd/<base64 of 'YYYY-MM-DD.zip'>/nrd   WhoisDS daily list
    /rdap/<domain>                          Verisign RDAP
    /site/<domain>                          the name's own web site
    /cert                                   Cert Spotter issuances
    /fts                                    EDGAR full-text search (only filings made by 'today')
    /sec/Archives/...                       a filing's primary_doc.xml
    """

    def __init__(self):
        self.today = date(2026, 11, 1)
        self.days: dict[str, list[str]] = {}       # feed day -> names published
        self.down: set[str] = set()                # 'nrd', 'rdap', 'edgar': answer 503
        self.registered: dict[str, str] = {}       # domain -> registration day
        self.filings: list[dict] = []              # {entity, filed, cik, adsh, location, amount}
        self.hits: list[tuple[str, str]] = []      # (route, detail) in arrival order
        self.lock = threading.Lock()
        self.feed_delay = 0.0                      # seconds before a feed answer starts
        self.stall = threading.Event()             # set: a feed download sends half its bytes, then hangs
        self.stalled = threading.Event()           # set by the server once a download hangs
        self.release = threading.Event()
        world = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                u = urllib.parse.urlsplit(self.path)
                parts = u.path.strip("/").split("/")
                route = parts[0]
                q = dict(urllib.parse.parse_qsl(u.query))
                with world.lock:
                    detail = parts[1] if len(parts) > 1 else q.get("q", q.get("domain", ""))
                    if route == "nrd":
                        try:
                            detail = base64.b64decode(urllib.parse.unquote(parts[1])).decode()[:-4]
                        except Exception:
                            detail = "?"
                    world.hits.append((route, detail))
                    status, ctype, body = world.answer(route, parts, q, detail)
                if route == "nrd" and world.feed_delay:
                    time.sleep(world.feed_delay)
                if route == "nrd" and status == 200 and world.stall.is_set():
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body[: len(body) // 2])
                    self.wfile.flush()
                    world.stalled.set()
                    world.release.wait(30)
                    return
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def answer(self, route, parts, q, detail):
        js = "application/json"
        if route == "nrd":
            if "nrd" in self.down:
                return 503, "text/html", b"<html><body>Service Temporarily Unavailable</body></html>"
            if detail in self.days and detail < self.today.isoformat():
                return 200, "application/zip", nrd_zip(self.days[detail])
            # like the real site: a web page with status 200, not a zip, for a day it does not hold
            return 200, "text/html", b"<html><body>No file for this date</body></html>"
        if route == "rdap":
            if "rdap" in self.down:
                return 503, js, b'{"errorCode": 503, "title": "Service Unavailable"}'
            d = parts[1].lower()
            if d not in self.registered:
                return 404, "application/rdap+json", b'{"errorCode": 404, "title": "Not Found"}'
            return 200, "application/rdap+json", json.dumps(rdap_doc(d, self.registered[d])).encode()
        if route == "site":
            d = parts[1].lower()
            page = f"<html><head><title>{d}</title></head><body>Welcome to {d}</body></html>"
            return 200, "text/html", page.encode()
        if route == "cert":
            return 200, js, b"[]"
        if route == "fts":
            if "edgar" in self.down:
                return 503, js, b'{"message": "Service Unavailable"}'
            phrases = [p.lower() for p in re.findall(r'"([^"]+)"', q.get("q", ""))]
            lo, hi = q.get("startdt", "0000"), min(q.get("enddt", "9999"), self.today.isoformat())
            hits = []
            for f in self.filings:
                if lo <= f["filed"] <= hi and any(p in f["entity"].lower() for p in phrases):
                    hits.append({"_index": "edgar_file", "_id": f"{f['adsh']}:primary_doc.xml", "_score": 5.0,
                                 "_source": {"ciks": [f["cik"]], "display_names": [f"{f['entity']}  (CIK {f['cik']})"],
                                             "form": "D", "root_forms": ["D"], "file_type": "D",
                                             "file_date": f["filed"], "adsh": f["adsh"],
                                             "biz_locations": [f["location"]], "inc_states": ["DE"]}})
            doc = {"took": 3, "timed_out": False,
                   "hits": {"total": {"value": len(hits), "relation": "eq"}, "max_score": 5.0, "hits": hits}}
            return 200, js, json.dumps(doc).encode()
        if route == "sec":
            if "edgar" in self.down:
                return 503, "text/html", b"<html>Service Unavailable</html>"
            for f in self.filings:
                if f["adsh"].replace("-", "") in parts:
                    xml = (f"<?xml version=\"1.0\"?><edgarSubmission><primaryIssuer><entityName>{f['entity']}"
                           "</entityName></primaryIssuer><offeringData><offeringSalesAmounts><totalOfferingAmount>"
                           f"{f['amount']}</totalOfferingAmount><totalAmountSold>0</totalAmountSold>"
                           "</offeringSalesAmounts></offeringData></edgarSubmission>")
                    return 200, "application/xml", xml.encode()
            return 404, "text/html", b"<html>Not Found</html>"
        return 404, "text/plain", b"no such route"

    def count(self, route, detail=None):
        with self.lock:
            return sum(1 for r, d in self.hits if r == route and (detail is None or d == detail))

    def close(self):
        self.release.set()
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def world(monkeypatch, allow_local):
    w = World()
    allow_local(w.port, hosts=("127.0.0.1",))
    monkeypatch.setenv("GETEM_NRD_URL", w.base + "/nrd/{token}/nrd")
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    monkeypatch.setattr(rollup, "RDAP_URL", w.base + "/rdap/{domain}")
    monkeypatch.setattr(rollup, "CERTSPOTTER_URL", w.base + "/cert")
    monkeypatch.setattr(rollup, "EDGAR_FTS_URL", w.base + "/fts")
    real_request, real_probe = rollup.request, rollup.probe

    def request(url, **kw):    # the filings' own XML lives on www.sec.gov: send it to the fake
        if url.startswith("https://www.sec.gov/"):
            url = w.base + "/sec/" + url[len("https://www.sec.gov/"):]
        return real_request(url, **kw)

    def probe(url, **kw):      # https://<name>/ -> the fake site, reported under the name's own URL
        host = urllib.parse.urlsplit(url).hostname or ""
        if url.startswith("http://"):
            return {"url": url, "status": None, "final_url": None, "content_type": None, "snippet": None,
                    "error": "ConnectionRefusedError: refused"}
        out = real_probe(f"{w.base}/site/{host}", **kw)
        return {**out, "url": url, "final_url": url if out.get("status") is not None else None}

    monkeypatch.setattr(rollup, "request", request)
    monkeypatch.setattr(rollup, "probe", probe)
    monkeypatch.setattr(rollup, "_sleep", lambda s: None)          # politeness pauses: recorded nowhere, waited never
    monkeypatch.setattr(rollup, "_last_call", {})
    monkeypatch.setattr(http_mod, "time", types.SimpleNamespace(   # retry back-off of the shared client
        sleep=lambda s: None, time=time.time, monotonic=time.monotonic))
    monkeypatch.setattr(con._cache, "_enabled", False)              # every day asks the sources again
    monkeypatch.setattr(radar_ops, "_today", lambda: w.today)
    monkeypatch.setattr(formd, "_today", lambda: w.today)
    yield w
    w.close()


# ================================================================================================
# 1. Two weeks in the life
# ================================================================================================

F0 = date(2026, 11, 1)      # feed day k is F0 + k days: F(1) = Monday 2026-11-02 (ISO week 45)


def F(k):
    return (F0 + timedelta(days=k)).isoformat()


# Flagged platform-shaped names, one or two a day, plus a near miss and a plain name.
DAILY = {
    1: ["keystonehvacholdings.com", "delta-plumbing.com", "oak-plain-shop.com"],
    2: ["northstarroofinggroup.com", "ridgepestalliance.com", "cedar-plain-shop.com"],
    3: ["summitplumbingpartners.com", "maple-plain-shop.com"],
    4: ["harborpoolpartners.com", "pine-plain-shop.com"],
    5: ["beaconsignagepartners.com", "meridianelectricalpartners.com", "birch-plain-shop.com"],
    6: ["prairieroofingbrands.com", "elm-plain-shop.com"],
    7: ["beaconlocksmithpartners.com", "ash-plain-shop.com"],
    # 8: never published (lost for good)
    9: ["crestlinegaragedoorgroup.com", "fir-plain-shop.com"],
    10: ["northstarroofinggroup.com", "granitewindowgroup.com", "yew-plain-shop.com"],   # re-listed name
    11: ["bluelinechimneypartners.com", "gum-plain-shop.com"],
    12: ["apexsnowremovalgroup.com", "ivy-plain-shop.com"],
    13: ["ridgeirrigationgroup.com", "box-plain-shop.com"],
    14: ["summitirrigationpartners.com", "bay-plain-shop.com"],
}


def ledger_days():
    return json.loads((home() / "feeds" / "nrd" / "ledger.json").read_text())["days"]


def sig(domain):
    rows = [s for s in Store().search_signals(RADAR, limit=1000) if s["key"] == domain]
    return rows[0] if rows else None


def test_two_weeks_in_the_life(world, monkeypatch, capsys):
    for k, names in DAILY.items():
        world.days[F(k)] = names
        for d in names:
            world.registered.setdefault(d, F(k - 1))
    world.filings += [
        {"entity": "Northstar Roofing Group LLC", "filed": (F0 - timedelta(days=40)).isoformat(),
         "cik": "0009000001", "adsh": "0009000001-26-000001", "location": "Denver, CO", "amount": 12000000},
        {"entity": "Summit Plumbing Partners LLC", "filed": F(7),            # filed after the name was first seen
         "cik": "0009000002", "adsh": "0009000002-26-000001", "location": "Austin, TX", "amount": 8000000},
    ]
    monkeypatch.setenv("GETEM_NRD_LOOKBACK_DAYS", "3")
    assert service.set_watch_input(RADAR, {"acknowledge_not_advice": True, "source": "feed", "check_limit": 10,
                                           "filing_first": "off"})["ok"]
    cli_days = {2, 4, 7, 9, 12, 14}
    runs, rechecks, snap = {}, {}, {}

    for k in range(1, 15):
        world.down = {"nrd"} if k in (4, 5) else {"rdap", "edgar"} if k == 10 else set()
        world.today = date.fromisoformat(F(k)) + timedelta(days=1)     # the job runs the morning after feed day k
        if k in cli_days:
            code = main(["watch", RADAR, "--provider", "mock"])
            out = capsys.readouterr()
            assert "Traceback" not in out.out + out.err
            runs[k] = {"exit_code": code}
        else:
            runs[k] = service.watch(RADAR, provider="mock")
        rechecks[k] = service.recheck_form_d(RADAR)
        snap[k] = {s["key"]: s for s in Store().search_signals(RADAR, limit=1000)}

    # -- the daily job's verdicts: a gap is never 'ok'; it is ok again once nothing in the window is missing
    codes = {k: r["exit_code"] for k, r in runs.items()}
    assert codes == {1: 0, 2: 0, 3: 0, 4: 5, 5: 5, 6: 0, 7: 0, 8: 5, 9: 5, 10: 5, 11: 0, 12: 0, 13: 0, 14: 0}, codes
    assert runs[6]["data"]["catch_up"]["caught_up"] == [F(4), F(5)]
    assert [d["feed_date"] for d in runs[6]["data"]["catch_up"]["days"]] == [F(4), F(5), F(6)]
    assert any(w.startswith("CAUGHT UP: 2 missed feed day(s)") for w in runs[6]["warnings"])
    assert runs[11]["data"]["catch_up"]["older_gaps"] == 1 and not runs[11]["data"]["catch_up"]["gaps_in_window"]

    # -- each published day downloaded exactly once; the outage and the lost day were asked politely, then left
    for k in DAILY:
        want = {4: 2 + 2 + 1, 5: 2 + 1}.get(k, 1)      # a 503 is retried once per attempt, then the good download
        assert world.count("nrd", F(k)) == want, (k, world.count("nrd", F(k)))
    assert world.count("nrd", F(8)) == 3              # tried on days 8, 9 and 10, then outside the window

    # -- the ledger: recovered outage, one permanent gap, every other day captured with its run
    led = ledger_days()
    assert sorted(led) == [F(k) for k in range(1, 15)]
    assert {d: e["status"] for d, e in led.items() if e["status"] != "captured"} == {
        F(4): "recovered", F(5): "recovered", F(8): "gap"}
    assert (led[F(4)]["attempts"], led[F(5)]["attempts"], led[F(8)]["attempts"]) == (3, 2, 3)
    assert "503" in led[F(4)]["gap_reason"] and "zip" in led[F(8)]["reason"]
    assert all(e.get("run_id") for d, e in led.items() if d != F(8))
    assert rollup.archived_days() == [F(k) for k in DAILY] and rollup.verify_archive() == []
    code = main(["watch", RADAR, "--gaps", "--json"])
    view = json.loads(capsys.readouterr().out)
    gaps_view = view.get("data", view)
    assert code == 0 and gaps_view["gaps"] == [F(8)] and gaps_view["gaps_in_window"] == []

    # -- the day RDAP and EDGAR were down: partial, said out loud, nothing lowered or dropped
    ev10 = next(s for s in runs[10]["data"]["result"]["steps"] if s["name"] == "evidence")["output"]
    assert set(ev10["sources_down"]) >= {"rdap_lookup", "edgar_form_d"} and ev10["status"] == "degraded"
    assert runs[10]["status"] == "partial" and rechecks[10]["status"] == "partial"
    assert rechecks[10]["data"]["checked"] == 0 and "edgar_form_d" in rechecks[10]["data"]["sources_down"]
    north2, north10 = snap[2]["northstarroofinggroup.com"], snap[10]["northstarroofinggroup.com"]
    assert north10["score"] == north2["score"] >= 7
    assert north10["first_seen"] == F(2) and north10["last_seen"] == F(10)
    assert north10["registered_on"] == north2["registered_on"] == F(1)
    assert north10["form_d_filed_on"] == north2["form_d_filed_on"]
    facts = {e["fact"] for e in north10["evidence"]}
    assert {"registration", "form_d", "site_status"} <= facts
    granite = snap[10]["granitewindowgroup.com"]                 # first seen on the bad day: missing, not invented
    assert granite["registered_on"] is None and granite.get("form_d_filed_on") is None
    unchecked = {r["factor"] for r in granite["reasons"] if not r["checked"]}
    assert {"registration", "form_d"} <= unchecked, granite["reasons"]
    assert any("503" in r["detail"] for r in granite["reasons"] if r["factor"] == "form_d")

    # -- the Form D filed on F(7) is found by the re-check that runs that day (job of feed day 6), not before
    summit = "summitplumbingpartners.com"
    assert all(snap[k][summit]["form_d_filed_on"] is None for k in (3, 4, 5))
    found_on = [k for k in rechecks if summit in {u["key"] for u in rechecks[k]["data"]["updated"]}]
    assert found_on == [6]
    s7 = snap[6][summit]
    assert s7["form_d_filed_on"] == F(7) and s7["first_seen"] == F(3) and s7["score"] > snap[5][summit]["score"]
    rc_ev = [e for e in s7["evidence"] if e["fact"] == "form_d"]
    assert rc_ev and rc_ev[0]["data"].get("found_by") == "recheck"
    assert snap[14][summit]["form_d_filed_on"] == F(7)               # later re-checks find it again, add nothing

    # -- outcomes with proof and lead time, through the CLI and the service
    north_id, summit_id = north10["signal_id"], s7["signal_id"]
    announced = (date.fromisoformat(F(14)) + timedelta(days=3)).isoformat()
    assert main(["outcome", north_id, "confirmed", "--date", announced,
                 "--proof", "https://news.example.org/northstar-roofing-platform", "--note", "platform announced"]) == 0
    capsys.readouterr()
    r = service.record_outcome(summit_id, "false", "single owner, no sponsor", proof_url="https://example.org/summit")
    assert r["ok"] and r["data"]["outcome"] == "false"
    lead = (date.fromisoformat(announced) - date.fromisoformat(F(2))).days
    assert Store().get_signal(north_id)["lead_days"] == lead == 15

    # -- replay of the whole archive after the keyword list and its versions change
    before = {s["key"]: s for s in Store().search_signals(RADAR, limit=1000)}
    runs_before = len(Store().list_runs(RADAR, limit=1000))
    monkeypatch.setattr(R, "DEFAULT_TRADES", {**R.DEFAULT_TRADES, "signage": ("signage",)})
    monkeypatch.setattr(R, "FILTER_VERSION", "test-filter-2")
    monkeypatch.setattr(R, "SCORE_VERSION", "test-score-2")
    world.hits.clear()
    rep = service.replay(RADAR, "all", provider="mock")
    assert rep["status"] in ("ok", "partial") and rep["exit_code"] in (0, 5), rep["errors"]
    assert [d["feed_date"] for d in rep["data"]["replay"]["days"]] == [F(k) for k in DAILY]
    assert all(d["replayed"] and d["run_id"] for d in rep["data"]["replay"]["days"])
    assert world.hits == []                                       # a replay is offline: nothing was asked
    assert len(Store().list_runs(RADAR, limit=1000)) == runs_before + len(DAILY)

    after = {s["key"]: s for s in Store().search_signals(RADAR, limit=1000)}
    assert set(after) == set(before) | {"beaconsignagepartners.com"}       # the one name the new keyword lets in
    new = after["beaconsignagepartners.com"]
    assert (new["trade"], new["first_seen"], new["filter_version"], new["origin"]) == ("signage", F(5), "test-filter-2", "domain")
    for key, old in before.items():
        cur = after[key]
        assert cur["first_seen"] == old["first_seen"], key                 # first_seen never moves on a replay
        assert cur["score_version"] == "test-score-2" and cur["filter_version"] == "test-filter-2", key
        assert cur["score"] >= old["score"], (key, old["score"], cur["score"])   # offline replay lowers nothing
        assert cur["outcome"] == old["outcome"] and cur["lead_days"] == old["lead_days"], key
        hist = service.signal_history(cur["signal_id"])["data"]["scores"]
        versions = [h["score_version"] for h in hist]
        assert versions[0] == old["score_version"] and versions[-1] == "test-score-2", (key, versions)
    assert after["northstarroofinggroup.com"]["form_d_filed_on"] == before["northstarroofinggroup.com"]["form_d_filed_on"]
    assert after[summit]["form_d_filed_on"] == F(7)

    # -- weekly counts: one count per signal, in the week it was first seen, before and after the replay
    def expected(signals):
        out = {}
        for s in signals.values():
            k = (s["trade"], iso_week(s["first_seen"]))
            out[k] = out.get(k, 0) + 1
        return out
    hist = service.history(RADAR, weeks=52)["data"]
    trend = {(r["trade"], r["iso_week"]): r["count"] for r in hist["trade_trend"]}
    assert trend == expected(after)
    assert sum(trend.values()) == len(after) == len(before) + 1
    assert {r["iso_week"] for r in hist["trade_change"]} == {iso_week(F(14))}
    roofing = next(r for r in hist["trade_change"] if r["trade"] == "roofing")
    assert (roofing["count"], roofing["previous_count"], roofing["change"]) == (0, 2, -2)  # northstar + prairie in week 45

    # -- the scoreboard tells the truth about a small sample
    sb = service.scoreboard(RADAR)["data"]
    assert (sb["total"], sb["confirmed"], sb["false"], sb["decided"], sb["pending"]) == (
        len(after), 1, 1, 2, len(after) - 2)
    assert sb["hit_rate"] is None and sb["sample_too_small"] and sb["confirmed_unproven"] == 0
    assert sb["lead_days"] == {"n": 1, "median": 15, "min": 15, "max": 15}
    assert [(g["score_version"], g["origin"], g["total"]) for g in sb["by_version"]] == [
        ("test-score-2", "domain", len(after))]


# ================================================================================================
# 2. Real processes: killed with SIGKILL, started twice at once, a full disk, a read-only home
# ================================================================================================

TODAY = date(2026, 12, 10)          # the child processes' pinned clock; feed day = 2026-12-09
DAY = (TODAY - timedelta(days=1)).isoformat()
DAY_NAMES = ["northstarroofinggroup.com", "keystonehvacholdings.com", "delta-plumbing.com", "oak-plain-shop.com"]

# The child runs the real CLI. It only pins the date and, when asked, stops dead at one point
# (writing the kept list, the store transaction, the ledger) so the parent can SIGKILL it there.
DRIVER = textwrap.dedent('''
    import os, sys, time
    from datetime import date
    sys.path.insert(0, os.environ["OPS_ROOT"])
    import urllib.parse
    import getem.core.http as http
    real_open = http._urlopen
    def loopback_only(req, *a, **k):      # same guard as conftest: a child never leaves loopback either
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if urllib.parse.urlsplit(url).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise http.HTTPError("test child: only loopback is allowed: " + url[:80])
        return real_open(req, *a, **k)
    http._urlopen = loopback_only
    from getem import radar_ops
    import getem.connectors.rollup as rollup
    from getem.store import Store
    radar_ops._today = lambda: date.fromisoformat(os.environ["OPS_TODAY"])
    hang, marker = os.environ.get("OPS_HANG", ""), os.environ.get("OPS_MARKER", "")

    def stop_here():
        open(marker, "w").close()
        while True:
            time.sleep(1)

    if hang in ("archive", "ledger"):
        real_write = rollup.atomic_write
        target = os.environ["OPS_DAY"] + ".txt.gz" if hang == "archive" else "ledger.json"
        def atomic_write(path, data):
            if path.name == target:      # half a temp file on disk, like a write cut short
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(f".{path.name}.{os.getpid()}.dead.tmp")
                with open(tmp, "wb") as fh:
                    fh.write(data[: len(data) // 2])
                stop_here()
            return real_write(path, data)
        rollup.atomic_write = atomic_write
    if hang == "store":                  # inside the signal transaction, after the rows, before COMMIT
        def rebuild(con, method):
            stop_here()
        Store._rebuild_trade_weekly = staticmethod(rebuild)
    from getem.cli import main
    sys.exit(main(sys.argv[1:]))
''')


def child_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST") and k != "GETEM_CONTACT"}
    env.update({"GETEM_NET_ALLOW": "127.0.0.1", "OPS_ROOT": str(ROOT), "OPS_TODAY": TODAY.isoformat(), "OPS_DAY": DAY,
                "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1", **(extra or {})})
    return env


def spawn(args, env=None, **kw):
    return subprocess.Popen([sys.executable, "-c", DRIVER, *args], cwd=ROOT, env=env or child_env(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)


def finish(proc, timeout=60):
    out, err = proc.communicate(timeout=timeout)
    return proc.returncode, out, err


def wait_for(cond, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def proc_world(world):
    """The fake world for child processes: one feed day published, no evidence look-ups."""
    world.today = TODAY
    world.days[DAY] = DAY_NAMES
    assert service.set_watch_input(RADAR, {"acknowledge_not_advice": True, "source": "feed", "check_limit": 0,
                                           "filing_first": "off"})["ok"]
    return world


def assert_consistent_after_crash():
    """What a crash may leave: a database that opens and passes SQLite's own check, an archive
    whose every kept file matches the manifest, and a ledger that reads as a ledger."""
    import sqlite3
    store = Store()
    assert store.schema_version() >= 3
    with sqlite3.connect(home() / "getem.db") as c:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert rollup.verify_archive() == []
    led = home() / "feeds" / "nrd" / "ledger.json"
    if led.exists():
        assert isinstance(json.loads(led.read_text())["days"], dict)
    for day in rollup.archived_days():
        assert rollup.load_archived_day(day)["domains"]     # a kept day is whole, never half a file


@pytest.mark.parametrize("point", ["download", "archive", "store", "ledger"])
def test_a_run_killed_at_any_point_leaves_a_usable_home_and_the_next_run_finishes_the_day(proc_world, tmp_path, point):
    marker = tmp_path / "stopped"
    if point == "download":
        proc_world.stall.set()
    p = spawn(["watch", RADAR, "--provider", "mock"],
              env=child_env({"OPS_HANG": "" if point == "download" else point, "OPS_MARKER": str(marker)}))
    try:
        reached = wait_for(proc_world.stalled.is_set if point == "download" else marker.exists)
        if not reached and p.poll() is not None:
            c, o, e = finish(p, timeout=5)
            print(o, e)
        assert reached, f"child never reached {point}"
        p.send_signal(signal.SIGKILL)
        p.wait(10)
    finally:
        if p.poll() is None:
            p.kill()
        p.communicate()
    assert p.returncode == -signal.SIGKILL
    proc_world.stall.clear()
    proc_world.release.set()

    assert_consistent_after_crash()
    kept = rollup.load_archived_day(DAY)
    led = radar_ops.read_ledger()
    if point in ("download", "archive"):
        assert kept is None and DAY not in led                    # nothing half-kept, nothing claimed
    else:
        assert kept["domains"] == DAY_NAMES                        # the list was kept before the crash
        assert not (led.get(DAY) or {}).get("run_id")              # ...but the day is not marked done
    assert Store().search_signals(RADAR, limit=100) == [] or point == "ledger"

    code, out, err = finish(spawn(["watch", RADAR, "--provider", "mock"]))
    assert code == 0, (out, err)
    assert "Traceback" not in out + err
    led = radar_ops.read_ledger()
    assert led[DAY]["status"] == "captured" and led[DAY]["run_id"]
    assert_consistent_after_crash()
    keys = sorted(s["key"] for s in Store().search_signals(RADAR, limit=100))
    assert keys == ["keystonehvacholdings.com", "northstarroofinggroup.com"]
    # one download when the list was kept before the crash; a second only when it was not
    assert proc_world.count("nrd", DAY) == (2 if point in ("download", "archive") else 1)
    stray = [p.name for p in rollup.feed_archive_dir().iterdir() if p.name.endswith(".tmp")]
    assert all(".dead." in n for n in stray), stray        # only the simulated crash's own leftover, if any


def test_two_daily_jobs_started_together_fetch_once_and_do_not_corrupt(proc_world):
    proc_world.feed_delay = 0.4         # both jobs are in flight at the same time
    a = spawn(["watch", RADAR, "--provider", "mock"])
    b = spawn(["watch", RADAR, "--provider", "mock"])
    (ca, oa, ea), (cb, ob, eb) = finish(a), finish(b)
    assert (ca, cb) == (0, 0), (oa, ea, ob, eb)
    assert "Traceback" not in oa + ea + ob + eb
    assert proc_world.count("nrd", DAY) == 1, proc_world.hits
    assert_consistent_after_crash()
    led = radar_ops.read_ledger()
    assert led[DAY]["status"] == "captured" and led[DAY]["attempts"] == 1
    keys = sorted(s["key"] for s in Store().search_signals(RADAR, limit=100))
    assert keys == ["keystonehvacholdings.com", "northstarroofinggroup.com"]
    trend = Store().trade_trend(RADAR)
    assert sum(r["count"] for r in trend) == 2


def _full_disk():
    """In the child: every write that would grow a regular file fails with EFBIG, like a
    disk with no space left (pipes, so the child's own output, are not affected)."""
    import resource
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))


def _read_only_as_nobody():
    if os.geteuid() == 0:          # root writes anywhere: drop to nobody so the mode bits count
        os.setgid(65534)
        os.setuid(65534)


@pytest.fixture
def shared_tmp():
    """A temp folder outside pytest's root-only tree, so an unprivileged child can reach it."""
    d = Path(tempfile.mkdtemp(prefix="getem-ops-"))
    os.chmod(d, 0o755)
    yield d
    for p in [d, *d.rglob("*")]:
        try:
            os.chmod(p, 0o755 if p.is_dir() else 0o644)
        except OSError:
            pass
    shutil.rmtree(d, ignore_errors=True)


WATCH_INPUT = {"acknowledge_not_advice": True, "source": "feed", "check_limit": 0, "filing_first": "off"}


@pytest.mark.parametrize("kind", ["full_disk", "full_disk_existing_home", "read_only"])
@pytest.mark.parametrize("cmd", ["watch", pytest.param("run", marks=pytest.mark.xfail(strict=True, reason=(
    "known bug, reported not fixed (cli.py belongs to another worker): 'getem run' on a full disk or read-only "
    "home exits 0 and prints '[ok] run ... saved' next to 'note: run was not saved'")))])
def test_a_full_disk_or_read_only_home_exits_1_with_a_clear_message(proc_world, shared_tmp, kind, cmd):
    gh = shared_tmp / "home"
    inp = shared_tmp / "watch-input.json"
    inp.write_text(json.dumps(WATCH_INPUT))
    os.chmod(inp, 0o644)
    argv = (["watch", RADAR, "-i", str(inp), "--provider", "mock"] if cmd == "watch" else
            ["run", RADAR, "-i", "examples/pe-rollup-radar.json", "--offline", "--provider", "mock"])
    env = child_env({"GETEM_HOME": str(gh), "GETEM_CACHE_DIR": str(gh / "cache")})
    if kind == "full_disk_existing_home":     # a home that worked yesterday: database and archive already there
        code, out, err = finish(spawn(["watch", RADAR, "-i", str(inp), "--provider", "mock"], env=env))
        assert code == 0, (out, err)
        proc_world.days[TODAY.isoformat()] = ["harborpoolpartners.com"]   # a new day to keep today
        proc_world.today = TODAY + timedelta(days=1)
        env["OPS_TODAY"] = (TODAY + timedelta(days=1)).isoformat()
    if kind == "read_only":
        gh.mkdir()
        os.chmod(gh, 0o555)
        pre = _read_only_as_nobody
        try:                                   # as root the child runs as nobody: it must reach python and the code
            reach = subprocess.run([sys.executable, "-c", f"import os; os.listdir({str(ROOT / 'getem')!r})"],
                                   preexec_fn=pre, capture_output=True, timeout=60).returncode == 0
        except PermissionError:
            reach = False
        if not reach:
            pytest.skip("an unprivileged user cannot reach this python or checkout (e.g. a venv in a 0700 temp folder)")
    else:
        pre = _full_disk
    p = subprocess.Popen([sys.executable, "-c", DRIVER, *argv], cwd=ROOT, env=env, preexec_fn=pre,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    code, out, err = finish(p)
    assert code == 1, (out, err)
    assert "Traceback" not in out + err
    assert not re.search(r"^\[ok\]|\bstatus: ok\b", out, re.M)
    assert re.search(r"(?i)file too large|permission denied", err), err          # the cause, in plain words
    assert re.search(r"(?i)run was not saved|could not be written", err), err    # and what it means


# ================================================================================================
# 3. The gate and the live smoke script exist and are well-formed (neither is run here)
# ================================================================================================

def test_the_verification_gate_script_is_valid_bash():
    gate = ROOT / "scripts" / "verify_gate.sh"
    assert gate.is_file()
    if shutil.which("bash"):
        r = subprocess.run(["bash", "-n", str(gate)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    text = gate.read_text(encoding="utf-8")
    for item in ("pip install -e", "pytest -q", "getem doctor", "getem list", "getem example pe-rollup-radar",
                 "--offline --provider mock", "getem watch pe-rollup-radar --offline", "getem history pe-rollup-radar",
                 "getem serve --port", "/api/health", "/api/methods", "api_token", "getem mcp", "recheck pe-rollup-radar --offline",
                 "--gaps", "--replay", "scripts/rollup_eval.py", 'kill "$SERVER_PID"'):
        assert item in text, item


def test_the_live_smoke_script_compiles_and_refuses_without_a_contact():
    import ast
    src = (ROOT / "scripts" / "live_smoke.py").read_text(encoding="utf-8")
    tree = ast.parse(src)                       # compiles; it is never run by the suite
    assert "GETEM_CONTACT" in src and '"--live"' in src
    calls = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "urlopen" not in calls and "import urllib.request" not in src    # only getem's own client
    assert "from getem.core.http import HTTPError, probe, request" in src
