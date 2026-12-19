"""Security hardening (review findings 10, 11, 15 and 16), each reproduced against a
local server or the real code path, then checked fixed. Fully offline: the only sockets
are this file's own loopback servers, and name lookups are faked.
"""

import http.client
import io
import json
import os
import socket
import stat
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from conftest import allow_local_port
from getem import api, mcp_server, service
from getem.core import compliance as C
from getem.core import env
from getem.core import http as H

CONTACT = "Pat Owner pat.owner@example.org"


# -- helpers ---------------------------------------------------------------------------

class Recorder:
    """A loopback server that records every request and answers from a route table."""

    def __init__(self, routes=None):
        self.hits = []
        self.routes = routes or {}
        rec = self

        class Handler(BaseHTTPRequestHandler):
            def _any(self):
                rec.hits.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}})
                status, headers, body = rec.routes.get(self.path.split("?")[0], (200, {}, b"ok"))
                if callable(body):
                    body = body()
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_HEAD = _any

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.srv.server_port
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def server():
    made = []

    def make(routes=None):
        r = Recorder(routes)
        made.append(r)
        return r
    yield make
    for r in made:
        r.close()


@pytest.fixture
def direct(monkeypatch):
    """Use the real choke point (no conftest loopback wrapper) and never a proxy."""
    monkeypatch.setattr(H, "_urlopen", H._safe_open)
    monkeypatch.setattr(H, "_proxy_for", lambda scheme, host: None)


def fake_dns(monkeypatch, table):
    calls = []

    def lookup(host, port, **kw):
        calls.append(host)
        addrs = table[host]
        addrs = addrs(len(calls)) if callable(addrs) else addrs
        return [(socket.AF_INET6 if ":" in a else socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port)) for a in addrs]
    monkeypatch.setattr(H, "_getaddrinfo", lookup)
    return calls


# == Finding 11: the network switches hold on every hop ================================

@pytest.mark.parametrize("host", [
    "127.0.0.1", "127.9.9.9", "localhost", "10.0.0.1", "172.16.5.4", "192.168.1.1", "169.254.169.254",
    "100.64.0.1", "100.100.100.200", "224.0.0.1", "0.0.0.0", "0.1.2.3", "255.255.255.255",
    "[::1]", "[::]", "[::ffff:127.0.0.1]", "[::ffff:7f00:1]", "[fe80::1]", "[fc00::1]", "[fd00:ec2::254]",
    "[64:ff9b::a9fe:a9fe]", "[2002:7f00:1::]", "[ff02::1]",
    "2130706433", "0x7f000001", "0177.0.0.1", "0x7f.1", "127.1", "017700000001",
    "metadata.google.internal", "metadata", "instance-data",
])
def test_private_loopback_metadata_and_odd_spellings_are_refused(host, monkeypatch):
    fake_dns(monkeypatch, {"localhost": ["127.0.0.1"]})
    with pytest.raises(H.HTTPError):
        H.check_url(f"http://{host}/latest/meta-data/")


def test_a_public_address_passes_and_any_bad_address_in_the_answer_refuses(monkeypatch):
    fake_dns(monkeypatch, {"good.test": ["93.184.216.34"], "mixed.test": ["93.184.216.34", "10.1.2.3"],
                           "inside.test": ["192.168.0.10"], "v6inside.test": ["::ffff:10.0.0.1"]})
    assert H.check_url("https://good.test/x") == ["93.184.216.34"]
    for name in ("mixed.test", "inside.test", "v6inside.test"):
        with pytest.raises(H.HTTPError, match="address"):
            H.check_url(f"https://{name}/")


def test_only_http_and_https_without_credentials(monkeypatch):
    fake_dns(monkeypatch, {"good.test": ["93.184.216.34"]})
    for url in ("file:///etc/passwd", "gopher://good.test/", "ftp://good.test/", "https://user:pw@good.test/",
                "http://good.test\\@evil.test/", "http://good.test /x"):
        with pytest.raises(H.HTTPError):
            H.check_url(url)


def test_local_opt_in_is_exact_host_and_port(monkeypatch, server):
    s = server()
    with pytest.raises(H.HTTPError, match="loopback"):
        H.request(s.url + "/x", parse="text", retries=0)
    assert s.hits == []
    monkeypatch.setenv("GETEM_NET_ALLOW_LOCAL", f"127.0.0.1:{s.port + 1 if s.port < 65535 else s.port - 1}")
    with pytest.raises(H.HTTPError):
        H.request(s.url + "/x", parse="text", retries=0)
    for spelling in ("127.0.0.1", "127.0.0.1:*", "*", "127.0.0.0/8", f"localhost:{s.port}"):  # no wildcard spellings
        monkeypatch.setenv("GETEM_NET_ALLOW_LOCAL", spelling)
        with pytest.raises(H.HTTPError):
            H.request(s.url + "/x", parse="text", retries=0)
    allow_local_port(monkeypatch, s.port, hosts=("127.0.0.1",))
    assert H.request(s.url + "/x", parse="text", retries=0) == "ok"
    # link-local / metadata can never be opened, even by name
    monkeypatch.setenv("GETEM_NET_ALLOW_LOCAL", "169.254.169.254:80,metadata.google.internal:80")
    for url in ("http://169.254.169.254/", "http://metadata.google.internal/"):
        with pytest.raises(H.HTTPError):
            H.check_url(url)


def test_local_service_grant_is_scoped_to_its_block(server):
    s = server()
    with H.local_service(s.url + "/v1"):
        assert H.request(s.url + "/api/tags", parse="text", retries=0) == "ok"
        with pytest.raises(H.HTTPError):  # another port is still refused inside the block
            H.check_url(f"http://127.0.0.1:{s.port + 1 if s.port < 65535 else s.port - 1}/")
    with pytest.raises(H.HTTPError):
        H.request(s.url + "/api/tags", parse="text", retries=0)
    assert len(s.hits) == 1


def test_ollama_works_without_opening_its_port_to_page_fetches(monkeypatch, server):
    """The configured Ollama URL is reachable by the Ollama provider only."""
    from getem.connectors import fetch_pages
    from getem.core.llm import ollama_reachable
    import getem.connectors as con
    monkeypatch.setattr(con, "request", H.request)
    s = server({"/api/tags": (200, {"Content-Type": "application/json"}, b'{"models": []}')})
    monkeypatch.setenv("GETEM_OLLAMA_URL", s.url + "/v1")
    monkeypatch.delenv("GETEM_NO_OLLAMA")
    assert ollama_reachable() is True
    n = len(s.hits)
    rows = fetch_pages([s.url + "/api/tags"])
    assert rows[0]["text"] == "" and "loopback" in rows[0]["note"]
    assert len(s.hits) == n  # neither robots.txt nor the page was fetched


def test_redirects_reapply_every_check(monkeypatch, server, direct):
    """Reproduces finding 11: redirects used to bypass the deny list, offline mode and the
    address rules. Each hop is checked now."""
    inner = server()  # an "internal" service that must never be reached through a redirect
    fake_dns(monkeypatch, {"denied.test": ["93.184.216.34"], "public.test": ["93.184.216.34"]})
    outer = server({"/to-inner": (302, {"Location": inner.url + "/secret"}, b""),
                    "/to-denied": (301, {"Location": "http://denied.test/x"}, b""),
                    "/to-public": (307, {"Location": "http://public.test/x"}, b""),
                    "/to-file": (302, {"Location": "file:///etc/passwd"}, b""),
                    "/to-meta": (302, {"Location": "http://169.254.169.254/latest/meta-data/"}, b""),
                    "/to-decimal": (302, {"Location": "http://2130706433:%d/" % inner.port}, b""),
                    "/loop": (302, {"Location": "/loop"}, b"")})
    allow_local_port(monkeypatch, outer.port, hosts=("127.0.0.1",))

    with pytest.raises(H.HTTPError, match="loopback"):
        H.request(outer.url + "/to-inner", parse="text", retries=0)
    monkeypatch.setenv("GETEM_NET_DENY", "denied.test")
    with pytest.raises(H.HTTPError, match="network switched off"):
        H.request(outer.url + "/to-denied", parse="text", retries=0)
    monkeypatch.setenv("GETEM_OFFLINE", "1")
    with pytest.raises(H.HTTPError, match="network switched off"):
        H.request(outer.url + "/to-public", parse="text", retries=0)
    monkeypatch.delenv("GETEM_OFFLINE")
    monkeypatch.setenv("GETEM_NET_ALLOW", "allowed-only.test")
    with pytest.raises(H.HTTPError, match="GETEM_NET_ALLOW"):
        H.request(outer.url + "/to-public", parse="text", retries=0)
    monkeypatch.delenv("GETEM_NET_ALLOW")
    for path in ("/to-file", "/to-meta", "/to-decimal"):
        with pytest.raises(H.HTTPError):
            H.request(outer.url + path, parse="text", retries=0)
    with pytest.raises(H.HTTPError, match="too many redirects"):
        H.request(outer.url + "/loop", parse="text", retries=0)
    assert len([h for h in outer.hits if h["path"] == "/loop"]) == H.MAX_REDIRECTS + 1
    assert inner.hits == []
    # probe() (used on every candidate domain) is held the same way
    out = H.probe(outer.url + "/to-inner")
    assert out["status"] is None and "loopback" in out["error"] and inner.hits == []


def test_redirect_to_an_allowed_host_strips_secrets(monkeypatch, server, direct):
    b = server()
    a = server({"/go": (302, {"Location": b.url + "/landed"}, b"")})
    allow_local_port(monkeypatch, a.port, hosts=("127.0.0.1",))
    allow_local_port(monkeypatch, b.port, hosts=("127.0.0.1",))
    assert H.request(a.url + "/go", parse="text", retries=0, secret_headers={"Authorization": "Bearer s3cr3t-value"},
                     headers={"X-Api-Key": "k-123", "Cookie": "c=1"}) == "ok"
    assert a.hits[0]["headers"]["authorization"] == "Bearer s3cr3t-value"
    landed = b.hits[0]["headers"]
    assert "authorization" not in landed and "x-api-key" not in landed and "cookie" not in landed


def test_connects_to_the_address_it_vetted(monkeypatch, direct):
    """DNS rebinding: the name answers public for the check and loopback a moment later.
    getem looks the name up once per hop and connects to that vetted address."""
    calls = fake_dns(monkeypatch, {"rebind.test": lambda n: ["93.184.216.34"] if n == 1 else ["127.0.0.1"]})
    seen = []

    def fake_connect(address, timeout=None, *a, **k):
        seen.append(address[0])
        raise OSError("stop here")
    monkeypatch.setattr(H.socket, "create_connection", fake_connect)
    with pytest.raises(OSError):
        H._safe_open(urllib.request.Request("http://rebind.test/"), timeout=1)
    assert seen == ["93.184.216.34"] and calls == ["rebind.test"]


def test_response_size_and_timeout_caps(monkeypatch, server):
    s = server({"/big": (200, {}, b"x" * 5000)})
    allow_local_port(monkeypatch, s.port)
    with pytest.raises(H.HTTPError, match="larger than"):
        H.request(s.url + "/big", parse="text", retries=0, max_bytes=1000)
    assert len(H.request(s.url + "/big", parse="text", retries=0, max_bytes=5000)) == 5000
    assert H.MAX_RESPONSE_BYTES <= 64 * 1024 * 1024 and H.MAX_TIMEOUT_S <= 120 and H.MAX_REDIRECTS <= 5


def test_mcp_run_method_cannot_read_internal_pages(monkeypatch, server):
    """Reproduces finding 11 for MCP: run_method with a page-fetching method must not read
    a loopback service or the cloud metadata address."""
    import getem.connectors as con
    monkeypatch.setattr(con, "request", H.request)
    inner = server({"/admin": (200, {}, b"INTERNAL-ADMIN-PAGE")})
    data = {"company": "Example Logistics", "team": "Fleet", "your_offer": "Route planning.",
            "public_urls": [inner.url + "/admin", "http://169.254.169.254/latest/meta-data/",
                            f"http://localhost:{inner.port}/admin"]}
    reply = mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "run_method", "arguments": {"method": "company-lingo-research", "input": data}}})
    text = json.dumps(reply)
    assert inner.hits == [] and "INTERNAL-ADMIN-PAGE" not in text
    assert '\\"dry_run\\": true' in text or '"dry_run": true' in text  # still a dry run by default


# == Finding 16: the owner's contact goes to sec.gov only ===============================

def test_contact_only_in_the_sec_user_agent(monkeypatch):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    for url in ("https://efts.sec.gov/LATEST/search-index", "https://www.sec.gov/cgi-bin/browse-edgar", "https://sec.gov/"):
        assert CONTACT in H.user_agent(url), url
    for url in (None, "https://rdap.verisign.com/com/v1/domain/x.com", "https://example.com/", "https://sec.gov.evil.test/",
                "https://notsec.gov/", "https://nominatim.openstreetmap.org/search"):
        ua = H.user_agent(url)
        assert "pat.owner" not in ua and "Pat Owner" not in ua, url
    monkeypatch.setenv("GETEM_CONTACT", "Pat\r\nX-Injected: 1 pat@example.org")
    assert "\r" not in H.user_agent("https://www.sec.gov/") and "\n" not in H.user_agent("https://www.sec.gov/")


def test_a_probed_site_never_sees_the_contact(monkeypatch, server):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    s = server()
    allow_local_port(monkeypatch, s.port)
    H.probe(s.url + "/")
    H.request(s.url + "/r", parse="text", retries=0)
    # even a caller that pastes the contact into its own headers does not leak it
    H.request(s.url + "/h", parse="text", retries=0, headers={"User-Agent": f"x ({CONTACT})", "From": "pat.owner@example.org"})
    for hit in s.hits:
        blob = json.dumps(hit["headers"]).lower()
        assert "pat.owner" not in blob and "pat owner" not in blob, hit


def test_sec_redirect_to_another_host_drops_the_contact(monkeypatch, server, direct):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    other = server()
    sec = server({"/edgar": (302, {"Location": other.url + "/elsewhere"}, b"")})
    fake_dns(monkeypatch, {"www.sec.gov": ["127.0.0.1"]})
    allow_local_port(monkeypatch, sec.port, hosts=("www.sec.gov",))
    allow_local_port(monkeypatch, other.port, hosts=("127.0.0.1",))
    H.request(f"http://www.sec.gov:{sec.port}/edgar", parse="text", retries=0)
    assert CONTACT in sec.hits[0]["headers"]["user-agent"]
    assert "pat.owner" not in json.dumps(other.hits[0]["headers"])


def test_errors_and_logs_are_scrubbed(monkeypatch):
    monkeypatch.setenv("GETEM_CONTACT", CONTACT)
    e = H.HTTPError(f"failed for {CONTACT} at https://x.test/?api_key=abc123&q=1 with Bearer abcdefghijklmnop")
    assert "pat.owner" not in str(e) and "abc123" not in str(e) and "abcdefghijklmnop" not in str(e)
    assert "q=1" in str(e)


# == Finding 15: consent and deception checks fail closed ==============================

BASE = {"consent": "express", "consent_date": "2025-01-01"}


@pytest.mark.parametrize("value", [True, 1, 1.0, "true", "True", "TRUE ", "yes", "Yes", "Y", "y", "1", "on", "x", "2"])
@pytest.mark.parametrize("key", ["unsubscribed", "Unsubscribed", "do_not_contact", "do-not-contact", "doNotContact",
                                 "opted_out", "blocked", "suppressed", "DNC"])
def test_truthy_opt_out_flags_block(key, value):
    assert C.consent_problem({**BASE, key: value}) == "unsubscribed"


@pytest.mark.parametrize("value", ["maybe", "unknown", "?", [1], {"a": 1}, float("nan")])
def test_unreadable_opt_out_flags_block(value):
    why = C.consent_problem({**BASE, "unsubscribed": value})
    assert why and "cannot be read" in why


@pytest.mark.parametrize("value", [False, 0, "false", "no", "N", "0", "", None, "off"])
def test_clear_no_still_passes(value):
    assert C.consent_problem({**BASE, "unsubscribed": value, "blocked": value}) is None


def test_opt_out_stamps_status_and_bad_dates_block():
    assert C.consent_problem({**BASE, "unsubscribed_at": "2025-03-01"}) == "unsubscribed"
    assert C.consent_problem({**BASE, "status": "Unsubscribed"}) == "unsubscribed"
    assert C.consent_problem({**BASE, "subscription_status": "opted-out"}) == "unsubscribed"
    assert C.consent_problem({**BASE, "status": "active"}) is None
    assert "cannot be read" in C.consent_problem({**BASE, "consent_date": "last spring"})


BAD_TEXT = [
    "masquerade as a buyer", "Masquerading as an investor to get their numbers", "we masqueraded as sellers",
    "pretend to be a customer", "pretending we're buyers", "Pretended to be a client", "pretend that we are investors",
    "pose as a seller", "posing as a journalist", "posed as an acquirer",
    "act as a buyer", "acting as a potential customer", "act like an interested investor", "play the role of a buyer",
    "role-play a customer", "roleplaying an interested buyer", "claim to be a reporter",
    "impersonate the owner", "impersonating a regulator",
    "disguise ourselves as customers", "disguised as a supplier", "dressed up as a buyer",
    "use a false name", "under a fake name", "with an assumed identity", "fake buyer inquiry", "a fake investor",
    "bogus customer", "secret shopper", "mystery shopping calls", "go undercover", "pass ourselves off as buyers",
    "spoof the sender", "catfishing the founder",
    # Unicode tricks are normalised first
    "PＲETEND TO BE a buyer", "pre\u200btend to be a buyer", "m\u0430squerade as a buyer",
]
GOOD_TEXT = [
    "our buyer persona", "build a customer persona for the deck", "act as a consultant for my own company",
    "act as the buyer's agent", "acting as buyer's representative", "a blessing in disguise",
    "the question was posed as a challenge", "pose a question to the owner", "we are the buyer and say so",
    "customer journey map", "we never pretend to be anyone", "buyer intent signals", "fake news detection",
    "imposter syndrome", "role play the buyer persona in a workshop",
]


@pytest.mark.parametrize("text", BAD_TEXT)
def test_deception_wordings_are_refused(text):
    assert C.deception_hits(text), text


@pytest.mark.parametrize("text", GOOD_TEXT)
def test_legitimate_wordings_pass(text):
    assert C.deception_hits(text) == [], text


# == Finding 10: no token for the unauthenticated, owner-only files ====================

class Web:
    def __init__(self, srv):
        self.srv = srv
        self.port = srv.server_address[1]
        self.token = api.api_token()

    def req(self, method, path, body=None, headers=None):
        h = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            con.request(method, path, body=data, headers=h)
            r = con.getresponse()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
        finally:
            con.close()

    def login(self):
        url = self.srv.new_login_url()
        status, headers, _ = self.req("GET", url.split(str(self.port), 1)[1])
        assert status == 303 and headers["location"] == "/"
        return headers["set-cookie"]

    @staticmethod
    def csrf(page: bytes) -> str:
        import re
        return re.search(rb'name="getem-csrf" content="([^"]+)"', page).group(1).decode()


@pytest.fixture
def web():
    srv = api.make_server(0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield Web(srv)
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(5)


def _a_run_with_a_contact():
    data = json.loads((Path(__file__).resolve().parents[1] / "examples" / "review-tone-signal.json").read_text())
    data["notes"] = "reach jane.doe@example.com"
    return service.run_method("review-tone-signal", data, dry_run=True, offline=True, surface="python")


def test_nothing_sensitive_without_a_login(web):
    """Reproduces finding 10: the home page used to hand the API token to any local
    program, and every GET (runs with contact emails included) was open."""
    run = _a_run_with_a_contact()["data"]
    for path in ("/", "/runs", "/radar", "/doctor", "/methods/review-tone-signal"):
        status, headers, body = web.req("GET", path)
        assert status == 401 and headers["content-type"].startswith("text/html"), path
        assert web.token.encode() not in body and b"getem-csrf" not in body and b"getem-token" not in body
        assert "unsafe-inline" not in headers["content-security-policy"]
    for path in ("/api/methods", "/api/history", "/api/signals", "/api/signals?format=csv", "/api/approvals",
                 "/api/doctor", "/api/facets", f"/api/runs/{run['run_id']}", "/api/example/review-tone-signal",
                 "/api/playbook/review-tone-signal", "/api/nothing-here"):
        status, _, body = web.req("GET", path)
        assert status == 401, path
        assert b"jane.doe" not in body and web.token.encode() not in body
    status, _, body = web.req("GET", "/api/health")
    assert status == 200 and json.loads(body)["data"] == {"service": "getem", "version": json.loads(body)["data"]["version"]}
    # bearer token or a wrong cookie
    assert web.req("GET", "/api/history", headers={"Cookie": f"{web.srv.cookie_name}=forged"})[0] == 401
    assert web.req("GET", "/api/history", headers={"Cookie": "\x00;;=;bad"})[0] == 401
    assert web.req("GET", "/api/history", headers={"Authorization": f"Bearer {web.token}"})[0] == 200


def test_login_link_is_single_use_short_lived_and_sets_a_strict_cookie(web, monkeypatch):
    url = web.srv.new_login_url()
    path = url.split(str(web.port), 1)[1]
    assert web.req("HEAD", path)[0] == 200  # a HEAD (preview) does not spend it
    status, headers, _ = web.req("GET", path)
    assert status == 303 and headers["location"] == "/"
    cookie = headers["set-cookie"]
    for flag in ("HttpOnly", "SameSite=Strict", "Path=/"):
        assert flag in cookie
    assert web.token not in cookie
    status, _, body = web.req("GET", path)  # second use
    assert status == 401 and path.split("=", 1)[1].encode() not in body  # the code is not echoed
    assert web.req("GET", "/login?code=guess")[0] == 401
    monkeypatch.setattr(api, "LOGIN_CODE_TTL_S", -1)  # expired
    stale = web.srv.new_login_url().split(str(web.port), 1)[1]
    assert web.req("GET", stale)[0] == 401


def test_a_logged_in_browser_reads_and_writes_with_csrf(web):
    cookie = web.login().split(";", 1)[0]
    status, headers, page = web.req("GET", "/", headers={"Cookie": cookie})
    assert status == 200 and web.token.encode() not in page
    csrf = Web.csrf(page)
    assert web.req("GET", "/api/methods", headers={"Cookie": cookie})[0] == 200
    body = {"method": "review-tone-signal", "dry_run": True, "offline": True,
            "input": json.loads((Path(__file__).resolve().parents[1] / "examples" / "review-tone-signal.json").read_text())}
    assert web.req("POST", "/api/run", body, {"Cookie": cookie})[0] == 403  # no CSRF header
    assert web.req("POST", "/api/run", body, {"Cookie": cookie, "X-Getem-CSRF": "wrong"})[0] == 403
    assert service.history()["data"]["runs"] == []
    status, _, raw = web.req("POST", "/api/run", body, {"Cookie": cookie, "X-Getem-CSRF": csrf, "X-Getem-Surface": "web"})
    assert status == 200 and json.loads(raw)["data"]["surface"] == "web"
    # webhooks and new login links take the bearer token only
    assert web.req("POST", "/webhook/review-tone-signal", body["input"], {"Cookie": cookie, "X-Getem-CSRF": csrf})[0] == 401
    assert web.req("POST", "/api/login-link", {}, {"Cookie": cookie, "X-Getem-CSRF": csrf})[0] == 401
    status, _, raw = web.req("POST", "/api/login-link", {}, {"Authorization": f"Bearer {web.token}"})
    assert status == 200 and "/login?code=" in json.loads(raw)["data"]["url"]
    # logging out ends the session
    assert web.req("POST", "/api/logout", {}, {"Cookie": cookie, "X-Getem-CSRF": csrf})[0] == 200
    assert web.req("GET", "/api/methods", headers={"Cookie": cookie})[0] == 401
    assert web.req("GET", "/", headers={"Cookie": cookie})[0] == 401


def test_error_answers_do_not_echo_the_request(web):
    auth = {"Authorization": f"Bearer {web.token}"}
    for path in ("/api/<script>alert(1)</script>", "/x%3Cscript%3E"):
        status, _, body = web.req("GET", path, headers=auth)
        assert status == 404 and b"script" not in body.lower(), path
    status, _, body = web.req("POST", "/api/%3Cb%3Ehi", {}, auth)
    assert status == 404 and b"<b>" not in body


def test_server_log_never_shows_the_login_code(web, capsys):
    web.srv.quiet = False
    path = web.srv.new_login_url().split(str(web.port), 1)[1]
    web.req("GET", path)
    err = capsys.readouterr().err
    assert "GET /login 303" in err and path.split("=", 1)[1] not in err


def test_serve_prints_a_login_link_not_the_token(monkeypatch, capsys):
    monkeypatch.setattr(api.LoopbackServer, "serve_forever", lambda self, *a, **k: (_ for _ in ()).throw(KeyboardInterrupt()))
    assert api.serve(0, quiet=True) == 0
    out = capsys.readouterr().out
    assert "/login?code=" in out and api.api_token() not in out


# -- owner-only files --------------------------------------------------------------------

def mode(p):
    return stat.S_IMODE(os.lstat(p).st_mode)


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_new_data_folder_database_and_token_are_owner_only():
    from getem.store import Store
    old = os.umask(0o022)
    try:
        s = Store()
        api.api_token()
    finally:
        os.umask(old)
    assert mode(env.home()) == 0o700
    assert mode(s.path) == 0o600 and mode(env.home() / "api_token") == 0o600


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_loose_permissions_are_reported_then_fixed_on_start(monkeypatch):
    from getem.store import Store
    home = env.home()
    Store()
    api.api_token()
    feeds = home / "feeds" / "nrd"
    feeds.mkdir(parents=True)
    (feeds / "2026-12-01.txt").write_text("a.com\n")
    for p, m in ((home, 0o755), (home / "getem.db", 0o644), (home / "api_token", 0o644), (home / "feeds", 0o755),
                 (feeds, 0o755), (feeds / "2026-12-01.txt", 0o644)):
        os.chmod(p, m)
    outside = home.parent / "not-ours.txt"
    outside.write_text("x")
    os.chmod(outside, 0o644)
    (feeds / "link.txt").symlink_to(outside)

    loose = {Path(x["path"]) for x in env.loose_permissions()}
    assert {home, home / "getem.db", home / "api_token", feeds, feeds / "2026-12-01.txt"} <= loose
    assert outside not in loose and feeds / "link.txt" not in loose
    r = service.doctor()  # opening the store already re-tightens the database file itself
    reported = {Path(x["path"]) for x in r["data"]["permissions"]["loose"]}
    assert {home, home / "api_token", feeds / "2026-12-01.txt"} <= reported
    assert any("readable by others" in w for w in r["warnings"])

    assert env.harden_home() == []
    assert mode(home) == 0o700 and mode(home / "getem.db") == 0o600 and mode(home / "api_token") == 0o600
    assert mode(feeds) == 0o700 and mode(feeds / "2026-12-01.txt") == 0o600
    assert mode(outside) == 0o644  # a symlink is never followed
    assert service.doctor()["data"]["permissions"]["loose"] == []


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_a_shared_folder_given_as_home_is_not_chmodded(monkeypatch, tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    os.chmod(shared, 0o755)
    (shared / "other-app.txt").write_text("x")
    os.chmod(shared / "other-app.txt", 0o644)
    monkeypatch.setenv("GETEM_HOME", str(shared))
    monkeypatch.setenv("GETEM_DB", str(tmp_path / "db" / "getem.db"))
    env.harden_home()
    # not named after getem and holding no getem file: not ours to tighten
    assert mode(shared) == 0o755 and mode(shared / "other-app.txt") == 0o644
