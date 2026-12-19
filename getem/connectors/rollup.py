"""Connectors for the Roll-Up Radar (method #30, pe-rollup-radar). Standard library only.

nrd_feed            WhoisDS free daily newly-registered-domain list (a zip of one text file)
rdap_lookup         RDAP for .com at rdap.verisign.com: registration date and registrar
site_status         one polite GET per name: status, final URL, parked-page heuristic
cert_transparency   Cert Spotter: TLS certificates issued for the name
edgar_form_d        SEC EDGAR full-text search for Form D filings
edgar_form_d_search the same search, driven by trade and platform words (filing-first)
edgar_form_d_details the public fields of a Form D's own XML (amount, state, related persons)

Rules kept here: one feed download per day (cached on disk), a pause between calls to
the same host, no personal contact fields are ever read from RDAP (registrant identity
is redacted and getem never tries to unmask it), and the SEC is only called with a
real name and email from GETEM_CONTACT.
"""

from __future__ import annotations

import base64
import html
import io
import re
import time
import urllib.parse
import zipfile
from datetime import date, datetime, timedelta, timezone
from typing import Any

from . import ConnectorUnavailable, _now, connector
from ..core.env import flag, getenv, home
from ..core.http import HTTPError, cache_dir, probe, request

NRD_URL = "https://www.whoisds.com/whois-database/newly-registered-domains/{token}/nrd"
RDAP_URL = "https://rdap.verisign.com/com/v1/domain/{domain}"
CERTSPOTTER_URL = "https://api.certspotter.com/v1/issuances"
EDGAR_FTS_URL = "https://efts.sec.gov/LATEST/search-index"
EDGAR_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{file}"

NRD_MAX_ZIP_BYTES = 30 * 1024 * 1024      # the real file is well under 1 MB
NRD_MAX_TEXT_BYTES = 60 * 1024 * 1024     # zip-bomb guard: refuse anything that unpacks larger
NRD_MAX_MEMBERS = 5
NRD_MAX_DOMAINS = 2_000_000
RDAP_DELAY_S = 0.3
SITE_DELAY_S = 0.2
CERT_DELAY_S = 1.0
EDGAR_DELAY_S = 0.5                       # the SEC allows 10 requests a second; stay far below
SEC_BANNED_UA_WORDS = ("contact", "github")  # the SEC answered 403 "undeclared automated tool" for these
EDGAR_MAX_QUERIES = 6                     # per name lookup
EDGAR_SEARCH_MAX_QUERIES = 40             # per filing-first search (one query per trade)
EDGAR_DETAIL_MAX = 25                     # most filing XML documents read in one call
FORM_D_XML_MAX_CHARS = 2_000_000
FORM_D_MAX_PERSONS = 12

PARKED_MARKERS = ("domain is for sale", "this domain is parked", "domain parking", "buy this domain",
                  "this domain may be for sale", "parked free", "sedoparking", "parkingcrew", "bodis.com",
                  "hugedomains", "afternic", "dan.com", "parked domain", "domain has been registered",
                  "this web page is parked", "godaddy.com/forsale", "is parked", "namecheap parking")
PARKED_HOSTS = ("sedoparking.com", "sedo.com", "hugedomains.com", "afternic.com", "dan.com", "bodis.com",
                "parkingcrew.net", "above.com", "godaddy.com")

_sleep = time.sleep           # tests replace this
_last_call: dict[str, float] = {}


def _throttle(key: str, gap: float) -> None:
    """Wait so that calls to one host are at least 'gap' seconds apart."""
    last = _last_call.get(key)
    if last is not None:
        wait = gap - (time.monotonic() - last)
        if wait > 0:
            _sleep(wait)
    _last_call[key] = time.monotonic()


def _names(domain: Any = None, domains: Any = None, limit: int = 25) -> list[str]:
    raw = list(domains) if isinstance(domains, (list, tuple)) else ([domains] if domains else [])
    if domain:
        raw.insert(0, domain)
    out: list[str] = []
    for d in raw:
        d = str(d or "").strip().lower().rstrip(".")
        if re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9-]{1,63})+", d) and d not in out:
            out.append(d)
    if not out:
        raise ConnectorUnavailable("no domain name given")
    return out[:max(1, int(limit))]


def _day(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# -- nrd_feed ----------------------------------------------------------------------------

def nrd_url(day: str) -> str:
    """WhoisDS names each free daily file by the base64 of '<YYYY-MM-DD>.zip'."""
    token = base64.b64encode(f"{day}.zip".encode()).decode()
    return NRD_URL.format(token=urllib.parse.quote(token, safe="="))


def parse_nrd_text(text: str, limit: int = NRD_MAX_DOMAINS) -> list[str]:
    """One domain per line -> lower-case names, in order, without blanks or duplicates."""
    out: dict[str, None] = {}
    for line in text.splitlines():
        d = line.strip().lower().rstrip(".")
        if d and not d.startswith("#") and "." in d and " " not in d and len(d) <= 253:
            out.setdefault(d, None)
            if len(out) >= limit:
                break
    return list(out)


def parse_nrd_zip(raw: bytes) -> list[str]:
    """Read the one text file inside the WhoisDS zip. Guards against zip bombs: member
    count, declared size and the bytes actually read are all capped."""
    if len(raw) > NRD_MAX_ZIP_BYTES:
        raise ConnectorUnavailable(f"feed download is {len(raw)} bytes, over the {NRD_MAX_ZIP_BYTES}-byte cap")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as e:
        raise ConnectorUnavailable("the feed did not return a zip file (the list for that date may not "
                                   "be published yet, or is no longer on the free page)") from e
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos or len(infos) > NRD_MAX_MEMBERS:
            raise ConnectorUnavailable(f"unexpected feed zip: {len(infos)} files inside")
        info = next((i for i in infos if i.filename.lower().endswith(".txt")), infos[0])
        if info.file_size > NRD_MAX_TEXT_BYTES:
            raise ConnectorUnavailable(f"feed text claims {info.file_size} bytes, over the cap; refused")
        try:
            with zf.open(info) as fh:
                data = fh.read(NRD_MAX_TEXT_BYTES + 1)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as e:
            raise ConnectorUnavailable(f"could not unpack the feed zip: {type(e).__name__}") from e
    if len(data) > NRD_MAX_TEXT_BYTES:
        raise ConnectorUnavailable("feed text unpacks past the size cap; refused")
    return parse_nrd_text(data.decode("utf-8", "replace"))


def feed_archive_dir():
    """Where each day's raw name list is kept. Not a cache: nothing here expires."""
    return home() / "feeds" / "nrd"


@connector
def nrd_feed(date: Any = None, **_: Any) -> list[dict[str, Any]]:  # noqa: A002 (name used by callers)
    """WhoisDS free daily newly-registered-domain list for one day (default: yesterday, UTC).
    Returns one record: {feed_date, domains, count, source, source_url, retrieved_at, cached}.
    Every day's list is kept for good in <GETEM_HOME>/feeds/nrd/<date>.txt: a day is
    fetched once, and a kept day can be re-scored later (the free list only goes back a few days)."""
    day = _day(date) if date else datetime.now(timezone.utc).date() - timedelta(days=1)
    if day is None:
        raise ConnectorUnavailable(f"feed date must be YYYY-MM-DD, got {date!r}")
    if day > datetime.now(timezone.utc).date():
        raise ConnectorUnavailable(f"feed date {day} is in the future")
    url = nrd_url(day.isoformat())
    path = feed_archive_dir() / f"{day.isoformat()}.txt"
    base = {"feed_date": day.isoformat(), "source": "nrd_feed", "source_url": url}
    if not flag("GETEM_NO_CACHE"):
        try:
            text = path.read_text(encoding="utf-8")
            stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            names = parse_nrd_text(text)
            if names:
                return [{**base, "domains": names, "count": len(names), "retrieved_at": stamp, "cached": True}]
        except OSError:
            pass
    raw = request(url, parse="bytes", headers={"Accept": "application/zip, */*;q=0.5"}, timeout=60, retries=1)
    names = parse_nrd_zip(raw)
    if not names:
        raise ConnectorUnavailable(f"the feed for {day} held no domain names")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text("\n".join(names) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass
    return [{**base, "domains": names, "count": len(names), "retrieved_at": _now(), "cached": False}]


# -- rdap_lookup -------------------------------------------------------------------------

def parse_rdap(doc: Any, domain: str, url: str | None = None) -> dict[str, Any]:
    """Pull the registration date and the registrar out of an RDAP domain answer.
    Only the entity whose role is 'registrar' is read, and only its name and IANA id:
    registrant, admin, tech and abuse contacts are never read or stored."""
    doc = doc if isinstance(doc, dict) else {}
    events = {str(e.get("eventAction") or "").lower(): e.get("eventDate")
              for e in doc.get("events") or [] if isinstance(e, dict)}
    registrar = iana = None
    for ent in doc.get("entities") or []:
        if not isinstance(ent, dict) or "registrar" not in (ent.get("roles") or []):
            continue
        card = ent.get("vcardArray")
        for item in (card[1] if isinstance(card, list) and len(card) > 1 and isinstance(card[1], list) else []):
            if isinstance(item, list) and len(item) >= 4 and item[0] == "fn" and isinstance(item[3], str):
                registrar = item[3].strip() or None
        for pid in ent.get("publicIds") or []:
            if isinstance(pid, dict) and "iana" in str(pid.get("type") or "").lower():
                iana = str(pid.get("identifier") or "") or None
        break
    reg = events.get("registration")
    return {
        "domain": domain, "found": True,
        "registered": str(reg)[:10] if reg else None, "registered_at": reg or None,
        "expires": str(events["expiration"])[:10] if events.get("expiration") else None,
        "last_changed": str(events["last changed"])[:10] if events.get("last changed") else None,
        "registrar": registrar, "registrar_iana_id": iana,
        "statuses": [str(s) for s in doc.get("status") or [] if isinstance(s, str)],
        "nameservers": sorted({str(n.get("ldhName") or "").lower() for n in doc.get("nameservers") or []
                               if isinstance(n, dict) and n.get("ldhName")}),
        "source": "rdap_lookup", "source_url": url or RDAP_URL.format(domain=domain), "retrieved_at": _now(),
    }


@connector
def rdap_lookup(domain: Any = None, domains: Any = None, limit: int = 25, **_: Any) -> list[dict[str, Any]]:
    """RDAP (Verisign, .com only): registration date and registrar for each name. A name
    with no RDAP record comes back with found=False and null fields."""
    out = []
    for d in _names(domain, domains, limit):
        if not d.endswith(".com") or d.count(".") != 1:
            raise ConnectorUnavailable(f"rdap_lookup only covers .com names, got '{d}'")
        url = RDAP_URL.format(domain=urllib.parse.quote(d))
        _throttle("rdap", RDAP_DELAY_S)
        try:
            doc = request(url, headers={"Accept": "application/rdap+json, application/json"}, timeout=20, retries=1)
        except HTTPError as e:
            if e.status != 404:
                raise
            out.append({"domain": d, "found": False, "registered": None, "registered_at": None, "expires": None,
                        "last_changed": None, "registrar": None, "registrar_iana_id": None, "statuses": [],
                        "nameservers": [], "source": "rdap_lookup", "source_url": url, "retrieved_at": _now()})
            continue
        out.append(parse_rdap(doc, d, url))
    return out


# -- site_status -------------------------------------------------------------------------

def looks_parked(snippet: Any, final_url: Any = None) -> bool:
    """Heuristic: parking / for-sale page markers in the first bytes, or a parking host."""
    text = str(snippet or "").lower()
    host = (urllib.parse.urlsplit(str(final_url or "")).hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in PARKED_HOSTS):
        return True
    return any(m in text for m in PARKED_MARKERS)


def _title(snippet: Any) -> str | None:
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", str(snippet or ""))
    return re.sub(r"\s+", " ", m.group(1)).strip()[:120] or None if m else None


@connector
def site_status(domain: Any = None, domains: Any = None, limit: int = 25, **_: Any) -> list[dict[str, Any]]:
    """One GET per name (https, then http if that fails): HTTP status, final URL, whether
    it moved to another host, and a parked-page guess. No crawling, no retries."""
    out = []
    for d in _names(domain, domains, limit):
        _throttle("site", SITE_DELAY_S)
        p = probe(f"https://{d}/")
        if p.get("error") and "network switched off" in str(p["error"]):
            raise ConnectorUnavailable(p["error"])
        if p.get("status") is None:
            alt = probe(f"http://{d}/")
            if alt.get("status") is not None:
                p = alt
        final = p.get("final_url")
        host = (urllib.parse.urlsplit(str(final or "")).hostname or "").lower()
        status = p.get("status")
        parked = looks_parked(p.get("snippet"), final) if status is not None else None
        state = ("no_response" if status is None else "parked" if parked
                 else "live" if 200 <= status < 400 else "error_status")
        out.append({"domain": d, "status": status, "state": state, "final_url": final, "parked": parked,
                    "redirected_to": host if host and host != d and host != "www." + d else None,
                    "title": _title(p.get("snippet")), "error": p.get("error"),
                    "source": "site_status", "source_url": p.get("url"), "retrieved_at": _now()})
    return out


# -- cert_transparency -------------------------------------------------------------------

def parse_issuances(doc: Any, domain: str, url: str | None = None) -> dict[str, Any]:
    rows = [r for r in doc if isinstance(r, dict)] if isinstance(doc, list) else []
    starts = sorted(str(r["not_before"])[:10] for r in rows if r.get("not_before"))
    return {"domain": domain, "certificates": len(rows), "first_issued": starts[0] if starts else None,
            "latest_issued": starts[-1] if starts else None, "source": "cert_transparency",
            "source_url": url, "retrieved_at": _now()}


@connector
def cert_transparency(domain: Any = None, domains: Any = None, limit: int = 10, **_: Any) -> list[dict[str, Any]]:
    """Cert Spotter (free, keyless, small hourly quota): TLS certificates issued for the
    name and its subdomains. A failure here is missing evidence, not an error."""
    out = []
    for d in _names(domain, domains, limit):
        params = {"domain": d, "include_subdomains": "true", "expand": "dns_names"}
        _throttle("cert", CERT_DELAY_S)
        doc = request(CERTSPOTTER_URL, params=params, timeout=20, retries=0)
        out.append(parse_issuances(doc, d, CERTSPOTTER_URL + "?" + urllib.parse.urlencode(params)))
    return out


# -- edgar_form_d --------------------------------------------------------------------------

def sec_user_agent() -> str:
    """The User-Agent for sec.gov: the name and email from GETEM_CONTACT and nothing else
    (the SEC fair-access format). Raises ConnectorUnavailable when it is not set, has no
    email, or holds a word the SEC rejected in testing ('contact', 'github')."""
    raw = re.sub(r"[\r\n\t]+", " ", getenv("GETEM_CONTACT") or "").strip()
    if not raw:
        raise ConnectorUnavailable('GETEM_CONTACT is not set. The SEC asks for a real name and email: '
                                   'export GETEM_CONTACT="Your Name you@example.com"')
    if not re.search(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", raw):
        raise ConnectorUnavailable("GETEM_CONTACT needs a name and an email address for the SEC")
    low = raw.lower()
    bad = [w for w in SEC_BANNED_UA_WORDS if w in low]
    if bad:
        raise ConnectorUnavailable(f"GETEM_CONTACT holds the word(s) {', '.join(bad)}, which the SEC rejects in a "
                                   "User-Agent (403 'undeclared automated tool'). Use a plain name and another address.")
    return raw


def edgar_total(doc: Any) -> int | None:
    """How many filings the search matched in all (one answer holds the first page only)."""
    total = ((doc or {}).get("hits") or {}).get("total") if isinstance(doc, dict) else None
    v = total.get("value") if isinstance(total, dict) else total
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def parse_edgar_hits(doc: Any, query: str = "") -> list[dict[str, Any]]:
    """EDGAR full-text search answer -> Form D filings (D and D/A only)."""
    hits = ((doc or {}).get("hits") or {}).get("hits") if isinstance(doc, dict) else None
    out = []
    for h in hits or []:
        src = h.get("_source") if isinstance(h, dict) else None
        if not isinstance(src, dict):
            continue
        form = str(src.get("form") or src.get("file_type") or "")
        if form not in ("D", "D/A"):
            continue
        names = [n for n in src.get("display_names") or [] if isinstance(n, str)]
        entity = re.sub(r"\s*\(CIK \d+\)\s*$", "", names[0]).strip() if names else None
        entity = re.sub(r"\s{2,}", " ", entity) if entity else None
        ciks = [c for c in src.get("ciks") or [] if isinstance(c, str)]
        adsh = str(src.get("adsh") or str(h.get("_id") or "").split(":")[0])
        fname = str(h.get("_id") or "").split(":")[1] if ":" in str(h.get("_id") or "") else ""
        url = None
        if ciks and ciks[0].isdigit() and re.fullmatch(r"[\d-]+", adsh or "x") and adsh:
            url = EDGAR_ARCHIVE_URL.format(cik=int(ciks[0]), folder=adsh.replace("-", ""),
                                           file=urllib.parse.quote(fname) if fname else adsh + "-index.htm")
        out.append({"entity": entity, "cik": ciks[0] if ciks else None, "form": form,
                    "filed": src.get("file_date") or None, "accession": adsh or None,
                    "location": (src.get("biz_locations") or [None])[0], "inc_state": (src.get("inc_states") or [None])[0],
                    "amount": None, "amount_sold": None, "query": query,
                    "source": "edgar_form_d", "source_url": url, "retrieved_at": _now()})
    return out


def parse_form_d_amounts(xml_text: Any) -> dict[str, Any]:
    """Offering amounts from a Form D primary_doc.xml. 'Indefinite' or absent -> None."""
    def num(tag: str) -> int | None:
        m = re.search(rf"<{tag}>\s*(\d+)\s*</{tag}>", str(xml_text or ""))
        return int(m.group(1)) if m else None
    return {"amount": num("totalOfferingAmount"), "amount_sold": num("totalAmountSold")}


def _xml_text(block: str, tag: str, cap: int = 120) -> str | None:
    m = re.search(rf"<{tag}>\s*([^<]*?)\s*</{tag}>", block)
    if not m:
        return None
    v = re.sub(r"[\x00-\x1f\x7f]+", " ", html.unescape(m.group(1))).strip()
    return v[:cap] or None


def parse_form_d_xml(xml_text: Any) -> dict[str, Any]:
    """The public fields of a Form D primary_doc.xml that the radar uses: amounts, the
    issuer's name, state, legal form, year of incorporation and industry group, whether
    it is an amendment, and the related persons' names and roles exactly as filed.

    Read with plain pattern matching (no XML parser, so no entity-expansion tricks) and
    capped in size. Street addresses and phone numbers in the filing are never read.
    Anything absent is None (or an empty list): missing, not invented."""
    x = str(xml_text or "")[:FORM_D_XML_MAX_CHARS]
    issuer = (re.search(r"<primaryIssuer>(.*?)</primaryIssuer>", x, re.S) or [None, ""])[1]
    addr = (re.search(r"<issuerAddress>(.*?)</issuerAddress>", issuer, re.S) or [None, ""])[1]
    year = (re.search(r"<yearOfInc>(.*?)</yearOfInc>", issuer, re.S) or [None, ""])[1]
    y = _xml_text(year, "value")
    amend = _xml_text(x, "isAmendment")
    first = _day(_xml_text((re.search(r"<dateOfFirstSale>(.*?)</dateOfFirstSale>", x, re.S) or [None, ""])[1], "value"))
    persons: list[dict[str, Any]] = []
    for block in re.findall(r"<relatedPersonInfo>(.*?)</relatedPersonInfo>", x, re.S):
        nm = (re.search(r"<relatedPersonName>(.*?)</relatedPersonName>", block, re.S) or [None, ""])[1]
        parts = [_xml_text(nm, t, 60) for t in ("firstName", "middleName", "lastName")]
        name = " ".join(p for p in parts if p and p not in ("-", "N/A", "n/a"))
        if not name:
            continue
        roles = [re.sub(r"\s+", " ", html.unescape(r)).strip()[:40]
                 for r in re.findall(r"<relationship>\s*([^<]*?)\s*</relationship>", block)]
        persons.append({"name": name[:120], "relationships": [r for r in roles if r]})
        if len(persons) >= FORM_D_MAX_PERSONS:
            break
    return {**parse_form_d_amounts(x),
            "entity_name": _xml_text(issuer, "entityName", 200),
            "state": _xml_text(addr, "stateOrCountry", 20),
            "jurisdiction": _xml_text(issuer, "jurisdictionOfInc", 60),
            "entity_type": _xml_text(issuer, "entityType", 60),
            "year_of_inc": int(y) if y and y.isdigit() and len(y) == 4 else None,
            "industry_group": _xml_text(x, "industryGroupType", 80),
            "fund_type": _xml_text(x, "investmentFundType", 80),
            "is_amendment": {"true": True, "false": False}.get(str(amend).lower()) if amend else None,
            "date_of_first_sale": first.isoformat() if first else None,
            "related_persons": persons}


def _queries(queries: Any, query: Any = None) -> list[str]:
    raw = ([query] if query else []) + (list(queries) if isinstance(queries, (list, tuple)) else [queries] if queries else [])
    return list(dict.fromkeys(str(q).strip() for q in raw if str(q or "").strip()))


@connector
def edgar_form_d(queries: Any = None, query: Any = None, since: Any = None, until: Any = None, limit: int = 10,
                 fetch_amounts: Any = True, **_: Any) -> list[dict[str, Any]]:
    """SEC EDGAR full-text search for Form D filings whose text matches each query phrase
    (e.g. '"Guild Garage Group"' or '"GGG I LLC"') between 'since' and 'until' (default:
    the last 12 months). With fetch_amounts, the offering amount is read from the first
    few filings' own XML. Needs GETEM_CONTACT; see sec_user_agent."""
    ua = sec_user_agent()  # before any network call
    qs = _queries(queries, query)
    if not qs:
        raise ConnectorUnavailable("no search phrase given")
    end = _day(until) or datetime.now(timezone.utc).date()
    start = _day(since) or end - timedelta(days=365)
    headers = {"User-Agent": ua, "Accept": "application/json"}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for q in qs[:EDGAR_MAX_QUERIES]:
        _throttle("sec", EDGAR_DELAY_S)
        doc = request(EDGAR_FTS_URL, params={"q": q, "forms": "D", "dateRange": "custom",
                                             "startdt": start.isoformat(), "enddt": end.isoformat()},
                      headers=headers, timeout=30, retries=1)
        for rec in parse_edgar_hits(doc, q):
            key = rec["accession"] or f"{rec['entity']}|{rec['filed']}"
            if key not in seen:
                seen.add(key)
                out.append(rec)
    out = out[:max(1, int(limit))]
    if fetch_amounts:
        for rec in out[:3]:
            url = rec.get("source_url") or ""
            if not url.endswith(".xml"):
                continue
            _throttle("sec", EDGAR_DELAY_S)
            try:
                rec.update(parse_form_d_amounts(request(url, parse="text", timeout=30, retries=0,
                                                        headers={"User-Agent": ua, "Accept": "application/xml, text/xml, */*"})))
            except HTTPError:
                pass  # amount stays None (missing, not invented)
    return out


@connector
def edgar_form_d_search(queries: Any = None, since: Any = None, until: Any = None, per_query: int = 100,
                        max_queries: int = EDGAR_SEARCH_MAX_QUERIES, **_: Any) -> list[dict[str, Any]]:
    """Filing-first search: Form D filings between 'since' and 'until' (default: the last
    30 days) whose text matches each query (for example '"roofing group" OR "roofing
    partners"'). One call per query, paced like every SEC call, first page of results
    only. Returns one record: {filings, queries: [{query, total, returned, error}],
    since, until}. A query that fails is reported in 'queries' with its error; when every
    query fails the connector raises, so the caller reports the source as down."""
    ua = sec_user_agent()  # before any network call
    qs = _queries(queries)
    if not qs:
        raise ConnectorUnavailable("no search phrase given")
    end = _day(until) or datetime.now(timezone.utc).date()
    start = _day(since) or end - timedelta(days=30)
    headers = {"User-Agent": ua, "Accept": "application/json"}
    cap = max(1, min(100, int(per_query)))
    filings: list[dict[str, Any]] = []
    seen: set[str] = set()
    log: list[dict[str, Any]] = []
    last: Exception | None = None
    for q in qs[:max(1, min(EDGAR_SEARCH_MAX_QUERIES, int(max_queries)))]:
        _throttle("sec", EDGAR_DELAY_S)
        try:
            doc = request(EDGAR_FTS_URL, params={"q": q, "forms": "D", "dateRange": "custom",
                                                 "startdt": start.isoformat(), "enddt": end.isoformat()},
                          headers=headers, timeout=30, retries=1)
        except HTTPError as e:
            last = e
            log.append({"query": q, "total": None, "returned": 0, "error": str(e)[:160]})
            if len([x for x in log if x["error"]]) >= 2 and not filings:
                break  # the service is down: stop asking
            continue
        recs = parse_edgar_hits(doc, q)[:cap]
        log.append({"query": q, "total": edgar_total(doc), "returned": len(recs), "error": None})
        for rec in recs:
            key = rec["accession"] or f"{rec['entity']}|{rec['filed']}"
            if key not in seen:
                seen.add(key)
                filings.append(rec)
    if last is not None and all(x["error"] for x in log):
        raise last
    return [{"filings": filings, "queries": log, "since": start.isoformat(), "until": end.isoformat(),
             "source": "edgar_form_d", "source_url": EDGAR_FTS_URL, "retrieved_at": _now()}]


@connector
def edgar_form_d_details(urls: Any = None, url: Any = None, limit: int = EDGAR_DETAIL_MAX, **_: Any) -> list[dict[str, Any]]:
    """Read the public fields of each Form D's own XML (see parse_form_d_xml). Only
    sec.gov archive links to a primary_doc.xml are fetched. A filing whose XML cannot be
    read comes back with found=False and an error: missing, not invented."""
    ua = sec_user_agent()  # before any network call
    out: list[dict[str, Any]] = []
    for u in _queries(urls, url)[:max(1, min(EDGAR_DETAIL_MAX, int(limit)))]:
        if not re.fullmatch(r"https://www\.sec\.gov/Archives/edgar/data/\d+/\d+/[\w.%-]+\.xml", u):
            out.append({"source_url": u, "found": False, "error": "not a Form D XML link on sec.gov"})
            continue
        _throttle("sec", EDGAR_DELAY_S)
        try:
            text = request(u, parse="text", timeout=30, retries=0,
                           headers={"User-Agent": ua, "Accept": "application/xml, text/xml, */*"})
        except HTTPError as e:
            out.append({"source_url": u, "found": False, "error": str(e)[:160]})
            continue
        out.append({**parse_form_d_xml(text), "source_url": u, "found": True, "error": None,
                    "source": "edgar_form_d", "retrieved_at": _now()})
    return out
