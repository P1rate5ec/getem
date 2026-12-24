"""Loopback HTTP JSON API, webhooks and the web UI server. Standard library only.

Every route is a thin call into getem.service and answers with the service envelope
({ok, status, exit_code, data, errors, warnings}); see docs/CONTRACTS.md section 10.

Safety model
- The listening address is the constant 127.0.0.1. No option, argument or
  environment variable changes it.
- Every request must carry a loopback Host header with this server's port
  (127.0.0.1, localhost or [::1]). That stops DNS rebinding: a hostile page that
  re-points its own name at 127.0.0.1 still sends its own name as Host.
- A request with an Origin header must name this server's own origin, and a
  browser request marked cross-site by Sec-Fetch-Site is refused unless it is a
  plain top-level navigation. That stops cross-site request forgery.
- Everything except /api/health and /static/ needs a login (finding 10):
  either "Authorization: Bearer <token>" (scripts, webhooks) or the browser session
  cookie. The token lives in <GETEM_HOME>/api_token (mode 600) and is compared in
  constant time. Webhooks take the bearer token only.
- State-changing browser calls also need the session's CSRF token in X-Getem-CSRF.
- Bodies are JSON only (Content-Type: application/json) and capped in size.
- No CORS headers are ever sent, so no other origin can read a response.
- Tokens and request bodies are never logged. A handler exception becomes a 500
  envelope with the exception type only, never a traceback.

How the browser logs in (the API token is never served to anyone)
  `getem serve` prints a one-time login link: /login?code=<code>. The code is random,
  works once, and expires after LOGIN_CODE_TTL_S. Opening it starts a session: an
  HttpOnly, SameSite=Strict cookie (getem_session_<port>) that lasts SESSION_TTL_S and
  lives only in this server's memory, so restarting the server logs everyone out. The
  page shell is served only to a logged-in browser and carries that session's CSRF token
  in <meta name="getem-csrf">; the page's script sends it back as X-Getem-CSRF on POST
  calls. A new link can be made while the server runs with POST /api/login-link and the
  bearer token. A local program that is not logged in gets a "please log in" page and
  401 answers: no token, no runs, no contact details.
"""

from __future__ import annotations

import hmac
import html
import http.cookies
import json
import os
import re
import secrets
import stat
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import __version__, service
from .core import env
from .mcp_server import local_provider
from .web import STATIC_DIR, TEMPLATES_DIR, facets

BIND_HOST = "127.0.0.1"  # constant on purpose: see the module docstring
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 2 * 1024 * 1024
TOKEN_FILE = "api_token"
LOGIN_CODE_TTL_S = 300          # a login link works once, within 5 minutes
SESSION_TTL_S = 12 * 3600       # a browser session lasts 12 hours
MAX_SESSIONS = 32
MAX_LOGIN_CODES = 16
CSRF_HEADER = "X-Getem-CSRF"

_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,127}$")
_STATIC_TYPES = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}
# No inline script or style is allowed: everything comes from /static on this origin.
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
_COMMON_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Resource-Policy": "same-origin",
}
_HTTP_FOR_STATUS = {"ok": 200, "partial": 200, "invalid": 400, "blocked": 403, "error": 500}
_RUN_FIELDS = {"method", "input", "provider", "model", "offline", "dry_run"}
_WEBHOOK_FIELDS = {"input", "offline", "dry_run"}


# -- token ------------------------------------------------------------------------------

def token_path():
    return env.home() / TOKEN_FILE


def api_token() -> str:
    """The bearer token for non-GET calls. Created on first use in
    <GETEM_HOME>/api_token with mode 600, read from there afterwards."""
    path = token_path()
    for _ in range(3):
        try:
            tok = path.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            tok = None
        if tok:
            try:
                if stat.S_IMODE(path.stat().st_mode) != 0o600:
                    os.chmod(path, 0o600)
            except OSError:
                pass
            return tok
        env.make_private_dir(path.parent)
        if tok is not None:  # an empty file: replace it
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue  # another thread or process just made it: read that one
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(secrets.token_urlsafe(32) + "\n")
        os.chmod(path, 0o600)  # in case the umask or filesystem changed the mode
    raise RuntimeError("could not create the API token file")


# -- envelopes and status codes ---------------------------------------------------------

def http_status(envelope: dict[str, Any]) -> int:
    """HTTP status for a service envelope (docs/CONTRACTS.md section 1)."""
    status = envelope.get("status")
    if status == "usage":
        first = (envelope.get("errors") or [""])[0]
        # unknown method, run, approval or signal: the thing asked for does not exist
        return 404 if re.match(r"unknown (tool|method|run|approval|signal) ", str(first)) else 422
    return _HTTP_FOR_STATUS.get(str(status), 500)


def _refusal(message: str, status: str = "usage") -> dict[str, Any]:
    return service.envelope(status, None, [message])


class _Reply(Exception):
    """Raised inside a handler to answer straight away with an envelope."""

    def __init__(self, code: int, envelope: dict[str, Any], headers: dict[str, str] | None = None):
        super().__init__(code)
        self.code, self.envelope, self.headers = code, envelope, headers or {}


def _int_arg(q: dict[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = q.get(name)
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except ValueError:
        raise _Reply(422, _refusal(f"{name} must be a whole number")) from None
    if not low <= value <= high:
        raise _Reply(422, _refusal(f"{name} must be between {low} and {high}"))
    return value


def _bool_field(body: dict[str, Any], name: str) -> bool:
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise _Reply(422, _refusal(f"{name} must be true or false"))
    return value


def _str_field(body: dict[str, Any], name: str, required: bool = False) -> str | None:
    value = body.get(name)
    if value is None and not required:
        return None
    if not isinstance(value, str) or (required and not value):
        raise _Reply(422, _refusal(f"{name} must be a string" if value is not None else f"{name} is required"))
    return value


def _flag_arg(q: dict[str, str], name: str) -> bool:
    return q.get(name, "").strip().lower() in ("1", "true", "yes", "on")


# -- the handler ------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "getem"
    sys_version = ""
    timeout = 30  # seconds a client may stall on one request

    # -- plumbing ---------------------------------------------------------------------
    def log_message(self, fmt: str, *args: Any) -> None:  # the default logs the full request line
        return

    def _log(self, code: int) -> None:
        if getattr(self.server, "quiet", True):
            return
        # the path only: never the query string, headers or body
        path = urllib.parse.urlsplit(self.path).path[:200]
        safe = "".join(c if c.isprintable() and c != " " else "?" for c in path)
        print(f"{self.command} {safe} {code}", file=sys.stderr)

    def _send(self, code: int, body: bytes, content_type: str, headers: dict[str, str] | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for k, v in {"Cache-Control": "no-store", **_COMMON_HEADERS, **(headers or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self._log(code)

    def _send_envelope(self, code: int, envelope: dict[str, Any], headers: dict[str, str] | None = None) -> None:
        body = json.dumps(envelope, ensure_ascii=False, default=str).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8", headers)

    def _own_hosts(self) -> set[str]:
        port = self.server.server_address[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    def _check_origin(self) -> None:
        """Host, Origin and Sec-Fetch-Site checks. Runs before anything else."""
        host = (self.headers.get("Host") or "").strip().lower()
        if len(self.headers.get_all("Host") or []) != 1 or host not in self._own_hosts():
            raise _Reply(403, _refusal("Host header is not this loopback server"))
        origin = self.headers.get("Origin")
        if origin is not None and origin.strip().lower() not in {"http://" + h for h in self._own_hosts()}:
            raise _Reply(403, _refusal("Origin is not this loopback server"))
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if site and site not in ("same-origin", "none"):
            navigation = self.command == "GET" and (self.headers.get("Sec-Fetch-Mode") or "").lower() == "navigate"
            if not navigation:
                raise _Reply(403, _refusal("cross-site requests are refused"))

    def _has_bearer(self) -> bool:
        auth = self.headers.get("Authorization") or ""
        scheme, _, given = auth.partition(" ")
        given = given.strip()
        return scheme.lower() == "bearer" and bool(given) and hmac.compare_digest(
            given.encode("utf-8", "replace"), api_token().encode("utf-8"))

    def _check_token(self) -> None:
        if not self._has_bearer():
            raise _Reply(401, _refusal("missing or wrong bearer token (see the api_token file in GETEM_HOME)"),
                         {"WWW-Authenticate": 'Bearer realm="getem"'})

    def _session(self) -> dict[str, Any] | None:
        """This request's live browser session, or None."""
        raw = self.headers.get("Cookie")
        if not raw or len(raw) > 8192:
            return None
        try:
            jar = http.cookies.SimpleCookie()
            jar.load(raw)
        except http.cookies.CookieError:
            return None
        morsel = jar.get(self.server.cookie_name)
        return self.server.find_session(morsel.value) if morsel is not None else None

    def _check_read(self) -> None:
        """A GET needs the bearer token or a browser session."""
        if not (self._has_bearer() or self._session()):
            raise _Reply(401, _refusal("log in first: open the login link that 'getem serve' printed, "
                                       "or send the bearer token"), {"WWW-Authenticate": 'Bearer realm="getem"'})

    def _check_write(self) -> None:
        """A POST needs the bearer token, or a browser session plus its CSRF token."""
        if self._has_bearer():
            return
        sess = self._session()
        if sess is None:
            self._check_token()  # raises the usual 401
        given = (self.headers.get(CSRF_HEADER) or "").strip()
        if not given or not hmac.compare_digest(given.encode("utf-8", "replace"), sess["csrf"].encode("utf-8")):
            raise _Reply(403, _refusal(f"missing or wrong {CSRF_HEADER} header"))

    def _read_json(self) -> Any:
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise _Reply(415, _refusal("Content-Type must be application/json"))
        if self.headers.get("Transfer-Encoding"):
            raise _Reply(411, _refusal("send a Content-Length, not a chunked body"))
        try:
            length = int(self.headers.get("Content-Length") or "")
        except ValueError:
            raise _Reply(411, _refusal("Content-Length is required")) from None
        if length < 0:
            raise _Reply(400, _refusal("bad Content-Length", "invalid"))
        if length > MAX_BODY_BYTES:
            self.close_connection = True
            raise _Reply(413, _refusal(f"request body is larger than {MAX_BODY_BYTES} bytes"))
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise _Reply(400, _refusal("request body is shorter than Content-Length", "invalid"))
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            raise _Reply(400, _refusal("request body is not valid JSON", "invalid")) from None

    def _json_object(self, allowed: set[str] | None = None) -> dict[str, Any]:
        body = self._read_json()
        if not isinstance(body, dict):
            raise _Reply(422, _refusal("request body must be a JSON object"))
        if allowed is not None:
            extra = sorted(set(body) - allowed)
            if extra:
                raise _Reply(422, _refusal(f"unknown field(s): {', '.join(extra)[:200]}"))
        return body

    def _surface(self) -> str:
        """'web' when the bundled page says so, else 'api'. It is a label for the run
        record and it also turns on the web UI's local-providers-only rule."""
        return "web" if (self.headers.get("X-Getem-Surface") or "").strip().lower() == "web" else "api"

    # -- entry points -----------------------------------------------------------------
    def _handle(self) -> None:
        try:
            try:
                self._check_origin()
                parts = urllib.parse.urlsplit(self.path)
                if not self.path.startswith("/") or self.path.startswith("//"):
                    raise _Reply(400, _refusal("bad request path", "invalid"))
                path = urllib.parse.unquote(parts.path, errors="strict")
                query = {k: v[-1] for k, v in urllib.parse.parse_qs(parts.query).items()}
                if self.command in ("GET", "HEAD"):
                    self._get(path, query)
                elif self.command == "POST":
                    if path.startswith("/webhook/") or path == "/api/login-link":
                        self._check_token()  # webhooks and new login links: the bearer token only
                    else:
                        self._check_write()
                    self._post(path, query)
                else:
                    raise _Reply(405, _refusal(f"{self.command} is not supported"), {"Allow": "GET, HEAD, POST"})
            except _Reply as r:
                self._send_envelope(r.code, r.envelope, r.headers)
            except UnicodeDecodeError:
                self._send_envelope(400, _refusal("bad request path", "invalid"))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # never a traceback to the client
            if not getattr(self.server, "quiet", True):
                print(f"getem serve: handler error: {type(e).__name__}", file=sys.stderr)
            try:
                self._send_envelope(500, service.envelope("error", None, [f"internal error: {type(e).__name__}"]))
            except Exception:
                pass

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _handle

    def _result(self, envelope: dict[str, Any]) -> None:
        self._send_envelope(http_status(envelope), envelope)

    @staticmethod
    def _one(path: str, prefix: str) -> str | None:
        """The single safe path segment after a prefix, or None."""
        if not path.startswith(prefix):
            return None
        rest = path[len(prefix):]
        return rest if _SEGMENT.match(rest) else None

    # -- GET --------------------------------------------------------------------------
    def _get(self, path: str, q: dict[str, str]) -> None:
        if path.startswith("/static/"):
            return self._static(path)
        if path == "/api/health":  # the only open route: it reveals nothing about the data
            return self._result(service.envelope("ok", {"service": "getem", "version": __version__}))
        if path == "/login":
            return self._login(q)
        if not path.startswith(("/api/", "/webhook/")) and facets.is_ui_path(path):
            if not (self._session() or self._has_bearer()):
                return self._login_page(401, "Log in to use getem.")
            return self._page()
        self._check_read()
        if path == "/api/facets":
            return self._result(service.envelope("ok", facets.payload()))
        if path == "/api/methods":
            return self._result(service.list_methods())
        if path == "/api/history":
            return self._result(service.history(q.get("method") or None, limit=_int_arg(q, "limit", 20, 1, 500),
                                                weeks=_int_arg(q, "weeks", 8, 1, 520)))
        if path == "/api/signals":
            return self._signals(q)
        if path == "/api/approvals":
            return self._result(service.list_approvals(q.get("status") or None))
        if path == "/api/doctor":
            return self._result(service.doctor())
        if path == "/api/brief":
            return self._brief(q)
        if path == "/api/scoreboard":
            return self._result(service.scoreboard(q.get("method") or "pe-rollup-radar"))
        if path == "/api/ledger":
            return self._result(service.feed_ledger(q.get("method") or "pe-rollup-radar",
                                                    lookback=_int_arg(q, "lookback", 0, 0, 30) or None))
        if path == "/api/signals/export":
            return self._signals_export(q)
        m = re.fullmatch(r"/api/signals/([A-Za-z0-9_]{1,64})/history", path)
        if m:
            return self._result(service.signal_history(m.group(1)))
        for prefix, fn in (("/api/methods/", service.describe_method), ("/api/example/", service.example_input),
                           ("/api/playbook/", service.get_playbook), ("/api/runs/", service.get_run)):
            seg = self._one(path, prefix)
            if seg is not None:
                return self._result(fn(seg))
        raise _Reply(404, _refusal("no such route"))

    def _signals(self, q: dict[str, str]) -> None:
        filters = {"q": q.get("q") or None, "trade": q.get("trade") or None,
                   "min_score": q.get("min_score") or None, "outcome": q.get("outcome") or None,
                   "limit": q.get("limit") or 50, "include_people": _flag_arg(q, "people")}
        method = q.get("method") or None
        fmt = (q.get("format") or "json").lower()
        if fmt == "csv":
            r = service.signals_csv(method, **filters)
            if r["ok"]:
                return self._send(200, r["data"]["csv"].encode("utf-8"), "text/csv; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="getem-signals.csv"'})
            return self._result(r)
        if fmt != "json":
            raise _Reply(422, _refusal("format must be json or csv"))
        self._result(service.search_signals(method, **filters))

    def _brief(self, q: dict[str, str]) -> None:
        """GET /api/brief?week=2026-W51&top=10&people=1&format=json|md. format=md answers the
        Markdown file itself (a download); json the usual envelope with data.markdown."""
        fmt = (q.get("format") or "json").lower()
        if fmt not in ("json", "md"):
            raise _Reply(422, _refusal("format must be json or md"))
        r = service.weekly_brief(q.get("method") or "pe-rollup-radar", week=q.get("week") or None,
                                 top=_int_arg(q, "top", 10, 1, 100), include_people=_flag_arg(q, "people"))
        if fmt == "md" and r["ok"]:
            name = f"getem-brief-{r['data']['week']}.md"   # the week is validated: digits, '-' and 'W'
            return self._send(200, r["data"]["markdown"].encode("utf-8"), "text/markdown; charset=utf-8",
                              {"Content-Disposition": f'attachment; filename="{name}"'})
        self._result(r)

    def _signals_export(self, q: dict[str, str]) -> None:
        """GET /api/signals/export?format=json|csv plus the /api/signals filters: the fixed,
        versioned export layout (up to 1000 signals). people=1 adds the names of people listed
        in Form D filings, which are left out by default."""
        filters = {"q": q.get("q") or None, "trade": q.get("trade") or None,
                   "min_score": q.get("min_score") or None, "outcome": q.get("outcome") or None,
                   "limit": q.get("limit") or 1000, "include_people": _flag_arg(q, "people")}
        method = q.get("method") or None
        fmt = (q.get("format") or "json").lower()
        if fmt == "csv":
            r = service.signals_csv(method, **filters)
            if r["ok"]:
                return self._send(200, r["data"]["csv"].encode("utf-8"), "text/csv; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="getem-signals-export.csv"'})
            return self._result(r)
        if fmt != "json":
            raise _Reply(422, _refusal("format must be json or csv"))
        self._result(service.signals_export(method, **filters))

    def _page(self) -> None:
        """The page shell, for a logged-in browser only. It carries the session's CSRF
        token, never the API token."""
        sess = self._session()
        tpl = (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")
        page = tpl.replace("{{csrf}}", html.escape(sess["csrf"] if sess else "", quote=True)).replace(
            "{{version}}", html.escape(__version__, quote=True))
        self._send(200, page.encode("utf-8"), "text/html; charset=utf-8",
                   {"Content-Security-Policy": CSP, "Cross-Origin-Opener-Policy": "same-origin"})

    def _login_page(self, code: int, message: str) -> None:
        """A static 'please log in' page. It echoes nothing from the request."""
        page = (LOGIN_PAGE.replace("{{message}}", html.escape(message, quote=True))
                .replace("{{version}}", html.escape(__version__, quote=True)))
        self._send(code, page.encode("utf-8"), "text/html; charset=utf-8",
                   {"Content-Security-Policy": CSP, "Cross-Origin-Opener-Policy": "same-origin"})

    def _login(self, q: dict[str, str]) -> None:
        """GET /login?code=...: trade a one-time code for a session cookie."""
        code = q.get("code") or ""
        if self.command != "GET":  # a HEAD (link preview, prefetch check) never spends the code
            return self._login_page(200, "Open this link in your browser to log in.")
        if not code or not self.server.redeem_login_code(code):
            return self._login_page(401, "That login link is wrong, already used or expired. "
                                         "Run 'getem serve' again (or POST /api/login-link) for a new one.")
        sid = self.server.new_session()
        cookie = (f"{self.server.cookie_name}={sid}; Path=/; HttpOnly; SameSite=Strict; "
                  f"Max-Age={SESSION_TTL_S}")
        self._send(303, b"", "text/plain; charset=utf-8", {"Location": "/", "Set-Cookie": cookie})

    def _static(self, path: str) -> None:
        name = self._one(path, "/static/")
        ctype = _STATIC_TYPES.get(os.path.splitext(name)[1].lower()) if name else None
        if not name or not ctype or ".." in name:
            raise _Reply(404, _refusal("no such static file"))
        root = STATIC_DIR.resolve()
        target = (root / name).resolve()
        if target.parent != root or not target.is_file():  # a symlink out of the folder also fails here
            raise _Reply(404, _refusal("no such static file"))
        self._send(200, target.read_bytes(), ctype, {"Cache-Control": "no-cache"})

    # -- POST -------------------------------------------------------------------------
    def _post(self, path: str, q: dict[str, str]) -> None:
        if path == "/api/login-link":
            self._json_object(set())
            return self._result(service.envelope("ok", {"url": self.server.new_login_url(),
                                                        "expires_in_s": LOGIN_CODE_TTL_S}))
        if path == "/api/logout":
            self._json_object(set())
            sess = self._session()
            if sess is not None:
                self.server.end_session(sess["id"])
            return self._send_envelope(200, service.envelope("ok", {"logged_out": sess is not None}),
                                       {"Set-Cookie": f"{self.server.cookie_name}=; Path=/; HttpOnly; "
                                                      "SameSite=Strict; Max-Age=0"})
        if path == "/api/run":
            body = self._json_object(_RUN_FIELDS)
            return self._run(_str_field(body, "method", required=True), body.get("input", {}),
                             provider=_str_field(body, "provider"), model=_str_field(body, "model"),
                             offline=_bool_field(body, "offline"), dry_run=_bool_field(body, "dry_run"),
                             surface=self._surface())
        if path == "/api/outcome":
            body = self._json_object({"signal_id", "outcome", "note", "confirmed_on", "proof_url"})
            return self._result(service.record_outcome(
                _str_field(body, "signal_id", required=True), _str_field(body, "outcome", required=True),
                _str_field(body, "note"), surface=self._surface(),
                confirmed_on=_str_field(body, "confirmed_on"), proof_url=_str_field(body, "proof_url")))
        if path == "/api/recheck":
            body = self._json_object({"method", "limit", "offline"})
            limit = body.get("limit", 25)
            if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
                raise _Reply(422, _refusal("limit must be a whole number from 1 to 200"))
            return self._result(service.recheck_form_d(_str_field(body, "method") or "pe-rollup-radar", limit=limit,
                                                       offline=_bool_field(body, "offline"), surface=self._surface()))
        if path == "/api/replay":
            return self._replay(self._json_object({"method", "source", "provider", "dry_run"}))
        seg = self._one(path, "/api/approvals/")
        if seg is not None:
            body = self._json_object({"decision", "note"})
            return self._result(service.decide_approval(seg, _str_field(body, "decision", required=True),
                                                        _str_field(body, "note"), surface=self._surface()))
        seg = self._one(path, "/webhook/")
        if seg is not None:
            return self._webhook(seg, q)
        raise _Reply(404, _refusal("no such route"))

    def _replay(self, body: dict[str, Any]) -> None:
        """POST /api/replay {source: 'YYYY-MM-DD' | 'FIRST..LAST' | 'all', method?, provider?, dry_run?}.
        Only days already kept in the feed archive: a file path is never taken over HTTP, so this
        route cannot read other files on the machine. Providers as on POST /api/run."""
        source = (_str_field(body, "source", required=True) or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(\.\.\d{4}-\d{2}-\d{2})?|all", source):
            raise _Reply(422, _refusal("source must be a kept feed day (YYYY-MM-DD), a range FIRST..LAST or 'all'"))
        provider, dry_run, surface = _str_field(body, "provider"), _bool_field(body, "dry_run"), self._surface()
        notes: list[str] = []
        if surface == "web":
            provider, notes, err = local_provider(provider, dry_run)
            if err:
                raise _Reply(422, _refusal(err))
        r = service.replay(_str_field(body, "method") or "pe-rollup-radar", source, provider=provider or None,
                           dry_run=dry_run, surface=surface)
        r["warnings"] = notes + list(r.get("warnings") or [])
        self._result(r)

    def _run(self, method: str, data: Any, *, provider: str | None, model: str | None, offline: bool,
             dry_run: bool, surface: str) -> None:
        notes: list[str] = []
        if surface == "web":  # the page offers auto, ollama and mock only
            provider, notes, err = local_provider(provider, dry_run)
            if err:
                raise _Reply(422, _refusal(err))
            model = None
        r = service.run_method(method, data, provider=provider or None, model=model or None, offline=offline,
                               dry_run=dry_run, surface=surface)
        r["warnings"] = notes + list(r.get("warnings") or [])
        self._result(r)

    def _webhook(self, method: str, q: dict[str, str]) -> None:
        """Body: the method input itself, or {input, offline?, dry_run?}. The flags can
        also be given as ?offline=1&dry_run=1 for tools that post a fixed body."""
        body = self._read_json()
        offline, dry_run = _flag_arg(q, "offline"), _flag_arg(q, "dry_run")
        if isinstance(body, dict) and "input" in body and set(body) <= _WEBHOOK_FIELDS:
            offline = _bool_field(body, "offline") or offline
            dry_run = _bool_field(body, "dry_run") or dry_run
            body = body["input"]
        self._run(method, body, provider=None, model=None, offline=offline, dry_run=dry_run, surface="webhook")


# -- server -----------------------------------------------------------------------------

LOGIN_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>getem: log in</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="/static/app.css">
</head>
<body>
<main id="main" class="login">
<h1>getem <span class="version">v{{version}}</span></h1>
<p>{{message}}</p>
<p>Open the one-time login link that <code>getem serve</code> printed in its terminal.
A link works once and expires after a few minutes. Scripts can use the bearer token
from the <code>api_token</code> file in GETEM_HOME instead.</p>
</main>
</body>
</html>
"""


class LoopbackServer(ThreadingHTTPServer):
    """The HTTP server plus its in-memory login codes and browser sessions."""

    daemon_threads = True
    quiet = True

    def __init__(self, *a: Any, **kw: Any) -> None:
        super().__init__(*a, **kw)
        self._auth_lock = threading.Lock()
        self._codes: dict[str, float] = {}       # one-time login code -> expiry (monotonic)
        self._sessions: dict[str, dict[str, Any]] = {}

    @property
    def cookie_name(self) -> str:
        return f"getem_session_{self.server_address[1]}"

    def new_login_url(self) -> str:
        """A fresh one-time login link (valid LOGIN_CODE_TTL_S, single use)."""
        code = secrets.token_urlsafe(24)
        now = time.monotonic()
        with self._auth_lock:
            self._codes = {c: t for c, t in self._codes.items() if t > now}
            while len(self._codes) >= MAX_LOGIN_CODES:
                self._codes.pop(next(iter(self._codes)))
            self._codes[code] = now + LOGIN_CODE_TTL_S
        return f"http://{BIND_HOST}:{self.server_address[1]}/login?code={code}"

    def redeem_login_code(self, given: str) -> bool:
        """True once for a live code; the code is spent either way it matches."""
        now = time.monotonic()
        g = given.encode("utf-8", "replace")
        with self._auth_lock:
            hit = None
            for c in list(self._codes):  # constant-time compare against each live code
                if hmac.compare_digest(g, c.encode("utf-8")):
                    hit = c
            if hit is None:
                return False
            return self._codes.pop(hit) > now

    def new_session(self) -> str:
        sid = secrets.token_urlsafe(32)
        now = time.monotonic()
        with self._auth_lock:
            self._sessions = {k: v for k, v in self._sessions.items() if v["expires"] > now}
            while len(self._sessions) >= MAX_SESSIONS:
                self._sessions.pop(next(iter(self._sessions)))
            self._sessions[sid] = {"id": sid, "csrf": secrets.token_urlsafe(32), "expires": now + SESSION_TTL_S}
        return sid

    def find_session(self, given: str) -> dict[str, Any] | None:
        now = time.monotonic()
        g = given.encode("utf-8", "replace")
        with self._auth_lock:
            hit = None
            for sid, sess in self._sessions.items():
                if hmac.compare_digest(g, sid.encode("utf-8")):
                    hit = sess
            return hit if hit is not None and hit["expires"] > now else None

    def end_session(self, sid: str) -> None:
        with self._auth_lock:
            self._sessions.pop(sid, None)


def make_server(port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    """A server bound to 127.0.0.1. Port 0 picks a free port (see server_address)."""
    return LoopbackServer((BIND_HOST, int(port)), Handler)


def serve(port: int = DEFAULT_PORT, quiet: bool = False) -> int:
    """Run the web UI and API until Ctrl-C. Returns 0, or 1 if the port is taken."""
    try:
        srv = make_server(port)
    except OSError as e:
        print(f"getem serve: cannot listen on {BIND_HOST}:{port}: {e.strerror or e}", file=sys.stderr)
        return 1
    srv.quiet = bool(quiet)
    still_loose = env.harden_home()  # owner-only data folder, token, database, feeds archive
    api_token()  # create the token file now, so the path below exists
    url = f"http://{BIND_HOST}:{srv.server_address[1]}"
    print(f"getem {__version__} is serving on {url}  (this computer only)")
    print(f"  web UI : {srv.new_login_url()}")
    print(f"           (one-time login link: works once, within {LOGIN_CODE_TTL_S // 60} minutes; keep it private)")
    print(f"  API    : {url}/api/health")
    print(f"  token  : {token_path()}  (needed for API calls and webhooks; keep it private)")
    for fix in env.PERMISSION_FIXES:
        print(f"  fixed  : permissions {fix}")
    for item in still_loose:
        print(f"  WARNING: {item['path']} is mode {item['mode']} (want {item['want']}) and could not be fixed",
              file=sys.stderr)
    print("  stop   : Ctrl-C", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
