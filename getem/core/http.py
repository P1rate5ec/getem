"""HTTP with retries, backoff, timeouts and an on-disk cache. Standard library only."""

from __future__ import annotations

import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from .. import __version__
from .env import flag, getenv, net_allowed

USER_AGENT = f"getem/{__version__} (research tool; set GETEM_CONTACT for a contact address)"
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}
# Every outbound call in getem goes through this one name, so tests can guard it.
_urlopen = urllib.request.urlopen


class HTTPError(RuntimeError):
    def __init__(self, msg: str, status: int | None = None) -> None:
        super().__init__(msg)
        self.status = status


def user_agent() -> str:
    contact = getenv("GETEM_CONTACT")
    return USER_AGENT.replace("set GETEM_CONTACT for a contact address", contact) if contact else USER_AGENT


def cache_dir() -> Path:
    base = getenv("GETEM_CACHE_DIR") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "getem")
    return Path(base)


class DiskCache:
    """Content-addressed JSON cache: <dir>/<namespace>/<sha256>.json, with an optional TTL."""

    def __init__(self, namespace: str, ttl_s: float | None = None, enabled: bool = True) -> None:
        self.namespace = namespace
        self.ttl = ttl_s
        self._enabled = enabled

    @property
    def dir(self) -> Path:  # resolved per call so GETEM_CACHE_DIR changes take effect
        return cache_dir() / self.namespace

    @property
    def enabled(self) -> bool:
        return self._enabled and not flag("GETEM_NO_CACHE")

    @staticmethod
    def key(*parts: Any) -> str:
        return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()

    def get(self, key: str) -> Any:
        if not self.enabled:
            return None
        p = self.dir / f"{key}.json"
        try:
            if self.ttl is not None and time.time() - p.stat().st_mtime > self.ttl:
                return None
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def set(self, key: str, value: Any) -> None:
        if not self.enabled:
            return
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / f".{key}.{os.getpid()}.tmp"
            tmp.write_text(json.dumps(value, ensure_ascii=False, default=str), encoding="utf-8")
            os.replace(tmp, self.dir / f"{key}.json")
        except OSError:
            pass


def _retry_after(headers: Any) -> float | None:
    v = headers.get("retry-after") if headers else None
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        try:
            return max(0.0, parsedate_to_datetime(v).timestamp() - time.time())
        except (TypeError, ValueError):
            return None


def request(
    url: str,
    *,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    json_body: Any = None,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    secret_headers: dict[str, str] | None = None,
    timeout: float = 60,
    retries: int = 3,
    parse: str = "json",
    backoff: float = 1.0,
) -> Any:
    """Send a request. Retries 408/429/5xx/529 and network errors with exponential backoff
    and jitter, honouring Retry-After. secret_headers are never forwarded on redirects."""
    if not url.startswith(("https://", "http://")):
        raise HTTPError(f"refusing non-http URL: {url}")
    ok, why = net_allowed(url)
    if not ok:
        raise HTTPError(f"network switched off: {why}")
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(
            {k: v for k, v in params.items() if v is not None}, doseq=True)
    body = data
    hdrs = {"User-Agent": user_agent(), "Accept": "application/json", **(headers or {})}
    if json_body is not None:
        body = json.dumps(json_body).encode()
        hdrs["Content-Type"] = "application/json"
    last: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        for k, v in (secret_headers or {}).items():
            req.add_unredirected_header(k, v)
        wait = None
        try:
            with _urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            if parse == "json":
                try:
                    return json.loads(raw)
                except ValueError as e:
                    raise HTTPError(f"non-JSON response from {url[:80]}: {raw[:120]!r}") from e
            return raw.decode("utf-8", "replace") if parse == "text" else raw
        except urllib.error.HTTPError as e:
            detail = e.read()[:400].decode("utf-8", "replace")
            last = HTTPError(f"HTTP {e.code}: {detail}", e.code)
            if e.code not in RETRY_STATUS:
                raise last from e
            wait = _retry_after(e.headers)
        except HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = HTTPError(f"network error: {e}")
        if attempt < retries:
            time.sleep(min(60.0, wait if wait is not None else backoff * (2 ** attempt) + random.random() * backoff))
    raise last or HTTPError("request failed")


def probe(url: str, *, timeout: float = 8, max_bytes: int = 4096, headers: dict[str, str] | None = None) -> dict[str, Any]:
    """One polite GET, no retries, never raises. Used for site-liveness checks.

    Returns {"url", "status" (int or None), "final_url", "content_type", "snippet", "error"}.
    A 4xx/5xx answer is a result (status set), not an error; error is set only when the
    host could not be reached or the network is switched off."""
    out: dict[str, Any] = {"url": url, "status": None, "final_url": None, "content_type": None,
                           "snippet": None, "error": None}
    if not url.startswith(("https://", "http://")):
        out["error"] = "not an http(s) URL"
        return out
    ok, why = net_allowed(url)
    if not ok:
        out["error"] = f"network switched off: {why}"
        return out
    req = urllib.request.Request(url, headers={"User-Agent": user_agent(), "Accept": "text/html,*/*;q=0.5",
                                               **(headers or {})}, method="GET")
    try:
        with _urlopen(req, timeout=timeout) as resp:
            out["status"] = getattr(resp, "status", None) or resp.getcode()
            out["final_url"] = resp.geturl()
            out["content_type"] = resp.headers.get("Content-Type")
            out["snippet"] = resp.read(max_bytes).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        out["status"], out["final_url"] = e.code, e.geturl()
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
        out["error"] = f"{type(e).__name__}: {str(getattr(e, 'reason', e))[:160]}"
    return out
