# getem — start here

getem is Bobby's local-first opportunity radar. Its flagship is the **Roll-Up Radar**
(`pe-rollup-radar`): a daily scan of newly registered `.com` names for the start of a
private-equity roll-up of a local trade, checked against public records and scored 1-10 in
code. The same engine holds 29 earlier research methods, a CLI, a local web UI, a loopback
HTTP API and an MCP server. The full guide is [README.md](README.md).

## From zero to a daily radar

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                         # offline test suite
export GETEM_CONTACT="Your Name you@example.com"  # the SEC asks for it; sent to sec.gov only
getem doctor                                      # leads with the radar's readiness
getem watch pe-rollup-radar --offline             # a look first: the bundled SAMPLE DATA, no network
getem watch pe-rollup-radar                       # the first live run (catches up missed days)
getem recheck pe-rollup-radar                     # Form D filed since each name was first seen
getem watch pe-rollup-radar --gaps                # every feed day: captured, or a gap and why
getem serve                                       # web UI on 127.0.0.1:8765: open the one-time login link it prints
```

Then schedule the daily job: **[docs/DAILY_RUN.md](docs/DAILY_RUN.md)** has the whole path
for a non-developer, copy-paste cron / systemd / launchd units, and the checklist for the
first live run. No key and no AI model are needed for the radar. With
[Ollama](https://ollama.com) running (`ollama serve`, `ollama pull qwen3`) the optional
summary paragraph is real text; without it that one paragraph is a placeholder and says so.

Nothing in getem has run against the live sources yet (they were blocked in the build
sandbox): the first live run is the real test.

## What's inside

| Path | What it is |
|---|---|
| `README.md` | The Roll-Up Radar and its daily run, every CLI command, web UI and login, API, MCP, settings, safety rails, limitations. |
| `docs/DAILY_RUN.md` | From a fresh machine to an unattended daily run, healthy vs unhealthy runs, backups, the first live run checklist. |
| `getem/` | The package: engine (`core/`), connectors, the 30 methods, Form D logic, the daily job, SQLite store, service layer, CLI, API, MCP server, web UI. |
| `integrations/schedule/` | The daily job script and cron, systemd and launchd units. |
| `skills/` | 30 Agent Skills (`skills/<slug>/SKILL.md` plus references and an example input). |
| `examples/` | One example input per method. |
| `fixtures/rollup-radar/` | Reel transcript, caption, trimmed metadata, a 198-line sample of the WhoisDS new-domain list, hand-written RDAP, EDGAR and Cert Spotter fixtures, and the labelled eval set (assembled from memory). |
| `integrations/` | Optional Docker Compose stack (changedetection.io, Activepieces) and webhook examples. |
| `scripts/` | `secret_scan.sh` (the repository secret scan) and `rollup_eval.py` (radar recall and false flags on the eval set). |
| `tests/` | The offline test suite. |
| `docs/CONTRACTS.md` | The shared data shapes, settings and service functions every surface builds on. |
| `docs/BUILD_REPORT.md` | What was built, what was fixed after review, what is still open, and the gate output. |
| `docs/INTEGRATIONS.md` | Optional connectors and hooks from the 43-repo report. |
| `docs/Angus_Sewell_Methods_Report.md` | The researched report on the 29 earlier methods: verdicts, caveats, sources. |
| `docs/Angus_Methods_SOTA_Brief.md` | How people implemented each method in 2025–2026, and the gaps. |
| `docs/Repo_Feasibility_Report.md` | Research on the 43 open-source repos from Corey Ganim's video, with feasibility verdicts. |
| `docs/Rollup_Radar_Reel_and_Proposal.md` | The "Roll-Up Radar" reel (method #30), checks on its free data sources, and the getem proposal. |
| `docs/reference/` | The v2 README, council review and generator that getem grew from. Reference only. |
| `docs/future/krypt_inspiration.md` | **Phase 2 reference only**: krypt.cc UI style and Krypt app ideas. Not built. |
| `CLAUDE_ORCHESTRATOR_PROMPT.md` | The master prompt this build followed. Its section 7 is the verification gate. |

Not included on purpose: virtualenvs, caches, secrets or `.env` files, raw video/audio/frames, the Krypt repos, and a licence (not chosen yet).

## Ground rules

- **No paid APIs.** The radar needs no model at all; elsewhere the default is local Ollama, then the offline mock. Cloud providers are opt-in and never required.
- **Phase 1** (built): all 30 methods and skills, a shared SQLite store, one service layer, the CLI, a localhost web UI with a login link, a loopback API with webhooks, an MCP server, and the daily radar job with catch-up, gap ledger, archive, replay and Form D re-check.
- **Phase 2** (not started): the krypt.cc UI style and Krypt app facets.
- All safety rails stay on. getem never sends anything; outreach text is a draft that waits for approval; cold pretexting emails to trade shops are not built; registrants are never unmasked.
- Nothing is committed or pushed for you. You decide when.
