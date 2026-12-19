#!/usr/bin/env python3
"""Live smoke test of the Roll-Up Radar's sources, for the owner to run on a machine with
open network. Standard library only. It is NOT run by the test suite, and it was not run
by the person who wrote it (the sandbox blocks these hosts).

    GETEM_CONTACT="Your Name you@example.com" python3 scripts/live_smoke.py --live [--date YYYY-MM-DD] [--out DIR]

What it does, politely (one request per source, a pause between requests to one host,
getem's own HTTP client with its User-Agent and address rules; your contact goes to
sec.gov only):

  1. WhoisDS   downloads one day's free newly-registered-domain zip (default: yesterday, UTC)
  2. RDAP      looks up one .com name from that list (a flagged one if there is one)
  3. site      one GET of that name's web site
  4. Cert Spotter  the certificates issued for that name
  5. EDGAR     one full-text search for recent Form D filings ('"roofing group"')
  6. Form D    the primary_doc.xml of the first filing found

For each answer it runs getem's own parser and prints what matched the expected shape and
what did not, and saves the raw answer under --out (default ./live-smoke-<UTC time>/), with
a summary.json, so the owner can review the files and turn them into real fixtures (see
fixtures/parsers/README.md). Nothing is written to GETEM_HOME and nothing is sent anywhere
else. Exit 0 when every shape matched, 1 when something did not, 2 when it refused to run.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from getem.connectors import ConnectorUnavailable  # noqa: E402
from getem.connectors import rollup  # noqa: E402
from getem.core.env import getenv  # noqa: E402
from getem.core.http import HTTPError, probe, request  # noqa: E402
from getem.methods import _rollup as R  # noqa: E402

PAUSE_S = 3.0          # between two sources; each host is asked once
EDGAR_QUERY = '"roofing group"'


class Smoke:
    def __init__(self, out: Path) -> None:
        self.out = out
        self.rows: list[dict[str, Any]] = []

    def save(self, name: str, data: bytes | str) -> str:
        p = self.out / name
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return str(p)

    def report(self, source: str, url: str, checks: list[tuple[str, bool, str]], saved: list[str],
               error: str | None = None) -> None:
        ok = error is None and all(c[1] for c in checks)
        print(f"\n== {source}: {'SHAPE OK' if ok else 'MISMATCH' if error is None else 'FAILED'}  {url}")
        if error:
            print(f"   error: {error}")
        for what, good, detail in checks:
            print(f"   [{'ok' if good else 'NO'}] {what}" + (f": {detail}" if detail else ""))
        for s in saved:
            print(f"   saved: {s}")
        self.rows.append({"source": source, "url": url, "ok": ok, "error": error, "saved": saved,
                          "checks": [{"check": w, "ok": g, "detail": d} for w, g, d in checks]})


def fetch(url: str, **kw: Any) -> bytes:
    """One request through getem's client: its User-Agent, its address rules, one retry."""
    return request(url, parse="bytes", timeout=60, retries=1, **kw)


def jload(raw: bytes) -> Any:
    try:
        return json.loads(raw)
    except ValueError:
        return None


def step(smoke: Smoke, source: str, url: str, fn: Callable[[], tuple[list[tuple[str, bool, str]], list[str]]]) -> None:
    try:
        checks, saved = fn()
        smoke.report(source, url, checks, saved)
    except (HTTPError, ConnectorUnavailable, OSError, ValueError) as e:
        smoke.report(source, url, [], [], f"{type(e).__name__}: {str(e)[:300]}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true", help="really contact the live sources (required)")
    ap.add_argument("--date", help="feed day to fetch, YYYY-MM-DD (default: yesterday, UTC)")
    ap.add_argument("--out", help="folder for the raw answers (default: ./live-smoke-<UTC time>)")
    a = ap.parse_args(argv)
    if not a.live:
        print("live_smoke: refusing to run without --live (it contacts WhoisDS, Verisign RDAP, one web site, "
              "Cert Spotter and SEC EDGAR once each)", file=sys.stderr)
        return 2
    if not getenv("GETEM_CONTACT"):
        print('live_smoke: refusing to run without GETEM_CONTACT. The SEC asks every automated client for a real '
              'name and email: export GETEM_CONTACT="Your Name you@example.com"', file=sys.stderr)
        return 2
    try:
        ua = rollup.sec_user_agent()
    except ConnectorUnavailable as e:
        print(f"live_smoke: {e}", file=sys.stderr)
        return 2
    if os.environ.get("GETEM_OFFLINE"):
        print("live_smoke: GETEM_OFFLINE is set; unset it to run the live smoke test", file=sys.stderr)
        return 2
    day = R.parse_day(a.date) if a.date else datetime.now(timezone.utc).date() - timedelta(days=1)
    if day is None or day > datetime.now(timezone.utc).date():
        print(f"live_smoke: --date must be a past YYYY-MM-DD, got {a.date!r}", file=sys.stderr)
        return 2
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(a.out or f"live-smoke-{stamp}").resolve()
    out.mkdir(parents=True, exist_ok=True)
    smoke = Smoke(out)
    print(f"live smoke test, feed day {day}, raw answers in {out}")
    found: dict[str, Any] = {"name": None, "filing_xml": None}

    # 1. WhoisDS
    feed_url = rollup.nrd_url(day.isoformat())

    def feed() -> tuple[list[tuple[str, bool, str]], list[str]]:
        raw = fetch(feed_url, headers={"Accept": "application/zip, */*;q=0.5"})
        saved = [smoke.save(f"nrd-{day}.zip" if raw[:2] == b"PK" else f"nrd-{day}.unexpected", raw)]
        checks = [("answer is a zip file", raw[:4] == b"PK\x03\x04", f"{len(raw)} bytes, starts {raw[:8]!r}")]
        names: list[str] = []
        try:
            names = rollup.parse_nrd_zip(raw)
            checks.append(("parse_nrd_zip read it", True, f"{len(names)} names"))
        except ConnectorUnavailable as e:
            checks.append(("parse_nrd_zip read it", False, str(e)[:200]))
        com = [n for n in names if n.endswith(".com") and n.count(".") == 1]
        checks.append(("holds .com names", bool(com), f"{len(com)} .com"))
        checks.append(("names look like domain names", all(R.clean_domain(n) or not n.isascii() for n in names[:2000]),
                       "first 2000 checked"))
        flagged = R.filter_domains(names)["flagged"] if names else []
        checks.append(("the radar's filter ran on the day", True, f"{len(flagged)} flagged"))
        pick = next((c["domain"] for c in flagged if c["domain"].endswith(".com")), None) or (com[0] if com else None)
        found["name"] = pick
        return checks, saved

    step(smoke, "WhoisDS feed", feed_url, feed)
    name = found["name"] or "verisign.com"

    # 2. RDAP
    time.sleep(PAUSE_S)
    rdap_url = rollup.RDAP_URL.format(domain=urllib.parse.quote(name))

    def rdap() -> tuple[list[tuple[str, bool, str]], list[str]]:
        raw = fetch(rdap_url, headers={"Accept": "application/rdap+json, application/json"})
        saved = [smoke.save(f"rdap-{name}.json", raw)]
        doc = jload(raw)
        events = [e for e in (doc or {}).get("events") or [] if isinstance(e, dict)] if isinstance(doc, dict) else []
        ents = [e for e in (doc or {}).get("entities") or [] if isinstance(e, dict)] if isinstance(doc, dict) else []
        rec = rollup.parse_rdap(doc, name, rdap_url)
        return [("answer is a JSON object", isinstance(doc, dict), ""),
                ("objectClassName is 'domain'", isinstance(doc, dict) and doc.get("objectClassName") == "domain", ""),
                ("has a registration event", any(e.get("eventAction") == "registration" for e in events), ""),
                ("has an entity with the registrar role", any("registrar" in (e.get("roles") or []) for e in ents), ""),
                ("parse_rdap found the registration date", rec["registered"] is not None, str(rec["registered"])),
                ("parse_rdap found the registrar", rec["registrar"] is not None, str(rec["registrar"])),
                ("registrant identity was not read", "registrant" not in json.dumps(rec).lower(), "")], saved

    step(smoke, "Verisign RDAP", rdap_url, rdap)

    # 3. the site
    time.sleep(PAUSE_S)
    site_url = f"https://{name}/"

    def site() -> tuple[list[tuple[str, bool, str]], list[str]]:
        p = probe(site_url)
        saved = [smoke.save(f"site-{name}.json", json.dumps(p, indent=1))]
        status = p.get("status")
        return [("probe answered (a status or a clear error)", status is not None or bool(p.get("error")),
                 f"status {status}, error {p.get('error')}"),
                ("parked-page check ran", isinstance(rollup.looks_parked(p.get("snippet"), p.get("final_url")), bool),
                 f"parked={rollup.looks_parked(p.get('snippet'), p.get('final_url'))}"),
                ("title read when there is one", True, str(rollup._title(p.get("snippet"))))], saved

    step(smoke, "site status", site_url, site)

    # 4. Cert Spotter
    time.sleep(PAUSE_S)
    cert_params = {"domain": name, "include_subdomains": "true", "expand": "dns_names"}
    cert_url = rollup.CERTSPOTTER_URL + "?" + urllib.parse.urlencode(cert_params)

    def cert() -> tuple[list[tuple[str, bool, str]], list[str]]:
        raw = fetch(cert_url)
        saved = [smoke.save(f"certspotter-{name}.json", raw)]
        doc = jload(raw)
        rows = [r for r in doc if isinstance(r, dict)] if isinstance(doc, list) else []
        rec = rollup.parse_issuances(doc, name, cert_url)
        return [("answer is a JSON array", isinstance(doc, list), f"{len(rows)} issuance(s)"),
                ("every issuance has not_before", all("not_before" in r for r in rows), ""),
                ("parse_issuances counted them", rec["certificates"] == len(rows),
                 f"first {rec['first_issued']}, latest {rec['latest_issued']}")], saved

    step(smoke, "Cert Spotter", cert_url, cert)

    # 5. EDGAR full-text search
    time.sleep(PAUSE_S)
    since = (datetime.now(timezone.utc).date() - timedelta(days=30)).isoformat()
    until = datetime.now(timezone.utc).date().isoformat()
    fts_params = {"q": EDGAR_QUERY, "forms": "D", "dateRange": "custom", "startdt": since, "enddt": until}
    fts_url = rollup.EDGAR_FTS_URL + "?" + urllib.parse.urlencode(fts_params)

    def edgar() -> tuple[list[tuple[str, bool, str]], list[str]]:
        raw = fetch(fts_url, headers={"User-Agent": ua, "Accept": "application/json"})
        saved = [smoke.save("edgar-fts.json", raw)]
        doc = jload(raw)
        hits = ((doc or {}).get("hits") or {}).get("hits") if isinstance(doc, dict) else None
        srcs = [h.get("_source") for h in hits or [] if isinstance(h, dict)]
        want = {"ciks", "display_names", "file_date", "form", "adsh", "biz_locations", "inc_states"}
        missing = sorted({k for s in srcs if isinstance(s, dict) for k in want - set(s)})
        recs = rollup.parse_edgar_hits(doc, EDGAR_QUERY)
        found["filing_xml"] = next((r["source_url"] for r in recs if str(r.get("source_url") or "").endswith(".xml")), None)
        return [("answer has hits.hits", isinstance(hits, list), f"{len(hits or [])} hit(s)"),
                ("hits.total is read", rollup.edgar_total(doc) is not None, str(rollup.edgar_total(doc))),
                ("every _source has the fields getem reads", not missing, f"missing: {missing}" if missing else ""),
                ("parse_edgar_hits kept Form D filings", bool(recs) or not hits, f"{len(recs)} filing(s)"),
                ("filing dates are real dates", all(r["filed"] for r in recs), ""),
                ("archive links were built", all(r["source_url"] for r in recs), str(found["filing_xml"]))], saved

    step(smoke, "SEC EDGAR full-text search", fts_url, edgar)

    # 6. the first filing's primary_doc.xml
    if found["filing_xml"]:
        time.sleep(PAUSE_S)
        xml_url = found["filing_xml"]

        def form_d() -> tuple[list[tuple[str, bool, str]], list[str]]:
            raw = fetch(xml_url, headers={"User-Agent": ua, "Accept": "application/xml, text/xml, */*"})
            saved = [smoke.save("form-d-primary_doc.xml", raw)]
            text = raw.decode("utf-8", "replace")
            rec = rollup.parse_form_d_xml(text)
            return [("answer is a Form D submission", "<edgarSubmission" in text, ""),
                    ("issuer name read", rec["entity_name"] is not None, str(rec["entity_name"])),
                    ("state read", rec["state"] is not None, str(rec["state"])),
                    ("an amount read, or stated as indefinite", rec["amount"] is not None or "Indefinite" in text,
                     f"amount {rec['amount']}, sold {rec['amount_sold']}"),
                    ("related persons read", bool(rec["related_persons"]), f"{len(rec['related_persons'])}"),
                    ("no street address or phone read", "street" not in json.dumps(rec).lower(), "")], saved

        step(smoke, "Form D primary_doc.xml", xml_url, form_d)
    else:
        smoke.report("Form D primary_doc.xml", "-", [("a filing to read was found", False,
                                                       "the search gave no Form D XML link")], [])

    (out / "summary.json").write_text(json.dumps({"feed_day": day.isoformat(), "name": name, "at": stamp,
                                                  "results": smoke.rows}, indent=1), encoding="utf-8")
    bad = [r["source"] for r in smoke.rows if not r["ok"]]
    print(f"\n{len(smoke.rows) - len(bad)} of {len(smoke.rows)} sources matched the expected shape"
          + (f"; check: {', '.join(bad)}" if bad else "") + f"\nraw answers and summary.json: {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
