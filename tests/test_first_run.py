"""First-run experience and docs: the flagship first, the radar run page, `getem login-link`,
the doctor's radar readiness, the daily-run guide and its scheduler files, and the
"angus" naming in product strings (review finding 18). Offline throughout."""

from __future__ import annotations

import http.client
import json
import os
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from getem import api, service
from getem.cli import main
from getem.core.registry import registry

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "getem" / "web" / "static"
SCHEDULE = ROOT / "integrations" / "schedule"
DAILY = ROOT / "docs" / "DAILY_RUN.md"
RADAR = "pe-rollup-radar"
SAMPLE = ROOT / "fixtures" / "rollup-radar" / "nrd-2026-12-17-sample.txt"


def subcommands() -> set[str]:
    import argparse
    from getem import cli
    seen: set[str] = set()
    real_add = argparse._SubParsersAction.add_parser

    def spy(self, name, **kw):
        seen.add(name)
        return real_add(self, name, **kw)
    argparse._SubParsersAction.add_parser = spy
    try:
        with pytest.raises(SystemExit):
            cli.main(["--version"])
    finally:
        argparse._SubParsersAction.add_parser = real_add
    return seen


# -- 1. flagship first ----------------------------------------------------------------------

def test_list_shows_the_flagship_first_and_marked(capsys):
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    lines = [ln for ln in out.splitlines() if ln.strip()]
    assert lines[0].startswith("FLAGSHIP")
    assert lines[1].startswith(RADAR) and "[RISK: HIGH]" in lines[1]
    assert f"getem watch {RADAR}" in lines[2] and "docs/DAILY_RUN.md" in lines[2]
    assert out.count(RADAR) == 2  # its row and the start-here hint, never listed twice as a method
    assert "Other methods (29)" in out and out.rstrip().endswith("30 methods")
    rows = [ln.split()[0] for ln in lines if re.match(r"^[a-z0-9]+(-[a-z0-9]+)+\s", ln)]
    assert rows[0] == RADAR and sorted(rows) == sorted(registry.slugs()) and len(rows) == 30


def test_slugs_and_json_stay_complete_and_in_the_registry_order(capsys):
    assert main(["list", "--slugs"]) == 0
    slugs = capsys.readouterr().out.split()
    assert slugs == registry.slugs() and len(slugs) == 30 == len(set(slugs))
    assert main(["list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["slug"] for r in rows] == slugs
    assert [r["slug"] for r in rows if r["flagship"]] == [RADAR]


def test_the_api_and_catalog_data_mark_exactly_one_flagship():
    rows = service.list_methods()["data"]
    assert [r["slug"] for r in rows if r.get("flagship") is True] == [RADAR]
    assert all(r["flagship"] is False for r in rows if r["slug"] != RADAR)
    assert service.FLAGSHIP == RADAR and RADAR in registry.slugs()


def test_web_catalog_puts_the_flagship_first():
    js = (STATIC / "view-catalog.js").read_text(encoding="utf-8")
    assert "all.filter((m) => m.flagship), ...all.filter((m) => !m.flagship)" in js
    assert 'routeLink("/radar", "Run today\'s radar"' in js


# -- 2. the radar run page ------------------------------------------------------------------

def test_radar_page_has_the_short_run_path_and_dry_run_is_not_the_default():
    view = (STATIC / "view-radar.js").read_text(encoding="utf-8")
    panel = (STATIC / "radar-run.js").read_text(encoding="utf-8")
    assert 'import { runPanel } from "/static/radar-run.js";' in view and "runPanel({" in view
    # the live run never asks for a dry run; the acknowledgement is required, never pre-ticked
    assert "dry_run: false" in panel and "dry_run: true" not in panel
    assert 'h("input", { type: "checkbox", id: "rr-ack" })' in panel and "ack.checked = true" not in panel
    assert "if (!ack.checked)" in panel
    # advanced fields are folded away, and the full form is one link away
    assert 'details("Advanced options"' in panel and "/methods/${encodeURIComponent(method)}" in panel
    # what the names were, said plainly
    for label in ('"LIVE"', '"SAMPLE DATA"', '"REPLAY"', '"LOCAL FILE"', '"STAND-IN FILE"', '"NO NAMES"'):
        assert label in panel, label
    assert "SOURCE DOWN" in panel and "Gaps in this run" in panel
    # only the summary is mocked, and the page says so
    assert "only the summary paragraph is mocked" in panel
    # the generic method page no longer ticks dry run for the radar
    method = (STATIC / "view-method.js").read_text(encoding="utf-8")
    assert 'const radar = slug === "pe-rollup-radar";' in method and "dry.checked = !radar;" in method


def test_radar_run_module_uses_no_html_injection_and_parses():
    panel = (STATIC / "radar-run.js").read_text(encoding="utf-8")
    for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert bad not in panel
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed: syntax not checked")
    for p in STATIC.glob("*.js"):
        r = subprocess.run([node, "--input-type=module", "--check"], input=p.read_text(encoding="utf-8"),
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, (p.name, r.stderr)


def _envelope(tmp_path, data, offline=True):
    return service.run_method(RADAR, data, offline=offline, dry_run=True, surface="python")


def test_radar_data_status_labels_sample_and_failed_live_runs(tmp_path, monkeypatch):
    """Runs the panel's own dataKind() and gaps() under node on real run envelopes."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    sample = _envelope(tmp_path, json.loads((ROOT / "examples" / f"{RADAR}.json").read_text(encoding="utf-8")))
    monkeypatch.setenv("GETEM_OFFLINE", "1")  # the live feed is refused by the network rail, never reached
    failed = _envelope(tmp_path, {"acknowledge_not_advice": True, "source": "feed"}, offline=False)
    assert failed["status"] == "partial"
    mods = tmp_path / "mods"
    mods.mkdir()
    for p in STATIC.glob("*.js"):
        text = re.sub(r'"/static/([a-z-]+)\.js"', r'"./\1.mjs"', p.read_text(encoding="utf-8"))
        (mods / (p.stem + ".mjs")).write_text(text, encoding="utf-8")
    (mods / "envs.json").write_text(json.dumps([sample, failed]), encoding="utf-8")
    (mods / "t.mjs").write_text(
        'globalThis.document = { querySelector: () => null };\n'
        'const { dataKind, gaps } = await import("./radar-run.mjs");\n'
        'import fs from "fs";\n'
        'const envs = JSON.parse(fs.readFileSync(new URL("envs.json", import.meta.url)));\n'
        'console.log(JSON.stringify(envs.map((e) => [dataKind(e.data.result.steps.find((s) => s.name === "feed").output), gaps(e.data)])));\n',
        encoding="utf-8")
    r = subprocess.run([node, str(mods / "t.mjs")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    (k1, g1), (k2, g2) = json.loads(r.stdout)
    assert k1[1] == "SAMPLE DATA" and "Not live" in k1[2]
    assert any("Offline: no live lookups" in g for g in g1)
    assert k2[1] == "NO NAMES" and k2[0] == "bad"
    assert any(g.startswith("LIVE FEED FAILED") for g in g2)


# -- 3. login-link ----------------------------------------------------------------------------

@pytest.fixture
def server():
    srv = api.make_server(0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield srv
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(5)


def _get(port, path, cookie=None):
    con = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": f"127.0.0.1:{port}"}
    if cookie:
        headers["Cookie"] = cookie
    con.request("GET", path, headers=headers)
    res = con.getresponse()
    body = res.read()
    con.close()
    return res.status, {k.lower(): v for k, v in res.getheaders()}, body


def test_login_link_prints_a_working_one_time_link_and_never_the_token(server, capsys, monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:9")   # never used: the call goes straight to 127.0.0.1
    monkeypatch.setenv("http_proxy", "http://proxy.invalid:9")
    port = server.server_address[1]
    token = api.api_token()
    assert main(["login-link", "--port", str(port)]) == 0
    out, err = capsys.readouterr()
    url = out.strip()
    assert re.fullmatch(rf"http://127\.0\.0\.1:{port}/login\?code=[A-Za-z0-9_\-]+", url)
    assert token not in out and token not in err and "once" in err
    path = url.split(str(port), 1)[1]
    status, headers, _ = _get(port, path)
    assert status == 303 and "HttpOnly" in headers["set-cookie"] and "SameSite=Strict" in headers["set-cookie"]
    cookie = headers["set-cookie"].split(";")[0]
    assert _get(port, "/radar", cookie)[0] == 200
    assert _get(port, path)[0] == 401            # single use
    assert main(["login-link", "--port", str(port), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["url"] != url and d["expires_in_s"] == api.LOGIN_CODE_TTL_S


def test_login_link_without_a_token_does_not_create_one(capsys):
    assert main(["login-link", "--port", "1"]) == 2
    assert "getem serve" in capsys.readouterr().err
    assert not api.token_path().exists()


def test_login_link_with_no_server_or_a_wrong_token(server, capsys):
    port = server.server_address[1]
    api.api_token()
    with socket_free_port() as free:
        assert main(["login-link", "--port", str(free)]) == 1
        assert "no getem server answered" in capsys.readouterr().err
    api.token_path().write_text("not-the-servers-token-0123456789", encoding="utf-8")
    real = api.api_token
    try:
        # the server keeps answering with the token it reads from the same file, so make the
        # server see a different one than the CLI sends
        api.api_token = lambda: "the-real-server-token-abcdefghij"
        assert main(["login-link", "--port", str(port)]) == 1
    finally:
        api.api_token = real
    out, err = capsys.readouterr()
    assert "different GETEM_HOME" in err
    assert "not-the-servers-token" not in out + err and "the-real-server-token" not in out + err
    assert main(["login-link", "--port", "70000"]) == 2


class socket_free_port:
    def __enter__(self):
        import socket
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        return self.s.getsockname()[1]  # bound, never listening: connections are refused

    def __exit__(self, *a):
        self.s.close()


def test_login_link_is_a_real_subcommand_in_help(capsys):
    assert "login-link" in subcommands()
    with pytest.raises(SystemExit):
        main(["--help"])
    assert "login-link" in capsys.readouterr().out


# -- 4. doctor --------------------------------------------------------------------------------

def _doctor(capsys) -> str:
    main(["doctor"])
    return capsys.readouterr().out


def test_doctor_leads_with_radar_readiness(capsys):
    out = _doctor(capsys)
    lines = out.splitlines()
    assert lines[0].startswith("getem ") and lines[2] == f"Roll-Up Radar ({RADAR}) readiness"
    head = out.split("\nDetails\n", 1)[0]
    assert "[!!] GETEM_CONTACT is not set" in head and "no radar run stored yet" in head
    assert "no live feed day captured yet" in head and "permissions: owner-only" in head
    assert "only the optional summary is a placeholder" in head
    assert 'next: export GETEM_CONTACT="Your Name you@example.com"' in head
    assert "\nDetails\nmethods: 30" in out  # the old detail lines follow


def test_doctor_readiness_with_contact_kept_day_gaps_and_offline(capsys, monkeypatch):
    monkeypatch.setenv("GETEM_CONTACT", "Pat Example pat@example.com")
    r = service.replay(RADAR, str(SAMPLE), feed_date="2026-12-17", keep=True, dry_run=True)
    assert r["ok"], r
    out = _doctor(capsys)
    head = out.split("\nDetails\n", 1)[0]
    assert "[ok] GETEM_CONTACT is set" in head and "pat@example.com" not in out  # the value is never printed
    assert "last captured feed day: 2026-12-17" in head
    assert "last radar run:" in head
    monkeypatch.setenv("GETEM_OFFLINE", "1")
    head = _doctor(capsys).split("\nDetails\n", 1)[0]
    assert "[!!] GETEM_OFFLINE is set" in head and "unset GETEM_OFFLINE" in head


def test_doctor_readiness_reports_gaps_and_survives_a_broken_ledger(capsys, monkeypatch):
    real = service.feed_ledger

    def with_gap(method, **kw):
        r = real(method, **kw)
        r["data"]["gaps_in_window"] = ["2026-12-18"]
        return r
    monkeypatch.setattr(service, "feed_ledger", with_gap)
    assert "unrecovered gaps in the last" in _doctor(capsys)

    def boom(*a, **k):
        raise ValueError("ledger.json is damaged")
    monkeypatch.setattr(service, "feed_ledger", boom)
    out = _doctor(capsys)
    assert "feed ledger could not be read" in out and "ledger.json is damaged" in out


def test_doctor_readiness_flags_loose_permissions(capsys, monkeypatch):
    if os.name != "posix":
        pytest.skip("POSIX permissions only")
    home = Path(os.environ["GETEM_HOME"])
    service.doctor()  # creates the store
    os.chmod(home, 0o755)
    try:
        head = _doctor(capsys).split("\nDetails\n", 1)[0]
        assert "readable by other users" in head
    finally:
        os.chmod(home, 0o700)


# -- 5. the daily-run guide and the scheduler files -------------------------------------------

def test_daily_run_guide_covers_the_path_from_install_to_a_daily_run():
    text = DAILY.read_text(encoding="utf-8")
    for must in ("pip install -e .", "GETEM_CONTACT", "getem watch pe-rollup-radar", "getem recheck pe-rollup-radar",
                 "LIVE FEED FAILED", "SOURCES DOWN", "SAMPLE DATA", "REPLAY", "GAP", "--gaps", "--replay",
                 "crontab", "systemctl --user", "launchctl", "getem.db", "feeds/nrd", "ledger.json",
                 "backup", "getem outcome", "--proof", "lead time", "scoreboard", "brief",
                 "TO VERIFY AFTER MERGE", "First live run checklist"):
        assert must in text, must
    exits = re.search(r"\| Exit \| Meaning \| What you do \|(.+?)\n\n", text, re.S).group(1)
    for code in ("**0**", "**5**", "**1**"):
        assert code in exits
    checklist = text.split("## 9. First live run checklist", 1)[1]
    for item in ("WhoisDS download address", "How many days WhoisDS keeps", "RDAP", "SEC EDGAR", "Cert Spotter",
                 "Ollama", "Docker stack", "Browser login", "GETEM_NRD_URL"):
        assert item in checklist, item


def _non_comment(text: str, comment: str) -> list[str]:
    return [ln.rstrip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith(comment)]


def test_units_in_the_guide_match_the_shipped_files():
    text = DAILY.read_text(encoding="utf-8")
    blocks = re.findall(r"```(ini|xml|cron)\n(.*?)```", text, re.S)
    ini = [b for k, b in blocks if k == "ini"]
    assert _non_comment(ini[0], "#") == _non_comment((SCHEDULE / "getem-daily.service").read_text(), "#")
    assert _non_comment(ini[1], "#") == _non_comment((SCHEDULE / "getem-daily.timer").read_text(), "#")
    xml = [b for k, b in blocks if k == "xml"][0]
    shipped = re.sub(r"<!--.*?-->\n?", "", (SCHEDULE / "com.getem.daily.plist").read_text(), flags=re.S)
    assert _non_comment(xml, "#") == _non_comment(shipped, "#")
    cron = [b for k, b in blocks if k == "cron"][0]
    assert _non_comment(cron, "#") == _non_comment((SCHEDULE / "crontab.example").read_text(), "#")


def test_scheduler_files_are_valid_and_run_watch_then_recheck():
    plist = plistlib.loads((SCHEDULE / "com.getem.daily.plist").read_bytes())
    assert plist["Label"] == "com.getem.daily" and plist["ProgramArguments"][-1].endswith("getem-daily.sh")
    assert plist["StartCalendarInterval"] == {"Hour": 8, "Minute": 30}
    service_unit = (SCHEDULE / "getem-daily.service").read_text()
    timer = (SCHEDULE / "getem-daily.timer").read_text()
    assert "Type=oneshot" in service_unit and "ExecStart=%h/getem/integrations/schedule/getem-daily.sh" in service_unit
    assert "OnCalendar=*-*-* 08:30:00" in timer and "Persistent=true" in timer and "WantedBy=timers.target" in timer
    assert "getem-daily.sh" in (SCHEDULE / "crontab.example").read_text()
    env_example = (SCHEDULE / "daily.env.example").read_text()
    assert 'GETEM_CONTACT="Your Name you@example.com"' in env_example
    script = (SCHEDULE / "getem-daily.sh").read_text()
    assert script.index("run watch pe-rollup-radar") < script.index("run recheck pe-rollup-radar")
    assert "--offline" not in script and "0.0.0.0" not in script
    assert os.access(SCHEDULE / "getem-daily.sh", os.X_OK)
    bash = shutil.which("bash")
    if bash:
        assert subprocess.run([bash, "-n", str(SCHEDULE / "getem-daily.sh")], timeout=30).returncode == 0


@pytest.mark.parametrize("watch_rc,recheck_rc,want", [(0, 0, 0), (0, 5, 5), (5, 5, 5), (5, 1, 1), (1, 0, 1),
                                                       (3, 0, 1), (2, 0, 2)])
def test_daily_script_exits_with_the_worst_step(tmp_path, watch_rc, recheck_rc, want):
    bash = shutil.which("bash")
    if not bash or os.name != "posix":
        pytest.skip("needs bash")
    stub = tmp_path / "getem"
    stub.write_text("#!/bin/sh\necho \"called: $*\"\n"
                    f"case \"$1\" in watch) exit {watch_rc};; recheck) exit {recheck_rc};; esac\nexit 9\n")
    stub.chmod(0o755)
    home = tmp_path / "home"
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path), "GETEM_BIN": str(stub),
           "GETEM_HOME": str(home), "GETEM_DAILY_ENV": str(tmp_path / "none.env"),
           "GETEM_CONTACT": "Pat Example pat@example.com"}
    r = subprocess.run([bash, str(SCHEDULE / "getem-daily.sh")], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == want, r.stdout + r.stderr
    assert "called: watch pe-rollup-radar" in r.stdout and "called: recheck pe-rollup-radar" in r.stdout
    logs = list((home / "logs").glob("daily-*.log"))
    assert len(logs) == 1 and f"-> exit {want}" in logs[0].read_text()
    assert stat.S_IMODE((home / "logs").stat().st_mode) == 0o700
    assert stat.S_IMODE(logs[0].stat().st_mode) & 0o077 == 0


def test_daily_script_reads_the_settings_file(tmp_path):
    bash = shutil.which("bash")
    if not bash or os.name != "posix":
        pytest.skip("needs bash")
    stub = tmp_path / "getem"
    stub.write_text('#!/bin/sh\necho "contact-is-set=${GETEM_CONTACT:+yes}"\nexit 0\n')
    stub.chmod(0o755)
    conf = tmp_path / "daily.env"
    conf.write_text(f'GETEM_CONTACT="Pat Example pat@example.com"\nGETEM_BIN={stub}\n')
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path), "GETEM_HOME": str(tmp_path / "h"),
           "GETEM_DAILY_ENV": str(conf)}
    r = subprocess.run([bash, str(SCHEDULE / "getem-daily.sh")], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.count("contact-is-set=yes") == 2
    assert "GETEM_CONTACT is not set" not in r.stdout + r.stderr


# -- 6. README and docs say what the code does -----------------------------------------------

PENDING = {"brief", "scoreboard"}  # built by another worker in parallel; marked TO VERIFY in the docs


@pytest.mark.parametrize("doc", ["README.md", "README_START_HERE.md", "docs/DAILY_RUN.md", "integrations/schedule/README.md"])
def test_every_getem_command_in_the_docs_is_real(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    used = set(re.findall(r"(?:^|[`(\s])getem ([a-z][a-z-]+)", text, re.M))
    used -= {"is", "was", "has", "does", "never", "itself", "uses", "grew", "works", "sends", "keeps", "reads",
             "refuses", "to", "and", "the", "folder", "repository", "integrations", "daily", "settings", "job",
             "on", "for", "in", "from", "binds", "listens", "serve's", "used", "at", "with", "says", "checks",
             "could", "gate", "may", "got", "data", "command", "proposal"}
    assert used and used <= subcommands() | PENDING, used - subcommands() - PENDING


def test_readme_auth_and_network_sections_are_current():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "GET routes need no token" not in text
    assert "Only `/api/health` is open" in text and "X-Getem-CSRF" in text and "getem login-link" in text
    assert "HttpOnly" in text and "GETEM_NET_ALLOW_LOCAL" in text and "GETEM_NRD_LOOKBACK_DAYS" in text
    assert "nothing has run" in text.lower() and "docs/DAILY_RUN.md" in text
    assert "TO VERIFY AFTER MERGE" in text
    assert text.index("Roll-Up Radar") < text.index("29 earlier")
    assert "look-alike letters from other alphabets and some invisible format characters are not folded" not in text
    assert "OpenStreetMap User-Agent" not in text   # GETEM_CONTACT goes to sec.gov only now


def test_build_report_has_the_gap_closing_section_and_the_gate_placeholder():
    text = (ROOT / "docs" / "BUILD_REPORT.md").read_text(encoding="utf-8")
    sec = text.split("## Gap closing (2026-12-19)", 1)[1].split("## First build (history)", 1)[0]
    rows = re.findall(r"^\| (\d+) \|", sec.split("### The owner's plan additions", 1)[0], re.M)
    assert [int(n) for n in rows] == list(range(1, 20))
    plan = re.findall(r"^\| (\d) \|", sec.split("### The owner's plan additions", 1)[1], re.M)
    assert [int(n) for n in plan] == list(range(1, 9))
    assert "LEAD: paste the final gate run here" in sec and "LICENSE" in sec
    assert "## After the council review (2026-12-19)" in text   # the history is kept


# -- 7. "angus" in product strings --------------------------------------------------------------

ALLOWED_ANGUS = re.compile(r"ANGUS_|angus_methods\.tools|@angusthenontechnical|Angus Sewell, Dec 17, 2026|"
                           r"Angus_Sewell_Methods_Report|Angus_Methods_SOTA_Brief|angus-methods v2 plus the research|"
                           r"the angus-methods v2 name ANGUS_")


def test_product_strings_say_getem():
    hits = []
    paths = [p for p in (ROOT / "getem").rglob("*") if p.is_file() and p.suffix in (".py", ".js", ".css", ".html", ".json", ".md")]
    paths += list((ROOT / "skills").rglob("*.md")) + [ROOT / "pyproject.toml", ROOT / "README.md", ROOT / "README_START_HERE.md",
                                                     ROOT / "docs" / "DAILY_RUN.md", ROOT / "docs" / "INTEGRATIONS.md"]
    paths += [p for p in (ROOT / "integrations").rglob("*") if p.is_file()]
    for p in paths:
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search("angus", ALLOWED_ANGUS.sub("", line), re.I):
                hits.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:100]}")
    assert hits == []


def test_cli_help_and_list_never_say_angus(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    assert main(["list"]) == 0
    main(["doctor"])
    assert "angus" not in capsys.readouterr().out.lower()
    assert "angus" not in json.dumps(service.list_methods()).lower()
    assert all("angus" not in json.dumps(service.describe_method(s)["data"]).lower().replace("angusthenontechnical", "")
               .replace("angus sewell, dec 17, 2026", "") for s in registry.slugs())
