"""Optional connectors from the 43-repo feasibility report. None is required.

scrapling_fetch       public pages via Scrapling (pip install "getem[fetch]"); falls back to
                      the stdlib fetcher when Scrapling is absent. Plain polite fetching only.
docling_parse         local PDF / Office files -> Markdown via Docling (pip install "getem[docs]").
                      Plain .txt / .md are read without it.
changedetection_diff  what changed on the pages a local changedetection.io instance watches
                      (GETEM_CHANGEDETECTION_URL, GETEM_CHANGEDETECTION_KEY).

Third-party imports happen inside the functions, so this module always imports. Every
record carries source, source_url and retrieved_at. A connector that cannot run raises
ConnectorUnavailable (the gather step is then marked missing); it never returns made-up data.
"""

from __future__ import annotations

import re
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import ConnectorUnavailable, _now, _strip_html, connector
from ..core import http as _http
from ..core.env import LOOPBACK_HOSTS, flag, getenv, net_allowed

MAX_URLS = 15            # same cap as fetch_pages
SAME_HOST_DELAY_S = 1.0  # pause between two Scrapling requests to the same host


def _pkg() -> Any:
    """The connectors package, looked up at call time so its helpers (fetch_pages, _allowed)
    stay the single implementation of the stdlib fetch and the robots.txt check."""
    from .. import connectors
    return connectors


# --- Scrapling -------------------------------------------------------------------------
def _clean_urls(urls: Any) -> list[str]:
    if isinstance(urls, (str, dict)):
        urls = [urls]
    out = []
    for u in (urls or [])[:MAX_URLS]:
        u = u.get("url") if isinstance(u, dict) else u
        if isinstance(u, str) and u.startswith(("http://", "https://")):
            out.append(u)
    return out


def _stdlib_fetch(urls: list[str], max_chars: int, why: str = "") -> list[dict[str, Any]]:
    rows = _pkg().fetch_pages(urls, max_chars=max_chars)
    for r in rows:
        r["source"] = "scrapling_fetch"
        r["fetcher"] = "stdlib"
        if why:
            r["fetcher_note"] = why
    return rows


def _page_text(page: Any) -> tuple[str, str]:
    """(title, readable text) from a Scrapling response, tolerant of API differences."""
    title = ""
    try:
        title = str(page.css("title::text").get() or "")
    except Exception:
        pass
    try:
        text = str(page.get_all_text(separator=" ", strip=True, ignore_tags=("script", "style", "noscript")))
    except Exception:
        text = _strip_html(str(getattr(page, "html_content", "") or ""))
    return re.sub(r"\s+", " ", title).strip(), re.sub(r"\s+", " ", text).strip()


@connector
def scrapling_fetch(urls: Any, max_chars: int = 15000, **_: Any) -> list[dict[str, Any]]:
    """Fetch public pages you list with Scrapling's plain HTTP fetcher, or with the stdlib
    fetcher when Scrapling is not installed. Each record says which one ran ("fetcher").

    Always: robots.txt is checked first (and again for the final URL after redirects), the
    honest getem User-Agent is sent, and the network switches apply. Never: Scrapling's
    stealth or browser fetchers, browser impersonation, generated browser headers, proxies,
    cookies or logins."""
    targets = _clean_urls(urls)
    if not targets:
        raise ConnectorUnavailable("no http(s) URLs given")
    try:
        from scrapling.fetchers import Fetcher  # optional extra: imported here on purpose
    except ImportError as e:
        missing = getattr(e, "name", "") or "scrapling"
        why = ('Scrapling not installed (pip install "getem[fetch]"): used the stdlib fetcher'
               if missing.split(".")[0] == "scrapling" else
               f"Scrapling's fetcher could not load (missing '{missing}'; pip install \"scrapling[fetchers]\"): "
               "used the stdlib fetcher")
        return _stdlib_fetch(targets, max_chars, why)

    allowed = _pkg()._allowed
    out: list[dict[str, Any]] = []
    last_hit: dict[str, float] = {}
    for u in targets:
        row: dict[str, Any] = {"source": "scrapling_fetch", "source_url": u, "text": "", "fetcher": "scrapling",
                               "retrieved_at": _now()}
        out.append(row)
        ok, why = net_allowed(u)
        if not ok:
            row["note"] = f"network switched off: {why}"
            continue
        try:
            if not allowed(u):
                row["note"] = "robots.txt disallows fetching"
                continue
        except Exception as e:  # robots.txt could not be checked: do not fetch
            row["note"] = f"robots.txt check failed, not fetched: {type(e).__name__}: {str(e)[:100]}"
            continue
        host = urllib.parse.urlsplit(u).netloc
        wait = SAME_HOST_DELAY_S - (time.monotonic() - last_hit.get(host, -1e9))
        if wait > 0:
            time.sleep(wait)
        try:
            # Scrapling opens its own connection, so the address rules are checked here first
            # and it is told not to follow redirects: a redirect is handed to the stdlib
            # fetcher, which re-checks every hop (getem/core/http.py).
            _http.check_url(u)
            page = Fetcher.get(u, stealthy_headers=False, impersonate=None, timeout=30, retries=1,
                               follow_redirects=False,
                               headers={"User-Agent": _http.user_agent(u), "Accept": "text/html,text/plain"})
        except _http.HTTPError as e:
            row["note"] = f"not fetched: {str(e)[:160]}"
            continue
        except TypeError as e:
            if "follow_redirects" not in str(e):
                row["note"] = f"{type(e).__name__}: {str(e)[:120]}"
                continue
            out[-1] = row = _stdlib_fetch([u], max_chars, "this Scrapling cannot switch redirects off: used the stdlib fetcher")[0]
            continue
        except Exception as e:
            row["note"] = f"{type(e).__name__}: {str(e)[:120]}"
            continue
        finally:
            last_hit[host] = time.monotonic()
            row["retrieved_at"] = _now()
        status = getattr(page, "status", None)
        if isinstance(status, int) and 300 <= status < 400:
            out[-1] = row = _stdlib_fetch([u], max_chars, "redirect: followed by the stdlib fetcher")[0]
            continue
        row["status"] = status
        final = str(getattr(page, "url", "") or u)
        if final != u:
            row["final_url"] = final
            try:
                final_ok = (final.startswith(("http://", "https://")) and net_allowed(final)[0]
                            and bool(_http.check_url(final)) and allowed(final))
            except Exception:
                final_ok = False
            if not final_ok:
                row["note"] = "redirected to a URL that robots.txt or the network switches disallow: discarded"
                continue
        if isinstance(status, int) and status >= 400:
            row["note"] = f"HTTP {status}"
            continue
        title, text = _page_text(page)
        row["title"] = title
        row["text"] = text[:max_chars]
    return out


# --- Docling ---------------------------------------------------------------------------
DOCLING_MISSING = 'Docling not installed: pip install "getem[docs]"'
TEXT_SUFFIXES = frozenset({".txt", ".md", ".markdown"})
DOCLING_SUFFIXES = frozenset({".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm", ".csv", ".adoc", ".asciidoc"})
MAX_FILES = 10
MAX_DOC_BYTES = 50 * 1024 * 1024
MAX_TEXT_BYTES = 5 * 1024 * 1024
MAX_PAGES = 300


def _safe_file(raw: Any) -> tuple[Path | None, str]:
    """Resolve one user-supplied path to a regular local file, or say why not.

    Refused: URLs, '..' segments, anything that is not a regular file, hidden files and
    folders (~/.ssh, ~/.config, ...), getem's own data folder, unknown file types, and,
    when GETEM_DOCS_ROOT is set, anything that resolves outside that folder (symlinks
    are followed before the check)."""
    if not isinstance(raw, str) or not raw.strip():
        return None, "not a file path"
    raw = raw.strip()
    if "\x00" in raw:
        return None, "not a file path"
    if re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*://", raw):
        return None, "local files only: URLs are not accepted (use fetch_pages or scrapling_fetch)"
    p = Path(raw).expanduser()
    if ".." in p.parts:
        return None, "'..' is not allowed in a path"
    try:
        real = p.resolve(strict=True)
    except (OSError, RuntimeError):
        return None, "file not found"
    if not real.is_file():
        return None, "not a regular file"
    if any(part.startswith(".") for part in real.parts[1:]):
        return None, "hidden files and folders are not read"
    root = getenv("GETEM_DOCS_ROOT")
    if root:
        try:
            real.relative_to(Path(root).expanduser().resolve())
        except (OSError, ValueError):
            return None, "outside GETEM_DOCS_ROOT"
    from ..core.env import home
    try:
        real.relative_to(home().resolve())
        return None, "getem's own data folder is not read"
    except ValueError:
        pass
    suffix = real.suffix.lower()
    if suffix not in TEXT_SUFFIXES | DOCLING_SUFFIXES:
        return None, f"unsupported file type '{suffix or '(none)'}'"
    return real, ""


@connector
def docling_parse(paths: Any, max_chars: int = 60000, max_bytes: int = MAX_DOC_BYTES, **_: Any) -> list[dict[str, Any]]:
    """Local PDF / Office / HTML files -> Markdown with Docling. Plain .txt and .md files are
    read directly. Local files only, at most 10, each within the size cap.

    Without Docling: raises ConnectorUnavailable("Docling not installed: ...") when no listed
    file can be read without it; otherwise the text files are returned and each file that
    needed Docling gets a record with empty text and that note."""
    if isinstance(paths, (str, dict)):
        paths = [paths]
    items = [(p.get("path") if isinstance(p, dict) else p) for p in (paths or [])][:MAX_FILES]
    if not items:
        raise ConnectorUnavailable("no file paths given")
    try:
        cap = max(1, min(int(max_bytes), MAX_DOC_BYTES))
    except (TypeError, ValueError):
        cap = MAX_DOC_BYTES
    out: list[dict[str, Any]] = []
    converter: Any = None
    docling_missing = False
    got_text = False
    for raw in items:
        real, why = _safe_file(raw)
        if real is None:
            out.append({"source": "docling_parse", "source_url": None, "path": str(raw)[:300], "text": "",
                        "note": why, "retrieved_at": _now()})
            continue
        row: dict[str, Any] = {"source": "docling_parse", "source_url": real.as_uri(), "path": str(real),
                               "title": real.name, "text": "", "retrieved_at": _now()}
        out.append(row)
        size = real.stat().st_size
        row["bytes"] = size
        is_text = real.suffix.lower() in TEXT_SUFFIXES
        limit = min(cap, MAX_TEXT_BYTES) if is_text else cap
        if size > limit:
            row["note"] = f"file too large ({size} bytes; the cap is {limit})"
            continue
        if is_text:
            try:
                text = real.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                row["note"] = f"could not read: {type(e).__name__}"
                continue
            row.update(parser="stdlib", format="text" if real.suffix.lower() == ".txt" else "markdown")
        else:
            if converter is None and not docling_missing:
                try:
                    from docling.document_converter import DocumentConverter  # optional extra
                    converter = DocumentConverter()
                except ImportError:
                    docling_missing = True
            if docling_missing:
                row["note"] = DOCLING_MISSING
                continue
            try:
                result = converter.convert(real, max_file_size=cap, max_num_pages=MAX_PAGES)
                text = str(result.document.export_to_markdown() or "")
            except Exception as e:
                row["note"] = f"Docling could not convert this file: {type(e).__name__}: {str(e)[:120]}"
                continue
            row.update(parser="docling", format="markdown")
        row["truncated"] = len(text) > max_chars
        row["text"] = text[:max_chars]
        got_text = got_text or bool(row["text"].strip())
    if not got_text:
        if docling_missing:
            raise ConnectorUnavailable(DOCLING_MISSING)
        raise ConnectorUnavailable("no readable local files: "
                                   + "; ".join(f"{r.get('path')}: {r.get('note') or 'empty'}" for r in out)[:400])
    return out


# --- changedetection.io ----------------------------------------------------------------
def _cd_base() -> str:
    url = (getenv("GETEM_CHANGEDETECTION_URL") or "").strip().rstrip("/")
    if not url:
        raise ConnectorUnavailable("changedetection.io not configured: set GETEM_CHANGEDETECTION_URL "
                                   "(for the bundled compose file: http://127.0.0.1:5000) and GETEM_CHANGEDETECTION_KEY")
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise ConnectorUnavailable("GETEM_CHANGEDETECTION_URL must be a plain http(s) URL such as http://127.0.0.1:5000")
    if p.hostname.lower() not in LOOPBACK_HOSTS:
        if not flag("GETEM_CHANGEDETECTION_ALLOW_REMOTE"):
            raise ConnectorUnavailable(f"GETEM_CHANGEDETECTION_URL points at '{p.hostname}', which is not this machine. "
                                       "Only loopback is used unless you also set GETEM_CHANGEDETECTION_ALLOW_REMOTE=1")
        if p.scheme != "https":
            raise ConnectorUnavailable("a non-loopback changedetection.io host must use https (the API key is sent to it)")
    if p.path.endswith("/api/v1"):
        url = url[: -len("/api/v1")]
    return url


def _iso(ts: Any) -> str | None:
    try:
        n = int(ts)
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(n, timezone.utc).isoformat(timespec="seconds") if n > 0 else None


@connector
def changedetection_diff(watch: Any = None, tag: str = "", limit: int = 10, max_chars: int = 6000,
                         only_changed: bool = True, **_: Any) -> list[dict[str, Any]]:
    """Latest change on each page watched by your own changedetection.io instance.

    Uses its REST API: GET /api/v1/watch (the list), /watch/<uuid>/history (snapshot
    timestamps) and /watch/<uuid>/difference/previous/latest?format=text (the diff).
    watch: a UUID, a URL or title fragment, or a list of them, to narrow the list.
    tag: a changedetection.io tag name. only_changed: skip watches that never changed.
    source_url is the watched page; api_url is the local API call the diff came from."""
    base = _cd_base()
    key = (getenv("GETEM_CHANGEDETECTION_KEY") or "").strip()
    secret = {"x-api-key": key} if key else None
    api = base + "/api/v1"

    def call(path: str, parse: str = "json", **params: Any) -> Any:
        with _http.local_service(base):  # the configured changedetection.io host:port only
            return _http.request(api + path, params=params or None, secret_headers=secret, parse=parse,
                                 retries=1, timeout=30)

    try:
        watches = call("/watch", tag=tag or None)
    except _http.HTTPError as e:
        if e.status in (401, 403):
            raise ConnectorUnavailable("changedetection.io refused the API key: set GETEM_CHANGEDETECTION_KEY "
                                       "(Settings > API in its dashboard)") from e
        raise ConnectorUnavailable(f"changedetection.io not reachable at {base}: {str(e)[:120]}") from e
    if not isinstance(watches, dict):
        raise ConnectorUnavailable("unexpected answer from changedetection.io (is the URL right?)")

    wanted = [str(w).casefold() for w in (watch if isinstance(watch, list) else [watch]) if w]
    rows = []
    for uuid, w in watches.items():
        if not isinstance(w, dict) or not re.fullmatch(r"[0-9a-fA-F-]{8,64}", str(uuid)):
            continue
        blob = " ".join(str(x or "") for x in (uuid, w.get("url"), w.get("link"), w.get("title"), w.get("page_title"))).casefold()
        if wanted and not any(x in blob for x in wanted):
            continue
        try:
            changed = int(w.get("last_changed") or 0)
        except (TypeError, ValueError):
            changed = 0
        if only_changed and changed <= 0:
            continue
        rows.append((changed, str(uuid), w))
    rows.sort(key=lambda r: r[0], reverse=True)

    out: list[dict[str, Any]] = []
    for changed, uuid, w in rows[: max(1, min(int(limit), 50))]:
        page_url = w.get("link") or w.get("url")
        diff_path = f"/watch/{uuid}/difference/previous/latest"
        row: dict[str, Any] = {"source": "changedetection_diff", "source_url": page_url, "api_url": api + diff_path,
                               "watch_uuid": uuid, "title": w.get("title") or w.get("page_title") or "",
                               "last_changed": _iso(changed), "last_checked": _iso(w.get("last_checked")),
                               "snapshots": None, "text": "", "retrieved_at": _now()}
        out.append(row)
        try:
            history = call(f"/watch/{uuid}/history")
            stamps = sorted(int(t) for t in history) if isinstance(history, dict) else []
            row["snapshots"] = len(stamps)
            if len(stamps) < 2:
                row["note"] = "fewer than two snapshots: nothing to compare yet"
                continue
            row["from"], row["to"] = _iso(stamps[-2]), _iso(stamps[-1])
            diff = call(diff_path, parse="text", format="text")
        except (_http.HTTPError, ValueError) as e:
            row["note"] = f"could not read the diff: {str(e)[:120]}"
            continue
        row["truncated"] = len(diff) > max_chars
        row["text"] = diff[:max_chars]
        row["retrieved_at"] = _now()
    return out
