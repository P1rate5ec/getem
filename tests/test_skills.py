"""Skills <-> registry <-> examples consistency for all 30 methods, the stale-wording
audit, and the repository secret scan. Offline; reads files only.

tests/test_core.py::test_skills_are_complete checks the SKILL.md format. This file
checks that what a skill says matches what the method actually is.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from getem import service
from getem.core.registry import registry

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
SLUGS = registry.slugs()
RADAR = "pe-rollup-radar"


def skill(slug):
    return (SKILLS / slug / "SKILL.md").read_text(encoding="utf-8")


def frontmatter(text):
    head = text.split("---\n", 2)[1]
    desc = json.loads(head.split("description: ", 1)[1].split("\n", 1)[0])
    verdict = json.loads(re.search(r'^  verdict: (".*")$', head, re.M).group(1))
    risk = re.search(r"^  risk: (\w+)$", head, re.M).group(1)
    name = re.search(r"^name: (.+)$", head, re.M).group(1)
    return {"name": name, "description": desc, "verdict": verdict, "risk": risk}


def md_files():
    return sorted(SKILLS.rglob("*.md"))


def test_there_are_30_skills_and_they_match_the_registry():
    dirs = sorted(p.name for p in SKILLS.iterdir() if p.is_dir())
    assert dirs == sorted(SLUGS) and len(dirs) == 30 and RADAR in dirs
    for d in dirs:
        files = sorted(str(p.relative_to(SKILLS / d)) for p in (SKILLS / d).rglob("*") if p.is_file())
        assert files == ["SKILL.md", "assets/example-input.json", "references/evidence.md", "references/prompts.md",
                         "references/sota-2026.md"], d


@pytest.mark.parametrize("slug", SLUGS)
def test_skill_matches_its_method(slug):
    text, spec = skill(slug), registry.get(slug).spec
    fm = frontmatter(text)
    assert fm["name"] == slug
    assert fm["verdict"] == spec.verdict and fm["risk"] == spec.risk_level      # verdict and risk are the method's
    assert f"# {spec.title}\n" in text
    assert f"Research verdict: **{spec.verdict}**" in text and f"Risk: **{spec.risk_level}**" in text
    assert "getem CLI" in fm["description"]
    assert ("Not for:" in fm["description"]) == bool(spec.excluded_features)     # refused uses are named up front
    # the inputs table lists exactly the method's inputs, in order, with the right required flag
    table = text.split("## Inputs", 1)[1].split("\n## ", 1)[0]
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in table.splitlines()
            if line.startswith("| ") and not line.startswith("| Input") and not line.startswith("|---")]
    assert [r[0] for r in rows] == [f.name for f in spec.inputs]
    for row, f in zip(rows, spec.inputs):
        assert row[1] == f.type, (slug, f.name)
        assert row[2].startswith("yes" if f.required else "no"), (slug, f.name)
    # every caveat of the method is repeated in the skill
    caveats = text.split("## Caveats", 1)[1].split("\n## ", 1)[0]
    for c in spec.caveats:
        assert c in caveats, (slug, c)
    # the commands shown are real
    assert f"getem example {slug} > in.json" in text and f"getem run {slug} -i in.json" in text
    assert "local Ollama if running, else a mock dry run" in text
    for code in ("0 done", "5 partial", "3 blocked", "4 invalid input", "2 setup problem"):
        assert code in text, (slug, code)


@pytest.mark.parametrize("slug", SLUGS)
def test_skill_example_equals_the_repo_example(slug):
    asset = json.loads((SKILLS / slug / "assets" / "example-input.json").read_text(encoding="utf-8"))
    example = json.loads((ROOT / "examples" / f"{slug}.json").read_text(encoding="utf-8"))
    assert asset == example == service.example_input(slug)["data"]
    clean, errors = registry.get(slug).validate(asset)
    assert errors == [], (slug, errors)


@pytest.mark.parametrize("slug", SLUGS)
def test_skill_prompts_match_the_method_prompts(slug):
    text, spec = (SKILLS / slug / "references" / "prompts.md").read_text(encoding="utf-8"), registry.get(slug).spec
    assert text.startswith(f"# Prompts: {spec.title}\n")
    llm_steps = [s for s in spec.steps if s.kind == "llm"]
    for st in llm_steps:
        assert f"## {st.name}: " in text, (slug, st.name)
        assert st.prompt.strip() in text, (slug, st.name)        # the exact prompt the app sends
    for feature in spec.excluded_features:
        assert feature[0].upper() + feature[1:] in text, (slug, feature)
    evidence = (SKILLS / slug / "references" / "evidence.md").read_text(encoding="utf-8")
    assert evidence.startswith(f"# Evidence: {spec.title}\n") and f"**Verdict:** {spec.verdict}." in evidence
    assert spec.video_url in evidence and "## Sources" in evidence
    assert (SKILLS / slug / "references" / "sota-2026.md").read_text(encoding="utf-8").strip()


@pytest.mark.parametrize("slug", SLUGS)
def test_playbook_is_served_from_the_skill_file(slug):
    r = service.get_playbook(slug)
    assert r["status"] == "ok" and r["data"] == {"slug": slug, "skill_md": skill(slug)}


STALE = [
    (r"angus[-_ ]methods", "old package name"),
    (r"angus_methods", "old module name"),
    (r"python3? -m angus", "old module command"),
    (r"ANGUS_[A-Z]", "old environment variable prefix"),
    (r"ANTHROPIC_API_KEY|OPENAI_API_KEY", "a cloud key is never the default path"),
    (r"--provider (anthropic|openai)", "cloud is opt-in; skills use the default provider"),
    (r"getem-app|\.zip\b", "the old zip packaging"),
    (r"pip install angus", "old install command"),
    (r"\b29 (self-contained )?skills\b|\b29 methods\b", "there are 30"),
]


@pytest.mark.parametrize("pattern,why", STALE, ids=[w for _, w in STALE])
def test_no_stale_wording_in_any_skill_file(pattern, why):
    rx = re.compile(pattern, re.I if "angus" in pattern and "ANGUS_" not in pattern else 0)
    hits = []
    for p in md_files():
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if rx.search(line):
                hits.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:120]}")
    assert hits == [], why


def test_every_getem_command_in_a_skill_is_a_real_subcommand():
    real = {"list", "describe", "example", "run", "watch", "history", "signals", "outcome", "approve", "serve", "mcp",
            "doctor", "recheck"}
    used = set()
    for p in md_files():
        text = p.read_text(encoding="utf-8")
        used |= set(re.findall(r"(?:^|['`(]|\s)getem ([a-z]+)(?= |$)", text, re.M)) - {"app", "automates", "does", "reads",
                                                                                        "never", "skills", "in", "s"}
    assert used and used <= real, used - real


def test_skills_readme_lists_all_30_with_the_method_verdict_and_risk():
    text = (SKILLS / "README.md").read_text(encoding="utf-8")
    assert "30 self-contained skills" in text and "getem" in text and "Ollama" in text
    rows = re.findall(r"^\| `([a-z0-9-]+)` \| (.+?) \| ([^|]+?) \| (low|medium|high) \|$", text, re.M)
    assert [r[0] for r in rows] == sorted(SLUGS) and len(rows) == 30
    for slug, title, verdict, risk in rows:
        spec = registry.get(slug).spec
        assert (title, verdict, risk) == (spec.title, spec.verdict, spec.risk_level), slug


# -- #30 specifics ---------------------------------------------------------------------------

def test_radar_skill_hard_rules():
    text = skill(RADAR)
    rules = text.split("## Hard rules", 1)[1].split("\n## ", 1)[0]
    for needle in ("Never contact anyone yourself", "No cold pretext emails to trade shops",
                   "how many people have recently tried to buy you", "Do not unmask", "redacts the registrant",
                   "Not financial or investment advice", "acknowledge_not_advice", "Scores are computed in code",
                   "buy or sell recommendations", "Never invent"):
        assert needle in rules, needle
    desc = frontmatter(text)["description"]
    assert "Use when" in desc and "Not for: contacting anyone" in desc and len(desc) <= 1024


def test_radar_skill_commands_and_outputs_are_the_real_ones():
    text = skill(RADAR)
    for cmd in ("getem example pe-rollup-radar > in.json", "getem run pe-rollup-radar -i in.json --offline --out out/",
                "getem watch pe-rollup-radar --offline", "getem history pe-rollup-radar --weeks 8",
                "getem signals pe-rollup-radar --format csv", "getem outcome <signal_id> confirmed",
                "getem watch pe-rollup-radar -i in.json --save", "--every 24", "GETEM_CONTACT"):
        assert cmd in text, cmd
    assert ", ".join(service.SIGNAL_CSV_COLUMNS) in text            # the CSV columns named are the real ones
    for near in ("not .com", "spam pattern", "suffix before the trade", "inside another word", "no trade", "no suffix"):
        assert near in text, near


def test_radar_skill_scoring_table_matches_the_code():
    from getem.methods import _rollup as R
    text = skill(RADAR)
    rows = dict(re.findall(r"^\| ([^|]+?) \| ([+\-/ 0-9]+?) \|$", text, re.M))

    def pts(label_part):
        [value] = [v for k, v in rows.items() if label_part in k]
        return [int(x) for x in value.replace(" ", "").split("/")]
    assert pts("(base)") == [R.BASE_POINTS]
    assert pts("Name shape") == [R.POINTS["platform_shape"], R.POINTS["shop_shape"]]
    assert pts("Registered within") == [R.POINTS["registered_recent"], R.POINTS["registered_old"]]
    assert pts("no record of the name") == [R.POINTS["rdap_not_found"]]
    assert pts("brand-protection registrar") == [R.POINTS["corporate_registrar"]]
    assert pts("Site is live") == [R.POINTS["site_live"], R.POINTS["site_parked"]]
    assert pts("TLS certificate") == [R.POINTS["certificate_issued"]]
    assert pts("matched by the full name") == [R.POINTS["form_d_name"], R.POINTS["form_d_initials"]]
    assert pts("found nothing") == [R.POINTS["form_d_none"]]
    assert pts("offering is") == [R.POINTS["form_d_large"]]
    assert pts("supplied by the user") == [R.POINTS["pe_signals"]]
    assert len(rows) == 11 == len(R.POINTS) - 4 + 1     # fourteen point entries, four rows hold a pair, plus the base
    assert f"at most +{R.SHAPE_CAP} / -{R.SHAPE_CAP}" in text and f"top band ({R.TOP_BAND}-10)" in text
    assert f"within {R.RECENT_DAYS} days" in text and f"more than {R.OLD_DAYS} days" in text
    assert f"${R.FORM_D_LARGE_USD:,}" in text and "Start at 3" in text and "clamp to 1-10" in text
    for word in R.DEFAULT_SUFFIXES:
        assert word in text


# -- secret scan -------------------------------------------------------------------------------

SCAN = ROOT / "scripts" / "secret_scan.sh"
needs_bash = pytest.mark.skipif(shutil.which("bash") is None or shutil.which("grep") is None,
                                reason="bash or grep is not available")


def scan(folder=None):
    args = ["bash", str(SCAN)] + ([str(folder)] if folder else [])
    return subprocess.run(args, capture_output=True, text=True, timeout=120)


@needs_bash
def test_secret_scan_script_does_not_match_itself():
    assert SCAN.is_file()
    work = SCAN.read_text(encoding="utf-8")
    assert "--exclude-dir=.venv" in work and "--exclude-dir=.git" in work and "'.env*'" in work


@needs_bash
def test_secret_scan_finds_planted_secrets_and_env_files(tmp_path):
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "notes.txt").write_text("nothing to see\nexport GETEM_CONTACT=\"Jane Roe jane@example.com\"\n", encoding="utf-8")
    (clean / "env.example").write_text("GETEM_CHANGEDETECTION_KEY=\n", encoding="utf-8")
    r = scan(clean)
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")
    planted = {  # built in pieces so this test file stays clean
        "anthropic.txt": "key = " + "sk-" + "ant-" + "api03-" + "a1B2c3D4e5F6",
        "openai.txt": "s" + "k-" + "A1b2C3d4" * 4,
        "github.txt": "gh" + "p_" + "A1b2C3d4" * 3,
        "pat.txt": "github_" + "pat_" + "11ABCDEFG0",
        "aws.txt": "AKI" + "A" + "ABCDEFGH12345678",
        "key.pem": "-----BEGIN RSA " + "PRIVATE KEY-----",
    }
    for name, text in planted.items():
        dirty = tmp_path / ("dirty-" + name)
        dirty.mkdir()
        (dirty / "sub").mkdir()
        (dirty / "sub" / name).write_text(text + "\n", encoding="utf-8")
        r = scan(dirty)
        assert r.returncode == 1 and f"./sub/{name}:1:" in r.stdout, name
    # excluded folders are skipped
    hidden = tmp_path / "hidden"
    (hidden / ".venv").mkdir(parents=True)
    (hidden / ".git").mkdir()
    (hidden / ".venv" / "x.txt").write_text(planted["github.txt"], encoding="utf-8")
    (hidden / ".git" / "x.txt").write_text(planted["aws.txt"], encoding="utf-8")
    assert scan(hidden).returncode == 0
    # .env files are findings even when they are empty
    for name in (".env", ".env.local", ".envrc"):
        envdir = tmp_path / ("env-" + name.strip("."))
        (envdir / "deep").mkdir(parents=True)
        (envdir / "deep" / name).write_text("", encoding="utf-8")
        r = scan(envdir)
        assert r.returncode == 1 and r.stdout.strip() == f"./deep/{name}", name


@needs_bash
def test_repository_passes_the_secret_scan():
    r = scan()
    assert r.stdout == "" and r.returncode == 0, f"secret scan findings:\n{r.stdout}{r.stderr}"
