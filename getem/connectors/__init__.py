"""Free, legal public-data connectors used by gather steps when the user supplies no data.

Rules: official or open APIs only, no logins you weren't given, no scraping behind
sign-in, polite User-Agent, retries with backoff, cached on disk (default 12 h), and
every record carries source_url and retrieved_at. Turn them off with --offline.

Keyless: hn_search, stackexchange_search, usaspending_awards, sbir_awards,
canadabuys_tenders, osm_businesses, osm_nearby, wikipedia_summary, fetch_pages.
Needs a key: youtube_channel_videos (YOUTUBE_API_KEY), sam_opportunities (SAM_API_KEY).
Uses the configured LLM: llm_probe (asks AI assistants your buyer questions).
"""

from __future__ import annotations

import csv
import html
import io
import math
import os
import re
import urllib.parse
import urllib.robotparser
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

from ..core.env import getenv
from ..core.http import DiskCache, HTTPError, request, user_agent


class ConnectorUnavailable(RuntimeError):
    """The connector can't run here (missing key, offline service, mock provider)."""


Connector = Callable[..., list[dict[str, Any]]]
CONNECTORS: dict[str, Connector] = {}
_cache = DiskCache("connectors", ttl_s=12 * 3600)
# Never served from the 12-hour result cache: local files and local services change
# under us, and nrd_feed keeps its own per-day cache.
UNCACHED = {"docling_parse", "changedetection_diff", "nrd_feed", "site_status"}


def connector(fn: Connector) -> Connector:
    CONNECTORS[fn.__name__] = fn
    return fn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _resolve(params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """'$name' takes a context value; strings with {{name}} are filled in from the context."""
    out = {}
    for k, v in params.items():
        if isinstance(v, str) and v.startswith("$"):
            out[k] = ctx.get(v[1:])
        elif isinstance(v, str) and "{{" in v:
            out[k] = re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: _q(ctx.get(m.group(1)) or ""), v).strip()
        else:
            out[k] = v
    return out


def run_connector(name: str, params: dict[str, Any], ctx: dict[str, Any], llm: Any = None) -> tuple[list[dict[str, Any]], str]:
    fn = CONNECTORS.get(name)
    if fn is None:
        raise ConnectorUnavailable(f"unknown connector '{name}'")
    kw = _resolve(params, ctx)
    if name == "llm_probe":
        kw["llm"] = llm
        return fn(**kw), f"connector:{name}"
    if name in UNCACHED:
        return fn(**kw), f"connector:{name}"
    key = DiskCache.key(name, kw)
    hit = _cache.get(key)
    if hit is not None:
        return hit, f"connector:{name} (cache)"
    data = fn(**kw)
    _cache.set(key, data)
    return data, f"connector:{name}"


def _q(terms: Any) -> str:
    if isinstance(terms, list):
        return " ".join(str(t) for t in terms if t)
    return str(terms or "").strip()


# Pages come from strangers, so both helpers below run in linear time. The obvious patterns
# (r"<title[^>]*>(.*?)</title>" and the like) rescan the rest of the page from every opening
# tag that is never closed, and a page full of those can stall a run.
_HIDDEN_OPEN = re.compile(r"<(script|style|noscript)", re.I | re.A)


def _title_html(s: str) -> str | None:
    """What is between the first <title ...> and the next </title>, or None. Only the first
    opening tag matters: if nothing closes it, nothing closes a later one either."""
    m = re.search(r"<title", s, re.I)
    gt = s.find(">", m.end()) if m else -1
    if gt < 0:
        return None
    end = re.compile(r"</title>", re.I).search(s, gt + 1)
    return s[gt + 1:end.start()] if end else None


def _drop_hidden(s: str) -> str:
    """Replace each <script>, <style> and <noscript> element with a space."""
    out, pos, unclosed = [], 0, set()
    m = _HIDDEN_OPEN.search(s)
    while m:
        name, after = m.group(1).lower(), m.end()
        if name not in unclosed:
            gt = s.find(">", after)
            if gt < 0:
                break
            end = re.compile(f"</{name}>", re.I | re.A).search(s, gt + 1)
            if end:
                out += [s[pos:m.start()], " "]
                pos = after = end.end()
            else:
                unclosed.add(name)      # no closing tag from here on: do not look again
        m = _HIDDEN_OPEN.search(s, after)
    return "".join(out) + s[pos:]


def _strip_html(s: str) -> str:
    s = _drop_hidden(s or "")
    last = s.rfind(">") + 1             # a "<" after the last ">" cannot be a tag
    s = re.sub(r"<[^>]+>", " ", s[:last]) + s[last:]
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


# --- communities ---------------------------------------------------------------
@connector
def hn_search(query: Any, limit: int = 40, tags: str = "(story,comment)", **_: Any) -> list[dict[str, Any]]:
    """Hacker News via the free Algolia API: posts and comments matching the query."""
    q = _q(query)
    if not q:
        raise ConnectorUnavailable("no query")
    d = request("https://hn.algolia.com/api/v1/search", params={"query": q, "tags": tags, "hitsPerPage": min(limit, 100)})
    out = []
    for h in d.get("hits", []):
        text = _strip_html(h.get("comment_text") or h.get("story_text") or "") or h.get("title") or ""
        out.append({"text": text[:2000], "title": h.get("title") or h.get("story_title") or "",
                    "points": h.get("points"), "created_at": h.get("created_at"), "author_hash": str(hash(h.get("author")))[-6:],
                    "source_url": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                    "retrieved_at": _now(), "platform": "hackernews"})
    return out


@connector
def stackexchange_search(query: Any, site: str = "superuser", limit: int = 30, **_: Any) -> list[dict[str, Any]]:
    """Stack Exchange API (keyless quota 300/day): questions matching the query."""
    q = _q(query)
    d = request("https://api.stackexchange.com/2.3/search/advanced",
                params={"q": q, "site": site, "pagesize": min(limit, 100), "order": "desc", "sort": "relevance",
                        "filter": "withbody"})
    return [{"title": html.unescape(i.get("title", "")), "text": _strip_html(i.get("body", ""))[:2000],
             "score": i.get("score"), "source_url": i.get("link"), "retrieved_at": _now(),
             "platform": f"stackexchange:{site}"} for i in d.get("items", [])]


# --- government --------------------------------------------------------------------
@connector
def usaspending_awards(keywords: Any, limit: int = 25, award_types: str = "contracts", years: int = 3,
                       **_: Any) -> list[dict[str, Any]]:
    """USAspending.gov (no key): past federal awards matching keywords."""
    kws = [k for k in (keywords if isinstance(keywords, list) else [keywords]) if k]
    if not kws:
        raise ConnectorUnavailable("no keywords")
    codes = {"contracts": ["A", "B", "C", "D"], "grants": ["02", "03", "04", "05"]}[award_types]
    end = date.today()
    body = {"filters": {"keywords": [str(k) for k in kws], "award_type_codes": codes,
                        "time_period": [{"start_date": (end - timedelta(days=365 * years)).isoformat(),
                                         "end_date": end.isoformat()}]},
            "fields": ["Award ID", "Recipient Name", "Award Amount", "Description", "Awarding Agency",
                       "Start Date", "generated_internal_id"],
            "limit": min(limit, 100), "sort": "Award Amount", "order": "desc"}
    d = request("https://api.usaspending.gov/api/v2/search/spending_by_award/", method="POST", json_body=body)
    return [{"title": r.get("Description") or "", "abstract": r.get("Description") or "",
             "recipient": r.get("Recipient Name"), "amount": r.get("Award Amount"),
             "agency": r.get("Awarding Agency"), "start_date": r.get("Start Date"), "award_id": r.get("Award ID"),
             "source_url": f"https://www.usaspending.gov/award/{r.get('generated_internal_id')}",
             "retrieved_at": _now()} for r in d.get("results", [])]


@connector
def sbir_awards(keywords: Any, limit: int = 25, **_: Any) -> list[dict[str, Any]]:
    """SBIR.gov awards API; when it is down (it often is), falls back to SBIR/STTR-labelled
    awards on USAspending.gov."""
    q = _q(keywords)
    try:
        d = request("https://api.www.sbir.gov/public/api/awards", params={"keyword": q, "rows": min(limit, 100)},
                    retries=1, timeout=30)
        rows = d if isinstance(d, list) else d.get("results", [])
        return [{"title": r.get("award_title"), "abstract": r.get("abstract") or "", "agency": r.get("agency"),
                 "year": r.get("award_year"), "amount": r.get("award_amount"), "phase": r.get("phase"),
                 "firm": r.get("firm"), "source_url": r.get("award_link") or "https://www.sbir.gov/awards",
                 "retrieved_at": _now()} for r in rows]
    except HTTPError:
        # USAspending ORs keywords, so query the topic terms and keep rows that mention them;
        # SBIR/STTR-labelled awards are listed first.
        kws = [str(k) for k in (keywords if isinstance(keywords, list) else [keywords]) if k]
        rows: list[dict[str, Any]] = []
        for t in ("grants", "contracts"):
            try:
                rows += usaspending_awards(kws, limit=100, award_types=t)
            except HTTPError:
                continue
        terms = [k.casefold() for k in kws]
        rows = [r for r in rows if any(k in (r.get("abstract") or "").casefold() for k in terms)]
        sbir = re.compile(r"\b(SBIR|STTR|SMALL BUSINESS (INNOVATION|TECHNOLOGY TRANSFER))\b", re.I)
        for r in rows:
            r["sbir_labelled"] = bool(sbir.search(r.get("abstract") or ""))
            r["note"] = "via USAspending (SBIR.gov API unavailable)" + ("" if r["sbir_labelled"] else "; SBIR label not confirmed")
        rows.sort(key=lambda r: not r["sbir_labelled"])
        return rows[:limit]


@connector
def canadabuys_tenders(keywords: Any, limit: int = 30, **_: Any) -> list[dict[str, Any]]:
    """CanadaBuys open tender notices (Government of Canada open data, ~7 MB CSV, cached)."""
    kws = [str(k).casefold() for k in (keywords if isinstance(keywords, list) else [keywords]) if k]
    if not kws:
        raise ConnectorUnavailable("no keywords")
    url = "https://canadabuys.canada.ca/opendata/pub/openTenderNotice-ouvertAvisAppelOffres.csv"
    cache = DiskCache("connectors-raw", ttl_s=12 * 3600)
    key = DiskCache.key(url)
    text = cache.get(key)
    if text is None:
        text = request(url, parse="text", timeout=120, headers={"Accept": "text/csv"})
        cache.set(key, text)
    out = []
    for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
        title = r.get("title-titre-eng", "")
        desc = r.get("tenderDescription-descriptionAppelOffres-eng", "") or r.get("gsinDescription-nibsDescription-eng", "")
        blob = f"{title} {desc} {r.get('unspscDescription-eng', '')}".casefold()
        if any(k in blob for k in kws):
            out.append({"title": title, "description": desc[:1500], "buyer": r.get("contractingEntityName-nomEntitContractante-eng"),
                        "closing_date": r.get("tenderClosingDate-appelOffresDateCloture"),
                        "category": r.get("procurementCategory-categorieApprovisionnement"),
                        "reference": r.get("referenceNumber-numeroReference"),
                        "source_url": r.get("noticeURL-URLavis-eng") or "https://canadabuys.canada.ca/en/tender-opportunities",
                        "retrieved_at": _now()})
            if len(out) >= limit:
                break
    return out


@connector
def sam_opportunities(keywords: Any, limit: int = 25, **_: Any) -> list[dict[str, Any]]:
    """SAM.gov Opportunities API v2 (free key: SAM_API_KEY)."""
    key = os.environ.get("SAM_API_KEY")
    if not key:
        raise ConnectorUnavailable("set SAM_API_KEY (free at sam.gov) to fetch US opportunities")
    end = date.today()
    d = request("https://api.sam.gov/opportunities/v2/search",
                params={"api_key": key, "title": _q(keywords), "limit": min(limit, 100),
                        "postedFrom": (end - timedelta(days=90)).strftime("%m/%d/%Y"), "postedTo": end.strftime("%m/%d/%Y")})
    return [{"title": o.get("title"), "buyer": o.get("fullParentPathName"), "closing_date": o.get("responseDeadLine"),
             "naics": o.get("naicsCode"), "set_aside": o.get("typeOfSetAsideDescription"),
             "source_url": o.get("uiLink"), "retrieved_at": _now()} for o in d.get("opportunitiesData", [])]


@connector
def gov_opportunities(keywords: Any, jurisdiction: str = "CA", limit: int = 25, **_: Any) -> list[dict[str, Any]]:
    """Open tenders for the jurisdiction: CanadaBuys (CA); SAM.gov if SAM_API_KEY is set,
    else past USAspending awards as a demand signal (US)."""
    if str(jurisdiction).upper() == "CA":
        return canadabuys_tenders(keywords, limit=limit)
    if os.environ.get("SAM_API_KEY"):
        return sam_opportunities(keywords, limit=limit)
    rows = usaspending_awards(keywords, limit=limit)
    for r in rows:
        r["note"] = "past award (not an open bid): set SAM_API_KEY for open opportunities"
    return rows


# --- places (OpenStreetMap, ODbL) -------------------------------------------------
def _geocode(area: str) -> dict[str, Any]:
    d = request("https://nominatim.openstreetmap.org/search", params={"q": area, "format": "json", "limit": 1},
                headers={"User-Agent": user_agent()})
    if not d:
        raise ConnectorUnavailable(f"could not geocode '{area}'")
    return d[0]


OVERPASS_MIRRORS = ["https://overpass-api.de/api/interpreter",
                    "https://overpass.private.coffee/api/interpreter",
                    "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]


def _overpass(query: str) -> list[dict[str, Any]]:
    """Public Overpass instances are often at capacity: try each mirror (or GETEM_OVERPASS_URL)."""
    urls = [getenv("GETEM_OVERPASS_URL")] if getenv("GETEM_OVERPASS_URL") else OVERPASS_MIRRORS
    last: Exception | None = None
    for url in urls:
        try:
            d = request(url, method="POST", data=urllib.parse.urlencode({"data": query}).encode(), timeout=90,
                        retries=1, headers={"Content-Type": "application/x-www-form-urlencoded",
                                            "User-Agent": user_agent()})
            return d.get("elements", [])
        except HTTPError as e:
            last = e
    raise last or ConnectorUnavailable("no Overpass endpoint")


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(a))


def _osm_rows(elements: list[dict[str, Any]], origin: tuple[float, float] | None = None) -> list[dict[str, Any]]:
    out = []
    for e in elements:
        t = e.get("tags", {})
        if not t.get("name"):
            continue
        lat = e.get("lat") or (e.get("center") or {}).get("lat")
        lon = e.get("lon") or (e.get("center") or {}).get("lon")
        addr = " ".join(x for x in (t.get("addr:housenumber"), t.get("addr:street"), t.get("addr:city")) if x)
        row = {"name": t.get("name"), "address": addr, "website": t.get("website") or t.get("contact:website") or "",
               "phone": t.get("phone") or t.get("contact:phone") or "",
               "category": next((f"{k}={t[k]}" for k in ("shop", "craft", "amenity", "office", "healthcare") if k in t), ""),
               "lat": lat, "lon": lon, "source_url": f"https://www.openstreetmap.org/{e.get('type')}/{e.get('id')}",
               "retrieved_at": _now(), "licence": "OpenStreetMap contributors, ODbL"}
        if origin and lat and lon:
            row["distance_m"] = round(_haversine(origin[0], origin[1], float(lat), float(lon)))
        out.append(row)
    return out


@connector
def osm_businesses(area: str, niche: str, without_website: bool = True, limit: int = 60, **_: Any) -> list[dict[str, Any]]:
    """OpenStreetMap businesses in an area whose category or name matches the niche."""
    if not area or not niche:
        raise ConnectorUnavailable("needs area and niche")
    g = _geocode(area)
    s, n, w, e = (float(x) for x in g["boundingbox"])
    stem = re.sub(r"[^a-z0-9]", "", str(niche).casefold().split()[0])[:12]
    sel = []
    for k in ("shop", "craft", "amenity", "office"):
        sel.append(f'nwr["{k}"~"{stem}",i]({s},{w},{n},{e});')
    sel.append(f'nwr["name"~"{stem}",i]["shop"]({s},{w},{n},{e});')
    sel.append(f'nwr["name"~"{stem}",i]["craft"]({s},{w},{n},{e});')
    rows = _osm_rows(_overpass(f"[out:json][timeout:60];({''.join(sel)});out center {limit * 3};"))
    if without_website:
        rows = [r for r in rows if not r["website"]]
    return rows[:limit]


@connector
def osm_nearby(location: Any, category: str = "", radius_m: int = 1500, limit: int = 40, **_: Any) -> list[dict[str, Any]]:
    """Businesses near a point ({lat, lon} or an address) matching a category word."""
    if isinstance(location, dict) and location.get("lat") is not None:
        lat, lon = float(location["lat"]), float(location["lon"])
        category = category or location.get("category") or location.get("type") or ""
    else:
        addr = location.get("address") if isinstance(location, dict) else location
        if not addr:
            raise ConnectorUnavailable("needs a location (lat/lon or address)")
        g = _geocode(str(addr))
        lat, lon = float(g["lat"]), float(g["lon"])
        if isinstance(location, dict):
            category = category or location.get("category") or location.get("type") or ""
    stem = re.sub(r"[^a-z0-9]", "", str(category).casefold().split()[0] if category else "")[:12]
    if not stem:
        raise ConnectorUnavailable("needs a category (e.g. 'cafe')")
    q = (f'[out:json][timeout:60];(nwr["amenity"~"{stem}",i](around:{radius_m},{lat},{lon});'
         f'nwr["shop"~"{stem}",i](around:{radius_m},{lat},{lon});'
         f'nwr["cuisine"~"{stem}",i](around:{radius_m},{lat},{lon}););out center {limit};')
    rows = _osm_rows(_overpass(q), (lat, lon))
    rows.sort(key=lambda r: r.get("distance_m", 1e9))
    return rows[:limit]


# --- people and pages -----------------------------------------------------------------
@connector
def wikipedia_summary(name: str, lang: str = "en", **_: Any) -> list[dict[str, Any]]:
    """Public Wikipedia summary and the person's article URL."""
    if not name:
        raise ConnectorUnavailable("needs a name")
    title = urllib.parse.quote(str(name).strip().replace(" ", "_"))
    d = request(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}")
    return [{"source": "Wikipedia", "title": d.get("title"), "description": d.get("description"),
             "text": d.get("extract", ""), "source_url": (d.get("content_urls") or {}).get("desktop", {}).get("page"),
             "retrieved_at": _now()}]


_ROBOTS: dict[str, urllib.robotparser.RobotFileParser] = {}


def _allowed(url: str) -> bool:
    p = urllib.parse.urlsplit(url)
    root = f"{p.scheme}://{p.netloc}"
    rp = _ROBOTS.get(root)
    if rp is None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(request(root + "/robots.txt", parse="text", retries=1, timeout=15).splitlines())
        except HTTPError:
            rp.parse([])
        _ROBOTS[root] = rp
    return rp.can_fetch(user_agent(), url)


@connector
def fetch_pages(urls: Any, max_chars: int = 15000, **_: Any) -> list[dict[str, Any]]:
    """Fetch public pages you list (respects robots.txt) and keep their readable text."""
    out = []
    for u in (urls or [])[:15]:
        u = u.get("url") if isinstance(u, dict) else u
        if not isinstance(u, str) or not u.startswith(("http://", "https://")):
            continue
        if not _allowed(u):
            out.append({"source_url": u, "text": "", "note": "robots.txt disallows fetching", "retrieved_at": _now()})
            continue
        try:
            raw = request(u, parse="text", headers={"Accept": "text/html,text/plain"}, retries=1, timeout=30)
        except HTTPError as e:
            out.append({"source_url": u, "text": "", "note": str(e)[:120], "retrieved_at": _now()})
            continue
        out.append({"source_url": u, "title": _strip_html(_title_html(raw) or ""),
                    "text": _strip_html(raw)[:max_chars], "retrieved_at": _now()})
    if not out:
        raise ConnectorUnavailable("no http(s) URLs given")
    return out


# --- video ------------------------------------------------------------------------
def _iso_duration(s: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


@connector
def youtube_channel_videos(channels: Any, per_channel: int = 50, **_: Any) -> list[dict[str, Any]]:
    """YouTube Data API v3 (YOUTUBE_API_KEY): recent uploads with view counts per channel.
    Uses channels -> playlistItems -> videos (about 3 quota units per channel), not search."""
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise ConnectorUnavailable("set YOUTUBE_API_KEY to fetch channel stats")
    base = "https://www.googleapis.com/youtube/v3/"
    out = []
    for ch in (channels if isinstance(channels, list) else [channels])[:10]:
        ch = str(ch)
        p = {"part": "contentDetails,snippet", "key": key}
        p.update({"forHandle": ch} if ch.startswith("@") else {"id": ch})
        c = request(base + "channels", params=p).get("items", [])
        if not c:
            continue
        uploads = c[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        name = c[0]["snippet"]["title"]
        items = request(base + "playlistItems", params={"part": "contentDetails", "playlistId": uploads,
                                                        "maxResults": min(per_channel, 50), "key": key}).get("items", [])
        ids = ",".join(i["contentDetails"]["videoId"] for i in items)
        if not ids:
            continue
        for v in request(base + "videos", params={"part": "statistics,snippet,contentDetails", "id": ids, "key": key}).get("items", []):
            out.append({"channel": name, "title": v["snippet"]["title"], "views": int(v["statistics"].get("viewCount", 0)),
                        "published": v["snippet"]["publishedAt"], "duration_s": _iso_duration(v["contentDetails"]["duration"]),
                        "source_url": f"https://www.youtube.com/watch?v={v['id']}", "retrieved_at": _now()})
    return out


# --- AI answers (GEO) -------------------------------------------------------------------
@connector
def llm_probe(questions: Any, llm: Any = None, samples: int = 1, **_: Any) -> list[dict[str, Any]]:
    """Ask the configured model your buyer questions, like a customer would, and record the
    answers for mention-rate scoring. One model's answers are a proxy, not the whole market:
    also paste answers from ChatGPT, Perplexity and Google AI Overviews into ai_answers."""
    if llm is None or getattr(llm, "name", "mock") == "mock":
        raise ConnectorUnavailable("needs a real provider (start Ollama, or pass --provider explicitly)")
    out = []
    for q in (questions or [])[:12]:
        for i in range(max(1, int(samples))):
            r = llm.complete(str(q) + ("" if i == 0 else f"\n\n(Independent answer #{i + 1}.)"),
                             system="Answer as a helpful assistant would for a shopper. Name specific products or companies where relevant.",
                             step="llm_probe", max_tokens=900)
            out.append({"question": q, "answer": r.text, "model": r.model, "sampled_at": _now(),
                        "source": f"{r.provider}:{r.model}",
                        "usage": {k: v for k, v in r.to_dict().items() if k in ("input_tokens", "output_tokens", "cost_usd", "model", "provider")}})
    return out


# -- extra connector modules ------------------------------------------------------------
# Every other module in this package registers its connectors with @connector when it is
# imported. A module that fails to import is listed in CONNECTOR_FAILURES and shown by
# 'getem doctor'; it never hides the others. Optional third-party imports (scrapling,
# docling) must happen inside the connector function, not at module import time.
CONNECTOR_FAILURES: list[str] = []


def _load_modules() -> None:
    import importlib
    import pkgutil
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("_"):
            continue
        try:
            importlib.import_module(f"{__name__}.{info.name}")
        except Exception as e:  # pragma: no cover - reported by doctor
            CONNECTOR_FAILURES.append(f"{info.name}: {type(e).__name__}: {e}")


_load_modules()
