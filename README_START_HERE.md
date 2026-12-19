# getem — start here

getem is Bobby's local-first opportunity-radar workbench: 30 research methods on one engine,
with a CLI, a local web UI, a loopback HTTP API and an MCP server. Phase 1 is built in this
repository. The full guide is [README.md](README.md).

## Try it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                   # offline test suite
getem doctor                                # providers, store, connectors, extras, spec lint
getem list                                  # 30 methods
getem run pe-rollup-radar -i examples/pe-rollup-radar.json --offline --provider mock
getem watch pe-rollup-radar --offline       # one stored radar run
getem history pe-rollup-radar               # runs, signals, trades by week
getem serve                                 # web UI and API on http://127.0.0.1:8765/
```

No key is needed. With [Ollama](https://ollama.com) running (`ollama serve`, `ollama pull qwen3`)
the model sections are real; without it getem does a mock dry run and says so.

## What's inside

| Path | What it is |
|---|---|
| `README.md` | Install, Ollama setup, every CLI command, the Roll-Up Radar walkthrough, web UI, API, MCP, settings, safety rails, limitations. |
| `getem/` | The package: engine (`core/`), connectors, the 30 methods, SQLite store, service layer, CLI, API, MCP server, web UI. |
| `skills/` | 30 Agent Skills (`skills/<slug>/SKILL.md` plus references and an example input). |
| `examples/` | One example input per method. |
| `fixtures/rollup-radar/` | Reel transcript, caption, trimmed metadata, a 198-line sample of the WhoisDS new-domain list, and hand-written RDAP, EDGAR and Cert Spotter fixtures for offline tests. |
| `integrations/` | Optional Docker Compose stack (changedetection.io, Activepieces) and webhook examples. |
| `scripts/secret_scan.sh` | The repository secret scan. |
| `tests/` | The offline test suite. |
| `docs/CONTRACTS.md` | The shared data shapes, settings and service functions every surface builds on. |
| `docs/INTEGRATIONS.md` | Optional connectors and hooks from the 43-repo report. |
| `docs/Angus_Sewell_Methods_Report.md` | The researched report on Angus Sewell's 29 methods: verdicts, caveats, sources. |
| `docs/Angus_Methods_SOTA_Brief.md` | How people implemented each method in 2025–2026, and the gaps. |
| `docs/Repo_Feasibility_Report.md` | Research on the 43 open-source repos from Corey Ganim's video, with feasibility verdicts. |
| `docs/Rollup_Radar_Reel_and_Proposal.md` | The "Roll-Up Radar" reel (method #30), checks on its free data sources, and the getem proposal. |
| `docs/reference/` | The angus-methods v2 README, council review and generator that getem grew from. Reference only. |
| `docs/future/krypt_inspiration.md` | **Phase 2 reference only**: krypt.cc UI style and Krypt app ideas. Not built. |
| `CLAUDE_ORCHESTRATOR_PROMPT.md` | The master prompt this build followed. Its section 7 is the verification gate. |

Not included on purpose: virtualenvs, caches, secrets or `.env` files, raw video/audio/frames, and the Krypt repos.

## Ground rules

- **No paid APIs.** The default is local Ollama, then the offline mock. Cloud providers are opt-in and never required.
- **Phase 1** (built): all 30 methods and skills, a shared SQLite store, one service layer, the CLI, a localhost web UI, a loopback API with webhooks, and an MCP server.
- **Phase 2** (not started): the krypt.cc UI style and Krypt app facets.
- All safety rails stay on. getem never sends anything; outreach text is a draft that waits for approval; cold pretexting emails to trade shops are not built.
- Nothing is committed or pushed for you. You decide when.
