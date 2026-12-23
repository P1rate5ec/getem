"""Robustness of every live-source parser of the Roll-Up Radar.

Review finding 19: "Live parsers are tested only on hand-written fixtures." Live captures
cannot be made here (the sandbox blocks the hosts; scripts/live_smoke.py is for the owner),
so this file does the next best thing:

  * reads realistic fixtures written from the public format documentation
    (fixtures/parsers/, every one labelled as hand-written, not a capture)
  * mutates them with a seeded, deterministic fuzzer (stdlib random, fixed seed): truncation,
    wrong types, huge fields, odd encodings, nested junk, HTML error pages, empty bodies
  * asserts each parser either returns a well-formed result or raises the connector's own
    ConnectorUnavailable; never another exception, never a hang (a time budget per call),
    and never a value that is not in the input (dates must be real dates read from the input)
  * sends the same junk through the real HTTP client from a loopback server, so the
    connectors around the parsers are covered too (there HTTPError, the shared client's
    "could not get an answer", is the other accepted failure)
"""

from __future__ import annotations

import copy
import gzip
import io
import json
import random
import re
import threading
import time
import zipfile
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

import getem.connectors as connectors
import getem.connectors.rollup as rollup
from getem.connectors import ConnectorUnavailable
from getem.core.http import HTTPError

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures" / "parsers"
OLD_FIX = ROOT / "fixtures" / "rollup-radar"
SEED = 20261219
CASES = 250            # mutated documents per parser
BUDGET_S = 1.0         # one parse of one document; the slowest honest case takes milliseconds


def load(name, folder=FIX):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def timed(fn, *a, **k):
    """Call fn; return ('ok', value) or ('unavailable', exc). Any other exception fails the
    test, and so does a call slower than the budget (a hang in the making)."""
    t = time.perf_counter()
    try:
        out = ("ok", fn(*a, **k))
    except ConnectorUnavailable as e:
        out = ("unavailable", e)
    took = time.perf_counter() - t
    assert took < BUDGET_S, f"{fn.__name__} took {took:.2f}s"
    return out


def is_day(v):
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        return False
    try:
        date.fromisoformat(v)
        return True
    except ValueError:
        return False


def strings_in(doc):
    """Every string anywhere in a JSON document (keys and values)."""
    out = []
    stack = [doc]
    while stack:
        x = stack.pop()
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, dict):
            stack += list(x.keys()) + list(x.values())
        elif isinstance(x, list):
            stack += x
    return out


# -- the mutation engine -----------------------------------------------------------------------

def junk_values(rnd):
    deep = []
    cur = deep
    for _ in range(60):
        nxt = []
        cur.append(nxt)
        cur = nxt
    return [None, True, False, 0, -1, 2 ** 63, 1e308, float("-inf"), "", " ", "x" * rnd.choice((300, 20000)),
            "\u0000\u202e\ufeff", "\ud800", "😀" * 50, "2026-13-45", "2026-02-30T00:00:00Z", "0000-00-00",
            "9999-99-99", "20261102", "not a date", "<html><body>Error</body></html>", "Null", "None",
            [], {}, [None], [[]], {"": {}}, deep, {"a": {"b": {"c": [1, "2", None]}}},
            ["registrar"], ["D"], "D", "D/A", "10-K", 12345, "0009000001", ["0009000001"], "Denver, CO"]


def paths(doc, prefix=()):
    yield prefix
    if isinstance(doc, dict):
        for k, v in doc.items():
            yield from paths(v, prefix + (k,))
    elif isinstance(doc, list):
        for i, v in enumerate(doc):
            yield from paths(v, prefix + (i,))


def get_at(doc, path):
    for p in path:
        doc = doc[p]
    return doc


def set_at(doc, path, value):
    if not path:
        return value
    get_at(doc, path[:-1])[path[-1]] = value
    return doc


def mutate_json(rnd, base):
    """One to four random edits of a JSON document."""
    doc = copy.deepcopy(base)
    for _ in range(rnd.randint(1, 4)):
        ps = list(paths(doc))
        path = rnd.choice(ps)
        op = rnd.random()
        if op < 0.55:
            doc = set_at(doc, path, rnd.choice(junk_values(rnd)))
        elif op < 0.7 and path:
            parent = get_at(doc, path[:-1])
            if isinstance(parent, dict):
                parent.pop(path[-1], None)
            elif isinstance(parent, list) and parent:
                parent.pop(path[-1] if path[-1] < len(parent) else -1)
        elif op < 0.8:
            doc = set_at(doc, path, [get_at(doc, path)])                       # wrapped in a list
        elif op < 0.9:
            v = get_at(doc, path)
            doc = set_at(doc, path, json.dumps(v) if not isinstance(v, str) else {"value": v})   # type swapped
        else:
            v = get_at(doc, path)
            if isinstance(v, list):
                doc = set_at(doc, path, v * rnd.choice((2, 50)))               # many copies
            elif isinstance(v, str):
                doc = set_at(doc, path, v[: rnd.randint(0, len(v))])           # truncated
    return doc


TOP_LEVEL_JUNK = [None, "", "null", 0, [], {}, "<!DOCTYPE html><html><body><h1>503 Service Unavailable</h1></body></html>",
                  ["not", "an", "object"], {"hits": None}, {"hits": {"hits": None}}, {"hits": []}, {"hits": {"hits": {}}},
                  {"events": "registration"}, {"entities": 7}, {"status": 5}, {"nameservers": "ns1.example.net"}]


def text_mutations(rnd, text, n):
    """Mutated copies of a text document: truncations, deleted/duplicated spans, junk inserts."""
    junk = ["<", ">", "</", "&", "&#0;", "&#xD800;", "&amp;lt;", "\x00", "\ufffd", "<![CDATA[", "]]>", "<!--",
            " " * 5000, "\t\n" * 2000, "9" * 400, "²²²²", "١٢٣٤", "Indefinite", "<value>", "</value>",
            "<html><body>Error</body></html>", "😀"]
    out = []
    for _ in range(n):
        t = text
        for _ in range(rnd.randint(1, 5)):
            op, i = rnd.random(), rnd.randint(0, len(t))
            if op < 0.3:
                t = t[:i]
            elif op < 0.5:
                j = rnd.randint(i, min(len(t), i + 400))
                t = t[:i] + t[j:]
            elif op < 0.7:
                j = rnd.randint(i, min(len(t), i + 200))
                t = t[:j] + t[i:j] * rnd.choice((2, 30)) + t[j:]
            else:
                t = t[:i] + rnd.choice(junk) + t[i:]
        out.append(t)
    return out


# -- RDAP ----------------------------------------------------------------------------------------

RDAP_KEYS = {"domain", "found", "registered", "registered_at", "expires", "last_changed", "registrar",
             "registrar_iana_id", "statuses", "nameservers", "source", "source_url", "retrieved_at"}


def check_rdap(doc, out):
    assert set(out) == RDAP_KEYS
    assert out["domain"] == "northstarroofinggroup.com" and out["found"] is True
    events = doc.get("events") if isinstance(doc, dict) else None
    dates = {}
    for e in events if isinstance(events, list) else []:
        if isinstance(e, dict):
            dates[str(e.get("eventAction") or "").lower()] = e.get("eventDate")
    for key, action in (("registered", "registration"), ("expires", "expiration"), ("last_changed", "last changed")):
        v = out[key]
        assert v is None or (is_day(v) and isinstance(dates.get(action), str) and dates[action].startswith(v)), (key, v)
    assert out["registered_at"] is None or out["registered_at"] == dates.get("registration")
    assert out["registrar"] is None or (isinstance(out["registrar"], str) and out["registrar"] in strings_in(doc)
                                         or out["registrar"] in {s.strip() for s in strings_in(doc)})
    assert out["registrar_iana_id"] is None or isinstance(out["registrar_iana_id"], str)
    assert isinstance(out["statuses"], list) and all(isinstance(s, str) for s in out["statuses"])
    assert isinstance(out["nameservers"], list) and all(isinstance(s, str) for s in out["nameservers"])
    # the registrant and the abuse contact are never read, whatever shape the answer has
    flat = json.dumps(out)
    assert "abuse@registrar.example" not in flat and "contact-registrant" not in flat and "5555550100" not in flat


def test_rdap_realistic_fixture_reads_registrar_and_dates_and_nothing_personal():
    doc = load("rdap-rfc9083-redacted.json")
    out = rollup.parse_rdap(doc, "northstarroofinggroup.com")
    check_rdap(doc, out)
    assert (out["registered"], out["expires"], out["last_changed"]) == ("2026-11-02", "2027-11-02", "2026-11-02")
    assert (out["registrar"], out["registrar_iana_id"]) == ("Example Registrar, LLC", "9999")
    assert out["nameservers"] == ["ns1.example-dns.net", "ns2.example-dns.net"] and len(out["statuses"]) == 3


def test_rdap_parser_survives_mutations():
    rnd = random.Random(SEED)
    bases = [load("rdap-rfc9083-redacted.json"), load("rdap-fremontelectriciangroup.json", OLD_FIX)]
    docs = TOP_LEVEL_JUNK + [mutate_json(rnd, rnd.choice(bases)) for _ in range(CASES)]
    for doc in docs:
        kind, out = timed(rollup.parse_rdap, doc, "northstarroofinggroup.com")
        assert kind == "ok"            # the parser has no reason to refuse: a bad answer reads as "not stated"
        check_rdap(doc, out)


# -- Cert Spotter ----------------------------------------------------------------------------------

def check_issuances(doc, out):
    assert set(out) == {"domain", "certificates", "first_issued", "latest_issued", "source", "source_url", "retrieved_at"}
    assert isinstance(out["certificates"], int) and out["certificates"] >= 0
    starts = [r.get("not_before") for r in doc if isinstance(r, dict)] if isinstance(doc, list) else []
    for key in ("first_issued", "latest_issued"):
        v = out[key]
        assert v is None or (is_day(v) and any(isinstance(s, str) and s.startswith(v) for s in starts)), (key, v)
    if out["first_issued"] and out["latest_issued"]:
        assert out["first_issued"] <= out["latest_issued"]


def test_cert_spotter_realistic_fixture():
    doc = load("certspotter-issuances-expanded.json")
    out = rollup.parse_issuances(doc, "northstarroofinggroup.com")
    check_issuances(doc, out)
    assert (out["first_issued"], out["latest_issued"]) == ("2026-11-03", "2026-11-10")


def test_cert_spotter_parser_survives_mutations():
    rnd = random.Random(SEED + 1)
    bases = [load("certspotter-issuances-expanded.json"), load("certspotter-issuances.json", OLD_FIX)]
    docs = TOP_LEVEL_JUNK + [mutate_json(rnd, rnd.choice(bases)) for _ in range(CASES)]
    for doc in docs:
        kind, out = timed(rollup.parse_issuances, doc, "northstarroofinggroup.com")
        assert kind == "ok"
        check_issuances(doc, out)


# -- EDGAR full-text search ----------------------------------------------------------------------------

def check_hits(doc, out):
    assert isinstance(out, list)
    texts = strings_in(doc)
    for rec in out:
        assert rec["form"] in ("D", "D/A")
        assert rec["entity"] is None or (isinstance(rec["entity"], str) and rec["entity"] and len(rec["entity"]) <= 400)
        assert rec["cik"] is None or (isinstance(rec["cik"], str) and rec["cik"] in texts)
        assert rec["filed"] is None or (is_day(rec["filed"]) and rec["filed"] in texts), rec["filed"]
        assert rec["accession"] is None or isinstance(rec["accession"], str)
        for k in ("location", "inc_state"):
            assert rec[k] is None or (isinstance(rec[k], str) and rec[k] in texts), (k, rec[k])
        assert rec["source_url"] is None or rec["source_url"].startswith("https://www.sec.gov/Archives/edgar/data/")
        assert rec["amount"] is None and rec["amount_sold"] is None        # never in the search answer
    total = rollup.edgar_total(doc)
    assert total is None or (isinstance(total, int) and not isinstance(total, bool))


def test_edgar_realistic_fixture_keeps_form_d_and_skips_a_10k():
    doc = load("edgar-fts-search-index.json")
    out = rollup.parse_edgar_hits(doc, '"Northstar Roofing Group"')
    check_hits(doc, out)
    assert [(r["form"], r["filed"], r["entity"]) for r in out] == [
        ("D", "2026-11-20", "Northstar Roofing Group LLC"), ("D/A", "2026-12-04", "Northstar Roofing Group LLC")]
    assert out[0]["source_url"] == ("https://www.sec.gov/Archives/edgar/data/9000001/000900000126000001/primary_doc.xml")
    assert (out[0]["location"], out[0]["inc_state"], out[0]["cik"]) == ("Denver, CO", "DE", "0009000001")
    assert rollup.edgar_total(doc) == 3


def test_edgar_search_parser_survives_mutations():
    rnd = random.Random(SEED + 2)
    bases = [load("edgar-fts-search-index.json"), load("edgar-fts-form-d.json", OLD_FIX),
             load("edgar-fts-filing-first.json", OLD_FIX)]
    docs = TOP_LEVEL_JUNK + [mutate_json(rnd, rnd.choice(bases)) for _ in range(CASES)]
    for doc in docs:
        kind, out = timed(rollup.parse_edgar_hits, doc, "q")
        assert kind == "ok"
        check_hits(doc, out)


def test_edgar_search_parser_is_linear_on_hostile_names():
    hit = load("edgar-fts-search-index.json")["hits"]["hits"][0]
    for name in (" " * 200_000 + "x", "(CIK " * 40_000, "  " * 100_000 + "(CIK 1)"):
        h = copy.deepcopy(hit)
        h["_source"]["display_names"] = [name]
        kind, out = timed(rollup.parse_edgar_hits, {"hits": {"hits": [h]}})
        check_hits({"hits": {"hits": [h]}}, out)


# -- Form D primary_doc.xml ----------------------------------------------------------------------------

FORM_D_KEYS = {"amount", "amount_sold", "entity_name", "state", "jurisdiction", "entity_type", "year_of_inc",
               "industry_group", "fund_type", "is_amendment", "date_of_first_sale", "related_persons"}


def check_form_d(text, out):
    assert set(out) == FORM_D_KEYS
    for k in ("amount", "amount_sold"):
        v = out[k]
        assert v is None or (type(v) is int and v >= 0 and str(v) in text), (k, v)
    y = out["year_of_inc"]
    assert y is None or (type(y) is int and 1000 <= y <= 9999 and str(y) in text)
    assert out["is_amendment"] in (None, True, False)
    assert out["date_of_first_sale"] is None or (is_day(out["date_of_first_sale"]) and out["date_of_first_sale"] in text)
    for k, cap in (("entity_name", 200), ("state", 20), ("jurisdiction", 60), ("entity_type", 60),
                   ("industry_group", 80), ("fund_type", 80)):
        v = out[k]
        assert v is None or (isinstance(v, str) and v == v.strip() and 0 < len(v) <= cap), (k, v)
    persons = out["related_persons"]
    assert isinstance(persons, list) and len(persons) <= rollup.FORM_D_MAX_PERSONS
    for p in persons:
        assert set(p) == {"name", "relationships"} and isinstance(p["name"], str) and 0 < len(p["name"]) <= 120
        assert all(isinstance(r, str) and r and len(r) <= 40 for r in p["relationships"])
    flat = json.dumps(out)
    assert "Example Street" not in flat and "555-555-0199" not in flat and "80202" not in flat


def test_form_d_realistic_fixture_reads_public_fields_and_no_address():
    text = (FIX / "form-d-primary-doc-full.xml").read_text(encoding="utf-8")
    out = rollup.parse_form_d_xml(text)
    check_form_d(text, out)
    assert out == {
        "amount": None, "amount_sold": 4250000, "entity_name": "Northstar Roofing Group LLC", "state": "CO",
        "jurisdiction": "DELAWARE", "entity_type": "Limited Liability Company", "year_of_inc": 2025,
        "industry_group": "Construction", "fund_type": None, "is_amendment": False, "date_of_first_sale": "2026-11-14",
        "related_persons": [{"name": "Alex Q Sample", "relationships": ["Executive Officer", "Director"]},
                            {"name": "Example Capital Partners IV, L.P.", "relationships": ["Promoter"]}]}


@pytest.mark.parametrize("name", ["form-d-primary-doc-full.xml", "form-d-apex-roofing.xml", "form-d-pooled-fund.xml",
                                  "form-d-primary-doc.xml"])
def test_form_d_parser_survives_mutations(name):
    folder = FIX if (FIX / name).exists() else OLD_FIX
    text = (folder / name).read_text(encoding="utf-8")
    rnd = random.Random(f"{SEED}:{name}")
    docs = [None, "", "null", 12345, b"<edgarSubmission/>", "<html><body>Server Error</body></html>",
            text.encode("utf-16").decode("latin-1"), text.encode("utf-8").decode("latin-1")]
    docs += text_mutations(rnd, text, CASES // 2)
    for doc in docs:
        kind, out = timed(rollup.parse_form_d_xml, doc)
        assert kind == "ok"
        check_form_d(str(doc or ""), out)
        a = rollup.parse_form_d_amounts(doc)
        assert set(a) == {"amount", "amount_sold"} and all(v is None or type(v) is int for v in a.values())


@pytest.mark.parametrize("hostile", [
    "<primaryIssuer>" * 8000,                                     # many openings, no closing tag
    "<relatedPersonInfo>" * 8000,
    "<edgarSubmission><primaryIssuer><entityName>" + " " * 60000 + "</primaryIssuer>",
    "<relatedPersonInfo><relationship>" + " \t" * 30000 + "</relatedPersonInfo>",
    "<relatedPersonInfo><relatedPersonName><firstName>" + " " * 60000 + "x</relatedPersonName></relatedPersonInfo>",
    "<primaryIssuer><yearOfInc>" * 4000 + "<value>²²²²</value></yearOfInc></primaryIssuer>",
    "<offeringSalesAmounts><totalOfferingAmount>" + "9" * 5000 + " " * 5000,
])
def test_form_d_parser_is_linear_on_hostile_documents(hostile):
    kind, out = timed(rollup.parse_form_d_xml, hostile)
    assert kind == "ok"
    check_form_d(hostile, out)


def test_form_d_year_must_be_four_ascii_digits():
    for v in ("²²²²", "١٢٣٤", "20 25", "202", "20251"):
        out = rollup.parse_form_d_xml(f"<primaryIssuer><yearOfInc><value>{v}</value></yearOfInc></primaryIssuer>")
        assert out["year_of_inc"] is None, v


# -- the WhoisDS zip and dated domain files -------------------------------------------------------------

def check_names(raw_text, out):
    assert isinstance(out, list) and len(out) == len(set(out))
    low = raw_text.lower()
    for d in out:
        assert isinstance(d, str) and d == d.lower() and "." in d and " " not in d and 0 < len(d) <= 253
        assert d in low


def zip_of(members, method=zipfile.ZIP_DEFLATED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", method) as zf:
        for name, data in members:
            zf.writestr(name, data)
    return buf.getvalue()


def test_feed_zip_parser_survives_mutations(tmp_path):
    rnd = random.Random(SEED + 3)
    sample = (OLD_FIX / "nrd-2026-12-17-sample.txt").read_text(encoding="utf-8")
    good = zip_of([("domain-names.txt", sample)])
    cases = [b"", b"PK", b"PK\x03\x04", b"<html><body>No file for this date</body></html>", b"\x1f\x8b\x08\x00",
             good[:-22], good[: len(good) // 2], gzip.compress(sample.encode()), good * 2,
             zip_of([]), zip_of([("dir/", "")]), zip_of([(f"f{i}.txt", "a.com") for i in range(9)]),
             zip_of([("domain-names.txt", "\ufeff" + sample)]), zip_of([("domain-names.txt", sample.encode("utf-16"))]),
             zip_of([("domain-names.txt", b"\xff\xfe\x00bad\x80\x81.com\n" + bytes(range(256)))]),
             zip_of([("../../../etc/passwd.txt", "evil.com\n")]), zip_of([("inner.zip", good)]),
             zip_of([("domain-names.txt", ("x" * 300 + ".com\n") * 10 + "a" * 100_000)]),
             zip_of([("domain-names.txt", sample)], zipfile.ZIP_STORED)]
    for _ in range(CASES):
        b = bytearray(good)
        for _ in range(rnd.randint(1, 8)):
            op, i = rnd.random(), rnd.randrange(len(b))
            if op < 0.6:
                b[i] = rnd.randrange(256)                               # flipped byte (CRC, header or data)
            elif op < 0.8:
                del b[i:]                                               # truncated download
            else:
                b[i:i] = bytes(rnd.randrange(256) for _ in range(rnd.randint(1, 64)))
            if not b:
                break
        cases.append(bytes(b))
    for raw in cases:
        kind, out = timed(rollup.parse_nrd_zip, raw)
        if kind == "ok":
            check_names(raw.decode("latin-1") + sample + "evil.com a.com", out)
        p = tmp_path / "2026-12-01.bin"
        p.write_bytes(raw)
        kind, out = timed(rollup.read_domain_file, p)
        if kind == "ok":
            check_names(raw.decode("utf-8", "replace") + raw.decode("latin-1") + sample + "evil.com a.com", out)


def test_plain_domain_text_never_invents_names():
    rnd = random.Random(SEED + 4)
    sample = (OLD_FIX / "nrd-2026-12-17-sample.txt").read_text(encoding="utf-8")
    for text in text_mutations(rnd, sample, CASES) + ["", "\n\n", "#comment.com\n", "a b.com\n", "x" * 400 + ".com"]:
        kind, out = timed(rollup.parse_nrd_text, text)
        assert kind == "ok"
        check_names(text, out)
        assert all(not d.startswith("#") for d in out)


# -- site status and parked detection --------------------------------------------------------------------

def test_parked_detection_and_title_survive_junk():
    rnd = random.Random(SEED + 5)
    page = ("<!DOCTYPE html><html><head><meta charset=utf-8><title>  Northstar   Roofing\nGroup </title></head>"
            "<body><h1>Welcome</h1><p>Serving Colorado since 2026.</p></body></html>")
    pages = text_mutations(rnd, page, CASES) + [None, "", 0, b"bytes", "<title>" * 5000, "<TITLE>x</TITLE>",
                                                 "<title>" + "a" * 5000 + "</title>", "\x00" * 4096]
    for snip in pages:
        for url in (None, "", "https://northstarroofinggroup.com/", "https://www.sedoparking.com/x", "not a url",
                    "http://[::1", 12):
            kind, parked = timed(rollup.looks_parked, snip, url)
            assert kind == "ok" and isinstance(parked, bool)
        kind, title = timed(rollup._title, snip)
        assert kind == "ok" and (title is None or (isinstance(title, str) and 0 < len(title) <= 120))
    assert rollup._title(page) == "Northstar Roofing Group"
    assert rollup.looks_parked("<p>This domain is for sale!</p>") and rollup.looks_parked("", "https://sedo.com/a")
    assert not rollup.looks_parked(page, "https://northstarroofinggroup.com/")


HOSTILE_PAGES = {     # tags opened over and over and never closed, about 1 MB each
    "open titles": "<title>" * 150_000,
    "titles without >": "<title" * 170_000,
    "open scripts": "<script>" * 125_000,
    "open scripts, one late >": "<script" * 140_000 + ">",
    "mixed hidden tags": "<script><style><noscript>" * 40_000,
    "bare <": "<" * 1_000_000,
}


@pytest.mark.parametrize("name", HOSTILE_PAGES)
def test_a_hostile_page_cannot_stall_the_page_reader(monkeypatch, name):
    monkeypatch.setattr(connectors, "_allowed", lambda url: True)
    monkeypatch.setattr(connectors, "request", lambda *a, **k: HOSTILE_PAGES[name])
    kind, pages = timed(connectors.fetch_pages, ["https://hostile.example/"])
    assert kind == "ok" and len(pages) == 1
    assert pages[0]["title"] == "" and len(pages[0]["text"]) <= 15000
    assert timed(rollup._title, HOSTILE_PAGES[name]) == ("ok", None)


def test_page_text_and_title_match_the_plain_patterns():
    """The linear-time helpers give what the simple (slow on junk) patterns give."""
    def plain_title(s):
        m = re.search(r"(?is)<title[^>]*>(.*?)</title>", s)
        return m.group(1) if m else None

    def plain_drop(s):
        return re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", s)

    def plain_strip(s):
        s = re.sub(r"(?s)<[^>]+>", " ", plain_drop(s))
        return re.sub(r"\s+", " ", connectors.html.unescape(s)).strip()

    rnd = random.Random(SEED + 7)
    bits = ["<title>", "<TITLE lang=en>", "</title>", "</Title>", "<title", "<script>", "<Script src=x>", "</script>",
            "<style>", "</STYLE>", "<noscript>", "</noscript>", "<script", "<", ">", "<>", "<p>", "</p>", "a", " b\n", "&lt;"]
    for _ in range(5000):
        s = "".join(rnd.choice(bits) for _ in range(rnd.randrange(14)))
        assert connectors._title_html(s) == plain_title(s), s
        assert connectors._drop_hidden(s) == plain_drop(s), s
        assert connectors._strip_html(s) == plain_strip(s), s


def test_site_status_record_is_well_formed_for_any_probe_answer(monkeypatch):
    rnd = random.Random(SEED + 6)
    monkeypatch.setattr(rollup, "_sleep", lambda s: None)
    monkeypatch.setattr(rollup, "_last_call", {})
    answers = [{"status": None, "final_url": None, "snippet": None, "error": "ConnectionRefusedError: refused"},
               {"status": 200, "final_url": "https://northstarroofinggroup.com/", "snippet": "", "error": None},
               {"status": 200, "final_url": "https://www.hugedomains.com/domain_profile.cfm?d=x", "snippet": None,
                "error": None},
               {"status": 503, "final_url": "https://northstarroofinggroup.com/", "snippet": "<html>busy</html>",
                "error": None},
               {"status": 301, "final_url": "https://othername.example/", "snippet": None, "error": None}]
    for snip in text_mutations(rnd, "<html><title>Home</title><body>domain is for sale</body></html>", 60):
        answers.append({"status": rnd.choice((200, 404, 500)), "final_url": rnd.choice((None, "https://x.example/")),
                        "snippet": snip, "error": None})
    for a in answers:
        monkeypatch.setattr(rollup, "probe", lambda url, a=a, **kw: {"url": url, "content_type": None, **a})
        kind, out = timed(rollup.site_status, domain="northstarroofinggroup.com")
        assert kind == "ok" and len(out) == 1
        rec = out[0]
        assert rec["state"] in ("no_response", "parked", "live", "error_status")
        assert rec["parked"] in (None, True, False) and (rec["parked"] is None) == (a["status"] is None)
        assert rec["status"] == a["status"] and (rec["title"] is None or len(rec["title"]) <= 120)


# -- the same junk through the real HTTP client, from a loopback server ---------------------------------

class Junk:
    """Answers every request with the next canned (status, content type, body)."""

    def __init__(self):
        self.answer = (200, "application/json", b"{}")
        junk = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                status, ctype, body = junk.answer
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


BODIES = [
    (200, "text/html", b"<!DOCTYPE html><html><body><h1>Error</h1><p>Something went wrong.</p></body></html>"),
    (200, "application/json", b""),
    (200, "application/json", b"{\"hits\": {\"hits\": [{\"_source\": "),          # truncated JSON
    (200, "application/json", b"[1, 2, 3]"),
    (200, "application/json", b"\"just a string\""),
    (200, "application/json", b"null"),
    (200, "application/json", json.dumps({"hits": {"hits": [{"_source": {"form": "D", "display_names": [7],
                                                                      "file_date": 20261102}}]}}).encode()),
    (200, "application/json", b"\xff\xfe{\x00}\x00"),                              # UTF-16 with a BOM
    (200, "application/zip", b"PK\x03\x04garbage"),
    (404, "text/html", b"<html>Not Found</html>"),
    (403, "text/html", b"<html>Undeclared Automated Tool</html>"),
    (503, "text/html", b"<html>Service Unavailable</html>"),
]


@pytest.fixture
def junk_server(monkeypatch, allow_local):
    s = Junk()
    allow_local(s.srv.server_address[1], hosts=("127.0.0.1",))
    monkeypatch.setenv("GETEM_CONTACT", "Pat Example pat.example@example.org")
    monkeypatch.setenv("GETEM_NO_CACHE", "1")
    monkeypatch.setenv("GETEM_NRD_URL", s.base + "/nrd/{token}")
    monkeypatch.setattr(rollup, "RDAP_URL", s.base + "/rdap/{domain}")
    monkeypatch.setattr(rollup, "CERTSPOTTER_URL", s.base + "/cert")
    monkeypatch.setattr(rollup, "EDGAR_FTS_URL", s.base + "/fts")
    monkeypatch.setattr(rollup, "_sleep", lambda s: None)
    monkeypatch.setattr(rollup, "_last_call", {})
    import getem.core.http as http_mod
    import types
    monkeypatch.setattr(http_mod, "time", types.SimpleNamespace(sleep=lambda s: None, time=time.time,
                                                                monotonic=time.monotonic))
    yield s
    s.srv.shutdown()
    s.srv.server_close()


def test_connectors_turn_any_junk_answer_into_a_clean_result_or_a_clean_failure(junk_server):
    calls = [("rdap_lookup", lambda: rollup.rdap_lookup(domain="northstarroofinggroup.com")),
             ("cert_transparency", lambda: rollup.cert_transparency(domain="northstarroofinggroup.com")),
             ("edgar_form_d", lambda: rollup.edgar_form_d(queries=['"Northstar Roofing Group"'], fetch_amounts=False)),
             ("edgar_form_d_search", lambda: rollup.edgar_form_d_search(queries=['"roofing group"'])),
             ("nrd_feed", lambda: rollup.nrd_feed(date="2026-12-01"))]
    for answer in BODIES:
        junk_server.answer = answer
        for name, call in calls:
            t = time.perf_counter()
            try:
                out = call()
            except (ConnectorUnavailable, HTTPError):
                continue
            finally:
                assert time.perf_counter() - t < 5, name
            assert isinstance(out, list), (name, answer)
            for rec in out:
                assert isinstance(rec, dict)
                for k in ("registered", "first_issued", "latest_issued", "filed"):
                    assert rec.get(k) is None or is_day(rec[k]), (name, k, rec.get(k))
            if name == "rdap_lookup":
                assert answer[0] == 404 or out[0]["registered"] is None      # junk never gives a date
                assert out[0]["found"] is (answer[0] != 404)
            if name == "nrd_feed":
                pytest.fail(f"the feed accepted junk as a day's list: {answer}")
