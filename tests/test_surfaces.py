"""The surfaces: loopback HTTP API + web UI shell, webhooks, the stdio MCP server,
and the proof that every surface gives the same result for the same input.

Fully offline. The only sockets are this file's own loopback test servers.
"""

import http.client
import io
import json
import re
import socket
import stat
import threading
from pathlib import Path

import pytest

from getem import api, mcp_server, service
from getem.cli import main as cli_main
from getem.core import env
from getem.core.registry import registry
from getem.web import STATIC_DIR, TEMPLATES_DIR, facets

ROOT = Path(__file__).resolve().parents[1]
JSON = {"Content-Type": "application/json"}


def load(slug):
    return json.loads((ROOT / "examples" / f"{slug}.json").read_text(encoding="utf-8"))


BLOCKED_INPUT = {**load("review-tone-signal"), "acknowledge_not_advice": False}


# -- helpers --------------------------------------------------------------------------

class Client:
    def __init__(self, srv):
        self.srv = srv
        self.host, self.port = srv.server_address[:2]
        self.token = api.api_token()
        self.cookie = None

    def login(self):
        """Log a 'browser' in the way a person does: open the one-time link serve prints."""
        url = self.srv.new_login_url()
        status, headers, _ = self.request("GET", url.split(str(self.port), 1)[1], token=False)
        assert status == 303 and headers["location"] == "/"
        self.cookie = headers["set-cookie"].split(";", 1)[0]
        return self.cookie

    def page(self, path, headers=None):
        """GET a UI page as the logged-in browser (cookie, no bearer token)."""
        if self.cookie is None:
            self.login()
        return self.request("GET", path, headers={"Cookie": self.cookie, **(headers or {})}, token=False)

    def request(self, method, path, body=None, headers=None, token=True, raw=None):
        h = dict(headers or {})
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
        if token is True:
            h.setdefault("Authorization", f"Bearer {self.token}")
        elif token:
            h["Authorization"] = f"Bearer {token}"
        con = http.client.HTTPConnection(self.host, self.port, timeout=30)
        try:
            con.request(method, path, body=data, headers=h)
            res = con.getresponse()
            return res.status, dict((k.lower(), v) for k, v in res.getheaders()), res.read()
        finally:
            con.close()

    def json(self, method, path, body=None, **kw):
        status, headers, raw = self.request(method, path, body, **kw)
        assert headers["content-type"].startswith("application/json"), (status, raw[:200])
        env_ = json.loads(raw)
        assert set(env_) == {"ok", "status", "exit_code", "data", "errors", "warnings"}
        assert "access-control-allow-origin" not in headers
        return status, env_

    def get(self, path, **kw):
        # every GET except /api/health needs a login since the security hardening (finding 10)
        kw.setdefault("token", True)
        return self.json("GET", path, **kw)

    def post(self, path, body, **kw):
        return self.json("POST", path, body, **kw)


@pytest.fixture
def client():
    srv = api.make_server(0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield Client(srv)
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(5)


def mcp(*messages):
    """Send messages (dicts or raw strings) through the MCP server; return the replies."""
    lines = [m if isinstance(m, str) else json.dumps(m) for m in messages]
    out = io.StringIO()
    assert mcp_server.serve(io.StringIO("\n".join(lines) + "\n"), out) == 0
    return [json.loads(line) for line in out.getvalue().splitlines()]


def mcp_call(name, arguments=None, id_=1):
    [reply] = mcp({"jsonrpc": "2.0", "id": id_, "method": "tools/call",
                   "params": {"name": name, "arguments": arguments or {}}})
    return reply


# -- HTTP API ---------------------------------------------------------------------------

def test_server_binds_loopback_only():
    srv = api.make_server(0)
    try:
        assert srv.server_address[0] == "127.0.0.1" == api.BIND_HOST
        assert srv.server_address[1] > 0
    finally:
        srv.server_close()
    import inspect
    assert list(inspect.signature(api.make_server).parameters) == ["port"]
    assert list(inspect.signature(api.serve).parameters) == ["port", "quiet"]


def test_token_file_is_private_and_stable():
    tok = api.api_token()
    path = env.home() / "api_token"
    assert path.read_text().strip() == tok and len(tok) >= 32
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert api.api_token() == tok
    path.chmod(0o644)  # a loosened file is tightened again on the next read
    assert api.api_token() == tok and stat.S_IMODE(path.stat().st_mode) == 0o600


def test_read_routes(client):
    status, r = client.get("/api/health")
    assert status == 200 and r["ok"] and r["data"]["version"]
    status, r = client.get("/api/methods")
    assert status == 200 and len(r["data"]) == len(registry.slugs())
    assert {"slug", "title", "verdict", "risk", "tags", "fetches_data"} <= set(r["data"][0])
    status, r = client.get("/api/methods/review-tone-signal")
    assert status == 200 and r["data"]["slug"] == "review-tone-signal" and r["data"]["inputs"]
    status, r = client.get("/api/example/review-tone-signal")
    assert status == 200 and r["data"] == service.example_input("review-tone-signal")["data"]
    status, r = client.get("/api/playbook/review-tone-signal")
    assert status == 200 and r["data"]["slug"] == "review-tone-signal"
    status, r = client.get("/api/doctor")
    assert status in (200, 500) and r["data"]["methods"] == len(registry.slugs())
    status, r = client.get("/api/facets")
    assert status == 200 and [f["id"] for f in r["data"]["facets"]] == [f["id"] for f in facets.FACETS]


def test_unknown_method_and_route_are_404(client):
    for path in ("/api/methods/nope", "/api/example/nope", "/api/playbook/nope", "/api/runs/run_nope",
                 "/api/nothing", "/api/methods/a/b", "/nothing/here"):
        status, r = client.get(path)
        assert status == 404 and r["status"] == "usage" and r["errors"], path
    status, r = client.get("/api/history?method=nope")
    assert status == 404
    status, r = client.post("/api/run", {"method": "nope", "input": {}})
    assert status == 404 and r["exit_code"] == 2
    status, r = client.post("/api/nothing", {})
    assert status == 404
    status, r = client.json("PUT", "/api/run", {})
    assert status == 405
    status, r = client.json("OPTIONS", "/api/run", headers={"Origin": f"http://127.0.0.1:{client.port}"})
    assert status == 405  # no CORS preflight support


def test_run_needs_the_token(client):
    body = {"method": "review-tone-signal", "input": load("review-tone-signal"), "dry_run": True, "offline": True}
    status, r = client.post("/api/run", body)
    assert status == 200 and r["status"] == "ok" and r["data"]["surface"] == "api" and r["data"]["dry_run"]
    assert r["data"]["report_md"] and r["data"]["result"]["compliance"]

    for token in (False, "wrong-token", client.token + "x", ""):
        status, r = client.post("/api/run", body, token=token)
        assert status == 401 and r["status"] == "usage" and r["data"] is None, token
    status, _, _ = client.request("POST", "/api/run", body, token=False, headers={"Authorization": f"Basic {client.token}"})
    assert status == 401
    for path, b in (("/webhook/review-tone-signal", load("review-tone-signal")), ("/api/outcome", {}),
                    ("/api/approvals/apr_x", {"decision": "approve"})):
        assert client.post(path, b, token=False)[0] == 401, path
    # nothing ran without the token
    assert len(service.history()["data"]["runs"]) == 1


def test_bad_bodies(client):
    status, r = client.json("POST", "/api/run", raw=b"{not json", headers=JSON)
    assert status == 400 and r["status"] == "invalid"
    status, r = client.json("POST", "/api/run", raw=b'{"method": "review-tone-signal"}', headers={"Content-Type": "text/plain"})
    assert status == 415
    status, r = client.json("POST", "/api/run", raw=b"a=b", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert status == 415
    status, r = client.post("/api/run", ["not", "an", "object"])
    assert status == 422
    status, r = client.post("/api/run", {"input": {}})
    assert status == 422 and "method" in r["errors"][0]
    status, r = client.post("/api/run", {"method": "review-tone-signal", "input": {}, "dry_run": "yes"})
    assert status == 422
    status, r = client.post("/api/run", {"method": "review-tone-signal", "input": {}, "host": "0.0.0.0"})
    assert status == 422
    status, r = client.post("/api/run", {"method": "review-tone-signal", "input": load("review-tone-signal"),
                                         "provider": "no-such-provider"})
    assert status == 422 and r["status"] == "usage"
    assert service.history()["data"]["runs"] == []


def test_blocked_and_invalid_runs_keep_the_record(client):
    status, r = client.post("/api/run", {"method": "review-tone-signal", "input": BLOCKED_INPUT, "dry_run": True})
    assert status == 403 and r["status"] == "blocked" and r["exit_code"] == 3
    rec = r["data"]
    assert rec["status"] == "blocked" and rec["result"]["steps"] == []
    assert any(c["status"] != "pass" for c in rec["result"]["compliance"])
    status, again = client.get(f"/api/runs/{rec['run_id']}")
    assert status == 200 and again["data"]["status"] == "blocked"

    status, r = client.post("/api/run", {"method": "decision-outcome-engine", "input": {"min_sample": "ten", "bogus": 1},
                                         "dry_run": True})
    assert status == 400 and r["status"] == "invalid" and r["exit_code"] == 4 and r["data"]["status"] == "invalid"
    assert "bogus" in " ".join(r["errors"])


def raw_request(port, text):
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.sendall(text.encode())
        chunks = []
        while True:
            c = s.recv(65536)
            if not c:
                break
            chunks.append(c)
    head, _, body = b"".join(chunks).partition(b"\r\n\r\n")
    return int(head.split()[1]), head.decode("latin-1"), body


def test_host_and_origin_checks(client):
    own = f"127.0.0.1:{client.port}"
    for host in ("evil.example", f"evil.example:{client.port}", "127.0.0.1", "127.0.0.1:1", f"127.0.0.1.evil.example:{client.port}",
                 f"0.0.0.0:{client.port}", ""):
        status, r = client.get("/api/health", headers={"Host": host})
        assert status == 403 and not r["ok"], host
        assert client.request("GET", "/", headers={"Host": host}, token=False)[0] == 403, host
    status, _, _ = raw_request(client.port, "GET /api/health HTTP/1.0\r\n\r\n")  # no Host at all
    assert status == 403
    for host in (own, f"localhost:{client.port}", f"[::1]:{client.port}", f"LOCALHOST:{client.port}"):
        assert client.get("/api/health", headers={"Host": host})[0] == 200, host

    for origin in ("http://evil.example", "null", f"https://127.0.0.1:{client.port}", "http://127.0.0.1",
                   f"http://127.0.0.1:{client.port}.evil.example"):
        assert client.get("/api/health", headers={"Origin": origin})[0] == 403, origin
        status, r = client.post("/api/run", {"method": "review-tone-signal", "input": load("review-tone-signal"),
                                             "dry_run": True}, headers={"Origin": origin})
        assert status == 403 and r["status"] == "usage", origin
        assert client.request("GET", "/", headers={"Origin": origin}, token=False)[0] == 403, origin
    assert client.get("/api/health", headers={"Origin": f"http://{own}"})[0] == 200
    assert client.get("/api/health", headers={"Origin": f"http://localhost:{client.port}"})[0] == 200

    # browser metadata: a cross-site subresource or fetch is refused, a plain navigation is not
    assert client.get("/api/methods", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors"})[0] == 403
    assert client.get("/api/methods", headers={"Sec-Fetch-Site": "same-site", "Sec-Fetch-Mode": "cors"})[0] == 403
    assert client.post("/api/run", {"method": "x"}, headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"})[0] == 403
    assert client.page("/", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"})[0] == 200
    assert client.get("/api/methods", headers={"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Mode": "cors"})[0] == 200
    assert service.history()["data"]["runs"] == []  # none of the refused POSTs ran anything


def test_body_too_large_is_rejected(client):
    head = (f"POST /api/run HTTP/1.1\r\nHost: 127.0.0.1:{client.port}\r\nAuthorization: Bearer {client.token}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {api.MAX_BODY_BYTES + 1}\r\n\r\n")
    status, _, body = raw_request(client.port, head)
    assert status == 413 and json.loads(body)["status"] == "usage"
    status, r = client.json("POST", "/api/run", raw=b"{}", headers={**JSON, "Transfer-Encoding": "chunked"})
    assert status == 411
    assert service.history()["data"]["runs"] == []


def test_static_files_and_path_traversal(client):
    status, headers, body = client.request("GET", "/static/main.js", token=False)
    assert status == 200 and headers["content-type"].startswith("text/javascript") and b"import" in body
    assert headers["x-content-type-options"] == "nosniff"
    status, headers, _ = client.request("GET", "/static/app.css", token=False)
    assert status == 200 and headers["content-type"].startswith("text/css")
    secret = env.home() / "api_token"
    for path in ("/static/../api.py", "/static/..%2fapi.py", "/static/%2e%2e/%2e%2e/api.py", "/static/..%5c..%5capi.py",
                 "/static/....//api.py", "/static//etc/passwd", "/static/%2fetc%2fpasswd", f"/static/{secret}",
                 "/static/..", "/static/", "/static/.hidden", "/static/main.js/", "/static/main.js%00.css",
                 "/static/../templates/index.html", "/static/nope.js", "/static/facets.py", "/../../etc/passwd",
                 "/static/%ff"):
        status, _, body = raw_request(client.port, f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{client.port}\r\nConnection: close\r\n\r\n")
        # 401: a path outside /static is not a static file, and it needs a login first
        assert status in (400, 401, 404), (path, status)
        assert client.token.encode() not in body and b"def " not in body, path


def test_ui_shell_headers_and_no_inline_code(client):
    for path in ("/", "/methods/review-tone-signal", "/runs", "/runs/run_x", "/radar", "/approvals", "/doctor"):
        status, headers, body = client.page(path)
        assert status == 200 and headers["content-type"].startswith("text/html"), path
        csp = headers["content-security-policy"]
        assert "script-src 'self'" in csp and "default-src 'none'" in csp and "unsafe-inline" not in csp and "unsafe-eval" not in csp
        assert "frame-ancestors 'none'" in csp
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"
        assert headers["x-frame-options"] == "DENY"
        assert headers["cache-control"] == "no-store"
        assert "access-control-allow-origin" not in headers
        page = body.decode()
        assert not re.search(r"<[^>]+\son\w+\s*=", page), "inline event handler"
        assert "javascript:" not in page.lower()
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", page, re.S):
            assert 'src="/static/' in m.group(1) and not m.group(2).strip(), "inline script"
        assert "<style" not in page and " style=" not in page
        assert not re.search(r"""(src|href)=["'](https?:)?//""", page), "external resource"
        # the shell carries the session's CSRF token, never the API token (finding 10)
        assert re.search(r'<meta name="getem-csrf" content="[A-Za-z0-9_\-]{32,}">', page)
        assert client.token not in page
    # the token is never in a page, an API answer or a static file
    for path in ("/api/health", "/api/doctor", "/api/facets", "/static/core.js"):
        assert client.token.encode() not in client.request("GET", path)[2]


def test_web_assets_are_safe_and_self_contained():
    files = sorted(STATIC_DIR.glob("*")) + sorted(TEMPLATES_DIR.glob("*"))
    names = {p.name for p in files}
    assert {"index.html", "app.css", "main.js", "core.js"} <= names
    for f in facets.FACETS:  # every facet's view module exists and its routes resolve
        assert f["module"] in names, f["id"]
        for route in f["routes"]:
            assert facets.facet_for(route.replace("*", "x"))["id"] == f["id"]
    assert not facets.is_ui_path("/api/health") and not facets.is_ui_path("/methods/a/b") and not facets.is_ui_path("/nope")
    for p in files:
        text = p.read_text(encoding="utf-8")
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
            assert bad not in text, (p.name, bad)
        # works offline: no CDN, no remote font or script
        assert not re.search(r"""(?:src|href|url\(|import\s|from\s)\s*=?\s*["'(]\s*(?:https?:)?//""", text), p.name
        assert "@import" not in text, p.name
    # the pages only ever get data over the API: nothing under web/ imports the service or the store
    for p in (STATIC_DIR.parent).glob("*.py"):
        imports = [ln for ln in p.read_text(encoding="utf-8").splitlines() if re.match(r"\s*(import|from)\s", ln)]
        assert not [ln for ln in imports if re.search(r"service|store|sqlite|pipeline", ln)], p.name


def test_web_surface_is_limited_to_local_providers(client):
    web = {"X-Getem-Surface": "web"}
    body = {"method": "review-tone-signal", "input": load("review-tone-signal"), "offline": True}
    for provider in ("anthropic", "openai"):
        status, r = client.post("/api/run", {**body, "provider": provider}, headers=web)
        assert status == 422 and r["data"] is None, provider
    status, r = client.post("/api/run", {**body, "dry_run": True}, headers=web)
    assert status == 200 and r["data"]["surface"] == "web"


def test_history_signals_and_csv_routes(client, monkeypatch):
    client.post("/api/run", {"method": "review-tone-signal", "input": load("review-tone-signal"), "dry_run": True})
    status, r = client.get("/api/history")
    assert status == 200 and set(r["data"]) >= {"runs", "top_signals", "trade_trend"} and len(r["data"]["runs"]) == 1
    assert "result" not in r["data"]["runs"][0]
    status, r = client.get("/api/history?method=review-tone-signal&limit=5&weeks=4")
    assert status == 200 and r["data"]["method"] == "review-tone-signal"
    assert client.get("/api/history?limit=abc")[0] == 422
    assert client.get("/api/history?weeks=0")[0] == 422

    # the radar page's calls work before any signal exists, and for a method that is not installed
    status, r = client.get("/api/signals?method=pe-rollup-radar")
    assert status == 200 and isinstance(r["data"], list)
    assert client.get("/api/signals?outcome=maybe")[0] == 422
    assert client.get("/api/signals?min_score=high")[0] == 422
    assert client.get("/api/signals?format=xml")[0] == 422

    from getem.store import Store
    Store().upsert_signals("demo-radar", [{
        "kind": "domain", "key": "exampleroofinggroup.com", "trade": "roofing", "score": 7,
        "reasons": [{"factor": "base", "points": 5, "detail": "trade + group"}, {"factor": "recent", "points": 2, "detail": "new"}],
        "evidence": [{"source": "fixture", "source_url": "https://example.com/x", "retrieved_at": "2026-12-17T00:00:00+00:00",
                      "fact": "registration", "data": {"registrar": None}}],
        "first_seen": "2026-12-17", "last_seen": "2026-12-17"}], None)
    status, r = client.get("/api/signals?method=demo-radar&min_score=5&trade=roofing&q=roofing&outcome=pending&limit=10")
    assert status == 200 and [s["key"] for s in r["data"]] == ["exampleroofinggroup.com"]
    sig = r["data"][0]
    assert client.get("/api/signals?method=demo-radar&min_score=9")[1]["data"] == []

    status, headers, body = client.request("GET", "/api/signals?method=demo-radar&format=csv")
    assert status == 200 and headers["content-type"].startswith("text/csv")
    assert "attachment" in headers["content-disposition"]
    lines = body.decode().splitlines()
    assert lines[0] == ",".join(service.SIGNAL_CSV_COLUMNS) and "exampleroofinggroup.com" in lines[1] and len(lines) == 2
    assert client.get("/api/signals?format=csv&outcome=maybe")[0] == 422

    # outcome writes need the token and go through the service
    assert client.post("/api/outcome", {"signal_id": sig["signal_id"], "outcome": "confirmed"}, token=False)[0] == 401
    status, r = client.post("/api/outcome", {"signal_id": sig["signal_id"], "outcome": "confirmed", "note": "checked"})
    assert status == 200 and r["data"]["outcome"] == "confirmed"
    assert client.post("/api/outcome", {"signal_id": sig["signal_id"], "outcome": "maybe"})[0] == 422
    assert client.post("/api/outcome", {"signal_id": "sig_nope", "outcome": "false"})[0] == 404

    # a handler crash is a 500 envelope with no traceback
    def boom(*a, **k):
        raise RuntimeError("secret detail /home/someone")
    monkeypatch.setattr(service, "list_methods", boom)
    status, r = client.get("/api/methods")
    assert status == 500 and r["status"] == "error" and r["errors"] == ["internal error: RuntimeError"]


def test_approval_flow_through_the_api(client):
    status, r = client.post("/api/run", {"method": "website-visitor-followup", "input": load("website-visitor-followup"),
                                         "dry_run": True, "offline": True})
    assert status == 200 and r["ok"]
    [approval_id] = r["data"]["approvals_created"]
    status, r = client.get("/api/approvals?status=pending")
    assert status == 200 and [a["approval_id"] for a in r["data"]] == [approval_id]
    assert r["data"][0]["payload"]["drafts"] and r["data"][0]["status"] == "pending"
    assert client.get("/api/approvals?status=sent")[0] == 422

    assert client.post(f"/api/approvals/{approval_id}", {"decision": "approve"}, token=False)[0] == 401
    assert client.post(f"/api/approvals/{approval_id}", {"decision": "send-it"})[0] == 422
    assert client.post(f"/api/approvals/{approval_id}", {})[0] == 422
    status, r = client.post(f"/api/approvals/{approval_id}", {"decision": "approve", "note": "reviewed"})
    assert status == 200 and r["data"]["status"] == "approved" and r["data"]["note"] == "reviewed"
    assert any("did not send" in w for w in r["warnings"])
    status, r = client.post(f"/api/approvals/{approval_id}", {"decision": "reject"})  # only pending can be decided
    assert status == 422 and not r["ok"] and r["data"]["status"] == "approved"
    assert client.post("/api/approvals/apr_nope", {"decision": "approve"})[0] == 404
    assert client.get("/api/approvals?status=pending")[1]["data"] == []


def test_webhook_body_forms(client):
    ex = load("police-auction-arbitrage")
    status, a = client.post("/webhook/police-auction-arbitrage", {"input": ex, "offline": True, "dry_run": True})
    assert status == 200 and a["data"]["surface"] == "webhook" and a["data"]["offline"] and a["data"]["dry_run"]
    status, b = client.post("/webhook/police-auction-arbitrage?offline=1&dry_run=true", ex)
    assert status == 200 and b["data"]["offline"] and b["data"]["dry_run"]
    assert service.stable_view(a["data"]) == service.stable_view(b["data"])
    assert client.post("/webhook/nope", ex)[0] == 404
    assert client.post("/webhook/police-auction-arbitrage", {"input": ex, "offline": "yes"})[0] == 422
    status, r = client.post("/webhook/review-tone-signal", BLOCKED_INPUT)
    assert status == 403 and r["data"]["status"] == "blocked"


# -- MCP --------------------------------------------------------------------------------

INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}}
EXPECTED_TOOLS = {"list_methods", "describe_method", "get_playbook", "example_input", "run_method", "history",
                  "search_signals", "list_approvals", "weekly_brief", "scoreboard", "feed_ledger"}


def test_mcp_handshake_and_tool_list():
    replies = mcp(INIT, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                  {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": "p", "method": "ping"})
    assert [r["id"] for r in replies] == [1, 2, "p"]  # the notification got no reply
    init = replies[0]["result"]
    assert init["protocolVersion"] == "2025-06-18" and init["serverInfo"]["name"] == "getem"
    assert "tools" in init["capabilities"]
    tools = replies[1]["result"]["tools"]
    assert {t["name"] for t in tools} == EXPECTED_TOOLS
    for t in tools:
        assert t["description"] and t["inputSchema"]["type"] == "object" and "properties" in t["inputSchema"]
        assert set(t["inputSchema"]["required"]) <= set(t["inputSchema"]["properties"])
        assert not re.search(r"approve|decide|reject|outcome|send|record|settings", t["name"]), t["name"]
    run = next(t for t in tools if t["name"] == "run_method")["inputSchema"]["properties"]
    assert run["dry_run"]["default"] is True and run["offline"]["default"] is False
    assert run["provider"]["enum"] == ["auto", "ollama", "mock"]
    assert next(t for t in tools if t["name"] == "list_approvals")["annotations"]["readOnlyHint"] is True
    assert replies[2]["result"] == {}


@pytest.mark.parametrize("asked,answer", [("2025-06-18", "2025-06-18"), ("2025-03-26", "2025-03-26"),
                                          ("2024-11-05", "2024-11-05"), ("1999-01-01", "2025-06-18"),
                                          ("2099-01-01", "2025-06-18")])
def test_mcp_version_negotiation(asked, answer):
    [r] = mcp({**INIT, "params": {**INIT["params"], "protocolVersion": asked}})
    assert r["result"]["protocolVersion"] == answer


def test_mcp_tools_return_the_envelope():
    r = mcp_call("list_methods")["result"]
    env_ = r["structuredContent"]
    assert r["isError"] is False and len(env_["data"]) == len(registry.slugs())
    assert r["content"][0]["type"] == "text" and json.loads(r["content"][0]["text"]) == env_
    assert mcp_call("describe_method", {"method": "review-tone-signal"})["result"]["structuredContent"]["data"]["slug"] == "review-tone-signal"
    assert mcp_call("get_playbook", {"method": "review-tone-signal"})["result"]["structuredContent"]["data"]["slug"] == "review-tone-signal"
    ex = mcp_call("example_input", {"method": "review-tone-signal"})["result"]["structuredContent"]["data"]
    assert ex == load("review-tone-signal")
    r = mcp_call("describe_method", {"method": "nope"})["result"]
    assert r["isError"] is True and r["structuredContent"]["status"] == "usage"
    for name in ("history", "search_signals", "list_approvals"):
        r = mcp_call(name)["result"]
        assert r["isError"] is False and r["structuredContent"]["ok"], name
    r = mcp_call("search_signals", {"outcome": "pending", "min_score": 5, "limit": 3})["result"]
    assert r["structuredContent"]["data"] == []


def test_mcp_run_is_a_dry_run_by_default_and_stays_local(monkeypatch):
    r = mcp_call("run_method", {"method": "review-tone-signal", "input": load("review-tone-signal")})["result"]
    rec = r["structuredContent"]["data"]
    assert r["isError"] is False and rec["dry_run"] is True and rec["provider"] == "mock" and rec["surface"] == "mcp"
    assert rec["offline"] is False

    r = mcp_call("run_method", {"method": "review-tone-signal", "input": BLOCKED_INPUT})["result"]
    assert r["isError"] is True and r["structuredContent"]["status"] == "blocked"
    assert r["structuredContent"]["data"]["result"]["compliance"]

    # cloud providers cannot be reached: not by name, and not through 'auto' with cloud allowed
    for provider in ("anthropic", "openai"):
        e = mcp_call("run_method", {"method": "review-tone-signal", "input": load("review-tone-signal"),
                                    "dry_run": False, "provider": provider})["error"]
        assert e["code"] == -32602
    monkeypatch.setenv("GETEM_ALLOW_CLOUD", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-real-key")
    monkeypatch.setenv("GETEM_PROVIDER", "anthropic")
    r = mcp_call("run_method", {"method": "review-tone-signal", "input": load("review-tone-signal"),
                                "dry_run": False, "offline": True})["result"]
    assert r["structuredContent"]["data"]["provider"] == "mock"
    assert any("pinned" in w for w in r["structuredContent"]["warnings"])

    # an outreach run through MCP only queues a draft; MCP can list it but not decide it
    r = mcp_call("run_method", {"method": "website-visitor-followup", "input": load("website-visitor-followup")})["result"]
    [approval_id] = r["structuredContent"]["data"]["approvals_created"]
    listed = mcp_call("list_approvals", {"status": "pending"})["result"]["structuredContent"]["data"]
    assert [a["approval_id"] for a in listed] == [approval_id]
    for name in ("decide_approval", "approve", "record_outcome"):
        assert mcp_call(name, {"approval_id": approval_id, "decision": "approve"})["error"]["code"] == -32602
    assert service.list_approvals("pending")["data"][0]["approval_id"] == approval_id


def test_mcp_protocol_errors():
    replies = mcp(
        "{this is not json",
        {"jsonrpc": "2.0", "id": 1, "method": "no/such/method"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "describe_method", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "run_method", "arguments": {
            "method": "review-tone-signal", "input": {}, "dry_run": "no"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "run_method", "arguments": {
            "method": "review-tone-signal", "input": {}, "model": "x"}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": ["positional"]},
        {"jsonrpc": "2.0", "id": 7, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "no_such_tool"}},  # notification: silence
        {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1}},
        "",
        "42",
        {"id": 8, "method": "ping"},
        {"jsonrpc": "2.0", "id": 9, "result": {}},  # a stray reply from the client: ignored
        {"jsonrpc": "2.0", "id": 10, "method": "ping"},
    )
    by_id = {r["id"]: r for r in replies}
    assert [r["id"] for r in replies] == [None, 1, 2, 3, 4, 5, 6, 7, None, 8, 10]
    assert replies[0]["error"]["code"] == -32700
    assert by_id[1]["error"]["code"] == -32601
    for i in (2, 3, 4, 5, 6, 7):
        assert by_id[i]["error"]["code"] == -32602, i
    assert replies[8]["error"]["code"] == -32600 and by_id[8]["error"]["code"] == -32600
    assert by_id[10]["result"] == {}
    assert all(r["jsonrpc"] == "2.0" for r in replies)
    assert service.history()["data"]["runs"] == []

    [batch] = mcp(json.dumps([{"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                              {"jsonrpc": "2.0", "id": 2, "method": "nope"}]))
    assert [r["id"] for r in batch] == [1, 2] and batch[1]["error"]["code"] == -32601
    assert mcp(json.dumps([{"jsonrpc": "2.0", "method": "notifications/initialized"}])) == []


def test_mcp_stdout_carries_only_json_rpc(monkeypatch):
    def noisy():
        print("a stray print from somewhere in the engine")
        return service.envelope("ok", [])
    monkeypatch.setattr(service, "list_methods", noisy)
    out = io.StringIO()
    mcp_server.serve(io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                             "params": {"name": "list_methods"}}) + "\n"), out)
    lines = out.getvalue().splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["result"]["structuredContent"]["ok"] is True

    def boom():
        raise RuntimeError("secret detail")
    monkeypatch.setattr(service, "list_methods", boom)
    r = mcp_call("list_methods")["result"]
    assert r["isError"] is True and r["structuredContent"]["errors"] == ["internal error: RuntimeError"]


# -- the same input gives the same result on every surface -----------------------------

CASES = [
    ("review-tone-signal", load("review-tone-signal"), "ok"),
    ("police-auction-arbitrage", load("police-auction-arbitrage"), None),
    ("review-tone-signal", BLOCKED_INPUT, "blocked"),
    ("decision-outcome-engine", {"min_sample": "ten", "bogus": 1}, "invalid"),
]


@pytest.mark.parametrize("slug,data,expected", CASES, ids=["ok", "ok-2", "blocked", "invalid"])
def test_same_result_on_every_surface(client, capsys, tmp_path, slug, data, expected):
    f = tmp_path / "input.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    direct = service.run_method(slug, data, provider="mock", offline=True)

    capsys.readouterr()
    code = cli_main(["run", slug, "-i", str(f), "--offline", "--provider", "mock", "--format", "envelope"])
    cli = json.loads(capsys.readouterr().out)
    assert code == cli["exit_code"]

    http_status_, over_http = client.post("/api/run", {"method": slug, "input": data, "provider": "mock", "offline": True})
    hook_status, hook = client.post(f"/webhook/{slug}", {"input": data, "offline": True, "dry_run": True})
    over_mcp = mcp_call("run_method", {"method": slug, "input": data, "provider": "mock", "offline": True})["result"]

    envelopes = {"python": direct, "cli": cli, "api": over_http, "webhook": hook, "mcp": over_mcp["structuredContent"]}
    want = service.stable_view(direct["data"])
    assert want["result"]["steps"] or direct["status"] in ("blocked", "invalid")
    if expected:
        assert direct["status"] == expected
    for surface, e in envelopes.items():
        assert e["data"]["surface"] == surface
        assert service.stable_view(e["data"]) == want, surface
        assert (e["status"], e["exit_code"], e["ok"]) == (direct["status"], direct["exit_code"], direct["ok"]), surface
        assert e["data"]["status"] == direct["status"] and e["data"]["exit_code"] == direct["exit_code"], surface
        assert e["errors"] == direct["errors"], surface
    assert http_status_ == hook_status == api.http_status(direct)
    assert over_mcp["isError"] is (not direct["ok"])
    # all five runs were stored, once each
    stored = service.history(slug, limit=50)["data"]["runs"]
    assert sorted(r["surface"] for r in stored) == sorted(envelopes)


def test_readme_lists_exactly_the_mcp_tools_there_are():
    from getem.mcp_server import TOOLS
    text = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    listed = re.search(r"\bTools: (.*?)\.\n", text, re.S).group(1)
    assert sorted(re.findall(r"`(\w+)`", listed)) == sorted(t["name"] for t in TOOLS)
