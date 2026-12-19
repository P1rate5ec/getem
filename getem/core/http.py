"""HTTP with retries, backoff, timeouts and an on-disk cache. Standard library only.

This module is the single choke point for outbound HTTP. Every connector, probe, model
call and optional fetcher ends in _urlopen (= _safe_open), which, for the first URL and
again for EVERY redirect hop:

1. accepts http and https only, with no user:password@ part;
2. applies the network switches (GETEM_OFFLINE, GETEM_NET_DENY, GETEM_NET_ALLOW);
3. resolves the host and refuses it if ANY of its addresses is loopback, private,
   link-local, CGNAT, multicast, unspecified, reserved or a cloud-metadata address
   (IPv4 and IPv6, including IPv4-mapped / 6to4 / NAT64 / Teredo forms). Odd numeric
   spellings such as http://2130706433/ or http://0x7f.1/ are refused outright;
4. connects to the address it just vetted (the name is used only for the Host header
   and TLS), so a DNS answer that changes between the check and the connect cannot
   swap the target (DNS rebinding);
5. picks the User-Agent for that host: the owner's GETEM_CONTACT goes only to the
   hosts that require one (CONTACT_HOSTS), every other host gets a generic one.

Redirects are followed by hand, at most MAX_REDIRECTS hops; secret headers are never
sent past the first hop. Responses are capped (MAX_RESPONSE_BYTES) and so are timeouts.

Loopback and private addresses are refused by default. Two narrow ways open one:
- the documented local integrations (the configured Ollama URL, the configured
  changedetection.io URL) run their own calls inside local_service(url), which opens
  that one host:port for those calls only: a page fetch or probe still cannot reach it;
- GETEM_NET_ALLOW_LOCAL names exact host:port pairs, e.g. "localhost:11434,127.0.0.1:5000"
  (tests use it for their own fake servers). There is no wildcard.
Link-local and cloud-metadata addresses cannot be opened at all.

With an HTTP(S)_PROXY set, public hosts go through the proxy as before. The proxy then
does the final name lookup, so step 4 cannot be enforced there; steps 1-3 and 5 still are.
"""

from __future__ import annotations

import contextlib
import contextvars
import hashlib
import http.client
import io
import ipaddress
import json
import os
import random
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Iterator

from .. import __version__
from . import env as _env
from .env import flag, getenv, net_allowed

USER_AGENT = f"getem/{__version__} (research tool)"  # the generic one: no personal data
# Hosts (and their subdomains) whose published policy requires a contact in the User-Agent.
# SEC EDGAR does. RDAP servers, OpenStreetMap and Cert Spotter do not, so they get the generic one.
CONTACT_HOSTS: tuple[str, ...] = ("sec.gov",)
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}
MAX_REDIRECTS = 5
MAX_RESPONSE_BYTES = 64 * 1024 * 1024
MAX_TIMEOUT_S = 120.0          # per socket operation
MAX_TOTAL_S = 300.0            # per request, connect to last byte
_REDIRECT_STATUS = {301, 302, 303, 307, 308}
_ERROR_BODY_BYTES = 64 * 1024
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_URL_SECRET = re.compile(r"(?i)\b(api[_-]?key|apikey|key|token|access_token|secret|password)=[^&\s\"']+")
_BEARER = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=\-]{8,}")


def redact(text: Any) -> str:
    """Take the owner's contact, any key=value secret in a URL and bearer tokens out of a
    message before it is raised, stored or logged."""
    t = str(text)
    contact = (getenv("GETEM_CONTACT") or "").strip()
    if contact:
        t = t.replace(contact, "[contact]")
        for mail in _EMAIL.findall(contact):
            t = t.replace(mail, "[contact]")
    t = _URL_SECRET.sub(lambda m: m.group(1) + "=[redacted]", t)
    return _BEARER.sub(lambda m: m.group(1) + " [redacted]", t)


class HTTPError(RuntimeError):
    def __init__(self, msg: str, status: int | None = None) -> None:
        super().__init__(redact(msg))
        self.status = status


def _host_of(url: str | None) -> str:
    try:
        return (urllib.parse.urlsplit(url or "").hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def wants_contact(url: str | None) -> bool:
    """True only for hosts that require a contact address in the User-Agent."""
    host = _host_of(url)
    return bool(host) and any(host == h or host.endswith("." + h) for h in CONTACT_HOSTS)


def user_agent(url: str | None = None) -> str:
    """The User-Agent for a URL. The owner's GETEM_CONTACT is included only when the URL's
    host requires one (see CONTACT_HOSTS); with no URL, or any other host, it is generic."""
    contact = re.sub(r"[\r\n\t]+", " ", getenv("GETEM_CONTACT") or "").strip()
    if contact and wants_contact(url):
        return f"getem/{__version__} (research tool; {contact})"
    return USER_AGENT


def _leaks_contact(value: str) -> bool:
    contact = (getenv("GETEM_CONTACT") or "").strip()
    if not contact:
        return False
    low = value.lower()
    return contact.lower() in low or any(m.lower() in low for m in _EMAIL.findall(contact))


def cache_dir() -> Path:
    return _env.cache_dir()


# -- address vetting ----------------------------------------------------------------------
_getaddrinfo = socket.getaddrinfo  # the one name lookup; tests replace it to fake DNS
_METADATA_ADDRS = frozenset(ipaddress.ip_address(a) for a in (
    "169.254.169.254", "169.254.170.2", "169.254.169.123", "100.100.100.200", "192.0.0.192",
    "fd00:ec2::254", "fd20:ce::254", "fe80::a9fe:a9fe"))
_METADATA_NAMES = frozenset({"metadata", "metadata.google.internal", "metadata.goog", "instance-data",
                             "instance-data.ec2.internal", "metadata.azure.internal", "metadata.tencentyun.com"})
_CGNAT = ipaddress.ip_network("100.64.0.0/10")
_NAT64 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))
_LOCAL_OPT_IN = ("loopback", "private")  # the only kinds GETEM_NET_ALLOW_LOCAL can open


def address_kind(addr: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    """Why an address must not be contacted, or None for a public address.
    One of: metadata, unspecified, loopback, link-local, multicast, cgnat, private, reserved."""
    ip = ipaddress.ip_address(str(addr).split("%", 1)[0]) if not isinstance(
        addr, (ipaddress.IPv4Address, ipaddress.IPv6Address)) else addr
    if isinstance(ip, ipaddress.IPv6Address):
        inner: Any = ip.ipv4_mapped or ip.sixtofour
        if inner is None and ip.teredo:
            inner = ip.teredo[1]
        if inner is None and any(ip in n for n in _NAT64):
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is None and int(ip) >> 32 == 0 and int(ip) > 1:  # ::a.b.c.d (IPv4-compatible)
            inner = ipaddress.IPv4Address(int(ip))
        if inner is not None:
            return address_kind(inner) or ("reserved" if ip.ipv4_mapped is None and not ip.is_global else None)
    if ip in _METADATA_ADDRS:
        return "metadata"
    if ip.is_unspecified:
        return "unspecified"
    if ip.is_loopback:
        return "loopback"
    if ip.is_link_local:
        return "link-local"
    if ip.is_multicast:
        return "multicast"
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT:
        return "cgnat"
    if isinstance(ip, ipaddress.IPv4Address) and ip.packed[0] == 0:
        return "unspecified"                     # the whole 0/8 block reaches this machine on Linux
    if ip.is_private or (isinstance(ip, ipaddress.IPv6Address) and ip.is_site_local):
        return "private"
    if ip.is_reserved or not ip.is_global:
        return "reserved"
    return None


def _numeric_spelling(host: str) -> bool:
    """True for hosts made only of numbers: 2130706433, 0x7f000001, 0177.0.0.1, 127.1 ..."""
    labels = host.split(".")
    return bool(host) and all(re.fullmatch(r"\d+|0x[0-9a-f]*", x) for x in labels)


_LOCAL_GRANT: contextvars.ContextVar[frozenset[tuple[str, int]]] = contextvars.ContextVar(
    "getem_local_grant", default=frozenset())


@contextlib.contextmanager
def local_service(url: str) -> Iterator[None]:
    """Inside this block, the one host:port of `url` may be a loopback or private address.

    For the documented local integrations only (the configured Ollama URL and the
    configured changedetection.io URL), so they work without GETEM_NET_ALLOW_LOCAL while a
    page fetch, a probe or an MCP run still cannot reach them. The grant is for this exact
    host:port, for this thread / task, and only while the block runs; it never opens
    link-local or cloud-metadata addresses."""
    try:
        p = urllib.parse.urlsplit(url)
        pair = ((p.hostname or "").lower().rstrip("."), p.port or (443 if p.scheme == "https" else 80))
    except ValueError:
        pair = None
    if not pair or not pair[0]:
        yield
        return
    token = _LOCAL_GRANT.set(_LOCAL_GRANT.get() | {pair})
    try:
        yield
    finally:
        _LOCAL_GRANT.reset(token)


def vet_host(host: str, port: int) -> list[str]:
    """Resolve a host and return the addresses it may be contacted on. Raises HTTPError
    when the host is, or resolves to, an address getem must not contact. Fails closed:
    one bad address among several refuses the host."""
    host = (host or "").strip("[]").lower().rstrip(".")
    if not host:
        raise HTTPError("refusing a URL with no host")
    if host in _METADATA_NAMES:
        raise HTTPError(f"refusing '{host}': cloud metadata service")
    local_ok = _env.local_allowed(host, port) or (host, int(port)) in _LOCAL_GRANT.get()
    try:
        literal: Any = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        literal = None
    if literal is None and _numeric_spelling(host):
        raise HTTPError(f"refusing '{host}': not a plain IP address or host name")
    if literal is not None:
        addrs = [str(literal)]
    else:
        try:
            infos = _getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as e:
            raise _Unresolved(f"network error: cannot resolve '{host}': {getattr(e, 'strerror', None) or e}") from e
        addrs = list(dict.fromkeys(str(i[4][0]) for i in infos))
        if not addrs:
            raise _Unresolved(f"network error: '{host}' has no address")
    for a in addrs:
        try:
            kind = address_kind(a)
        except ValueError:
            kind = "reserved"
        if kind is None or (kind in _LOCAL_OPT_IN and local_ok):
            continue
        hint = (f" (to use a local service, name it exactly: GETEM_NET_ALLOW_LOCAL={host}:{port})"
                if kind in _LOCAL_OPT_IN else "")
        raise HTTPError(f"refusing '{host}': {a} is a {kind} address{hint}")
    return [a.split("%", 1)[0] for a in addrs]


class _Unresolved(HTTPError):
    """The name lookup failed (as opposed to: the lookup gave a forbidden address)."""


def check_url(url: str) -> list[str]:
    """Every policy check for one URL, without connecting: scheme, no credentials, the
    network switches and the address rules. Returns the vetted addresses. Raises HTTPError."""
    try:
        p = urllib.parse.urlsplit(url)
        port = p.port
    except ValueError as e:
        raise HTTPError(f"refusing a malformed URL: {e}") from e
    if p.scheme not in ("http", "https"):
        raise HTTPError(f"refusing non-http URL: {url[:120]}")
    if p.username is not None or p.password is not None:
        raise HTTPError("refusing a URL with a user:password@ part")
    if not p.hostname or re.search(r"[\x00-\x20\x7f\\]", url):
        raise HTTPError("refusing a malformed URL")
    ok, why = net_allowed(url)
    if not ok:
        raise HTTPError(f"network switched off: {why}")
    return vet_host(p.hostname, port or (443 if p.scheme == "https" else 80))


# -- the connection -----------------------------------------------------------------------
class _PinnedHTTP(http.client.HTTPConnection):
    """Connects to one vetted address; the host name is kept for the Host header only."""

    def __init__(self, host: str, port: int, addr: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._addr = addr

    def connect(self) -> None:
        self.sock = socket.create_connection((self._addr, self.port), self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    """As _PinnedHTTP, with the certificate checked against the host name."""

    def __init__(self, host: str, port: int, addr: str, timeout: float) -> None:
        self._ctx = ssl.create_default_context()
        super().__init__(host, port, timeout=timeout, context=self._ctx)
        self._addr = addr

    def connect(self) -> None:
        sock = socket.create_connection((self._addr, self.port), self.timeout)
        try:
            self.sock = self._ctx.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def _proxy_for(scheme: str, host: str) -> urllib.parse.SplitResult | None:
    """The HTTP(S)_PROXY for a public host, as urllib would pick it, or None."""
    try:
        raw = urllib.request.getproxies().get(scheme)
        if not raw or urllib.request.proxy_bypass(host):
            return None
        p = urllib.parse.urlsplit(raw if "://" in raw else "http://" + raw)
        return p if p.scheme in ("http", "https") and p.hostname else None
    except Exception:
        return None


class _Response:
    """What _urlopen returns: status, headers, geturl(), read(n). read() never returns more
    than the cap and never runs past the total deadline."""

    def __init__(self, resp: http.client.HTTPResponse, conn: http.client.HTTPConnection, url: str,
                 deadline: float, max_bytes: int = MAX_RESPONSE_BYTES) -> None:
        self._resp, self._conn, self._url, self._deadline = resp, conn, url, deadline
        self.status, self.headers, self.max_bytes, self._got = resp.status, resp.headers, max_bytes, 0

    def getcode(self) -> int:
        return self.status

    def geturl(self) -> str:
        return self._url

    def read(self, amt: int | None = None) -> bytes:
        chunks: list[bytes] = []
        want = self.max_bytes + 1 if amt is None or amt < 0 else amt
        while want > 0:
            if time.monotonic() > self._deadline:
                raise HTTPError(f"network error: response from {_host_of(self._url)} took too long")
            c = self._resp.read(min(65536, want))
            if not c:
                break
            chunks.append(c)
            want -= len(c)
            self._got += len(c)
            if self._got > self.max_bytes:
                raise HTTPError(f"response from {_host_of(self._url)} is larger than {self.max_bytes} bytes")
        return b"".join(chunks)

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *a: Any) -> None:
        self.close()


def _connect(scheme: str, host: str, port: int, addrs: list[str], timeout: float,
             proxy: urllib.parse.SplitResult | None) -> tuple[http.client.HTTPConnection, dict[str, str], bool]:
    """(connection, extra headers, absolute_target). Direct connections are pinned."""
    if proxy is not None:
        ctx = ssl.create_default_context()
        pport = proxy.port or (443 if proxy.scheme == "https" else 80)
        auth: dict[str, str] = {}
        if proxy.username:
            import base64
            cred = f"{urllib.parse.unquote(proxy.username)}:{urllib.parse.unquote(proxy.password or '')}"
            auth = {"Proxy-Authorization": "Basic " + base64.b64encode(cred.encode()).decode()}
        # http.client speaks plain HTTP to the proxy: CONNECT for https targets, an absolute
        # request line for http ones. The TLS session is with the target, checked by name.
        if scheme == "https":
            conn: http.client.HTTPConnection = http.client.HTTPSConnection(proxy.hostname, pport, timeout=timeout, context=ctx)
            conn.set_tunnel(host, port, headers=auth)
            return conn, {}, False
        return http.client.HTTPConnection(proxy.hostname, pport, timeout=timeout), auth, True
    last: Exception | None = None
    for addr in addrs[:4]:
        conn = (_PinnedHTTPS if scheme == "https" else _PinnedHTTP)(host, port, addr, timeout)
        try:
            conn.connect()
            return conn, {}, False
        except (OSError, ssl.SSLError) as e:
            last = e
            conn.close()
    raise last or OSError("no address to connect to")


def _safe_open(req: urllib.request.Request, timeout: float = 60, max_bytes: int = MAX_RESPONSE_BYTES) -> _Response:
    """Open a urllib Request under the rules in the module docstring. Returns a _Response for
    a 2xx/3xx-without-Location answer and raises urllib.error.HTTPError for 4xx/5xx (as
    urllib does), HTTPError for a refusal, OSError for a network failure."""
    url = req.full_url
    method = req.get_method().upper()
    body = req.data
    headers = {k.title(): v for k, v in req.headers.items()}
    secret = {k.title(): v for k, v in req.unredirected_hdrs.items()}
    timeout = max(0.05, min(float(timeout or MAX_TIMEOUT_S), MAX_TIMEOUT_S))
    deadline = time.monotonic() + MAX_TOTAL_S
    first = urllib.parse.urlsplit(url)
    for hop in range(MAX_REDIRECTS + 1):
        p = urllib.parse.urlsplit(url)
        scheme, host = p.scheme, (p.hostname or "").lower()
        proxy = None
        try:
            addrs = check_url(url)
            port = p.port or (443 if scheme == "https" else 80)
            if all(address_kind(a) is None for a in addrs):
                proxy = _proxy_for(scheme, host)
        except _Unresolved:
            # No local DNS (a proxy-only network): the proxy does the lookup. Every other
            # check has passed; a numeric or metadata host never gets here.
            port = p.port or (443 if scheme == "https" else 80)
            proxy = _proxy_for(scheme, host)
            if proxy is None:
                raise
            addrs = []
        hdrs = dict(headers)
        if hop == 0:
            hdrs.update(secret)
        # User-Agent per host: a contact (ours or the caller's) only goes where it is required
        ua = hdrs.get("User-Agent") or user_agent(url)
        if not wants_contact(url) and (hop > 0 or _leaks_contact(ua)):
            ua = USER_AGENT
        hdrs["User-Agent"] = ua
        for k in [k for k, v in hdrs.items() if k != "User-Agent" and not wants_contact(url) and _leaks_contact(str(v))]:
            del hdrs[k]
        hdrs.setdefault("Connection", "close")
        target = (p.path or "/") + ("?" + p.query if p.query else "")
        try:
            conn, extra, absolute = _connect(scheme, host, port, addrs, timeout, proxy)
            hdrs.update(extra)
            conn.request(method, urllib.parse.urlunsplit((scheme, p.netloc, p.path or "/", p.query, "")) if absolute else target,
                         body=body, headers=hdrs)
            resp = conn.getresponse()
        except (ValueError, http.client.HTTPException) as e:  # bad header value, bad status line ...
            raise OSError(f"{type(e).__name__}: {e}") from e
        status = resp.status
        location = resp.headers.get("Location")
        if status in _REDIRECT_STATUS and location:
            conn.close()
            if hop >= MAX_REDIRECTS:
                raise HTTPError(f"too many redirects (more than {MAX_REDIRECTS}) from {first.hostname}")
            nxt = urllib.parse.urljoin(url, location.strip())
            nxt = urllib.parse.urlunsplit(urllib.parse.urlsplit(nxt)._replace(fragment=""))
            n = urllib.parse.urlsplit(nxt)
            same_origin = (n.scheme, n.hostname, n.port) == (p.scheme, p.hostname, p.port)
            if method not in ("GET", "HEAD"):
                if status in (301, 302, 303):
                    method, body = "GET", None
                    for k in ("Content-Type", "Content-Length"):
                        headers.pop(k, None)
                elif not same_origin:
                    raise HTTPError(f"refusing to re-send a {method} body to another host after a redirect")
            if not same_origin:
                for k in ("Authorization", "Cookie", "Proxy-Authorization", "X-Api-Key"):
                    headers.pop(k, None)
            if p.scheme == "https" and n.scheme == "http":
                headers.pop("Referer", None)
            url = nxt
            continue
        out = _Response(resp, conn, url, deadline, max_bytes)
        if status >= 400:
            try:
                detail = out.read(_ERROR_BODY_BYTES)
            except Exception:
                detail = b""
            out.close()
            raise urllib.error.HTTPError(url, status, resp.reason or "", resp.headers, io.BytesIO(detail))
        return out
    raise HTTPError(f"too many redirects from {first.hostname}")


# Every outbound call in getem goes through this one name, so tests can guard it.
_urlopen = _safe_open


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
            _env.make_private_dir(self.dir)  # cached prompts and pages are the owner's business only
            tmp = self.dir / f".{key}.{os.getpid()}.tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(json.dumps(value, ensure_ascii=False, default=str))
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
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> Any:
    """Send a request. Retries 408/429/5xx/529 and network errors with exponential backoff
    and jitter, honouring Retry-After. secret_headers are never forwarded on redirects.
    Redirects, address rules and the User-Agent are handled per hop by _urlopen (see the
    module docstring). A response larger than max_bytes is an error, not a truncation."""
    if not url.startswith(("https://", "http://")):
        raise HTTPError(f"refusing non-http URL: {url[:120]}")
    ok, why = net_allowed(url)
    if not ok:
        raise HTTPError(f"network switched off: {why}")
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(
            {k: v for k, v in params.items() if v is not None}, doseq=True)
    body = data
    max_bytes = max(1, min(int(max_bytes), MAX_RESPONSE_BYTES))
    hdrs = {"User-Agent": user_agent(url), "Accept": "application/json", **(headers or {})}
    if not wants_contact(url) and _leaks_contact(str(hdrs.get("User-Agent") or "")):
        hdrs["User-Agent"] = USER_AGENT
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
                raw = resp.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise HTTPError(f"response from {_host_of(url)} is larger than {max_bytes} bytes")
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
        except _Unresolved as e:  # a name lookup can fail for a moment: retry like a network error
            last = e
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
    hdrs = {"User-Agent": user_agent(url), "Accept": "text/html,*/*;q=0.5", **(headers or {})}
    if not wants_contact(url) and _leaks_contact(str(hdrs.get("User-Agent") or "")):
        hdrs["User-Agent"] = USER_AGENT
    try:
        req = urllib.request.Request(url, headers=hdrs, method="GET")
    except ValueError as e:
        out["error"] = f"ValueError: {str(e)[:160]}"
        return out
    try:
        with _urlopen(req, timeout=timeout) as resp:
            out["status"] = getattr(resp, "status", None) or resp.getcode()
            out["final_url"] = resp.geturl()
            out["content_type"] = resp.headers.get("Content-Type")
            out["snippet"] = resp.read(max_bytes).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        out["status"], out["final_url"] = e.code, e.geturl()
    except HTTPError as e:  # refused by the address rules or the switches, on any hop
        out["error"] = str(e)[:200]
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
        out["error"] = redact(f"{type(e).__name__}: {str(getattr(e, 'reason', e))[:160]}")
    return out
