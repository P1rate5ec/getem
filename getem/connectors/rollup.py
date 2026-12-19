"""Connectors for the Roll-Up Radar (method #30, pe-rollup-radar). Standard library only.

nrd_feed            WhoisDS free daily newly-registered-domain list (a zip of one text file),
                    kept for good in <GETEM_HOME>/feeds/nrd/ (compressed, with a manifest)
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
import gzip
import hashlib
import html
import io
import json
import os
import re
import secrets
import time
import urllib.parse
import zipfile
import zlib
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from . import ConnectorUnavailable, _now, connector
from ..core.env import PRIVATE_FILE_MODE, flag, getenv, home, make_private_dir, make_private_file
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


def _list(v: Any) -> list[Any]:
    """A JSON value that should be an array: itself when it is one, else empty (an answer
    of the wrong shape reads as 'not stated', never as a crash)."""
    return v if isinstance(v, list) else []


def _date_text(v: Any) -> str | None:
    """'YYYY-MM-DD' when v is a string that starts with a real date, else None: a value the
    answer does not hold is never made up from a number, a word or a broken date."""
    if not isinstance(v, str):
        return None
    d = _day(v)
    return d.isoformat() if d and v.startswith(d.isoformat()) else None


# -- nrd_feed ----------------------------------------------------------------------------

def nrd_url(day: str) -> str:
    """WhoisDS names each free daily file by the base64 of '<YYYY-MM-DD>.zip'.
    GETEM_NRD_URL replaces the address if the scheme changes: a template that may hold
    {token} (that base64 name) and {date} (YYYY-MM-DD)."""
    token = urllib.parse.quote(base64.b64encode(f"{day}.zip".encode()).decode(), safe="=")
    template = getenv("GETEM_NRD_URL") or NRD_URL
    try:
        return template.format(token=token, date=day)
    except (KeyError, IndexError, ValueError) as e:
        raise ConnectorUnavailable("GETEM_NRD_URL must be a URL that may hold {token} and {date}") from e


def parse_nrd_text(text: str, limit: int = NRD_MAX_DOMAINS) -> list[str]:
    """One domain per line -> lower-case names, in order, without blanks or duplicates."""
    out: dict[str, None] = {}
    for line in text.splitlines():
        d = line.strip().lstrip("\ufeff").lower().rstrip(".")   # a byte-order mark is not part of a name
        if d and not d.startswith("#") and "." in d and " " not in d and len(d) <= 253 and d.isprintable():
            out.setdefault(d, None)
            if len(out) >= limit:
                break
    return list(out)


def parse_nrd_zip(raw: bytes) -> list[str]:
    """Read the one text file inside the WhoisDS zip. Guards against zip bombs: member
    count, declared size and the bytes actually read are all capped. Nothing is ever
    extracted to disk, so a member name cannot escape to another folder."""
    if len(raw) > NRD_MAX_ZIP_BYTES:
        raise ConnectorUnavailable(f"feed download is {len(raw)} bytes, over the {NRD_MAX_ZIP_BYTES}-byte cap")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, EOFError, OSError) as e:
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
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, EOFError, ValueError, zlib.error) as e:
            raise ConnectorUnavailable(f"could not unpack the feed zip: {type(e).__name__}") from e
    if len(data) > NRD_MAX_TEXT_BYTES:
        raise ConnectorUnavailable("feed text unpacks past the size cap; refused")
    return parse_nrd_text(data.decode("utf-8", "replace"))


def _gunzip_capped(raw: bytes) -> bytes:
    """Unpack gzip bytes, refusing anything that grows past the text cap (gzip bomb guard)."""
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as fh:
            data = fh.read(NRD_MAX_TEXT_BYTES + 1)
    except (OSError, EOFError, zlib.error) as e:
        raise ConnectorUnavailable(f"could not unpack the gzip file: {type(e).__name__}") from e
    if len(data) > NRD_MAX_TEXT_BYTES:
        raise ConnectorUnavailable("gzip file unpacks past the size cap; refused")
    return data


def read_domain_file(path: Any) -> list[str]:
    """Names from a local dated domain list: plain text, .gz or .zip (told apart by the
    file's first bytes, not its name). Size-capped before and after unpacking; nothing is
    extracted to disk. Raises ConnectorUnavailable (too large or a bad archive) or OSError
    (unreadable)."""
    p = Path(path)
    size = p.stat().st_size
    if size > NRD_MAX_TEXT_BYTES:
        raise ConnectorUnavailable(f"file is {size} bytes, over the {NRD_MAX_TEXT_BYTES}-byte cap; refused")
    with open(p, "rb") as fh:
        raw = fh.read(NRD_MAX_TEXT_BYTES + 1)
    if raw[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return parse_nrd_zip(raw)
    if raw[:2] == b"\x1f\x8b":
        if len(raw) > NRD_MAX_ZIP_BYTES:
            raise ConnectorUnavailable(f"gzip file is {len(raw)} bytes, over the {NRD_MAX_ZIP_BYTES}-byte cap")
        raw = _gunzip_capped(raw)
    return parse_nrd_text(raw.decode("utf-8", "replace"))


# -- feed archive: <GETEM_HOME>/feeds/nrd/ -----------------------------------------------------
#   <date>.txt.gz        the day's name list, one per line, gzip (kept for good)
#   <date>.near.json.gz  the day's full near-miss list with reasons (written by radar_ops)
#   manifest.json        per day: file, sha256, count, where it came from
#   ledger.json          per expected day: captured / gap / recovered (written by radar_ops)

def feed_archive_dir() -> Path:
    """Where each day's raw name list is kept. Not a cache: nothing here expires."""
    return home() / "feeds" / "nrd"


def archive_file(day: str) -> Path:
    """The kept list for one day. 'day' must be a real YYYY-MM-DD date, so the name can
    never point outside the archive folder."""
    d = _day(day)
    if d is None or d.isoformat() != str(day):
        raise ConnectorUnavailable(f"feed date must be YYYY-MM-DD, got {str(day)[:40]!r}")
    return feed_archive_dir() / f"{d.isoformat()}.txt.gz"


def atomic_write(path: Path, data: bytes) -> None:
    """Write to a temp file in the same folder, flush to disk, then rename over the target:
    a killed run leaves either the old file or the new one, never half of one. The folder
    is created owner-only (700) and the file is created 600, before any byte is written."""
    make_private_dir(path.parent)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), PRIVATE_FILE_MODE)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


@contextmanager
def archive_lock() -> Iterator[None]:
    """One writer at a time for the manifest and the ledger (a cron run overlapping an
    '--every' loop). Uses flock where the platform has it; elsewhere it is a no-op."""
    fh = None
    try:
        import fcntl
        make_private_dir(feed_archive_dir())
        make_private_file(feed_archive_dir() / ".lock")
        fh = open(feed_archive_dir() / ".lock", "a+")
        fcntl.flock(fh, fcntl.LOCK_EX)
    except (ImportError, OSError):
        if fh is not None:
            fh.close()
            fh = None
    try:
        yield
    finally:
        if fh is not None:
            fh.close()   # closing drops the lock


def read_json_file(path: Path) -> Any:
    """A JSON file's content, or None when it is absent or unreadable."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json_file(path: Path, doc: Any) -> None:
    atomic_write(path, (json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"))


def manifest_path() -> Path:
    return feed_archive_dir() / "manifest.json"


def read_manifest() -> dict[str, dict[str, Any]]:
    """{date: {file, sha256, count, bytes, text_sha256, source, source_url, source_sha256, archived_at, ...}}"""
    doc = read_json_file(manifest_path())
    days = doc.get("days") if isinstance(doc, dict) else None
    return {k: v for k, v in days.items() if isinstance(v, dict)} if isinstance(days, dict) else {}


def update_manifest(day: str, **fields: Any) -> dict[str, Any]:
    with archive_lock():
        days = read_manifest()
        entry = {**days.get(day, {}), **fields}
        days[day] = entry
        write_json_file(manifest_path(), {"version": 1, "days": days})
    return entry


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_archived_day(day: str) -> dict[str, Any] | None:
    """The kept list for a day: {feed_date, domains, count, path, sha256, archived_at}, or
    None when the day is not kept (or its file cannot be read). A list kept by an older
    getem as plain <date>.txt is compressed on first use. A file with no manifest entry
    (a run killed between the two writes) gets its entry rebuilt from the file."""
    path = archive_file(day)
    legacy = path.with_name(f"{day}.txt")
    if not path.is_file() and legacy.is_file():
        try:
            names = parse_nrd_text(legacy.read_text(encoding="utf-8", errors="replace"))
            if names:
                when = datetime.fromtimestamp(legacy.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
                archive_day(day, names, source="nrd_feed", source_url=nrd_url(day), archived_at=when)
                legacy.unlink()
        except OSError:
            return None
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    try:
        names = parse_nrd_text(_gunzip_capped(raw).decode("utf-8", "replace"))
    except ConnectorUnavailable:
        names = []
    if not names:
        return None   # unreadable or empty: treated as not kept, so the day is fetched again
    entry = read_manifest().get(day) or {}
    if entry.get("sha256") != _sha(raw) or entry.get("count") != len(names):
        if not entry:
            stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            try:
                entry = update_manifest(day, file=path.name, sha256=_sha(raw), count=len(names), bytes=len(raw),
                                        text_sha256=_sha(("\n".join(names) + "\n").encode()), source="nrd_feed",
                                        source_url=None, source_sha256=None, archived_at=stamp,
                                        note="manifest entry rebuilt from the kept file")
            except OSError:
                entry = {"archived_at": stamp}
    return {"feed_date": day, "domains": names, "count": len(names), "path": str(path), "sha256": _sha(raw),
            "archived_at": entry.get("archived_at")}


def archive_day(day: str, names: list[str], *, source: str = "nrd_feed", source_url: str | None = None,
                source_sha256: str | None = None, source_bytes: int | None = None,
                archived_at: str | None = None) -> dict[str, Any]:
    """Keep a day's list as <date>.txt.gz with a manifest entry (sha256, count). Idempotent:
    the same list again changes nothing. A kept day is never replaced by an empty or
    smaller list; a larger one replaces it and the manifest notes what it replaced.
    Returns {path, count, sha256, written, kept_existing, domains}: 'domains' is the list
    that is on disk afterwards. Raises OSError when the disk refuses."""
    path = archive_file(day)
    if not names:
        raise ConnectorUnavailable(f"refusing to keep an empty list for {day}")
    text = ("\n".join(names) + "\n").encode("utf-8")
    blob = gzip.compress(text, mtime=0)   # mtime=0: the same names always give the same bytes
    old = load_archived_day(day) if path.is_file() else None
    if old and old["count"] >= len(names):
        return {"path": str(path), "count": old["count"], "sha256": old["sha256"], "written": False,
                "kept_existing": old["sha256"] != _sha(blob), "domains": old["domains"]}
    atomic_write(path, blob)
    fields: dict[str, Any] = dict(file=path.name, sha256=_sha(blob), count=len(names), bytes=len(blob),
                                  text_sha256=_sha(text), source=source, source_url=source_url,
                                  source_sha256=source_sha256, source_bytes=source_bytes,
                                  archived_at=archived_at or _now(), note=None)
    if old:
        fields["replaced"] = {"sha256": old["sha256"], "count": old["count"], "archived_at": old.get("archived_at")}
    update_manifest(day, **fields)
    return {"path": str(path), "count": len(names), "sha256": fields["sha256"], "written": True,
            "kept_existing": False, "domains": names}


def archived_days() -> list[str]:
    """Dates that have a kept list, oldest first."""
    try:
        found = {m.group(1) for p in feed_archive_dir().iterdir()
                 if (m := re.fullmatch(r"(\d{4}-\d{2}-\d{2})\.txt(\.gz)?", p.name)) and _day(m.group(1))}
    except OSError:
        return []
    return sorted(found)


def verify_archive() -> list[str]:
    """Problems found when each kept file is checked against the manifest (empty = all good)."""
    out, manifest = [], read_manifest()
    for day in sorted(set(manifest) | set(archived_days())):
        entry = manifest.get(day)
        try:
            raw = archive_file(day).read_bytes()
        except (OSError, ConnectorUnavailable):
            out.append(f"{day}: the manifest lists a kept list but the file is missing or unreadable")
            continue
        if not entry:
            out.append(f"{day}: kept file has no manifest entry (it is rebuilt on next use)")
        elif entry.get("sha256") != _sha(raw):
            out.append(f"{day}: kept file does not match its manifest checksum")
    return out


@connector
def nrd_feed(date: Any = None, **_: Any) -> list[dict[str, Any]]:  # noqa: A002 (name used by callers)
    """WhoisDS free daily newly-registered-domain list for one day (default: yesterday, UTC).
    Returns one record: {feed_date, domains, count, source, source_url, retrieved_at, cached,
    archived, archive_error}. Every day's list is kept for good, compressed, in
    <GETEM_HOME>/feeds/nrd/<date>.txt.gz with a checksum in manifest.json: a day is fetched
    once, and a kept day can be re-scored later (the free list only goes back a few days)."""
    day = _day(date) if date else datetime.now(timezone.utc).date() - timedelta(days=1)
    if day is None:
        raise ConnectorUnavailable(f"feed date must be YYYY-MM-DD, got {date!r}")
    if day > datetime.now(timezone.utc).date():
        raise ConnectorUnavailable(f"feed date {day} is in the future")
    iso = day.isoformat()
    url = nrd_url(iso)
    base = {"feed_date": iso, "source": "nrd_feed", "source_url": url}
    if not flag("GETEM_NO_CACHE"):
        kept = load_archived_day(iso)
        if kept:
            return [{**base, "domains": kept["domains"], "count": kept["count"],
                     "retrieved_at": kept.get("archived_at") or _now(), "cached": True,
                     "archived": True, "archive_error": None}]
    raw = request(url, parse="bytes", headers={"Accept": "application/zip, */*;q=0.5"}, timeout=60, retries=1)
    names = parse_nrd_zip(raw)
    if not names:
        raise ConnectorUnavailable(f"the feed for {day} held no domain names")
    archived, problem = True, None
    try:
        kept = archive_day(iso, names, source="nrd_feed", source_url=url, source_sha256=_sha(raw),
                           source_bytes=len(raw))
        names = kept["domains"]   # a smaller re-download never replaces (or stands in for) the kept list
    except OSError as e:
        archived, problem = False, f"{type(e).__name__}: {e}"
    return [{**base, "domains": names, "count": len(names), "retrieved_at": _now(), "cached": False,
             "archived": archived, "archive_error": problem}]


# -- rdap_lookup -------------------------------------------------------------------------

def parse_rdap(doc: Any, domain: str, url: str | None = None) -> dict[str, Any]:
    """Pull the registration date and the registrar out of an RDAP domain answer.
    Only the entity whose role is 'registrar' is read, and only its name and IANA id:
    registrant, admin, tech and abuse contacts are never read or stored."""
    doc = doc if isinstance(doc, dict) else {}
    events = {str(e.get("eventAction") or "").lower(): e.get("eventDate")
              for e in _list(doc.get("events")) if isinstance(e, dict)}
    registrar = iana = None
    for ent in _list(doc.get("entities")):
        if not isinstance(ent, dict) or "registrar" not in _list(ent.get("roles")):
            continue
        card = ent.get("vcardArray")
        for item in (card[1] if isinstance(card, list) and len(card) > 1 and isinstance(card[1], list) else []):
            if isinstance(item, list) and len(item) >= 4 and item[0] == "fn" and isinstance(item[3], str):
                registrar = item[3].strip() or None
        for pid in _list(ent.get("publicIds")):
            if isinstance(pid, dict) and "iana" in str(pid.get("type") or "").lower():
                iana = str(pid.get("identifier") or "") or None
        break
    reg = events.get("registration")
    return {
        "domain": domain, "found": True,
        "registered": _date_text(reg), "registered_at": reg if _date_text(reg) else None,
        "expires": _date_text(events.get("expiration")),
        "last_changed": _date_text(events.get("last changed")),
        "registrar": registrar, "registrar_iana_id": iana,
        "statuses": [str(s) for s in _list(doc.get("status")) if isinstance(s, str)],
        "nameservers": sorted({n["ldhName"].lower() for n in _list(doc.get("nameservers"))
                               if isinstance(n, dict) and isinstance(n.get("ldhName"), str) and n["ldhName"]}),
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
    try:
        host = (urllib.parse.urlsplit(str(final_url or "")).hostname or "").lower()
    except ValueError:      # e.g. a broken IPv6 literal in a redirect target
        host = ""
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
    starts = sorted(d for d in (_date_text(r.get("not_before")) for r in rows) if d)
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
    hits = doc.get("hits") if isinstance(doc, dict) else None
    total = hits.get("total") if isinstance(hits, dict) else None
    v = total.get("value") if isinstance(total, dict) else total
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def parse_edgar_hits(doc: Any, query: str = "") -> list[dict[str, Any]]:
    """EDGAR full-text search answer -> Form D filings (D and D/A only)."""
    hits = doc.get("hits") if isinstance(doc, dict) else None
    hits = hits.get("hits") if isinstance(hits, dict) else None
    out = []
    for h in _list(hits):
        src = h.get("_source") if isinstance(h, dict) else None
        if not isinstance(src, dict):
            continue
        form = str(src.get("form") or src.get("file_type") or "")
        if form not in ("D", "D/A"):
            continue
        names = [n[:400] for n in _list(src.get("display_names")) if isinstance(n, str)]   # capped: no regex on megabytes
        entity = re.sub(r"\s*\(CIK \d+\)\s*$", "", names[0]).strip() if names else None
        entity = re.sub(r"\s{2,}", " ", entity) if entity else None
        ciks = [c for c in _list(src.get("ciks")) if isinstance(c, str)]
        adsh = src.get("adsh") if isinstance(src.get("adsh"), str) else str(h.get("_id") or "").split(":")[0]
        fname = str(h.get("_id") or "").split(":")[1] if ":" in str(h.get("_id") or "") else ""
        url = None
        if ciks and ciks[0].isdigit() and re.fullmatch(r"[\d-]+", adsh or "x") and adsh:
            url = EDGAR_ARCHIVE_URL.format(cik=int(ciks[0]), folder=adsh.replace("-", ""),
                                           file=urllib.parse.quote(fname) if fname else adsh + "-index.htm")
        first = {k: next(iter(_list(src.get(k))), None) for k in ("biz_locations", "inc_states")}
        out.append({"entity": entity or None, "cik": ciks[0] if ciks else None, "form": form,
                    "filed": _date_text(src.get("file_date")), "accession": adsh or None,
                    "location": first["biz_locations"] if isinstance(first["biz_locations"], str) else None,
                    "inc_state": first["inc_states"] if isinstance(first["inc_states"], str) else None,
                    "amount": None, "amount_sold": None, "query": query,
                    "source": "edgar_form_d", "source_url": url, "retrieved_at": _now()})
    return out


def parse_form_d_amounts(xml_text: Any) -> dict[str, Any]:
    """Offering amounts from a Form D primary_doc.xml. 'Indefinite' or absent -> None."""
    def num(tag: str) -> int | None:
        m = re.search(rf"<{tag}>\s*([0-9]+)\s*</{tag}>", str(xml_text or ""))
        return int(m.group(1)) if m else None
    return {"amount": num("totalOfferingAmount"), "amount_sold": num("totalAmountSold")}


def _xml_text(block: str, tag: str, cap: int = 120) -> str | None:
    # [^<]* then the closing tag, and nothing that can match the same spaces twice: linear
    # time on any input (a lazy group between two \s* took minutes on a run of spaces)
    m = re.search(rf"<{tag}>([^<]*)</{tag}>", block)
    if not m:
        return None
    v = re.sub(r"[\x00-\x1f\x7f]+", " ", html.unescape(m.group(1).strip())).strip()
    return v[:cap].rstrip() or None


def _xml_blocks(text: str, tag: str, limit: int | None = None) -> list[str]:
    """The inside of each <tag>...</tag>, in order (like re.findall of '<tag>(.*?)</tag>'
    with DOTALL), found with plain string search: linear time, so a document with
    thousands of unclosed tags cannot stall the parser."""
    out, start, end, pos = [], f"<{tag}>", f"</{tag}>", 0
    while limit is None or len(out) < limit:
        i = text.find(start, pos)
        j = text.find(end, i + len(start)) if i >= 0 else -1
        if j < 0:
            break
        out.append(text[i + len(start):j])
        pos = j + len(end)
    return out


def _xml_block(text: str, tag: str) -> str:
    return next(iter(_xml_blocks(text, tag, 1)), "")


def parse_form_d_xml(xml_text: Any) -> dict[str, Any]:
    """The public fields of a Form D primary_doc.xml that the radar uses: amounts, the
    issuer's name, state, legal form, year of incorporation and industry group, whether
    it is an amendment, and the related persons' names and roles exactly as filed.

    Read with plain pattern matching (no XML parser, so no entity-expansion tricks) and
    capped in size. Street addresses and phone numbers in the filing are never read.
    Anything absent is None (or an empty list): missing, not invented."""
    x = str(xml_text or "")[:FORM_D_XML_MAX_CHARS]
    issuer = _xml_block(x, "primaryIssuer")
    addr = _xml_block(issuer, "issuerAddress")
    year = _xml_block(issuer, "yearOfInc")
    y = _xml_text(year, "value")
    amend = _xml_text(x, "isAmendment")
    first = _day(_xml_text(_xml_block(x, "dateOfFirstSale"), "value") or "")
    persons: list[dict[str, Any]] = []
    for block in _xml_blocks(x, "relatedPersonInfo"):
        nm = _xml_block(block, "relatedPersonName")
        parts = [_xml_text(nm, t, 60) for t in ("firstName", "middleName", "lastName")]
        name = " ".join(p for p in parts if p and p not in ("-", "N/A", "n/a"))
        if not name:
            continue
        roles = [re.sub(r"\s+", " ", html.unescape(r)).strip()[:40]
                 for r in re.findall(r"<relationship>([^<]*)</relationship>", block)]
        persons.append({"name": name[:120], "relationships": [r for r in roles if r]})
        if len(persons) >= FORM_D_MAX_PERSONS:
            break
    return {**parse_form_d_amounts(x),
            "entity_name": _xml_text(issuer, "entityName", 200),
            "state": _xml_text(addr, "stateOrCountry", 20),
            "jurisdiction": _xml_text(issuer, "jurisdictionOfInc", 60),
            "entity_type": _xml_text(issuer, "entityType", 60),
            "year_of_inc": int(y) if y and re.fullmatch(r"[0-9]{4}", y) else None,   # not str.isdigit: '²²²²' is a digit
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
    only, at most EDGAR_SEARCH_MAX_QUERIES queries. Returns one record: {filings,
    queries: [{query, total, returned, error}], skipped: [queries over the cap], since,
    until}. A query that fails is reported in 'queries' with its error; when every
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
    limit = max(1, min(EDGAR_SEARCH_MAX_QUERIES, int(max_queries)))
    skipped = qs[limit:]   # never silent: returned as 'skipped' so the caller can say so
    for q in qs[:limit]:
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
    return [{"filings": filings, "queries": log, "skipped": skipped, "since": start.isoformat(), "until": end.isoformat(),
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
