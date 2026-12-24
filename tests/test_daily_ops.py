"""Daily Roll-Up Radar operations: catch-up for missed feed days, the gap ledger, the
archive (raw list + every near miss), replays of dated files, and crash safety.

Review finding 12: the daily job had no catch-up, so a missed day was a silent hole in
the track record. Everything here runs against a fake feed server on loopback.
"""

import base64
import gzip
import hashlib
import io
import json
import os
import threading
import zipfile
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import getem.connectors.rollup as rollup
from getem import radar_ops, service
from getem import watch as watch_mod
from getem.cli import main
from getem.connectors import ConnectorUnavailable
from getem.core.env import home
from getem.store import Store, iso_week

RADAR = "pe-rollup-radar"
# A fixed past day, not the wall clock: it is never "in the future" for the feed connector
# (which compares with the real date) nor for the store (conftest pins its clock to
# 2027-06-30), so these tests give the same answer in any year. The feed fixture pins
# radar_ops' clock to it.
TODAY = date(2026, 12, 15)


def D(back):
    """ISO date 'back' days before today (UTC)."""
    return (TODAY - timedelta(days=back)).isoformat()


def nrd_zip(names, member="domain-names.txt"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, "\n".join(names) + ("\n" if names else ""))
    return buf.getvalue()


class Feed:
    """A stand-in for the WhoisDS free page: /<base64 of 'YYYY-MM-DD.zip'>/nrd."""

    def __init__(self):
        self.days, self.hits, self.raw = {}, [], {}
        feed = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                token = self.path.strip("/").split("/")[0]
                try:
                    day = base64.b64decode(token).decode()[:-4]
                except Exception:
                    day = "?"
                feed.hits.append(day)
                if day in feed.raw:
                    body, ctype = feed.raw[day], "application/zip"
                elif day in feed.days:
                    body, ctype = nrd_zip(feed.days[day]), "application/zip"
                else:   # like the real site: a web page, not a zip, when the day is not (or no longer) there
                    body, ctype = b"<html>No file for this date</html>", "text/html"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/{{token}}/nrd"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def feed(monkeypatch, allow_local):
    f = Feed()
    allow_local(f.srv.server_address[1], hosts=("127.0.0.1",))  # getem refuses loopback unless this exact port is named
    monkeypatch.setenv("GETEM_NRD_URL", f.url)
    monkeypatch.setattr(radar_ops, "_today", lambda: TODAY)
    pauses = []
    monkeypatch.setattr(rollup, "_sleep", pauses.append)
    f.pauses = pauses
    # no live evidence look-ups: this file is about the feed, and nothing may leave loopback
    service.set_watch_input(RADAR, {"acknowledge_not_advice": True, "source": "feed", "check_limit": 0})
    yield f
    f.close()


def at(monkeypatch, back):
    """Pretend the job runs 'back' days ago."""
    monkeypatch.setattr(radar_ops, "_today", lambda: TODAY - timedelta(days=back))


def watch(**kw):
    return service.watch(RADAR, provider="mock", **kw)


def ledger():
    return json.loads((home() / "feeds" / "nrd" / "ledger.json").read_text())["days"]


def radar_runs():
    """Stored radar runs, oldest first, as (feed_date, status, replay flag)."""
    out = []
    for row in reversed(Store().list_runs(RADAR, limit=200)):
        rec = Store().get_run(row["run_id"])
        feed_out = next(s for s in rec["result"]["steps"] if s["name"] == "feed")["output"]
        out.append((feed_out.get("feed_date"), rec["status"], bool(feed_out.get("replay"))))
    return out


def names(tag):
    """One flagged name, one plain name and one near miss (trade word, no suffix)."""
    return [f"{tag}roofinggroup.com", f"{tag}-plain-shop.com", f"{tag}plumbing.com"]


# -- 1. catch-up -------------------------------------------------------------------------------------

def test_missed_days_are_caught_up_oldest_first_each_as_its_own_run(feed, monkeypatch):
    for back in range(1, 7):
        feed.days[D(back)] = names(f"day{back}")
    at(monkeypatch, 4)
    assert watch()["status"] == "ok" and feed.hits == [D(5)]          # the job last ran four days ago
    at(monkeypatch, 0)
    r = watch()
    assert r["status"] == "ok" and r["exit_code"] == 0, r
    assert feed.hits == [D(5), D(4), D(3), D(2), D(1)]                  # oldest first, one download per day
    assert len(feed.pauses) == 3 and all(p == radar_ops.DEFAULT_PAUSE_S for p in feed.pauses)
    assert radar_runs() == [(D(5), "ok", False), (D(4), "ok", False), (D(3), "ok", False),
                            (D(2), "ok", False), (D(1), "ok", False)]
    cu = r["data"]["catch_up"]
    assert [d["feed_date"] for d in cu["days"]] == [D(4), D(3), D(2), D(1)]
    assert cu["caught_up"] == [D(4), D(3), D(2)] and cu["gaps_in_window"] == []
    assert len({d["run_id"] for d in cu["days"]}) == 4 and r["data"]["run_id"] == cu["days"][-1]["run_id"]
    assert any(w.startswith("CAUGHT UP: 3 missed feed day(s)") for w in r["warnings"])
    # every signal is dated with its own feed day, not with today
    seen = {s["key"]: s["first_seen"] for s in service.search_signals(RADAR)["data"]}
    assert seen == {f"day{b}roofinggroup.com": D(b) for b in range(1, 6)}
    assert {d: e["status"] for d, e in ledger().items()} == {D(b): "captured" for b in range(1, 6)}
    assert all(e["attempts"] == 1 and e["run_id"] for e in ledger().values())


def test_the_first_run_ever_starts_with_the_latest_day_only(feed):
    feed.days[D(1)] = names("a")
    r = watch()
    assert r["status"] == "ok" and feed.hits == [D(1)] and list(ledger()) == [D(1)]


def test_look_back_is_bounded_and_days_beyond_it_become_recorded_gaps(feed, monkeypatch):
    for back in range(1, 12):
        feed.days[D(back)] = names(f"d{back}")
    at(monkeypatch, 10)
    watch()
    at(monkeypatch, 0)
    feed.hits.clear()
    r = watch(lookback=3)
    assert feed.hits == [D(3), D(2), D(1)]                               # never asks for days past the look-back
    led = ledger()
    for back in range(4, 11):
        e = led[D(back)]
        assert e["status"] == "gap" and e["attempts"] == 0 and "never tried" in e["reason"]
    assert any("7 older feed day(s) are permanent gaps" in w for w in r["warnings"])
    assert r["data"]["catch_up"]["older_gaps"] == 7 and r["data"]["catch_up"]["lookback_days"] == 3
    # an old gap is not asked for again
    feed.hits.clear()
    watch(lookback=3)
    assert feed.hits == []


@pytest.mark.parametrize("var", ["GETEM_NRD_LOOKBACK_DAYS", "ANGUS_NRD_LOOKBACK_DAYS"])
def test_look_back_comes_from_the_flag_then_the_environment(monkeypatch, var):
    assert radar_ops.lookback_days() == 7
    monkeypatch.setenv(var, "4")
    assert radar_ops.lookback_days() == 4 and radar_ops.lookback_days(2) == 2
    assert radar_ops.lookback_days(999) == 30 and radar_ops.lookback_days(0) == 1
    monkeypatch.setenv(var, "junk")
    assert radar_ops.lookback_days() == 7


# -- 2. gaps: recorded, reported, recovered ------------------------------------------------------------

def test_an_unfetchable_day_is_a_gap_and_is_recovered_later(feed, monkeypatch, capsys):
    for back in (1, 2, 4, 5):
        feed.days[D(back)] = names(f"day{back}")
    at(monkeypatch, 4)
    watch()
    at(monkeypatch, 0)
    r = watch()
    assert r["status"] == "partial" and r["exit_code"] == 5             # never plain ok with a hole in the window
    assert feed.hits == [D(5), D(4), D(3), D(2), D(1)]                  # the bad day does not stop the later ones
    gap = ledger()[D(3)]
    assert gap["status"] == "gap" and gap["attempts"] == 1 and gap["first_tried_at"] == gap["last_tried_at"]
    assert "LIVE FEED FAILED" in gap["reason"] and "did not return a zip" in gap["reason"]
    assert r["data"]["catch_up"]["gaps_in_window"] == [D(3)]
    assert any(w.startswith("UNRECOVERED GAPS in the last 7 feed day(s)") and D(3) in w for w in r["warnings"])
    assert {d for d, e in ledger().items() if e["status"] == "captured"} == {D(5), D(4), D(2), D(1)}
    # the latest day's own run was fine; the job as a whole is not
    assert r["data"]["status"] == "ok" and r["data"]["catch_up"]["days"][-1]["ledger_status"] == "captured"

    # the service and the CLI show the ledger; a recent gap is exit 5
    led = service.feed_ledger(RADAR)
    assert led["status"] == "partial" and led["data"]["gaps_in_window"] == [D(3)] and led["data"]["gaps"] == [D(3)]
    assert led["data"]["counts"] == {"captured": 4, "recovered": 0, "gap": 1, "pending": 0}
    capsys.readouterr()
    assert main(["watch", RADAR, "--gaps"]) == 5
    out = capsys.readouterr().out
    line = next(ln for ln in out.splitlines() if ln.startswith(D(3)))
    assert "GAP" in line and "LIVE FEED FAILED" in line and "ledger.json" in out
    assert out.index(D(1)) < out.index(D(3)) < out.index(D(5))          # newest first

    # still missing: only the gap is asked for again, and the attempt is counted
    feed.hits.clear()
    r = watch()
    assert feed.hits == [D(3)] and r["exit_code"] == 5 and ledger()[D(3)]["attempts"] == 2
    assert ledger()[D(3)]["last_tried_at"] >= ledger()[D(3)]["first_tried_at"]

    # the day turns up: recovered, and the job is ok again
    feed.days[D(3)] = names("day3")
    feed.hits.clear()
    r = watch()
    assert feed.hits == [D(3)] and r["status"] == "ok" and r["exit_code"] == 0
    e = ledger()[D(3)]
    assert e["status"] == "recovered" and e["attempts"] == 3 and e["recovered_at"] and "LIVE FEED FAILED" in e["gap_reason"]
    assert e["count"] == 3 and e["run_id"]
    assert service.search_signals(RADAR, q="day3")["data"][0]["first_seen"] == D(3)
    led = service.feed_ledger(RADAR)
    assert led["status"] == "ok" and led["data"]["counts"]["recovered"] == 1 and led["data"]["gaps"] == []
    capsys.readouterr()
    assert main(["watch", RADAR, "--gaps", "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert [d["status"] for d in doc["days"]] == ["captured", "captured", "recovered", "captured", "captured"]


def test_the_cli_run_says_gap_and_exits_5(feed, monkeypatch, capsys):
    feed.days[D(2)] = names("b")
    at(monkeypatch, 1)
    watch()
    at(monkeypatch, 0)
    capsys.readouterr()
    assert main(["watch", RADAR, "--provider", "mock"]) == 5
    cap = capsys.readouterr()
    out = cap.out + cap.err                                                    # notes go to stderr
    assert f"day {D(1)}: GAP" in out and f"GAPS (unrecovered, last 7 day(s)): {D(1)}" in out
    assert "UNRECOVERED GAPS" in out and "[partial]" in out and "[ok]" not in out


def test_the_ledger_view_shows_untried_days_as_pending_then_gap(feed, monkeypatch):
    feed.days[D(12)] = names("x")
    at(monkeypatch, 11)
    watch()
    at(monkeypatch, 0)
    v = service.feed_ledger(RADAR)
    by = {d["feed_date"]: d for d in v["data"]["days"]}
    assert len(by) == 12 and by[D(12)]["status"] == "captured"
    assert all(by[D(b)]["status"] == "pending" for b in range(1, 8))    # can still be caught up
    assert all(by[D(b)]["status"] == "gap" and not by[D(b)]["recorded"] for b in range(8, 12))
    assert v["status"] == "partial" and any("waiting to be fetched" in w for w in v["warnings"])
    assert service.feed_ledger("no-such-method")["status"] == "usage"
    other = service.feed_ledger("sbir-award-research")
    assert other["status"] == "usage" and "only pe-rollup-radar" in other["errors"][0]
    assert service.replay("sbir-award-research", "all")["status"] == "usage"


def test_a_fresh_install_has_an_ok_ledger_with_one_pending_day():
    v = service.feed_ledger(RADAR)
    assert v["status"] == "ok" and [d["status"] for d in v["data"]["days"]] == ["pending"]


# -- 3. archive -------------------------------------------------------------------------------------------

def test_each_captured_day_keeps_the_compressed_list_a_manifest_and_every_near_miss(feed):
    near = [f"plumbing{i}.com" for i in range(60)] + ["groupdallasroofing.com"]
    feed.days[D(1)] = ["texasroofinggroup.com"] + near + ["plainshop.com"]
    r = watch()
    assert r["status"] == "ok"
    folder = home() / "feeds" / "nrd"
    raw = (folder / f"{D(1)}.txt.gz").read_bytes()
    assert raw[:2] == b"\x1f\x8b" and gzip.decompress(raw).decode().split() == feed.days[D(1)]
    m = json.loads((folder / "manifest.json").read_text())["days"][D(1)]
    assert m["sha256"] == hashlib.sha256(raw).hexdigest() and m["count"] == 63 and m["bytes"] == len(raw)
    assert m["file"] == f"{D(1)}.txt.gz" and m["source"] == "nrd_feed" and D(1).encode() in base64.b64decode(
        m["source_url"].split("/")[-2])
    assert m["source_sha256"] == hashlib.sha256(nrd_zip(feed.days[D(1)])).hexdigest()
    # the report keeps the closest 40 near misses; the archive keeps all of them, with reasons
    radar = next(s for s in r["data"]["result"]["steps"] if s["name"] == "radar")["output"]
    assert len(radar["near_misses"]) == 40 and radar["near_miss_total"] == 61
    doc = radar_ops.load_near_misses(D(1))
    assert doc["feed_date"] == D(1) and doc["near_miss_total"] == 61 and len(doc["near_misses"]) == 61
    assert doc["flagged"] == ["texasroofinggroup.com"] and doc["near_miss_counts"] == radar["near_miss_counts"]
    assert all(n["domain"] and n["reason_code"] and n["why_not_flagged"] for n in doc["near_misses"])
    assert doc["near_misses"][:40] == radar["near_misses"]              # same order as the report, just not cut
    assert m["near_file"] == f"{D(1)}.near.json.gz" and m["near_count"] == 61
    assert m["near_sha256"] == hashlib.sha256((folder / m["near_file"]).read_bytes()).hexdigest()
    assert rollup.verify_archive() == []


def test_the_archive_is_the_radars_own_filter_result_from_a_single_pass(feed, monkeypatch):
    # names that match only a platform phrase or a phrase suffix, with no trade and no suffix word
    feed.days[D(1)] = ["apexhomeservices.com", "summitfieldservices.com", "apexfacilityservices.net",
                       "apexofamerica.com", "joesplumbing.com", "plainshop.com"]
    seen, real = [], radar_ops.R.classify
    monkeypatch.setattr(radar_ops.R, "classify", lambda d, *a, **k: (seen.append(d), real(d, *a, **k))[1])
    r = watch()
    assert r["status"] == "ok"
    radar = next(s for s in r["data"]["result"]["steps"] if s["name"] == "radar")["output"]
    doc = radar_ops.load_near_misses(D(1))
    assert sorted(doc["flagged"]) == ["apexhomeservices.com", "summitfieldservices.com"] == sorted(s["key"] for s in radar["signals"])
    assert {n["domain"] for n in doc["near_misses"]} == {"apexfacilityservices.net", "apexofamerica.com", "joesplumbing.com"}
    assert doc["near_misses"] == radar["near_misses"] and doc["near_miss_counts"] == radar["near_miss_counts"]
    assert doc["scanned"] == 6 and "all_near_misses" not in json.dumps(r["data"])
    assert len(seen) == len(set(seen)) == 5                                    # each name classified once, not twice


def test_a_kept_day_is_never_replaced_by_a_smaller_or_empty_download(feed, monkeypatch):
    feed.days[D(1)] = names("a") + ["extra-one.com"]
    watch()
    path = home() / "feeds" / "nrd" / f"{D(1)}.txt.gz"
    before = path.read_bytes()
    monkeypatch.setenv("GETEM_NO_CACHE", "1")                           # force a second download
    feed.days[D(1)] = ["tiny.com"]
    rec = rollup.nrd_feed(date=D(1))[0]
    assert rec["count"] == 4 and rec["domains"] == names("a") + ["extra-one.com"] and not rec["cached"]
    assert path.read_bytes() == before
    feed.days[D(1)] = []                                                # an empty zip
    with pytest.raises(ConnectorUnavailable):
        rollup.nrd_feed(date=D(1))
    with pytest.raises(ConnectorUnavailable):
        rollup.archive_day(D(1), [])
    assert path.read_bytes() == before and ledger()[D(1)]["status"] == "captured"
    # a failed re-download never downgrades a kept day in the ledger
    del feed.days[D(1)]
    r = watch()
    assert ledger()[D(1)]["status"] == "captured" and "last_error" in ledger()[D(1)] and path.read_bytes() == before
    assert r["status"] == "partial"                                     # that run's own feed step failed
    # a fuller list does replace it, and the manifest says what it replaced
    feed.days[D(1)] = names("a") + ["extra-one.com", "extra-two.com"]
    assert rollup.nrd_feed(date=D(1))[0]["count"] == 5
    m = rollup.read_manifest()[D(1)]
    assert m["count"] == 5 and m["replaced"]["count"] == 4
    assert m["replaced"]["sha256"] == hashlib.sha256(before).hexdigest() and rollup.verify_archive() == []


def test_a_list_kept_by_an_older_getem_as_plain_text_is_compressed_and_used(feed):
    folder = home() / "feeds" / "nrd"
    folder.mkdir(parents=True)
    (folder / f"{D(1)}.txt").write_text("ohiohvacholdings.com\nplain.com\n")
    r = watch()
    assert r["status"] == "ok" and feed.hits == []                      # no download: the day was already kept
    assert not (folder / f"{D(1)}.txt").exists() and (folder / f"{D(1)}.txt.gz").is_file()
    assert rollup.read_manifest()[D(1)]["count"] == 2 and ledger()[D(1)]["status"] == "captured"
    assert [s["key"] for s in service.search_signals(RADAR)["data"]] == ["ohiohvacholdings.com"]


# -- 5. robustness -------------------------------------------------------------------------------------------

def test_running_the_job_twice_is_idempotent(feed):
    feed.days[D(1)] = names("texas") + ["ohioroofingpartners.com"]
    first = watch()
    folder = home() / "feeds" / "nrd"
    files = {p.name: p.read_bytes() for p in folder.iterdir() if p.name != "ledger.json" and p.is_file()}
    signals = service.search_signals(RADAR)["data"]
    trend = Store().trade_trend(RADAR)
    assert trend == [{"method": RADAR, "trade": "roofing", "iso_week": iso_week(D(1)), "count": 2}]
    for _ in range(3):
        again = watch()
        assert again["status"] == "ok"
    assert feed.hits == [D(1)] and feed.pauses == []                    # one download, ever
    assert {p.name: p.read_bytes() for p in folder.iterdir() if p.name != "ledger.json" and p.is_file()} == files
    assert Store().trade_trend(RADAR) == trend                          # weekly counts are not added to again
    after = service.search_signals(RADAR)["data"]
    assert [(s["signal_id"], s["first_seen"], s["last_seen"], s["score"]) for s in after] == \
           [(s["signal_id"], s["first_seen"], s["last_seen"], s["score"]) for s in signals]
    e = ledger()[D(1)]
    assert e["status"] == "captured" and e["attempts"] == 1 and e["run_id"] == again["data"]["run_id"]
    assert e["run_id"] != first["data"]["run_id"] and "from the kept archive" in again["data"]["result"]["steps"][0]["note"] + \
        next(s for s in again["data"]["result"]["steps"] if s["name"] == "feed")["output"]["note"]


def test_replaying_a_day_does_not_double_count_the_week(feed):
    feed.days[D(1)] = names("texas")
    watch()
    trend = Store().trade_trend(RADAR)
    assert service.replay(RADAR, D(1), provider="mock")["ok"]
    assert Store().trade_trend(RADAR) == trend and len(service.search_signals(RADAR)["data"]) == 1


class Killed(BaseException):
    """Stands in for the process being killed."""


def kill_when_writing(monkeypatch, name):
    real = os.replace

    def replace(src, dst, *a, **k):
        if os.path.basename(str(dst)) == name:
            raise Killed(name)
        return real(src, dst, *a, **k)
    monkeypatch.setattr(os, "replace", replace)
    return lambda: monkeypatch.setattr(os, "replace", real)


def no_temp_files():
    return not [p.name for p in (home() / "feeds" / "nrd").iterdir() if p.name.endswith(".tmp")]


def test_killed_while_writing_the_ledger_leaves_the_old_ledger_and_the_next_run_finishes(feed, monkeypatch):
    feed.days[D(2)], feed.days[D(1)] = names("b"), names("a")
    at(monkeypatch, 1)
    watch()
    at(monkeypatch, 0)
    before = (home() / "feeds" / "nrd" / "ledger.json").read_bytes()
    revive = kill_when_writing(monkeypatch, "ledger.json")
    with pytest.raises(Killed):
        watch()
    assert (home() / "feeds" / "nrd" / "ledger.json").read_bytes() == before   # old ledger, whole
    assert list(ledger()) == [D(2)] and no_temp_files()
    assert rollup.load_archived_day(D(1))["count"] == 3                       # the list itself was kept
    assert service.feed_ledger(RADAR)["data"]["days"][0]["status"] == "captured"
    revive()
    feed.hits.clear()
    r = watch()
    assert r["status"] == "ok" and feed.hits == []                            # finished without a second download
    assert ledger()[D(1)]["status"] == "captured" and ledger()[D(1)]["run_id"] == r["data"]["run_id"]
    assert len(service.search_signals(RADAR)["data"]) == 2


@pytest.mark.parametrize("target", ["{day}.txt.gz", "manifest.json", "{day}.near.json.gz"])
def test_killed_while_writing_the_archive_leaves_it_consistent(feed, monkeypatch, target):
    feed.days[D(1)] = names("a")
    revive = kill_when_writing(monkeypatch, target.format(day=D(1)))
    with pytest.raises(Killed):
        watch()
    folder = home() / "feeds" / "nrd"
    assert no_temp_files() and not (folder / "ledger.json").exists()
    for p in folder.iterdir():                                                # whatever is there is whole
        if p.name.endswith(".gz"):
            gzip.decompress(p.read_bytes())
        elif p.name.endswith(".json"):
            json.loads(p.read_text())
    revive()
    r = watch()
    assert r["status"] == "ok" and ledger()[D(1)]["status"] == "captured"
    assert feed.hits == ([D(1), D(1)] if target.endswith(".txt.gz") else [D(1)])
    m = rollup.read_manifest()[D(1)]
    assert m["count"] == 3 and m["near_count"] == 1 and rollup.verify_archive() == []
    assert m["sha256"] == hashlib.sha256((folder / f"{D(1)}.txt.gz").read_bytes()).hexdigest()


def test_a_half_written_or_damaged_file_is_never_taken_for_a_kept_day(feed):
    folder = home() / "feeds" / "nrd"
    folder.mkdir(parents=True)
    stray = folder / f".{D(1)}.txt.gz.123.abcd.tmp"                         # left by a run killed long ago
    stray.write_bytes(b"\x1f\x8b half")
    os.utime(stray, (0, 0))
    fresh = folder / f".{D(1)}.txt.gz.456.ef01.tmp"                          # maybe another run, writing now
    fresh.write_bytes(b"\x1f\x8b")
    (folder / f"{D(2)}.txt.gz").write_bytes(b"\x1f\x8b\x08 this is not a whole gzip file")
    assert rollup.load_archived_day(D(1)) is None and rollup.load_archived_day(D(2)) is None
    feed.days[D(1)] = names("a")
    r = watch()
    # the damaged D(2) file is not a kept day: it is fetched again (the feed no longer has it, so it is a gap)
    assert feed.hits == [D(2), D(1)] and r["status"] == "partial" and r["data"]["catch_up"]["gaps_in_window"] == [D(2)]
    assert rollup.load_archived_day(D(1))["count"] == 3 and ledger()[D(1)]["status"] == "captured"
    assert not stray.exists() and fresh.exists()                              # stale temp files are swept
    feed.days[D(2)] = names("b")                                              # it turns up: the bad file is replaced
    assert watch()["status"] == "ok" and rollup.load_archived_day(D(2))["count"] == 3
    assert ledger()[D(2)]["status"] == "recovered"


def test_an_unreadable_ledger_is_set_aside_and_rebuilt_from_the_manifest(feed):
    feed.days[D(1)] = names("a")
    watch()
    path = home() / "feeds" / "nrd" / "ledger.json"
    path.write_text("{ not json")
    led = radar_ops.read_ledger()
    assert led[D(1)]["status"] == "captured" and "rebuilt" in led[D(1)]["note"]
    assert [p.name for p in path.parent.iterdir() if p.name.startswith("ledger.json.unreadable-")]
    feed.hits.clear()
    assert watch()["status"] == "ok" and feed.hits == [] and ledger()[D(1)]["run_id"]


def test_the_every_loop_survives_a_dead_feed_and_catches_up_when_it_returns(feed, monkeypatch):
    feed.days[D(2)] = names("b")
    at(monkeypatch, 1)
    watch()
    at(monkeypatch, 0)
    seen = []
    real = service.watch

    def flaky(method, **kw):
        if len(seen) == 1:
            feed.days[D(1)] = names("a")                                      # the feed comes back before run 3
            raise RuntimeError("boom")
        return real(method, **kw)
    monkeypatch.setattr(service, "watch", flaky)
    code = watch_mod.run_forever(RADAR, 24, on_result=seen.append, max_runs=3, sleep=lambda s: None,
                                 provider="mock", lookback=5)
    assert [r["status"] for r in seen] == ["partial", "error", "ok"] and code == 0
    assert seen[0]["data"]["catch_up"]["gaps_in_window"] == [D(1)] and seen[0]["data"]["catch_up"]["lookback_days"] == 5
    assert ledger()[D(1)]["status"] == "recovered" and ledger()[D(1)]["attempts"] == 2


def test_the_every_loop_survives_a_result_it_cannot_show(feed, monkeypatch):
    feed.days[D(1)] = names("a")
    shown = []

    def broken(r):
        shown.append(r["status"])
        raise ValueError("terminal went away")
    assert watch_mod.run_forever(RADAR, 24, on_result=broken, max_runs=2, sleep=lambda s: None,
                                 provider="mock") == 0
    assert shown == ["ok", "ok"] and feed.hits == [D(1)]


def test_a_run_that_cannot_be_saved_is_an_error_and_the_day_is_scanned_again(feed, monkeypatch):
    feed.days[D(1)] = names("a")
    real = Store.add_run
    monkeypatch.setattr(Store, "add_run", lambda self, rec: (_ for _ in ()).throw(OSError("disk full")))
    r = watch()
    assert r["status"] == "error" and r["exit_code"] == 1 and "disk full" in r["errors"][0]
    assert ledger()[D(1)]["status"] == "captured" and ledger()[D(1)]["run_id"] is None
    monkeypatch.setattr(Store, "add_run", real)
    r = watch()
    assert r["status"] == "ok" and feed.hits == [D(1)] and ledger()[D(1)]["run_id"] == r["data"]["run_id"]


def test_offline_and_pinned_watch_runs_do_not_touch_the_ledger(feed):
    assert service.watch(RADAR, offline=True, provider="mock")["ok"]
    assert service.watch(RADAR, provider="mock", data={"acknowledge_not_advice": True, "check_limit": 0,
                                                       "domains": ["ohiohvacholdings.com"]})["ok"]
    assert not (home() / "feeds" / "nrd" / "ledger.json").exists() and feed.hits == []


def test_an_invalid_watch_input_is_reported_once_and_nothing_is_recorded(feed):
    r = service.watch(RADAR, provider="mock", data={"source": "feed"})          # no acknowledgement
    assert r["status"] in ("blocked", "invalid") and feed.hits == []
    assert not (home() / "feeds" / "nrd" / "ledger.json").exists()


# -- 4. replay ---------------------------------------------------------------------------------------------------

OLD = "2026-03-11"                    # a Wednesday long before today
OLD_NAMES = ["carolinahvacpartners.com", "texasroofinggroup.com", "plainshop.com", "groupdallasroofing.com"]


def write_list(tmp_path, kind, name=None):
    text = ("\n".join(OLD_NAMES) + "\n").encode()
    if kind == "txt":
        p = tmp_path / (name or f"nrd-{OLD}.txt")
        p.write_bytes(text)
    elif kind == "gz":
        p = tmp_path / (name or f"{OLD}.txt.gz")
        p.write_bytes(gzip.compress(text))
    else:
        p = tmp_path / (name or f"{OLD}.zip")
        p.write_bytes(nrd_zip(OLD_NAMES))
    return p


@pytest.mark.parametrize("kind", ["txt", "gz", "zip"])
def test_replay_of_an_old_dated_file_gives_that_days_dates(tmp_path, monkeypatch, kind):
    monkeypatch.setenv("GETEM_OFFLINE", "1")                                  # fully offline
    path = write_list(tmp_path, kind, name=f"list-without-a-date.{kind}")
    r = service.replay(RADAR, str(path), feed_date=OLD, provider="mock")
    assert r["status"] == "ok" and r["exit_code"] == 0, r
    rec = r["data"]
    feed_out = next(s for s in rec["result"]["steps"] if s["name"] == "feed")["output"]
    assert feed_out["feed_date"] == OLD and feed_out["replay"] is True and feed_out["source"] == "replay"
    assert feed_out["total"] == 4 and feed_out["note"].startswith(f"REPLAY of the list dated {OLD}")
    sig = service.search_signals(RADAR)["data"]
    assert sorted(s["key"] for s in sig) == ["carolinahvacpartners.com", "texasroofinggroup.com"]
    assert all(s["first_seen"] == OLD and s["last_seen"] == OLD for s in sig)
    assert all(s["evidence"][0]["source"] == "replay" and s["evidence"][0]["data"]["feed_date"] == OLD for s in sig)
    assert {t["iso_week"] for t in Store().trade_trend(RADAR)} == {iso_week(OLD)} == {"2026-W11"}
    # labelled as a replay in the stored run and in the report
    stored = Store().get_run(rec["run_id"])
    assert stored["input"]["replay"] is True and stored["input"]["feed_date"] == OLD and stored["offline"] is True
    assert "REPLAY" in stored["report_md"] and OLD in stored["report_md"]
    assert r["warnings"][0].startswith("REPLAY: 1 day(s) scanned again offline")
    assert r["data"]["replay"]["days"][0]["replayed"] is True and r["data"]["replay"]["days"][0]["from"] == "file"
    assert not (home() / "feeds" / "nrd" / "ledger.json").exists()          # a replay is not a capture


def test_plain_run_accepts_a_dated_compressed_file_offline(tmp_path, capsys):
    path = write_list(tmp_path, "gz")                                        # the date is in the file name
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"acknowledge_not_advice": True, "source": "file", "nrd_file": str(path)}))
    assert main(["run", RADAR, "--input", str(inp), "--offline", "--provider", "mock", "--format", "json"]) == 0
    capsys.readouterr()
    assert {s["first_seen"] for s in service.search_signals(RADAR)["data"]} == {OLD}
    # an explicit feed_date wins over the file name
    r = service.run_method(RADAR, {"acknowledge_not_advice": True, "nrd_file": str(path), "feed_date": "2026-02-02"},
                           provider="mock", offline=True)
    assert r["status"] == "ok" and next(s for s in r["data"]["result"]["steps"] if s["name"] == "feed")["output"][
        "feed_date"] == "2026-02-02"
    assert {s["first_seen"] for s in service.search_signals(RADAR)["data"]} == {"2026-02-02"}


def test_cli_replay_of_a_file_and_its_usage_errors(tmp_path, capsys):
    path = write_list(tmp_path, "zip", name="export.zip")
    assert main(["watch", RADAR, "--replay", str(path), "--provider", "mock"]) == 2      # which day is it?
    assert "--feed-date" in capsys.readouterr().err
    assert main(["watch", RADAR, "--replay", str(path), "--feed-date", "11/03/2026", "--provider", "mock"]) == 2
    assert main(["watch", RADAR, "--replay", str(path), "--feed-date", "2999-01-01", "--provider", "mock"]) == 2
    assert main(["watch", RADAR, "--replay", "2026-01-05", "--provider", "mock"]) == 2   # not kept
    assert main(["watch", RADAR, "--replay", "2026-01-05", "--feed-date", OLD, "--provider", "mock"]) == 2
    assert main(["watch", RADAR, "--feed-date", OLD, "--provider", "mock", "--offline"]) == 2
    assert main(["watch", RADAR, "--replay", str(tmp_path / "nope.txt"), "--provider", "mock"]) == 2
    assert Store().list_runs(RADAR) == []
    capsys.readouterr()
    assert main(["watch", RADAR, "--replay", str(path), "--feed-date", OLD, "--provider", "mock"]) == 0
    cap = capsys.readouterr()
    out = cap.out + cap.err                                                    # notes go to stderr
    assert f"replay: {OLD} from file" in out and "REPLAY: 1 day(s)" in out and f"feed: replay for {OLD}" in out
    assert radar_runs() == [(OLD, "ok", True)]


def test_replay_of_a_kept_day_a_range_and_all(feed, monkeypatch):
    for back in (1, 2, 4):
        feed.days[D(back)] = names(f"day{back}")
    at(monkeypatch, 3)
    watch()
    at(monkeypatch, 0)
    watch()                                                                   # keeps D(4), D(2), D(1); D(3) is a gap
    feed.hits.clear()
    monkeypatch.setenv("GETEM_OFFLINE", "1")
    led_before = ledger()
    one = service.replay(RADAR, D(2), provider="mock")
    assert one["status"] == "ok" and one["data"]["replay"]["days"][0]["from"] == "archive"
    assert next(s for s in one["data"]["result"]["steps"] if s["name"] == "feed")["output"]["feed_date"] == D(2)
    rng = service.replay(RADAR, f"{D(4)}..{D(1)}", provider="mock")
    assert rng["status"] == "partial" and rng["exit_code"] == 5                # one day in the range is not kept
    assert [d["feed_date"] for d in rng["data"]["replay"]["days"]] == [D(4), D(2), D(1)]   # oldest first
    assert rng["data"]["replay"]["not_kept"] == [D(3)] and any(f"NOT KEPT" in w and D(3) in w for w in rng["warnings"])
    assert len({d["run_id"] for d in rng["data"]["replay"]["days"]}) == 3
    assert all(d["replayed"] and d["run_status"] == "ok" and d["scanned"] == 3 for d in rng["data"]["replay"]["days"])
    everything = service.replay(RADAR, "all", provider="mock")
    assert everything["status"] == "ok" and len(everything["data"]["replay"]["days"]) == 3
    assert radar_runs()[-7:] == [(D(2), "ok", True), (D(4), "ok", True), (D(2), "ok", True), (D(1), "ok", True),
                                 (D(4), "ok", True), (D(2), "ok", True), (D(1), "ok", True)]
    assert feed.hits == [] and ledger() == led_before                          # no downloads, ledger untouched
    seen = {s["key"]: s["first_seen"] for s in service.search_signals(RADAR)["data"]}
    assert seen == {f"day{b}roofinggroup.com": D(b) for b in (1, 2, 4)}
    assert service.replay(RADAR, f"{D(1)}..{D(4)}", provider="mock")["status"] == "usage"     # backwards
    assert service.replay(RADAR, "2020-01-01..2026-01-01", provider="mock")["status"] == "usage"   # too long
    assert service.replay(RADAR, "2026-01-01..2026-01-03", provider="mock")["status"] == "usage"   # nothing kept
    assert service.replay("no-such-method", "all")["status"] == "usage"


def test_replay_with_keep_imports_the_file_and_recovers_a_gap(feed, monkeypatch, tmp_path, capsys):
    feed.days[D(3)], feed.days[D(1)] = names("c"), names("a")
    at(monkeypatch, 2)
    watch()
    at(monkeypatch, 0)
    assert watch()["exit_code"] == 5 and ledger()[D(2)]["status"] == "gap"
    got = tmp_path / "from-a-friend.txt"
    got.write_text("\n".join(names("b")) + "\n")
    capsys.readouterr()
    assert main(["watch", RADAR, "--replay", str(got), "--feed-date", D(2), "--keep", "--provider", "mock"]) == 0
    assert "kept as recovered" in capsys.readouterr().out
    e = ledger()[D(2)]
    assert e["status"] == "recovered" and e["via"] == "import" and e["attempts"] == 1 and e["count"] == 3
    m = rollup.read_manifest()[D(2)]
    assert m["source"] == "import" and m["source_url"] == "from-a-friend.txt" and m["near_count"] == 1
    feed.hits.clear()
    assert watch()["status"] == "ok" and feed.hits == []                       # nothing left to fetch
    assert service.feed_ledger(RADAR)["status"] == "ok"


# -- guards -------------------------------------------------------------------------------------------------------

def test_compressed_files_are_size_capped_and_never_extracted(tmp_path, monkeypatch):
    monkeypatch.setattr(rollup, "NRD_MAX_TEXT_BYTES", 2000)
    bomb = tmp_path / f"{OLD}.txt.gz"
    bomb.write_bytes(gzip.compress(b"a.com\n" * 5000))
    with pytest.raises(ConnectorUnavailable, match="size cap"):
        rollup.read_domain_file(bomb)
    big = tmp_path / f"{OLD}.txt"
    big.write_bytes(b"a.com\n" * 1000)
    with pytest.raises(ConnectorUnavailable, match="cap"):                   # too large before unpacking
        rollup.read_domain_file(big)
    monkeypatch.setattr(rollup, "NRD_MAX_TEXT_BYTES", 10000)
    zbomb = tmp_path / f"{OLD}.zip"
    zbomb.write_bytes(nrd_zip([f"n{i}.com" for i in range(2000)]))           # small zip, large text inside
    assert zbomb.stat().st_size < 10000
    with pytest.raises(ConnectorUnavailable, match="cap"):
        rollup.read_domain_file(zbomb)
    monkeypatch.setattr(rollup, "NRD_MAX_TEXT_BYTES", 2000)
    many = tmp_path / "many.zip"
    with zipfile.ZipFile(many, "w") as zf:
        for i in range(9):
            zf.writestr(f"f{i}.txt", "a.com\n")
    with pytest.raises(ConnectorUnavailable, match="files inside"):
        rollup.read_domain_file(many)
    # through the method: a refused file is a missing feed, never a crash and never names
    r = service.replay(RADAR, str(bomb), provider="mock")
    assert r["status"] == "partial" and r["data"]["signals_stored"] == 0
    assert "could not be read" in next(s for s in r["data"]["result"]["steps"] if s["name"] == "feed")["output"]["note"]
    # a zip member that points outside is only ever read in memory
    monkeypatch.setattr(rollup, "NRD_MAX_TEXT_BYTES", 60 * 1024 * 1024)
    evil = tmp_path / "evil.zip"
    evil.write_bytes(nrd_zip(["texasroofinggroup.com"], member="../../../escaped.txt"))
    before = sorted(p.name for p in tmp_path.rglob("*"))
    assert rollup.read_domain_file(evil) == ["texasroofinggroup.com"]
    assert sorted(p.name for p in tmp_path.rglob("*")) == before and not (tmp_path.parent / "escaped.txt").exists()


@pytest.mark.parametrize("bad", ["../../etc/passwd", "2026-13-40", "2026-12-01/../x", "..", "2026-12-01x", ""])
def test_archive_dates_cannot_point_outside_the_archive(bad):
    with pytest.raises(ConnectorUnavailable):
        rollup.archive_file(bad)
    assert service.replay(RADAR, bad, provider="mock")["status"] == "usage"
    assert not (home() / "feeds").exists() or not any((home() / "feeds").rglob("*passwd*"))


def test_the_feed_address_can_be_replaced_and_bad_templates_are_refused(monkeypatch):
    assert rollup.nrd_url("2026-12-17").startswith("https://www.whoisds.com/")
    monkeypatch.setenv("GETEM_NRD_URL", "http://127.0.0.1:9/{date}/{token}")
    assert rollup.nrd_url("2026-12-17") == "http://127.0.0.1:9/2026-12-17/" + base64.b64encode(b"2026-12-17.zip").decode()
    monkeypatch.setenv("GETEM_NRD_URL", "http://127.0.0.1:9/{nope}")
    with pytest.raises(ConnectorUnavailable):
        rollup.nrd_url("2026-12-17")


def test_watch_help_documents_the_new_flags(capsys):
    with pytest.raises(SystemExit):
        main(["watch", "--help"])
    out = " ".join(capsys.readouterr().out.split())
    for word in ("--lookback", "--gaps", "--replay", "--feed-date", "--keep", "only a few days of free lists"):
        assert word in out, word
