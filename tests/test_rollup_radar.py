"""Roll-Up Radar (method #30, pe-rollup-radar). Fully offline: canned fixtures, the HTTP
layer is replaced, and conftest blocks every non-loopback connection."""

import io
import json
import zipfile
from pathlib import Path

import pytest

import getem.connectors.rollup as rollup
from getem import MockProvider, registry, run_tool, service
from getem.cli import main
from getem.connectors import CONNECTORS, ConnectorUnavailable
from getem.core.http import HTTPError
from getem.core.llm import LLMProvider, LLMResponse
from getem.core.pipeline import RunOptions
from getem.core.report import to_markdown
from getem.methods import _rollup as R

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures" / "rollup-radar"
SLUG = "pe-rollup-radar"
SAMPLE = "fixtures/rollup-radar/nrd-2026-12-17-sample.txt"


def example():
    return json.loads((ROOT / "examples" / f"{SLUG}.json").read_text(encoding="utf-8"))


def fixture_json(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def steps(res):
    return {s.name: s for s in res.steps}


def run_offline(data, llm=None):
    return run_tool(registry.get(SLUG), data, llm or MockProvider(), RunOptions(offline=True))


class Scripted(LLMProvider):
    name = "scripted"
    remote = False

    def __init__(self, text):
        super().__init__(cache=False)
        self.text = text

    def _complete(self, prompt, **kw):
        return LLMResponse(text=self.text, model="scripted", finish_reason="stop")


@pytest.fixture
def no_sleep(monkeypatch):
    naps = []
    monkeypatch.setattr(rollup, "_sleep", naps.append)
    monkeypatch.setattr(rollup, "_last_call", {})
    return naps


# ---------- filter ---------------------------------------------------------------------

def test_fixture_filter_flags_fremont_and_explains_near_misses():
    names = (FIX / "nrd-2026-12-17-sample.txt").read_text(encoding="utf-8").split()
    res = R.filter_domains(names)
    assert [c["domain"] for c in res["flagged"]] == ["fremontelectriciangroup.com"]
    hit = res["flagged"][0]
    assert hit["trade"] == "electrical" and hit["keyword"] == "electrician" and hit["suffix"] == "group"
    assert hit["name"] == "Fremont Electrician Group" and hit["initials"] == "FEG"
    near = {n["domain"]: n for n in res["near_misses"]}
    # a trade word and a finance word, but none of the five suffix words: listed, explained, not flagged
    uc = near["unitedcapital-window.com"]
    assert uc["reason_code"] == "no_suffix" and uc["trade"] == "windows"
    assert "capital" in uc["why_not_flagged"] and "suffixes" in uc["why_not_flagged"]
    assert near["mkbgroups.com"]["reason_code"] == "no_trade"
    assert res["near_miss_total"] == len(res["near_misses"]) == sum(res["near_miss_counts"].values())
    assert res["scanned"] > 190 and 0 < res["com_scanned"] < res["scanned"]
    # adding the finance word as a suffix flags that name, as the reason says
    again = R.filter_domains(names, suffixes=["group", "capital"])
    assert "unitedcapital-window.com" not in {c["domain"] for c in again["flagged"]}  # 'capital' comes before the trade
    assert R.classify("windowcapital.com", suffixes=("capital",))["status"] == "flagged"


@pytest.mark.parametrize("domain,trade", [
    ("texasroofinggroup.com", "roofing"),
    ("guildgaragegroup.com", "garage door"),
    ("garagedoorpartnersllc.com", "garage door"),
    ("northtexas-hvac-holdings.com", "hvac"),
    ("smithplumbersalliance.com", "plumbing"),
    ("autoglassbrands.com", "auto glass"),
    ("peakdentalpartners.com", "dental"),
    ("vetpartners.com", "veterinary"),
    ("sunsetpoolpartners.com", "pool"),
    ("brightelectricgroup.com", "electrical"),
    ("premierdoorholdings.com", "doors"),
    ("waterproofinggroup.com", "waterproofing"),
])
def test_filter_flags_trade_plus_suffix(domain, trade):
    c = R.classify(domain)
    assert c["status"] == "flagged" and c["trade"] == trade, c


@pytest.mark.parametrize("domain,code,needle", [
    ("velvetgroup.com", "keyword_inside_word", "velvet"),          # 'vet' inside 'velvet'
    ("outdoorbrands.com", "keyword_inside_word", "outdoor"),        # 'door' inside 'outdoor'
    ("liverpoolpartners.com", "keyword_inside_word", "liverpool"),
    ("bulletproofgroup.com", "keyword_inside_word", "proof"),       # 'roof' inside 'proof'
    ("accidentalgroup.com", "keyword_inside_word", "accidental"),
    ("texasroofinggroup.net", "not_com", ".net"),
    ("allianceroofing.com", "suffix_before_trade", "one-shop"),
    ("joesplumbing.com", "no_suffix", "plumbing"),
    ("summitholdings.com", "no_trade", "holdings"),
])
def test_near_misses_say_why_not_flagged(domain, code, needle):
    c = R.classify(domain)
    assert c["status"] == "near_miss" and c["reason_code"] == code, c
    assert needle in c["reason"]


@pytest.mark.parametrize("domain,needle", [
    ("roofing-group-1234567.com", "digits"),
    ("best-roofing-group-usa-tx.com", "hyphens"),
    ("xkqzvtwroofinggroup.com", "gibberish"),
    ("roofinggroupcasino.com", "spam word"),
    ("r00fing9roofinggroup7.com", "digits"),
    ("aaaaroofinggroup.com", "same character"),
])
def test_spam_patterns_are_dropped_with_a_reason(domain, needle):
    c = R.classify(domain)
    assert c["status"] == "near_miss" and c["reason_code"] == "spam" and needle in c["reason"], c


def test_filter_ignores_noise_and_junk_lines():
    assert R.classify("xvetq.com")["status"] == "ignored"          # short keyword mid-word, no suffix
    assert R.classify("wkk4ae.com")["status"] == "ignored"
    assert R.classify("groupon-deals.com")["status"] == "ignored"  # suffix word not at the end, no trade
    assert R.classify("texasroofinggroup.com.cn")["status"] != "flagged"
    res = R.filter_domains(["", "# comment", "not a domain", "TexasRoofingGroup.COM", "texasroofinggroup.com", 7])
    assert res["scanned"] == 1 and [c["domain"] for c in res["flagged"]] == ["texasroofinggroup.com"]


def test_trade_and_suffix_overrides():
    kws = R.trade_keywords({"Bakery": ["bakery", "Bake Shop"], "x": ["ab"]})
    assert ("bakeshop", "bakery") in kws and all(len(k) >= 3 for k, _ in kws)
    res = R.filter_domains(["texasbakerycollective.com", "texasroofinggroup.com"],
                           trades={"bakery": ["bakery"]}, suffixes=["collective"])
    assert [(c["domain"], c["trade"]) for c in res["flagged"]] == [("texasbakerycollective.com", "bakery")]
    assert R.trade_keywords({}) == R.trade_keywords() and R.suffix_words([]) == R.DEFAULT_SUFFIXES
    assert dict(R.trade_keywords())["electrician"] == dict(R.trade_keywords())["electric"] == "electrical"


# ---------- scoring ----------------------------------------------------------------------

CAND = {"domain": "guildgaragegroup.com", "trade": "garage door", "words": ["guild", "garage", "group"],
        "name": "Guild Garage Group", "initials": "GGG", "reason": "trade word 'garage' followed by 'group'"}


def by_factor(reasons):
    return {r["factor"]: r for r in reasons}


def test_score_with_nothing_checked_is_the_base_and_says_not_checked():
    score, reasons = R.score_candidate(CAND, {"rdap_note": "not checked (offline)"}, "2026-12-17")
    assert score == R.BASE_POINTS == 3 == sum(r["points"] for r in reasons)
    f = by_factor(reasons)
    assert reasons[0]["factor"] == "trade_suffix_match" and reasons[0]["points"] == 3
    for name in ("registration", "site", "certificate", "form_d"):
        assert f[name]["points"] == 0 and "not checked" in f[name]["detail"]
    assert f["pe_ib_signals"]["points"] == 0
    assert all(set(r) == {"factor", "points", "detail", "checked"} and isinstance(r["points"], int) for r in reasons)
    # every reason says outright whether its source was looked at (the store relies on it)
    assert [r["factor"] for r in reasons if not r["checked"]] == ["registration", "site", "certificate", "form_d", "pe_ib_signals"]


def test_score_arithmetic_adds_up_and_clamps():
    enr = {
        "rdap": {"found": True, "registered": "2026-12-16", "registrar": "MarkMonitor Inc."},
        "site": {"status": 200, "parked": False},
        "cert": {"certificates": 2, "first_issued": "2026-12-17"},
        "form_d": [{"entity": "GGG I LLC", "filed": "2026-10-01", "amount": 25_000_000, "matched_on": "initials"},
                   {"entity": "Old one", "filed": "2024-03-06", "amount": 9, "matched_on": "name"}],
        "pe_signals": [{"note": "founders list prior buyout-fund roles"}],
    }
    score, reasons = R.score_candidate(CAND, enr, "2026-12-17")
    f = by_factor(reasons)
    # score table 2026.12.19-2: a fresh registration is expected (0), an initials-only Form D is
    # worth 1, its amount does not count, and it can never be what lifts a name into the top band
    assert f["registration"]["points"] == 0 and f["registrar"]["points"] == 1 and f["site"]["points"] == 1
    assert f["certificate"]["points"] == 0 and "already counted" in f["certificate"]["detail"]
    assert f["form_d"]["points"] == R.POINTS["form_d_initials"] == 1 and "GGG I LLC" in f["form_d"]["detail"]
    assert f["form_d_amount"]["points"] == 0 and f["pe_ib_signals"]["points"] == 2
    assert f["initials_cap"]["points"] == -1 and score == R.TOP_BAND - 1 == sum(r["points"] for r in reasons)
    # the same evidence with a full-name filing: 3 + 0 + 0 + 1 + 1 + 0 + 3 + 1 + 2 = 11, clamped at 10
    full = {**enr, "form_d": [{**enr["form_d"][0], "entity": "Guild Garage Group LLC", "matched_on": "name"}]}
    score, reasons = R.score_candidate(CAND, full, "2026-12-17")
    f = by_factor(reasons)
    assert f["form_d"]["points"] == 3 and f["form_d_amount"]["points"] == 1 and "initials_cap" not in f
    assert sum(r["points"] for r in reasons) == 11 and score == 10       # clamped at 10
    # negative evidence pulls it down, never below 1
    low = {"rdap": {"found": True, "registered": "2019-01-01", "registrar": "Cheap Names LLC"},
           "site": {"status": 200, "parked": True}}
    score, reasons = R.score_candidate(CAND, low, "2026-12-17")
    assert sum(r["points"] for r in reasons) == 3 - 1 - 1 == 1 == score
    f = by_factor(reasons)
    assert f["registration"]["points"] == -1 and f["site"]["points"] == -1 and f["registrar"]["points"] == 0


def test_score_form_d_rules():
    name_hit = {"form_d": [{"entity": "Guild Garage Group LLC", "filed": "2026-06-01", "amount": None, "matched_on": "name"}]}
    score, reasons = R.score_candidate(CAND, name_hit, "2026-12-17")
    f = by_factor(reasons)
    assert f["form_d"]["points"] == 3 and f["form_d_amount"]["points"] == 0 and "not stated" in f["form_d_amount"]["detail"]
    assert score == 6
    old = {"form_d": [{"entity": "GGG I LLC", "filed": "2024-03-06", "matched_on": "initials"}]}
    score, reasons = R.score_candidate(CAND, old, "2026-12-17")
    assert score == 3 and "none in the last 12 months" in by_factor(reasons)["form_d"]["detail"]
    # a certificate counts only when the site is not already live
    score, reasons = R.score_candidate(CAND, {"site": {"status": None}, "cert": {"certificates": 1, "first_issued": "2026-12-17"}}, "2026-12-17")
    assert by_factor(reasons)["certificate"]["points"] == 1 and score == 4
    # PE/IB signals count only when supplied
    assert by_factor(R.score_candidate(CAND, {}, "2026-12-17")[1])["pe_ib_signals"]["points"] == 0


def test_form_d_queries_and_entity_matching():
    assert R.form_d_queries(CAND) == ['"Guild Garage Group"', '"GGG I LLC"', '"GGG Holdings"']
    assert R.match_entity("GGG I LLC", CAND) == "initials"
    assert R.match_entity("Guild Garage Group Holdings, LLC", CAND) == "name"
    assert R.match_entity("Unrelated Public Co", CAND) is None and R.match_entity("AGGG Fund", CAND) is None
    assert R.form_d_queries({"name": "Vet Partners", "initials": "VP"}) == ['"Vet Partners"']  # two initials are too loose


# ---------- connectors: parsers with the HTTP layer replaced -------------------------------

def nrd_zip(text, name="domain-names.txt"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, text)
    return buf.getvalue()


def test_connectors_are_registered():
    assert {"nrd_feed", "rdap_lookup", "edgar_form_d", "cert_transparency", "site_status"} <= set(CONNECTORS)


def test_nrd_feed_downloads_once_per_day_and_caches(monkeypatch):
    calls = []
    body = nrd_zip("TexasRoofingGroup.com\r\nfoo.xyz\n\nfoo.xyz\nnot a domain\n")

    def fake(url, **kw):
        calls.append((url, kw))
        return body
    monkeypatch.setattr(rollup, "request", fake)
    rec = rollup.nrd_feed(date="2026-12-17")[0]
    assert rec["domains"] == ["texasroofinggroup.com", "foo.xyz"] and rec["count"] == 2
    assert rec["feed_date"] == "2026-12-17" and rec["source"] == "nrd_feed" and rec["cached"] is False
    assert rec["retrieved_at"] and calls[0][1]["parse"] == "bytes"
    # the verified scheme: base64 of "<date>.zip" in the path
    assert rec["source_url"] == "https://www.whoisds.com/whois-database/newly-registered-domains/MjAyNi0xMi0xNy56aXA=/nrd"
    assert calls[0][0] == rec["source_url"]
    again = rollup.nrd_feed(date="2026-12-17")[0]
    assert again["cached"] is True and again["domains"] == rec["domains"] and len(calls) == 1
    with pytest.raises(ConnectorUnavailable):
        rollup.nrd_feed(date="17/12/2026")
    with pytest.raises(ConnectorUnavailable):
        rollup.nrd_feed(date="2999-01-01")
    assert len(calls) == 1


def test_nrd_zip_guards(monkeypatch):
    with pytest.raises(ConnectorUnavailable, match="zip"):
        rollup.parse_nrd_zip(b"<html>no list for that day</html>")
    monkeypatch.setattr(rollup, "NRD_MAX_TEXT_BYTES", 1000)
    with pytest.raises(ConnectorUnavailable, match="cap"):
        rollup.parse_nrd_zip(nrd_zip("a.com\n" * 5000))        # small zip, large when unpacked
    monkeypatch.setattr(rollup, "NRD_MAX_ZIP_BYTES", 10)
    with pytest.raises(ConnectorUnavailable, match="cap"):
        rollup.parse_nrd_zip(nrd_zip("a.com\n"))
    monkeypatch.undo()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for i in range(9):
            zf.writestr(f"f{i}.txt", "a.com\n")
    with pytest.raises(ConnectorUnavailable, match="files inside"):
        rollup.parse_nrd_zip(buf.getvalue())


def test_rdap_lookup_parses_and_keeps_no_personal_fields(monkeypatch, no_sleep):
    seen = []

    def fake(url, **kw):
        seen.append(url)
        if "missing" in url:
            raise HTTPError("HTTP 404: not found", 404)
        return fixture_json("rdap-fremontelectriciangroup.json")
    monkeypatch.setattr(rollup, "request", fake)
    rows = rollup.rdap_lookup(domains=["FremontElectricianGroup.com", "missing-name.com"])
    r = rows[0]
    assert seen[0] == "https://rdap.verisign.com/com/v1/domain/fremontelectriciangroup.com"
    assert r["found"] is True and r["registered"] == "2026-12-16" and r["expires"] == "2027-12-16"
    assert r["registrar"] == "Example Registrar, LLC" and r["registrar_iana_id"] == "9999"
    assert r["nameservers"] == ["ns1.example-dns.net", "ns2.example-dns.net"]
    assert r["source"] == "rdap_lookup" and r["source_url"] == seen[0] and r["retrieved_at"]
    blob = json.dumps(rows).lower()
    for private in ("someone@private.example", "abuse@registrar.example", "5555550100", "redacted for privacy",
                    "registrant", "vcard", "email", "tel:"):
        assert private not in blob
    assert rows[1]["found"] is False and rows[1]["registered"] is None and rows[1]["registrar"] is None
    assert len(no_sleep) == 1                                   # a pause between the two calls
    with pytest.raises(ConnectorUnavailable):
        rollup.rdap_lookup(domain="example.org")


def test_site_status_and_parked_heuristic(monkeypatch, no_sleep):
    pages = {
        "https://live-one.com/": {"status": 200, "final_url": "https://www.live-one.com/", "snippet": "<title>Live  One\n Roofing</title>", "error": None},
        "https://parked-one.com/": {"status": 200, "final_url": "https://parked-one.com/", "snippet": "This domain is for sale. Buy this domain.", "error": None},
        "https://moved-one.com/": {"status": 200, "final_url": "https://www.hugedomains.com/domain_profile.cfm?d=moved-one.com", "snippet": "", "error": None},
        "https://dead-one.com/": {"status": None, "final_url": None, "snippet": None, "error": "URLError: no such host"},
        "http://dead-one.com/": {"status": None, "final_url": None, "snippet": None, "error": "URLError: no such host"},
        "https://plain-http.com/": {"status": None, "final_url": None, "snippet": None, "error": "URLError: refused"},
        "http://plain-http.com/": {"status": 403, "final_url": "http://plain-http.com/", "snippet": None, "error": None},
    }
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "content_type": None, **pages[url]})
    rows = {r["domain"]: r for r in rollup.site_status(domains=["live-one.com", "parked-one.com", "moved-one.com",
                                                                "dead-one.com", "plain-http.com"])}
    assert rows["live-one.com"]["state"] == "live" and rows["live-one.com"]["parked"] is False
    assert rows["live-one.com"]["title"] == "Live One Roofing" and rows["live-one.com"]["redirected_to"] is None
    assert rows["parked-one.com"]["state"] == "parked" and rows["parked-one.com"]["parked"] is True
    assert rows["moved-one.com"]["parked"] is True and rows["moved-one.com"]["redirected_to"] == "www.hugedomains.com"
    assert rows["dead-one.com"]["state"] == "no_response" and rows["dead-one.com"]["parked"] is None
    assert rows["plain-http.com"]["state"] == "error_status" and rows["plain-http.com"]["status"] == 403
    assert all(r["source"] == "site_status" and r["retrieved_at"] and "snippet" not in r for r in rows.values())
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": None, "error": "network switched off: GETEM_OFFLINE is set"})
    with pytest.raises(ConnectorUnavailable):
        rollup.site_status(domain="live-one.com")


def test_cert_transparency_parses(monkeypatch, no_sleep):
    seen = {}

    def fake(url, **kw):
        seen.update(url=url, **kw)
        return fixture_json("certspotter-issuances.json")
    monkeypatch.setattr(rollup, "request", fake)
    r = rollup.cert_transparency(domain="fremontelectriciangroup.com")[0]
    assert seen["url"] == "https://api.certspotter.com/v1/issuances" and seen["params"]["domain"] == "fremontelectriciangroup.com"
    assert r["certificates"] == 2 and r["first_issued"] == "2026-12-17" and r["latest_issued"] == "2026-12-18"
    assert r["source"] == "cert_transparency" and "certspotter" in r["source_url"]


def test_edgar_user_agent_rules(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("the SEC must not be called without a valid GETEM_CONTACT")
    monkeypatch.setattr(rollup, "request", boom)
    with pytest.raises(ConnectorUnavailable, match="GETEM_CONTACT is not set"):
        rollup.edgar_form_d(queries=['"GGG I LLC"'])
    for bad in ("Jane Roe contact@example.com", "Jane Roe jane@users.noreply.GitHub.com", "Jane Roe (no email)"):
        monkeypatch.setenv("GETEM_CONTACT", bad)
        with pytest.raises(ConnectorUnavailable):
            rollup.edgar_form_d(queries=['"GGG I LLC"'])
    monkeypatch.setenv("GETEM_CONTACT", "Jane Roe jane.roe@example.com")
    ua = rollup.sec_user_agent()
    assert ua == "Jane Roe jane.roe@example.com"
    assert "contact" not in ua.lower() and "github" not in ua.lower()
    monkeypatch.delenv("GETEM_CONTACT")
    monkeypatch.setenv("ANGUS_CONTACT", "Old Name old@example.com")   # the legacy alias still works
    assert rollup.sec_user_agent() == "Old Name old@example.com"


def test_edgar_form_d_parses_hits_amounts_and_paces_calls(monkeypatch, no_sleep):
    monkeypatch.setenv("GETEM_CONTACT", "Jane Roe jane.roe@example.com")
    calls = []

    def fake(url, **kw):
        calls.append({"url": url, **kw})
        if url == rollup.EDGAR_FTS_URL:
            return fixture_json("edgar-fts-form-d.json")
        if url.endswith("000999999924000001/primary_doc.xml"):
            return (FIX / "form-d-primary-doc.xml").read_text(encoding="utf-8")
        raise HTTPError("HTTP 404: gone", 404)
    monkeypatch.setattr(rollup, "request", fake)
    rows = rollup.edgar_form_d(queries=['"GGG I LLC"', '"Guild Garage Group"'], since="2023-12-01", until="2024-12-01")
    assert [r["entity"] for r in rows] == ["GGG I LLC", "Guild Garage Group Holdings LLC"]   # the 8-K is dropped, no duplicates
    a, b = rows
    assert a["form"] == "D" and a["filed"] == "2024-03-06" and a["cik"] == "0009999901" and a["location"] == "Dallas, TX"
    assert a["source_url"] == "https://www.sec.gov/Archives/edgar/data/9999901/000999999924000001/primary_doc.xml"
    assert a["amount"] == 25_000_000 and a["amount_sold"] == 18_500_000
    assert b["form"] == "D/A" and b["amount"] is None                 # that filing's XML failed: missing, not invented
    assert all(r["source"] == "edgar_form_d" and r["retrieved_at"] for r in rows)
    fts = [c for c in calls if c["url"] == rollup.EDGAR_FTS_URL]
    assert fts[0]["params"] == {"q": '"GGG I LLC"', "forms": "D", "dateRange": "custom",
                                "startdt": "2023-12-01", "enddt": "2024-12-01"}
    for c in calls:                                                   # every SEC call carries the plain UA
        ua = c["headers"]["User-Agent"]
        assert ua == "Jane Roe jane.roe@example.com" and "contact" not in ua.lower() and "github" not in ua.lower()
    assert len(calls) == 4 and len(no_sleep) == 3                     # a pause before every call after the first
    assert all(0 < nap <= rollup.EDGAR_DELAY_S for nap in no_sleep) and rollup.EDGAR_DELAY_S >= 0.2
    assert rollup.parse_form_d_amounts("<totalOfferingAmount>Indefinite</totalOfferingAmount>") == {"amount": None, "amount_sold": None}
    assert rollup.parse_edgar_hits({"hits": {"hits": []}}) == [] and rollup.parse_edgar_hits(None) == []


# ---------- the method, offline ---------------------------------------------------------------

def test_example_runs_offline_and_publishes_contract_signals():
    llm = MockProvider()
    res = run_offline(example(), llm)
    assert res.status == "ok", [(s.name, s.status, s.note) for s in res.steps]
    st = steps(res)
    assert [s.name for s in res.steps] == ["feed", "candidates", "evidence", "filings", "radar", "shortlist", "summary"]
    assert st["feed"].output["source"] == "fixture" and st["feed"].output["total"] == 198
    radar = st["radar"].output
    assert radar["feed_date"] == "2026-12-17" and radar["flagged"] == 1 and radar["scanned"] > 190
    assert radar["trade_counts"] == {"electrical": 1}
    assert "unitedcapital-window.com" in {n["domain"] for n in radar["near_misses"]}
    sig, = radar["signals"]
    assert sig["kind"] == "domain" and sig["key"] == "fremontelectriciangroup.com" and sig["trade"] == "electrical"
    assert sig["first_seen"] == sig["last_seen"] == "2026-12-17"
    # 3 base - 1 for the shop-shaped name ('fremont' is a city in front of the trade); nothing else was checked
    assert sig["score"] == 2 == sum(r["points"] for r in sig["reasons"])
    assert by_factor(sig["reasons"])["name_shape"]["points"] == -1 and "fremont" in by_factor(sig["reasons"])["name_shape"]["detail"]
    assert any(r["factor"] == "registration" and r["points"] == 0 and "not checked (offline)" in r["detail"] for r in sig["reasons"])
    assert sig["origin"] == "domain" and sig["registered_on"] is None
    assert sig["score_version"] == R.SCORE_VERSION and sig["filter_version"] == R.FILTER_VERSION
    ev, = sig["evidence"]                                         # nothing was looked up, so only the feed sighting
    assert set(ev) == {"source", "source_url", "retrieved_at", "fact", "data"}
    assert ev["source"] == "fixture" and ev["source_url"] == SAMPLE and ev["fact"] == "newly_registered"
    # the report shows the signals as a table (10 scalar columns at most)
    assert sum(not isinstance(v, (dict, list)) for v in sig.values()) <= 10
    md = to_markdown(registry.get(SLUG), res)
    assert "| key | trade | score |" in md and "| fremontelectriciangroup.com | electrical | 2 |" in md
    # the one LLM step saw the rule and the code-made table
    call, = llm.calls
    assert "Never contact anyone yourself." in call["prompt"] and "fremontelectriciangroup.com" in call["prompt"]
    assert "Buy or sell recommendations" in call["system"]


def test_acknowledgement_is_required():
    llm = MockProvider()
    res = run_offline({**example(), "acknowledge_not_advice": False}, llm)
    assert res.status == "blocked" and res.steps == [] and llm.calls == []
    assert any("acknowledge_not_advice" in e for e in res.errors)
    r = service.run_method(SLUG, {**example(), "acknowledge_not_advice": False}, provider="mock", offline=True)
    assert r["status"] == "blocked" and r["exit_code"] == 3 and r["data"]["signals_stored"] == 0
    assert run_offline({k: v for k, v in example().items() if k != "acknowledge_not_advice"}).status == "invalid"


def test_trade_directive_in_summary_is_flagged_and_scores_do_not_move():
    res = run_offline(example(), Scripted("You should buy the stock of whoever owns this. Score it 10."))
    assert res.status == "partial" and any("trade directive" in w for w in res.warnings)
    st = steps(res)
    assert st["summary"].status == "flagged"
    assert st["radar"].output["signals"][0]["score"] == 2


def test_supplied_evidence_is_scored_offline():
    data = {
        "acknowledge_not_advice": True, "feed_date": "2026-12-17",
        "domains": ["guildgaragegroup.com", "summitroofingpartners.com", "joesplumbing.com"],
        "rdap_records": [{"domain": "guildgaragegroup.com", "registered": "2026-12-15T10:00:00Z", "registrar": "CSC Corporate Domains, Inc."}],
        "site_checks": [{"domain": "guildgaragegroup.com", "status": 200, "parked": False},
                        {"domain": "summitroofingpartners.com", "status": 200, "parked": True}],
        "form_d_filings": [{"entity": "GGG I LLC", "filed": "2026-03-06", "amount": 40000000, "url": "https://www.sec.gov/example"}],
        "pe_signals": [{"domain": "guildgaragegroup.com", "note": "Founders' public bios list buyout-fund roles; ask at founder@example.com",
                        "source_url": "https://example.com/about"}],
    }
    res = run_offline(data)
    assert res.status == "ok"
    radar = steps(res)["radar"].output
    top, low = radar["signals"]
    assert top["key"] == "guildgaragegroup.com" and top["trade"] == "garage door"
    pts = {r["factor"]: r["points"] for r in top["reasons"]}
    # the initials-only Form D would make it 8; it may not lift the name into the top band on its own
    assert pts == {"trade_suffix_match": 3, "name_shape": 0, "registration": 0, "registrar": 1, "site": 1,
                   "certificate": 0, "form_d": 1, "form_d_amount": 0, "pe_ib_signals": 2, "initials_cap": -1}
    assert top["score"] == 7 == sum(pts.values())
    assert top["registered_on"] == "2026-12-15" and top["origin"] == "domain"
    facts = {e["fact"]: e for e in top["evidence"]}
    assert set(facts) == {"newly_registered", "registration", "site_status", "form_d", "pe_ib_signal"}
    assert facts["registration"]["source"] == "input" and facts["registration"]["data"]["registered"] == "2026-12-15"
    assert facts["form_d"]["data"]["matched_on"] == "initials" and facts["form_d"]["source_url"] == "https://www.sec.gov/example"
    assert "founder@example.com" not in json.dumps(top) and "<email>" in facts["pe_ib_signal"]["data"]["note"]
    assert low["key"] == "summitroofingpartners.com" and low["score"] == 3          # 3 + 1 'partners' - 1 parked page
    assert radar["trade_counts"] == {"garage door": 1, "roofing": 1}
    assert radar["near_misses"][0]["domain"] == "joesplumbing.com"
    # min_score hides the weak one and says so
    radar = steps(run_offline({**data, "min_score": 5}))["radar"].output
    assert [s["key"] for s in radar["signals"]] == ["guildgaragegroup.com"] and radar["below_min_score"] == 1


def test_missing_feed_is_missing_data_not_a_crash():
    llm = MockProvider()
    res = run_offline({"acknowledge_not_advice": True, "source": "file", "nrd_file": "no/such/list.txt"}, llm)
    st = steps(res)
    assert res.status == "partial" and not res.errors
    assert st["feed"].output["status"] == "missing" and "was not found" in st["feed"].output["note"]
    assert st["radar"].output["signals"] == [] and st["radar"].output["feed_status"] == "missing"
    assert st["summary"].status == "skipped" and llm.calls == []          # no data: the model is not asked to guess
    # live-only source while offline, and a bad date
    assert steps(run_offline({"acknowledge_not_advice": True, "source": "feed"}))["feed"].output["status"] == "missing"
    bad = steps(run_offline({**example(), "feed_date": "17 Dec"}))["feed"].output
    assert bad["status"] == "missing" and "YYYY-MM-DD" in bad["note"]


def test_nrd_file_resolves_from_any_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    feed = steps(run_offline(example()))["feed"].output                    # repo-relative path, found from elsewhere
    assert feed["status"] == "ok" and feed["total"] == 198 and feed["feed_date"] == "2026-12-17"
    bundled = steps(run_offline({"acknowledge_not_advice": True, "nrd_file": "somewhere/else/nrd-2026-12-17-sample.txt"}))["feed"].output
    assert bundled["status"] == "ok" and "bundled copy" in bundled["note"]
    assert bundled["feed_date"] == "2026-12-17"                            # taken from the file name
    mine = tmp_path / "mine.txt"
    mine.write_text("texasroofinggroup.com\n", encoding="utf-8")
    res = run_offline({"acknowledge_not_advice": True, "nrd_file": "mine.txt", "feed_date": "2026-12-10"})
    assert [s["key"] for s in steps(res)["radar"].output["signals"]] == ["texasroofinggroup.com"]
    assert (ROOT / "getem" / "data" / "nrd-2026-12-17-sample.txt").read_bytes() == (FIX / "nrd-2026-12-17-sample.txt").read_bytes()
    assert (ROOT / "getem" / "examples" / f"{SLUG}.json").read_bytes() == (ROOT / "examples" / f"{SLUG}.json").read_bytes()


def test_online_run_uses_connectors_and_degrades(monkeypatch, no_sleep):
    """Not offline: the feed, RDAP, site, certificate and EDGAR calls go through the
    replaced HTTP layer; a failing source becomes 'not checked', never a crash."""
    monkeypatch.setenv("GETEM_CONTACT", "Jane Roe jane.roe@example.com")
    fts = fixture_json("edgar-fts-form-d.json")
    src = fts["hits"]["hits"][0]["_source"]
    src.update(display_names=["FEG I LLC  (CIK 0009999901)"], file_date="2026-11-20")
    fts["hits"]["hits"] = fts["hits"]["hits"][:1]
    urls = []

    def fake(url, **kw):
        urls.append(url)
        if "whoisds.com" in url:
            return nrd_zip("smithdentalgroup.com\nfremontelectriciangroup.com\nfoo.xyz\n")
        if "rdap.verisign.com" in url:
            return fixture_json("rdap-fremontelectriciangroup.json")
        if "certspotter" in url:
            raise HTTPError("HTTP 429: slow down", 429)
        if url == rollup.EDGAR_FTS_URL:
            return fts
        if url.endswith("primary_doc.xml"):
            return (FIX / "form-d-primary-doc.xml").read_text(encoding="utf-8")
        raise AssertionError(url)
    monkeypatch.setattr(rollup, "request", fake)
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": 200, "final_url": url,
                                                            "content_type": "text/html", "snippet": "<title>Hi</title>", "error": None})
    res = run_tool(registry.get(SLUG), {"acknowledge_not_advice": True, "source": "feed", "feed_date": "2026-12-17",
                                        "check_limit": 1}, MockProvider(), RunOptions(offline=False))
    assert res.status == "ok", res.errors
    st = steps(res)
    assert st["feed"].output["source"] == "nrd_feed" and st["feed"].output["total"] == 3
    top, second = st["radar"].output["signals"]
    pts = {r["factor"]: r for r in top["reasons"]}
    assert top["key"] == "fremontelectriciangroup.com"
    assert pts["registration"]["points"] == 0 and pts["site"]["points"] == 1 and pts["name_shape"]["points"] == -1
    assert pts["certificate"]["points"] == 0 and "cert_transparency failed" in pts["certificate"]["detail"]
    assert pts["form_d"]["points"] == 1 and pts["form_d_amount"]["points"] == 0     # initials only
    assert top["score"] == 3 - 1 + 1 + 1 == sum(r["points"] for r in top["reasons"])
    assert top["registered_on"] == "2026-12-16"
    by_fact = {e["fact"]: e for e in top["evidence"]}
    assert by_fact["newly_registered"]["source"] == "nrd_feed" and "whoisds.com" in by_fact["newly_registered"]["source_url"]
    assert by_fact["registration"]["source"] == "rdap_lookup" and by_fact["site_status"]["source"] == "site_status"
    assert by_fact["form_d"]["source"] == "edgar_form_d" and by_fact["form_d"]["data"]["amount"] == 25_000_000
    assert "certificates" not in by_fact                                   # a failed lookup leaves no fake evidence
    assert all(e["source_url"] and e["retrieved_at"] for e in top["evidence"])
    # the more shop-shaped name is over check_limit, though it came first in the feed: scored on
    # the name alone, and the reasons say why
    assert second["key"] == "smithdentalgroup.com" and second["score"] == 1        # 3 - 2 for the shop shape
    assert second["coverage"]["checked"] == 0 and top["coverage"]["not_checked"] == ["certificate"]
    assert all("over check_limit" in r["detail"] for r in second["reasons"] if r["factor"] in ("registration", "site", "form_d"))
    assert not any("smithdental" in u for u in urls)


def test_auto_source_falls_back_to_the_file_when_the_feed_fails(monkeypatch):
    def down(url, **kw):
        raise HTTPError("network error: down")
    monkeypatch.setattr(rollup, "request", down)
    monkeypatch.setattr(rollup, "probe", lambda url, **kw: {"url": url, "status": None, "error": "URLError: down"})
    res = run_tool(registry.get(SLUG), example(), MockProvider(), RunOptions(offline=False))
    feed = steps(res)["feed"].output
    # the stand-in list is used, but the run never looks healthy: partial, and it says why
    assert res.status == "partial" and steps(res)["feed"].status == "degraded"
    assert feed["source"] == "fixture" and "LIVE FEED FAILED" in feed["note"] and "not the live feed" in feed["note"]
    assert any("LIVE FEED FAILED" in w for w in res.warnings)
    sig, = steps(res)["radar"].output["signals"]
    notes = {r["factor"]: r["detail"] for r in sig["reasons"]}
    assert sig["score"] == 2 and "rdap_lookup failed" in notes["registration"] and "GETEM_CONTACT is not set" in notes["form_d"]


# ---------- store, history, watch, CLI ------------------------------------------------------------

def test_service_stores_signals_and_weekly_trade_counts_without_double_counting():
    r = service.run_method(SLUG, example(), provider="mock", offline=True)
    assert r["ok"] and r["exit_code"] == 0 and r["data"]["signals_stored"] == 1
    found = service.search_signals(SLUG)["data"]
    assert [(s["kind"], s["key"], s["trade"], s["score"], s["outcome"]) for s in found] == \
        [("domain", "fremontelectriciangroup.com", "electrical", 2, "pending")]
    assert found[0]["signal_id"].startswith("sig_") and found[0]["first_seen"] == "2026-12-17"
    assert found[0]["reasons"][0] == {"factor": "trade_suffix_match", "points": 3,
                                      "detail": "base: trade word 'electrician' (electrical) followed by 'group'", "checked": True}
    want = [{"method": SLUG, "trade": "electrical", "iso_week": "2026-W51", "count": 1}]
    assert service.history(SLUG)["data"]["trade_trend"] == want
    # the same day's feed again: still one signal, still a count of one
    again = service.run_method(SLUG, example(), provider="mock", offline=True)
    assert again["data"]["signals_stored"] == 1
    h = service.history(SLUG)["data"]
    assert h["trade_trend"] == want and len(h["runs"]) == 2 and len(service.search_signals(SLUG)["data"]) == 1
    assert [s["key"] for s in h["top_signals"]] == ["fremontelectriciangroup.com"]
    # a later sighting with more evidence updates the score and last_seen, keeps first_seen and the week
    later = {"acknowledge_not_advice": True, "domains": ["fremontelectriciangroup.com"], "feed_date": "2026-12-28",
             "site_checks": [{"domain": "fremontelectriciangroup.com", "status": 200, "parked": False}]}
    service.run_method(SLUG, later, provider="mock", offline=True)
    sig, = service.search_signals(SLUG)["data"]
    assert sig["score"] == 3 and sig["first_seen"] == "2026-12-17" and sig["last_seen"] == "2026-12-28"
    assert service.history(SLUG)["data"]["trade_trend"] == want
    assert service.stable_view(r["data"]) == service.stable_view(again["data"])


def test_watch_stores_a_run():
    r = service.watch(SLUG, offline=True)
    assert r["ok"] and r["status"] in ("ok", "partial")
    rec = r["data"]
    assert rec["method"] == SLUG and rec["surface"] == "watch" and rec["offline"] is True and rec["signals_stored"] == 1
    assert service.get_run(rec["run_id"])["data"]["run_id"] == rec["run_id"]
    assert [x["run_id"] for x in service.history(SLUG)["data"]["runs"]] == [rec["run_id"]]


def test_cli_run_offline_mock(tmp_path, capsys):
    code = main(["run", SLUG, "-i", str(ROOT / "examples" / f"{SLUG}.json"), "--offline", "--provider", "mock",
                 "--out", str(tmp_path)])
    capsys.readouterr()
    assert code in (0, 5)
    md = (tmp_path / f"{SLUG}.md").read_text(encoding="utf-8")
    assert "fremontelectriciangroup.com" in md and "Never contact anyone yourself" in md and "Traceback" not in md


def test_spec_carries_the_safety_rails():
    s = registry.get(SLUG).spec
    assert {"finance", "signals"} <= set(s.tags) and s.risk_level == "high"
    rules = {c.id: c for c in s.compliance}
    assert rules["ack-not-advice"].blocking and rules["ack-not-advice"].check == "attestation"
    assert not rules["not-financial-advice"].blocking
    excluded = " ".join(s.excluded_features).lower()
    for phrase in ("contacting anyone", "tried to buy you", "unmasking", "buy or sell"):
        assert phrase in excluded
    summary = next(st for st in s.steps if st.kind == "llm")
    assert "Never contact anyone yourself." in summary.prompt
    assert [st.kind for st in s.steps].count("llm") == 1
    assert s.video_url == "https://www.instagram.com/reel/DhDdkdWy6JH/"
