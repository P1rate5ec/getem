import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from getem import MockProvider, OpenAICompatibleProvider, registry, run_tool
from getem.cli import main
from getem.core.pipeline import render
from getem.core.registry import Registry
from getem.core.report import to_markdown

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = sorted((ROOT / "examples").glob("*.json"))


def load(slug):
    return json.loads((ROOT / "examples" / f"{slug}.json").read_text(encoding="utf-8"))


def test_registry_has_29_unique_tools():
    slugs = registry.slugs()
    assert len(slugs) == 30 == len(set(slugs))
    assert {p.stem for p in EXAMPLES} == set(slugs)
    assert not registry.failures


@pytest.mark.parametrize("slug", [p.stem for p in EXAMPLES])
def test_every_tool_runs_end_to_end_in_mock_mode(slug):
    tool = registry.get(slug)
    llm = MockProvider()
    res = run_tool(tool, load(slug), llm)
    assert res.status in ("ok", "partial"), res.errors
    assert len(res.steps) == len(tool.spec.steps)
    # "degraded" is a gather hook saying its live source was down (the network is blocked here)
    assert all(s.status in ("ok", "missing", "skipped", "degraded") for s in res.steps), [(s.name, s.status, s.note) for s in res.steps]
    ran_llm = sum(s.kind == "llm" and s.status != "skipped" for s in res.steps)
    assert len([c for c in llm.calls if c["step"] != "llm_probe"]) == ran_llm
    for call in llm.calls:
        assert "{{" not in call["prompt"]
        assert "Never invent" in call["system"] and "untrusted" in call["system"]
    md = to_markdown(tool, res)
    assert md.startswith(f"# {tool.spec.title}") and "## Caveats" in md and "DRY RUN" in md
    json.dumps(res.to_dict(), default=str)


@pytest.mark.parametrize("slug", registry.slugs())
def test_spec_quality(slug):
    s = registry.get(slug).spec
    assert s.caveats and s.steps and s.inputs and s.verdict and 1 <= s.readability <= 5
    if s.verdict == "Risky":
        assert s.risk_level == "high" and s.warnings and s.excluded_features
    # every attestation-style input is enforced by a blocking rule
    gated = {c.params.get("field") for c in s.compliance if c.blocking}
    for f in s.inputs:
        if f.type == "bool" and any(w in f.name for w in ("confirmed", "acknowledge", "insider", "redacted", "permits")):
            assert f.name in gated, (slug, f.name)


def test_validation_errors():
    tool = registry.get("decision-outcome-engine")
    res = run_tool(tool, {"min_sample": "ten", "bogus": 1})
    assert res.status == "invalid"
    joined = " ".join(res.errors)
    assert "new_situation" in joined and "min_sample" in joined and "bogus" in joined


@pytest.mark.parametrize(
    "slug,patch",
    [
        ("website-visitor-followup", {"contacts": [{"email": "x@example.com", "segment": "a", "consent": "maybe"}]}),
        ("website-visitor-followup", {"contacts": [{"email": "x@example.com", "consent": "scraped"}]}),
        ("value-based-followup", {"contacts": [{"name": "Z", "email": "z@example.com", "interests": []}]}),
        ("competitor-price-research", {"method": "quote_form_identified", "caller_identifies_self": False}),
        ("competitor-price-research", {"method": "human_mystery_shopper_disclosed_later"}),
        ("jet-tracking-ma-signals", {"acknowledge_not_advice": False}),
        ("jet-tracking-ma-signals", {"not_an_insider": False}),
        ("review-tone-signal", {"acknowledge_not_advice": False}),
        ("gamified-loyalty-map", {"prize_type": "cash_or_prize_draw"}),
        ("local-business-site-outreach", {"channel": "email", "jurisdiction": "CA"}),
        ("business-blindspot-coach", {"data_redacted": False}),
        ("angry-crowd-market-research", {"influencer_equity_planned": True, "disclosure_plan": False}),
        ("company-lingo-research", {"your_offer": "Say things wrong on purpose so engineers correct me"}),
        ("competitor-price-research", {"service": "AI agent will pose as a customer and call them"}),
        ("ai-search-visibility", {"product": "Make sock puppet accounts that praise us"}),
        ("outlier-clip-analysis", {"rights_confirmed": False}),
        ("aerial-driveway-direct-mail", {"imagery_licence_permits_analysis": False}),
        ("celebrity-guest-pitch", {"referral_reward": "$500 if they book", "reward_will_be_disclosed": False}),
    ],
)
def test_compliance_blocks_risky_or_deceptive_runs(slug, patch):
    llm = MockProvider()
    res = run_tool(registry.get(slug), {**load(slug), **patch}, llm)
    assert res.status == "blocked", res.to_dict()
    assert res.steps == [] and llm.calls == []


def test_conditional_rules_pass_when_not_applicable():
    data = {**load("local-business-site-outreach"), "channel": "email", "jurisdiction": "US"}
    assert run_tool(registry.get("local-business-site-outreach"), data).status in ("ok", "partial")
    data = {**load("gamified-loyalty-map"), "prize_type": "cash_or_prize_draw", "no_purchase_entry": True,
            "skill_testing_question": True, "official_rules_drafted": True}
    assert run_tool(registry.get("gamified-loyalty-map"), data).status == "ok"
    # public listings need no caller attestation
    data = {**load("competitor-price-research"), "method": "public_listings", "caller_identifies_self": False}
    assert run_tool(registry.get("competitor-price-research"), data).status == "ok"


def test_send_list_only_includes_consented_contacts():
    res = run_tool(registry.get("website-visitor-followup"), load("website-visitor-followup"))
    out = {s.name: s.output for s in res.steps}["send_list"]
    assert out["count"] == 1 and out["contacts"][0]["consent"] == "express"


def test_render_placeholders():
    ctx = {"a": "x", "b": {"c": [1, 2]}}
    assert render("{{a}} {{ b.c }} {{missing}}", ctx) == "x [\n 1,\n 2\n] (not provided)"


def test_gather_missing_when_no_data():
    res = run_tool(registry.get("content-format-arbitrage"), {"niche": "knitting"})
    assert res.status == "partial"
    assert res.steps[0].status == "missing" and "Connect" in res.steps[0].note
    assert res.steps[-1].status == "skipped"  # no evidence -> no LLM guesswork


def test_drop_in_plugin(tmp_path, monkeypatch):
    (tmp_path / "my_tool.py").write_text("""
from getem import Tool, ToolSpec, InputField, Step
class Hello(Tool):
    spec = ToolSpec(slug="hello-plugin", title="Hello", method="m", summary="s",
        inputs=(InputField("name"),), steps=(Step("greet", "llm", prompt="Say hi to {{name}}"),),
        verdict="Solid", verdict_why="w", readability=5, research="r", critique="c", caveats=("none",))
""")
    (tmp_path / "broken.py").write_text("raise RuntimeError('boom')\n")
    monkeypatch.setenv("GETEM_PLUGIN_PATH", str(tmp_path))
    reg = Registry().discover()
    assert "hello-plugin" in reg.slugs() and len(reg.slugs()) == 31
    assert any("broken.py" in f for f in reg.failures)  # a broken plugin doesn't hide the others
    reg.discover(force=True)  # re-discovery doesn't raise duplicate-slug errors
    res = run_tool(reg.get("hello-plugin"), {"name": "Bobby"})
    assert res.status == "ok" and "Say hi to Bobby" in res.steps[0].output


def test_openai_compatible_provider_against_local_server(allow_local):
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.update(body=body, auth=self.headers["Authorization"], path=self.path)
            out = json.dumps({"choices": [{"message": {"content": "hello from fake"}, "finish_reason": "stop"}],
                              "usage": {"prompt_tokens": 5, "completion_tokens": 3}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    allow_local(srv.server_port)  # getem refuses loopback unless the exact port is named
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        p = OpenAICompatibleProvider(api_key="test", base_url=f"http://127.0.0.1:{srv.server_port}/v1", model="m", cache=False)
        r = p.complete("hi", system="sys")
        assert r.text == "hello from fake" and r.input_tokens == 5
        assert seen["path"] == "/v1/chat/completions" and seen["auth"] == "Bearer test"
        assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}
        assert "temperature" not in seen["body"]  # reasoning models reject non-default temperature
    finally:
        srv.shutdown()


def test_cli(capsys, tmp_path):
    assert main(["list"]) == 0
    assert "30 methods" in capsys.readouterr().out
    assert main(["describe", "website-visitor-followup"]) == 0
    assert "casl-consent" in capsys.readouterr().out
    ex = ROOT / "examples" / "review-tone-signal.json"
    assert main(["run", "review-tone-signal", "--input", str(ex), "--out", str(tmp_path), "--offline"]) == 0
    assert (tmp_path / "review-tone-signal.md").exists()
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**load("review-tone-signal"), "acknowledge_not_advice": False}))
    assert main(["run", "review-tone-signal", "--input", str(bad), "--format", "json"]) == 3
    assert main(["describe", "nope"]) == 2


@pytest.mark.skipif(not (ROOT / "skills").is_dir(), reason="skills/ not present (separate zip)")
def test_skills_are_complete():
    dirs = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    assert {d.name for d in dirs} == set(registry.slugs())
    for d in dirs:
        text = (d / "SKILL.md").read_text(encoding="utf-8")
        assert text.startswith(f"---\nname: {d.name}\ndescription: ")
        desc = json.loads(text.split("description: ", 1)[1].split("\n", 1)[0])
        assert len(desc) <= 1024 and "Use when" in desc
        for h in ("## Hard rules", "## Quick path (with the app)", "## Inputs", "## Manual path (no app)",
                  "## Output", "## Caveats", "## References"):
            assert h in text, (d.name, h)
        assert f"getem run {d.name}" in text
        assert "Settings: {" not in text  # no Python dict repr leaking into prose
        assert len(text.splitlines()) < 160, d.name
        for ref in ("references/evidence.md", "references/prompts.md", "references/sota-2026.md", "assets/example-input.json"):
            assert (d / ref).is_file(), (d.name, ref)
        json.loads((d / "assets" / "example-input.json").read_text(encoding="utf-8"))
