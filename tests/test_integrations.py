"""Optional integrations: Scrapling, Docling, changedetection.io, the compose file and docs.

Fully offline. The extras are not installed in the test environment: the absent paths are
tested as they are, and the installed paths with fake modules placed in sys.modules.
"""

import json
import re
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

import getem.connectors as con
from getem import MockProvider, RunOptions, Step, Tool, ToolSpec, InputField, run_tool, service
from getem.connectors import ConnectorUnavailable, optional
from getem.core.http import HTTPError

ROOT = Path(__file__).resolve().parents[1]
INTEGRATIONS = ROOT / "integrations"
EXCLUDED = ("dify", "invoice ninja", "invoiceninja", "typebot", "voice studio", "voicebox",
            "traccar", "frigate", "activitywatch")

PAGE = "<html><head><title>Bid &amp; Tender</title><script>x()</script></head><body><h1>Open tenders</h1><p>Chairs x40</p></body></html>"
ROBOTS = "User-agent: *\nDisallow: /private\n"


@pytest.fixture
def web(monkeypatch):
    """Fake HTTP layer for the stdlib fetcher and the robots.txt check."""
    seen: list[str] = []

    def fake(url, **kw):
        seen.append(url)
        if url.endswith("/robots.txt"):
            return ROBOTS
        if "missing" in url:
            raise HTTPError("HTTP 404: gone", 404)
        return PAGE
    monkeypatch.setattr(con, "request", fake)
    monkeypatch.setattr(con, "_ROBOTS", {})
    # the Scrapling path now checks where a host resolves before fetching: give the made-up
    # test hosts a public address (no real lookup happens)
    import getem.core.http as core_http
    monkeypatch.setattr(core_http, "_getaddrinfo", lambda host, port, **kw: [(2, 1, 6, "", ("93.184.216.34", port))])
    monkeypatch.setattr(optional, "SAME_HOST_DELAY_S", 0)
    return seen


def _provenance(rows, name):
    for r in rows:
        assert r["source"] == name
        assert "source_url" in r
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00", r["retrieved_at"])


# --- registration and doctor ------------------------------------------------------------
def test_extras_are_absent_and_connectors_registered():
    for name in ("scrapling_fetch", "docling_parse", "changedetection_diff"):
        assert name in con.CONNECTORS
    assert not con.CONNECTOR_FAILURES
    # the module imported without pulling in either optional package
    assert "scrapling" not in sys.modules and "docling" not in sys.modules


def test_doctor_lists_connectors_and_reports_extras_missing():
    env = service.doctor()
    data = env["data"]
    for name in ("scrapling_fetch", "docling_parse", "changedetection_diff"):
        assert name in data["connectors"]
    assert data["extras"]["scrapling"] == {"installed": False, "extra": "fetch", "install": 'pip install "getem[fetch]"'}
    assert data["extras"]["docling"]["installed"] is False and data["extras"]["docling"]["extra"] == "docs"
    assert not [e for e in env["errors"] if "connector module failed" in e]


# --- scrapling_fetch ----------------------------------------------------------------------
def test_scrapling_missing_falls_back_to_stdlib_and_says_so(web, monkeypatch):
    monkeypatch.setitem(sys.modules, "scrapling", None)  # import raises ImportError
    rows = optional.scrapling_fetch(["https://shop.example/a", {"url": "https://shop.example/private/x"},
                                     "ftp://nope", "https://shop.example/missing"])
    assert [r["fetcher"] for r in rows] == ["stdlib"] * 3
    _provenance(rows, "scrapling_fetch")
    assert rows[0]["title"] == "Bid & Tender" and "Chairs x40" in rows[0]["text"] and "x()" not in rows[0]["text"]
    assert "Scrapling not installed" in rows[0]["fetcher_note"]
    assert rows[1]["text"] == "" and "robots.txt" in rows[1]["note"]
    assert rows[2]["text"] == "" and "404" in rows[2]["note"]
    assert "https://shop.example/private/x" not in web  # never requested


def test_scrapling_fetch_through_run_connector_and_no_urls(web, monkeypatch):
    monkeypatch.setitem(sys.modules, "scrapling", None)
    rows, src = con.run_connector("scrapling_fetch", {"urls": "$pages", "max_chars": 12},
                                  {"pages": ["https://shop.example/a"]})
    assert src == "connector:scrapling_fetch" and rows[0]["fetcher"] == "stdlib" and len(rows[0]["text"]) == 12
    with pytest.raises(ConnectorUnavailable, match="no http"):
        optional.scrapling_fetch(["not a url"])


class _FakePage:
    def __init__(self, url, status=200, html=PAGE):
        self.url, self.status, self.html_content = url, status, html

    def css(self, sel):
        assert sel == "title::text"
        return types.SimpleNamespace(get=lambda: "Bid & Tender")

    def get_all_text(self, separator="\n", strip=False, ignore_tags=()):
        assert "script" in ignore_tags
        return "Open tenders\n  Chairs x40"


def _fake_scrapling(monkeypatch, redirect=None):
    calls: list[dict] = []

    class Fetcher:
        @staticmethod
        def get(url, **kw):
            calls.append({"url": url, **kw})
            if "boom" in url:
                raise RuntimeError("curl: (7) failed")
            if "gone" in url:
                return _FakePage(url, status=404)
            return _FakePage(redirect or url)

    class _Forbidden:
        def __getattr__(self, name):
            raise AssertionError("stealth / browser fetchers must never be used")

    pkg = types.ModuleType("scrapling")
    pkg.__path__ = []  # mark as a package
    fetchers = types.ModuleType("scrapling.fetchers")
    fetchers.Fetcher = Fetcher
    fetchers.StealthyFetcher = _Forbidden()
    fetchers.StealthySession = _Forbidden()
    pkg.fetchers = fetchers
    monkeypatch.setitem(sys.modules, "scrapling", pkg)
    monkeypatch.setitem(sys.modules, "scrapling.fetchers", fetchers)
    return calls


def test_scrapling_installed_path_is_used_plain_and_polite(web, monkeypatch):
    calls = _fake_scrapling(monkeypatch)
    rows = optional.scrapling_fetch(["https://shop.example/a", "https://shop.example/private/x",
                                     "https://shop.example/gone", "https://shop.example/boom"], max_chars=20)
    assert [r["fetcher"] for r in rows] == ["scrapling"] * 4
    _provenance(rows, "scrapling_fetch")
    assert rows[0]["title"] == "Bid & Tender" and rows[0]["text"] == "Open tenders Chairs "
    assert rows[0]["status"] == 200
    # robots.txt is respected: the disallowed URL is reported and never fetched
    assert "robots.txt disallows" in rows[1]["note"] and rows[1]["text"] == ""
    assert [c["url"] for c in calls] == ["https://shop.example/a", "https://shop.example/gone", "https://shop.example/boom"]
    assert rows[2]["note"] == "HTTP 404" and rows[2]["text"] == ""
    assert "RuntimeError" in rows[3]["note"] and rows[3]["text"] == ""
    # no stealth: no generated browser headers, no TLS impersonation, honest User-Agent,
    # no proxies, cookies or logins
    for c in calls:
        assert c["stealthy_headers"] is False and c["impersonate"] is None and c["retries"] == 1
        assert c["headers"]["User-Agent"].startswith("getem/")
        assert not {"proxy", "proxies", "cookies", "auth", "proxy_auth"} & set(c)
    # the stdlib page fetch was not used: only robots.txt went through the HTTP layer
    assert web == ["https://shop.example/robots.txt"]


def test_scrapling_redirect_into_disallowed_path_is_discarded(web, monkeypatch):
    _fake_scrapling(monkeypatch, redirect="https://shop.example/private/landing")
    rows = optional.scrapling_fetch(["https://shop.example/a"])
    assert rows[0]["text"] == "" and "redirected" in rows[0]["note"]
    assert rows[0]["final_url"] == "https://shop.example/private/landing"


def test_scrapling_respects_network_switches_and_robots_failures(web, monkeypatch):
    calls = _fake_scrapling(monkeypatch)
    monkeypatch.setenv("GETEM_OFFLINE", "1")
    rows = optional.scrapling_fetch(["https://shop.example/a"])
    assert not calls and "network switched off" in rows[0]["note"]
    monkeypatch.delenv("GETEM_OFFLINE")

    def broken(url):
        raise RuntimeError("robots unreachable")
    monkeypatch.setattr(con, "_allowed", broken)
    rows = optional.scrapling_fetch(["https://shop.example/a"])
    assert not calls and "not fetched" in rows[0]["note"]  # fail closed


def test_scrapling_without_its_fetcher_dependency_falls_back(web, monkeypatch):
    # 'pip install scrapling' without [fetchers]: the package is there, curl_cffi is not
    pkg = types.ModuleType("scrapling")
    pkg.__path__ = []
    monkeypatch.setitem(sys.modules, "scrapling", pkg)
    monkeypatch.setitem(sys.modules, "scrapling.fetchers", None)
    rows = optional.scrapling_fetch(["https://shop.example/a"])
    assert rows[0]["fetcher"] == "stdlib" and "Chairs x40" in rows[0]["text"]


# --- docling_parse --------------------------------------------------------------------------
class _DocTool(Tool):
    spec = ToolSpec(
        slug="doc-reader-test", title="t", method="m", summary="s",
        inputs=(InputField("files", type="list", required=False, default=[], role="config"),
                InputField("documents", type="list", required=False, default=[], role="corpus")),
        steps=(Step("docs", kind="gather", description="Read the documents.", from_input="documents",
                    source_hint="PDF or Office files", connector="docling_parse",
                    connector_params={"paths": "$files"}),),
        verdict="Solid", verdict_why="w", readability=3, research="r", critique="c")


def _pdf(tmp_path, name="rfp.pdf", data=b"%PDF-1.4 fake"):
    p = tmp_path / name
    p.write_bytes(data)
    return p


def test_docling_missing_raises_clear_unavailable(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docling", None)
    with pytest.raises(ConnectorUnavailable, match=r'Docling not installed: pip install "getem\[docs\]"'):
        optional.docling_parse([str(_pdf(tmp_path))])
    with pytest.raises(ConnectorUnavailable, match="no file paths"):
        optional.docling_parse([])


def test_docling_missing_marks_the_gather_step_missing(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docling", None)
    assert not _DocTool().spec.lint(set(), frozenset(), set(con.CONNECTORS))
    res = run_tool(_DocTool(), {"files": [str(_pdf(tmp_path))]}, MockProvider(), RunOptions())
    step = res.steps[0]
    assert step.status == "missing" and step.output == []
    assert "connector 'docling_parse' unavailable: Docling not installed" in step.note
    assert res.status == "partial"  # reported as missing, nothing invented


def test_plain_text_files_need_no_docling(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docling", None)
    md = tmp_path / "notes.md"
    md.write_text("# Scope\nForty chairs.", encoding="utf-8")
    txt = tmp_path / "long.txt"
    txt.write_text("x" * 50, encoding="utf-8")
    rows = optional.docling_parse([str(md), {"path": str(txt)}, str(_pdf(tmp_path))], max_chars=20)
    _provenance(rows, "docling_parse")
    assert rows[0]["parser"] == "stdlib" and rows[0]["format"] == "markdown" and rows[0]["text"].startswith("# Scope")
    assert rows[0]["source_url"] == md.resolve().as_uri() and rows[0]["title"] == "notes.md"
    assert rows[1]["text"] == "x" * 20 and rows[1]["truncated"] is True and rows[1]["format"] == "text"
    # the PDF could not be read: an empty record with the reason, not invented text
    assert rows[2]["text"] == "" and rows[2]["note"].startswith("Docling not installed")
    # and through the pipeline the step is ok, using what could be read
    res = run_tool(_DocTool(), {"files": [str(md)]}, MockProvider(), RunOptions())
    assert res.steps[0].status == "ok" and res.steps[0].output[0]["parser"] == "stdlib"


def _fake_docling(monkeypatch):
    calls: list[dict] = []

    class DocumentConverter:
        def convert(self, source, **kw):
            calls.append({"source": source, **kw})
            if "broken" in str(source):
                raise ValueError("not a PDF")
            doc = types.SimpleNamespace(export_to_markdown=lambda: f"# {Path(source).stem}\n\n| a | b |\n|---|---|\n")
            return types.SimpleNamespace(document=doc)

    pkg = types.ModuleType("docling")
    pkg.__path__ = []
    dc = types.ModuleType("docling.document_converter")
    dc.DocumentConverter = DocumentConverter
    pkg.document_converter = dc
    monkeypatch.setitem(sys.modules, "docling", pkg)
    monkeypatch.setitem(sys.modules, "docling.document_converter", dc)
    return calls


def test_docling_installed_path_is_used(tmp_path, monkeypatch):
    calls = _fake_docling(monkeypatch)
    pdf, bad = _pdf(tmp_path), _pdf(tmp_path, "broken.docx")
    rows, src = con.run_connector("docling_parse", {"paths": "$files"}, {"files": [str(pdf), str(bad)]})
    assert src == "connector:docling_parse"
    _provenance(rows, "docling_parse")
    assert rows[0]["parser"] == "docling" and rows[0]["format"] == "markdown" and rows[0]["text"].startswith("# rfp")
    assert rows[0]["source_url"] == pdf.resolve().as_uri() and rows[0]["bytes"] == 13 and rows[0]["truncated"] is False
    assert rows[1]["text"] == "" and "Docling could not convert" in rows[1]["note"]
    assert calls[0]["source"] == pdf.resolve() and calls[0]["max_file_size"] == optional.MAX_DOC_BYTES
    assert calls[0]["max_num_pages"] == optional.MAX_PAGES


def test_docling_path_guards(tmp_path, monkeypatch):
    calls = _fake_docling(monkeypatch)
    good = _pdf(tmp_path)
    sub = tmp_path / "sub"
    sub.mkdir()
    hidden = tmp_path / ".secrets"
    hidden.mkdir()
    (hidden / "keys.pdf").write_bytes(b"x")
    (tmp_path / "script.py").write_text("print(1)")
    (tmp_path / "id_rsa").write_text("key")
    link = tmp_path / "link.pdf"
    link.symlink_to(hidden / "keys.pdf")
    big = _pdf(tmp_path, "big.pdf", b"x" * 2000)
    home = Path(service.env.home())
    home.mkdir(parents=True, exist_ok=True)
    (home / "export.txt").write_text("token")

    cases = {
        "https://example.com/a.pdf": "URLs are not accepted",
        "file:///etc/passwd": "URLs are not accepted",
        str(sub / ".." / "rfp.pdf"): "'..'",
        str(sub): "not a regular file",
        str(tmp_path / "nope.pdf"): "file not found",
        str(hidden / "keys.pdf"): "hidden",
        str(link): "hidden",                      # symlinks are resolved before the checks
        str(tmp_path / "script.py"): "unsupported file type",
        str(tmp_path / "id_rsa"): "unsupported file type",
        str(home / "export.txt"): "own data folder",
        str(big): "too large",
    }
    rows = optional.docling_parse([str(good)] + list(cases)[:9])
    rows += optional.docling_parse([str(good)] + list(cases)[9:], max_bytes=1000)
    notes = {r["path"]: r.get("note", "") for r in rows}
    for path, expected in cases.items():
        key = path if path in notes else str(Path(path).resolve())
        assert expected in notes[key], (path, notes[key])
    # only the good file ever reached Docling
    assert {str(c["source"]) for c in calls} == {str(good.resolve())}
    for r in rows:
        if r.get("note"):
            assert r["text"] == ""

    # nothing readable at all: unavailable, with the reasons
    with pytest.raises(ConnectorUnavailable, match="no readable local files"):
        optional.docling_parse(["https://example.com/a.pdf", 42])

    # an optional root pins everything to one folder
    other = tmp_path.parent / (tmp_path.name + "-other")
    other.mkdir()
    outside = _pdf(other, "outside.pdf")
    monkeypatch.setenv("GETEM_DOCS_ROOT", str(tmp_path))
    rows = optional.docling_parse([str(good), str(outside)])
    assert rows[0]["text"] and rows[1]["note"] == "outside GETEM_DOCS_ROOT"


def test_docling_caps_the_number_of_files(tmp_path, monkeypatch):
    _fake_docling(monkeypatch)
    files = [str(_pdf(tmp_path, f"f{i}.pdf")) for i in range(optional.MAX_FILES + 3)]
    assert len(optional.docling_parse(files)) == optional.MAX_FILES


# --- changedetection_diff ---------------------------------------------------------------------
W1, W2, W3 = ("095be615-a8ad-4c33-8e9c-c7612fbf6c9f", "7c9e6b8d-f2a1-4e5c-9d3b-8a7f6e4c2d1a",
              "11111111-2222-4333-8444-555555555555")
WATCHES = {
    W1: {"uuid": W1, "url": "https://tenders.example/open", "link": "https://tenders.example/open",
         "title": "Open tenders", "last_checked": 1766000000, "last_changed": 1765990000},
    W2: {"uuid": W2, "url": "https://auctions.example/lots", "title": "", "page_title": "Police auction lots",
         "last_checked": 1766000100, "last_changed": 1765999000},
    W3: {"uuid": W3, "url": "https://quiet.example/", "title": "Never changed", "last_checked": 1766000200,
         "last_changed": 0},
}
DIFF = "(removed) Closing date: 2027-01-10\n(added) Closing date: 2027-01-24\n(added) Addendum 2 posted"


class _CD:
    """A loopback stand-in for the changedetection.io REST API."""

    def __init__(self, key="s3cret"):
        self.seen: list[tuple[str, str | None]] = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.seen.append((self.path, self.headers.get("x-api-key")))
                if key and self.headers.get("x-api-key") != key:
                    return self._send(403, b"Forbidden", "text/plain")
                path = self.path.split("?")[0]
                if path == "/api/v1/watch":
                    return self._send(200, json.dumps(WATCHES).encode(), "application/json")
                if path == f"/api/v1/watch/{W1}/history":
                    return self._send(200, json.dumps({"1765980000": "/a.txt", "1765990000": "/b.txt"}).encode(), "application/json")
                if path == f"/api/v1/watch/{W2}/history":
                    return self._send(200, json.dumps({"1765999000": "/a.txt"}).encode(), "application/json")
                if path == f"/api/v1/watch/{W1}/difference/previous/latest":
                    return self._send(200, DIFF.encode(), "text/plain")
                return self._send(404, b"not found", "text/plain")

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def cd(monkeypatch):
    srv = _CD()
    monkeypatch.setenv("GETEM_CHANGEDETECTION_URL", srv.url + "/")
    monkeypatch.setenv("GETEM_CHANGEDETECTION_KEY", "s3cret")
    yield srv
    srv.close()


def test_changedetection_unavailable_when_not_configured(monkeypatch):
    monkeypatch.delenv("GETEM_CHANGEDETECTION_URL", raising=False)
    monkeypatch.delenv("ANGUS_CHANGEDETECTION_URL", raising=False)
    with pytest.raises(ConnectorUnavailable, match="not configured: set GETEM_CHANGEDETECTION_URL"):
        optional.changedetection_diff()
    with pytest.raises(ConnectorUnavailable, match="not configured"):
        con.run_connector("changedetection_diff", {}, {})


@pytest.mark.parametrize("url,why", [
    ("http://192.168.1.20:5000", "not this machine"),
    ("https://watch.example.com", "not this machine"),
    ("ftp://127.0.0.1:5000", "plain http"),
    ("http://user:pw@127.0.0.1:5000", "plain http"),
])
def test_changedetection_is_loopback_only_by_default(monkeypatch, url, why):
    monkeypatch.setenv("GETEM_CHANGEDETECTION_URL", url)
    with pytest.raises(ConnectorUnavailable, match=why):  # refused before any request is made
        optional.changedetection_diff()


def test_changedetection_remote_needs_explicit_opt_in_and_https(monkeypatch):
    monkeypatch.setenv("GETEM_CHANGEDETECTION_ALLOW_REMOTE", "1")
    monkeypatch.setenv("GETEM_CHANGEDETECTION_URL", "http://192.168.1.20:5000")
    with pytest.raises(ConnectorUnavailable, match="must use https"):
        optional.changedetection_diff()
    monkeypatch.setenv("GETEM_CHANGEDETECTION_URL", "https://watch.example.com/api/v1")
    assert optional._cd_base() == "https://watch.example.com"


def test_changedetection_diff_reads_list_history_and_diff(cd):
    rows, src = con.run_connector("changedetection_diff", {}, {})
    assert src == "connector:changedetection_diff"
    _provenance(rows, "changedetection_diff")
    assert [r["watch_uuid"] for r in rows] == [W2, W1]  # most recently changed first; W3 never changed
    lots, tenders = rows
    assert tenders["source_url"] == "https://tenders.example/open" and tenders["title"] == "Open tenders"
    assert tenders["text"] == DIFF and tenders["snapshots"] == 2 and tenders["truncated"] is False
    assert tenders["from"] == "2025-12-17T14:00:00+00:00" and tenders["to"] == "2025-12-17T16:46:40+00:00"
    assert tenders["api_url"] == f"{cd.url}/api/v1/watch/{W1}/difference/previous/latest"
    # one snapshot: reported as nothing to compare, no diff invented
    assert lots["text"] == "" and lots["snapshots"] == 1 and "fewer than two snapshots" in lots["note"]
    assert lots["title"] == "Police auction lots"
    # the key went out as x-api-key on every call
    assert cd.seen and all(k == "s3cret" for _, k in cd.seen)
    assert any(p.startswith(f"/api/v1/watch/{W1}/difference/previous/latest?format=text") for p, _ in cd.seen)


def test_changedetection_filters_and_limits(cd):
    rows = optional.changedetection_diff(watch="tenders.example", max_chars=10)
    assert [r["watch_uuid"] for r in rows] == [W1] and rows[0]["text"] == DIFF[:10] and rows[0]["truncated"] is True
    assert [r["watch_uuid"] for r in optional.changedetection_diff(watch=[W2])] == [W2]
    assert len(optional.changedetection_diff(limit=1)) == 1
    quiet = optional.changedetection_diff(watch="quiet", only_changed=False)
    assert quiet[0]["watch_uuid"] == W3 and quiet[0]["last_changed"] is None and "could not read" in quiet[0]["note"]
    assert optional.changedetection_diff(watch="no-such-watch") == []


def test_changedetection_bad_key_and_unreachable(cd, monkeypatch):
    monkeypatch.setenv("GETEM_CHANGEDETECTION_KEY", "wrong")
    with pytest.raises(ConnectorUnavailable, match="refused the API key"):
        optional.changedetection_diff()
    monkeypatch.setenv("GETEM_CHANGEDETECTION_URL", "http://127.0.0.1:9")  # nothing listens on the discard port
    import getem.core.http as http
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    with pytest.raises(ConnectorUnavailable, match="not reachable"):
        optional.changedetection_diff()


def test_changedetection_missing_becomes_a_missing_step(monkeypatch):
    monkeypatch.delenv("GETEM_CHANGEDETECTION_URL", raising=False)

    class T(Tool):
        spec = ToolSpec(slug="watch-test", title="t", method="m", summary="s",
                        inputs=(InputField("changes", type="list", required=False, default=[], role="corpus"),),
                        steps=(Step("changes_seen", kind="gather", description="d", from_input="changes",
                                    source_hint="a local changedetection.io", connector="changedetection_diff"),),
                        verdict="Solid", verdict_why="w", readability=3, research="r", critique="c")
    res = run_tool(T(), {}, MockProvider(), RunOptions())
    assert res.steps[0].status == "missing" and "changedetection.io not configured" in res.steps[0].note


# --- compose file, env example, webhook examples, docs ----------------------------------------
def _compose() -> str:
    return (INTEGRATIONS / "docker-compose.yml").read_text(encoding="utf-8")


def _service_blocks(text: str) -> dict[str, str]:
    """Top-level service name -> its block, by indentation (no YAML library)."""
    body = text.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    blocks: dict[str, str] = {}
    name = None
    for line in body.splitlines():
        m = re.fullmatch(r"  ([A-Za-z0-9_-]+):\s*", line)
        if m:
            name = m.group(1)
            blocks[name] = ""
        elif name:
            blocks[name] += line + "\n"
    return blocks


def _entries(block: str, key: str = "ports") -> list[str]:
    out, inside = [], False
    for line in block.splitlines():
        if re.fullmatch(rf"\s*{key}:\s*", line):
            inside = True
            continue
        if inside:
            m = re.fullmatch(r"\s*-\s*[\"']?([^\"'#]+?)[\"']?\s*(#.*)?", line)
            if m:
                out.append(m.group(1))
            elif line.strip() and not line.strip().startswith("#"):
                inside = False
    return out


def test_compose_ports_are_loopback_only():
    text = _compose()
    blocks = _service_blocks(text)
    assert {"changedetection", "activepieces", "activepieces-worker", "postgres", "redis"} <= set(blocks)
    published = {name: _entries(b) for name, b in blocks.items()}
    assert published["changedetection"] == ["127.0.0.1:5000:5000"]
    assert published["activepieces"] == ["127.0.0.1:8080:80"]
    assert published["postgres"] == [] and published["redis"] == [] and published["activepieces-worker"] == []
    for ports in published.values():
        for p in ports:
            assert p.startswith("127.0.0.1:"), p
    # no other way to publish or widen: inline port lists, host networking, 0.0.0.0, privileged
    code = "\n".join(line.split("#")[0] for line in text.splitlines())
    assert not re.search(r"ports:\s*\[", code)
    assert len(re.findall(r"^\s*ports:", code, flags=re.M)) == 2
    for banned in ("0.0.0.0", "network_mode", "privileged", "docker.sock", "LISTEN_HOST"):
        assert banned not in code, banned


def test_compose_images_pinned_volumes_named_and_no_secrets():
    text = _compose()
    blocks = _service_blocks(text)
    images = {n: re.search(r"^\s*image:\s*(\S+)", b, flags=re.M).group(1) for n, b in blocks.items()}
    for name, image in images.items():
        repo, _, tag = image.rpartition(":")
        assert repo and re.fullmatch(r"\d[\w.-]*", tag), f"{name}: image must carry a version tag, got {image}"
        assert tag != "latest"
    assert images["activepieces"] == images["activepieces-worker"]
    # named volumes only: no bind mounts of host paths
    declared = set(re.findall(r"^  ([a-z_]+):\s*$", text.split("\nvolumes:\n", 1)[1], flags=re.M))
    mounts = [m for b in blocks.values() for m in _entries(b, "volumes")]
    assert len(mounts) == 5
    for m in mounts:
        name, _, target = m.partition(":")
        assert name in declared and target.startswith("/"), m  # not ./path, /path or ~/path
    # secrets come from the environment and are required, never written in the file
    for var in ("AP_ENCRYPTION_KEY", "AP_JWT_SECRET", "AP_POSTGRES_PASSWORD"):
        assert f"${{{var}:?" in text
        assert not re.search(rf"{var}:\s*[A-Za-z0-9]", text), var
    assert 'AP_TELEMETRY_ENABLED: "false"' in text


def test_integrations_have_no_dotenv_files_and_example_is_empty():
    assert INTEGRATIONS.is_dir()
    assert not [p for p in INTEGRATIONS.rglob("*") if p.name.startswith(".env")]
    example = (INTEGRATIONS / "env.example").read_text(encoding="utf-8")
    assigned = dict(line.split("=", 1) for line in example.splitlines() if line and not line.startswith("#"))
    assert set(assigned) == {"AP_ENCRYPTION_KEY", "AP_JWT_SECRET", "AP_POSTGRES_PASSWORD"}
    assert all(v == "" for v in assigned.values())  # placeholders only


def test_excluded_projects_are_not_shipped_or_depended_on():
    compose = _compose().casefold()
    for name in EXCLUDED:
        assert name not in compose, name
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8").casefold()
    source = optional.__file__ and Path(optional.__file__).read_text(encoding="utf-8").casefold()
    for name in EXCLUDED + ("whisperx", "impeccable"):
        assert name not in pyproject, name   # WhisperX and Impeccable are documented hooks only
        assert name not in source, name
    doc = (ROOT / "docs" / "INTEGRATIONS.md").read_text(encoding="utf-8")
    section = doc.split("## Excluded on purpose", 1)[1]
    for name in ("Dify", "Invoice Ninja", "Typebot", "Voice Studio", "Traccar", "Frigate", "ActivityWatch"):
        assert name in section, name


def test_webhook_examples_use_the_loopback_api_and_carry_no_token():
    hooks = INTEGRATIONS / "webhooks"
    for p in hooks.glob("*.json"):
        json.loads(p.read_text(encoding="utf-8"))  # every example is valid JSON
    n8n = json.loads((hooks / "n8n-getem-webhook.json").read_text(encoding="utf-8"))
    http_node = next(n for n in n8n["nodes"] if n["type"].endswith("httpRequest"))
    assert http_node["parameters"]["method"] == "POST"
    assert http_node["parameters"]["url"].startswith("http://127.0.0.1:8765/webhook/")
    assert http_node["parameters"]["genericAuthType"] == "httpHeaderAuth"  # token kept in a credential
    ap = json.loads((hooks / "activepieces-http-step.json").read_text(encoding="utf-8"))
    assert ap["step"]["url"].startswith("http://host.docker.internal:8765/webhook/")
    assert ap["step"]["headers"]["Authorization"].startswith("Bearer {{")
    curl = (hooks / "curl-example.sh").read_text(encoding="utf-8")
    assert "http://127.0.0.1:8765/webhook/$METHOD" in curl and "Authorization: Bearer $TOKEN" in curl
    assert "api_token" in curl
    # the example payloads are real inputs: both forms validate for the method they name
    tool = service.registry.get("government-bid-arbitrage")
    plain = json.loads((hooks / "payload-plain-input.json").read_text(encoding="utf-8"))
    wrapped = json.loads((hooks / "payload-with-options.json").read_text(encoding="utf-8"))
    assert tool.validate(plain)[1] == [] and tool.validate(wrapped["input"])[1] == []
    assert set(wrapped) == {"input", "offline", "dry_run"}
    # nothing under integrations/ or in the guide tells people to bind getem to every interface
    texts = [p.read_text(encoding="utf-8") for p in INTEGRATIONS.rglob("*") if p.is_file()]
    texts.append((ROOT / "docs" / "INTEGRATIONS.md").read_text(encoding="utf-8"))
    for t in texts:
        assert not re.search(r"--host[ =]0\.0\.0\.0|serve[^\n]*0\.0\.0\.0", t)
        assert not re.search(r"Bearer [A-Za-z0-9_\-]{20,}", t)  # no real-looking token
