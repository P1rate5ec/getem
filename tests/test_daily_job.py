"""The daily radar job must follow the live feed and must never look healthy when it is not.

Council findings 1 and 2: 'getem watch pe-rollup-radar' used to re-scan the bundled
sample day forever, and printed [ok] with exit 0 when every live source was down.
"""

import gzip
import io
import json
import zipfile
from datetime import date, timedelta

import pytest

import getem.connectors.rollup as rollup
from getem import service
from getem import watch as watch_mod
from getem.cli import main
from getem.core.env import home
from getem.core.http import HTTPError
from getem.store import Store

RADAR = "pe-rollup-radar"
# A fixed past day instead of the wall clock (see tests/test_daily_ops.py): the daily job's
# clock is pinned to it below, so the job's "yesterday" is the same in any year and never
# later than the store's pinned clock (conftest).
TODAY = date(2026, 12, 15)
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()


@pytest.fixture(autouse=True)
def _job_clock(monkeypatch):
    from getem import radar_ops
    monkeypatch.setattr(radar_ops, "_today", lambda: TODAY)


def nrd_zip(text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("domain-names.txt", text)
    return buf.getvalue()


def all_down(monkeypatch):
    def down(url, **kw):
        raise HTTPError("network error: down")
    monkeypatch.setattr(rollup, "request", down)
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": None, "error": "URLError: down"})


def live_feed(monkeypatch, names, seen=None):
    def fake(url, **kw):
        if seen is not None:
            seen.append(url)
        if "whoisds.com" in url:
            return nrd_zip("\n".join(names) + "\n")
        raise HTTPError("network error: down")
    monkeypatch.setattr(rollup, "request", fake)
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": None, "error": "URLError: down"})


def step(rec, name):
    return next(s for s in rec["result"]["steps"] if s["name"] == name)


# -- finding 1: the daily run follows the feed, not the sample day ---------------------------------

def test_live_watch_default_has_no_pinned_day_and_no_stand_in_file():
    data, origin = watch_mod.resolve_input(RADAR, offline=False)
    assert origin == "method" and data["source"] == "feed" and data["acknowledge_not_advice"] is True
    assert "feed_date" not in data and "nrd_file" not in data and "domains" not in data


def test_live_watch_scans_the_current_feed_day_and_keeps_the_raw_list(monkeypatch):
    seen = []
    live_feed(monkeypatch, ["texasroofinggroup.com", "plainshop.com"], seen)
    r = service.watch(RADAR, provider="mock")
    rec = r["data"]
    feed = step(rec, "feed")["output"]
    assert feed["status"] == "ok" and feed["source"] == "nrd_feed" and feed["feed_date"] == YESTERDAY
    assert feed["feed_date"] != "2026-12-17" or YESTERDAY == "2026-12-17"
    assert [s["key"] for s in service.search_signals(RADAR)["data"]] == ["texasroofinggroup.com"]
    assert service.search_signals(RADAR)["data"][0]["first_seen"] == YESTERDAY
    # the raw list is kept under GETEM_HOME (not the cache), one file per day
    kept = home() / "feeds" / "nrd" / f"{YESTERDAY}.txt.gz"   # compressed since the daily-ops work
    assert gzip.decompress(kept.read_bytes()).decode().split() == ["texasroofinggroup.com", "plainshop.com"]
    assert not any("SAMPLE DATA" in w or "pins feed_date" in w for w in r["warnings"])


def test_offline_watch_without_a_saved_input_says_it_is_sample_data():
    r = service.watch(RADAR, offline=True, provider="mock")
    assert r["ok"] and any(w.startswith("SAMPLE DATA") for w in r["warnings"])
    assert any("pins feed_date=2026-12-17" in w for w in r["warnings"])


def test_a_saved_watch_input_that_pins_a_day_is_called_out():
    service.set_watch_input(RADAR, {"acknowledge_not_advice": True, "domains": ["ohiohvacholdings.com"],
                                    "feed_date": "2026-12-01"})
    r = service.watch(RADAR, offline=True, provider="mock")
    assert any("pins feed_date=2026-12-01" in w for w in r["warnings"])
    assert not any("SAMPLE DATA" in w for w in r["warnings"])


# -- finding 2: a dead radar never reports ok --------------------------------------------------------

def test_watch_with_every_source_down_is_not_ok(monkeypatch, capsys):
    all_down(monkeypatch)
    r = service.watch(RADAR, provider="mock")
    rec = r["data"]
    assert r["status"] == "partial" and r["exit_code"] == 5
    assert step(rec, "feed")["status"] == "missing" and rec["signals_stored"] == 0
    assert any("LIVE FEED FAILED" in w for w in r["warnings"])
    assert step(rec, "feed")["output"]["source"] is None            # no silent fall-back to the bundled sample
    assert service.search_signals(RADAR)["data"] == []
    # and the CLI says so and exits non-zero
    assert main(["watch", RADAR, "--provider", "mock"]) == 5
    out = capsys.readouterr()
    assert "[partial]" in out.out and "feed: MISSING" in out.out and "LIVE FEED FAILED" in out.out
    assert "[ok]" not in out.out


def test_evidence_sources_down_make_the_run_partial_and_say_which(monkeypatch):
    live_feed(monkeypatch, ["texasroofinggroup.com"])
    r = service.watch(RADAR, provider="mock")
    ev = step(r["data"], "evidence")
    assert r["status"] == "partial" and r["exit_code"] == 5 and ev["status"] == "degraded"
    down = ev["output"]["sources_down"]
    assert {"rdap_lookup", "edgar_form_d"} <= set(down) and "SOURCES DOWN" in ev["note"]
    assert any("SOURCES DOWN" in w for w in r["warnings"])
    assert r["data"]["signals_stored"] == 1                         # the name is still recorded, on the name alone


def test_supplied_evidence_and_offline_runs_stay_ok():
    r = service.run_method(RADAR, {"acknowledge_not_advice": True, "domains": ["texasroofinggroup.com"]},
                           provider="mock", offline=True)
    assert r["status"] == "ok" and step(r["data"], "evidence")["status"] == "ok"


def test_a_watch_run_that_cannot_be_saved_is_an_error(monkeypatch):
    def boom(self, rec):
        raise OSError("disk full")
    monkeypatch.setattr(Store, "add_run", boom)
    r = service.watch(RADAR, offline=True, provider="mock")
    assert r["status"] == "error" and r["exit_code"] == 1 and "disk full" in r["errors"][0]
    assert main(["watch", RADAR, "--offline", "--provider", "mock"]) == 1


def test_the_repeat_loop_survives_a_crashing_run(monkeypatch):
    calls, seen = [], []
    real = service.watch

    def flaky(method, **kw):
        calls.append(method)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return real(method, **kw)
    monkeypatch.setattr(service, "watch", flaky)
    code = watch_mod.run_forever(RADAR, 24, on_result=seen.append, max_runs=3, sleep=lambda s: None,
                                 offline=True, provider="mock")
    assert len(calls) == 3 and seen[0]["status"] == "error" and "boom" in seen[0]["errors"][0]
    assert seen[1]["ok"] and seen[2]["ok"] and code == 0
    json.dumps(seen)
