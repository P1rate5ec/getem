# getem starter pack — start here

This pack holds everything built and researched so far for **getem**, Bobby's opportunity-radar workbench, plus a ready-to-paste prompt that has Claude build it into one working product.

## What's inside

| Path | What it is |
|---|---|
| `CLAUDE_ORCHESTRATOR_PROMPT.md` | The master prompt. Give this to Claude to start the build. |
| `app/` | **angus-methods v2**, the working engine: 29 methods as plug-in tools, 13 free data connectors, fail-closed compliance checks (CASL/GDPR consent, anti-deception), 122 offline tests, and the council review that shaped v2. |
| `skills/` | The 29 matching Agent Skills (`skills/<slug>/SKILL.md` plus references and example inputs). |
| `docs/Angus_Sewell_Methods_Report.md` | The researched report on Angus Sewell's 29 methods: verdicts, caveats, sources. |
| `docs/Angus_Methods_SOTA_Brief.md` | How people implemented each method in 2025–2026, and the gaps. |
| `docs/Repo_Feasibility_Report.md` | Research on the 43 open-source repos from Corey Ganim's video, with feasibility verdicts. |
| `docs/Rollup_Radar_Reel_and_Proposal.md` | The "Roll-Up Radar" reel (method #30), checks on its free data sources, and the getem proposal. |
| `docs/future/krypt_inspiration.md` | **Phase 2 reference only**: krypt.cc UI style and Krypt app ideas. Not part of Phase 1. |
| `fixtures/rollup-radar/` | Reel transcript, caption, trimmed metadata, and a 198-line sample of the WhoisDS new-domain list for offline tests. |

Not included on purpose: virtualenvs, caches, git folders, secrets or `.env` files, raw video/audio/frames, and the large cloned Krypt repos.

## How to use it

1. Unzip and copy the contents into the `getem` repo:
   ```bash
   unzip getem-starter-pack.zip
   git clone https://github.com/DreadpiratePickles/getem.git   # or use your existing clone
   cp -R getem-starter/. getem/
   cd getem
   ```
2. (Optional) Check the engine as it stands:
   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   pip install -e "./app[dev]"
   pytest -q app/tests        # expect 122 passed (app/skills/ is a copy of skills/)
   ```
3. Start Claude Code in the `getem` folder and paste the full contents of `CLAUDE_ORCHESTRATOR_PROMPT.md`:
   ```bash
   claude
   ```
   Then paste the prompt (or tell Claude: "Read CLAUDE_ORCHESTRATOR_PROMPT.md and follow it exactly").
4. Claude acts as the Lead Orchestrator: it inspects the files, writes shared data contracts, runs the workstreams (in parallel if subagents are enabled), integrates them, and runs the verification gate before calling it done.

## Ground rules baked into the prompt

- **No paid APIs.** The product defaults to local Ollama, then falls back to the offline mock mode. Cloud keys are optional and never required.
- **Phase 1** makes all 30 methods and skills work (the 29 Angus methods plus Roll-Up Radar), with a shared SQLite store, one service layer, a CLI, a localhost web UI, a loopback API and an MCP server.
- **Phase 2** (later) adds the krypt.cc UI style and Krypt app facets.
- All safety rails stay on, and cold pretexting emails to trade shops are never automated.
