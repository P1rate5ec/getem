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
- Every non-GET call needs "Authorization: Bearer <token>". The token lives in
  <GETEM_HOME>/api_token (mode 600) and is compared in constant time.
- Bodies are JSON only (Content-Type: application/json) and capped in size.
- No CORS headers are ever sent, so no other origin can read a response.
- Tokens and request bodies are never logged. A handler exception becomes a 500
  envelope with the exception type only, never a traceback.

How the web UI gets the token
  The page shell (templates/index.html) is rendered with the token in a
  <meta name="getem-token"> tag, and the page's own script (served from /static)
  reads it and sends it as the Bearer token on POST calls. This is safe because the
  shell is only served to a request that passed the Host and Origin checks above,
  it is sent with no CORS headers, "Cache-Control: no-store" and
  "X-Frame-Options: DENY", so a page on another origin can neither read the HTML
  (same-origin policy) nor frame it, and a DNS-rebinding page never gets it because
  its Host header is not loopback. Anyone who can already read 127.0.0.1 responses
  as the local user can read the token file too, so the tag gives them nothing new.
"""

from __future__ import annotations

import hmac
import html
import json
import os
import re
import secrets
import stat
import sys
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
        path.parent.mkdir(parents=True, exist_ok=True)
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

    def _check_token(self) -> None:
        auth = self.headers.get("Authorization") or ""
        scheme, _, given = auth.partition(" ")
        given = given.strip()
        ok = scheme.lower() == "bearer" and bool(given) and hmac.compare_digest(
            given.encode("utf-8", "replace"), api_token().encode("utf-8"))
        if not ok:
            raise _Reply(401, _refusal("missing or wrong bearer token (see the api_token file in GETEM_HOME)"),
                         {"WWW-Authenticate": 'Bearer realm="getem"'})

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
                    self._check_token()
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
        if path == "/api/health":
            return self._result(service.envelope("ok", {"service": "getem", "version": __version__}))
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
        for prefix, fn in (("/api/methods/", service.describe_method), ("/api/example/", service.example_input),
                           ("/api/playbook/", service.get_playbook), ("/api/runs/", service.get_run)):
            seg = self._one(path, prefix)
            if seg is not None:
                return self._result(fn(seg))
        if not path.startswith(("/api/", "/webhook/")) and facets.is_ui_path(path):
            return self._page()
        raise _Reply(404, _refusal(f"no such route: GET {path[:120]}"))

    def _signals(self, q: dict[str, str]) -> None:
        filters = {"q": q.get("q") or None, "trade": q.get("trade") or None,
                   "min_score": q.get("min_score") or None, "outcome": q.get("outcome") or None,
                   "limit": q.get("limit") or 50}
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

    def _page(self) -> None:
        """The page shell. See the module docstring for why the token may be in it."""
        tpl = (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")
        page = tpl.replace("{{token}}", html.escape(api_token(), quote=True)).replace(
            "{{version}}", html.escape(__version__, quote=True))
        self._send(200, page.encode("utf-8"), "text/html; charset=utf-8",
                   {"Content-Security-Policy": CSP, "Cross-Origin-Opener-Policy": "same-origin"})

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
        if path == "/api/run":
            body = self._json_object(_RUN_FIELDS)
            return self._run(_str_field(body, "method", required=True), body.get("input", {}),
                             provider=_str_field(body, "provider"), model=_str_field(body, "model"),
                             offline=_bool_field(body, "offline"), dry_run=_bool_field(body, "dry_run"),
                             surface=self._surface())
        if path == "/api/outcome":
            body = self._json_object({"signal_id", "outcome", "note"})
            return self._result(service.record_outcome(
                _str_field(body, "signal_id", required=True), _str_field(body, "outcome", required=True),
                _str_field(body, "note"), surface=self._surface()))
        seg = self._one(path, "/api/approvals/")
        if seg is not None:
            body = self._json_object({"decision", "note"})
            return self._result(service.decide_approval(seg, _str_field(body, "decision", required=True),
                                                        _str_field(body, "note"), surface=self._surface()))
        seg = self._one(path, "/webhook/")
        if seg is not None:
            return self._webhook(seg, q)
        raise _Reply(404, _refusal(f"no such route: POST {path[:120]}"))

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

class LoopbackServer(ThreadingHTTPServer):
    daemon_threads = True
    quiet = True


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
    api_token()  # create the token file now, so the path below exists
    url = f"http://{BIND_HOST}:{srv.server_address[1]}"
    print(f"getem {__version__} is serving on {url}  (this computer only)")
    print(f"  web UI : {url}/")
    print(f"  API    : {url}/api/health")
    print(f"  token  : {token_path()}  (needed for POST calls; keep it private)")
    print("  stop   : Ctrl-C", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
