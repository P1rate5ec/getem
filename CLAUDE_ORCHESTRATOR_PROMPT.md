# getem — Master Orchestrator Prompt (Phase 1)

> Paste this whole file into Claude Code (or any multi-agent orchestrator) from the root of the unzipped
> `getem-starter/` folder, or from the root of the `DreadpiratePickles/getem` repo after copying the starter
> pack contents into it. Phase 1 = make every function we have built and researched work perfectly as one
> product called **getem**. The krypt.cc UI and Krypt app facets are **Phase 2** and must NOT be built now.

---

## 1. Role and operating mode

You are the **Lead Orchestrator** for building **getem**, a local-first "opportunity radar" workbench.
Your job is to turn the staged research and code in this folder into one rock-solid, tested, working product.

Work in this order:

1. **Inspect.** Read every file in the map in section 2 (skim long docs, read code closely). Do not start coding before you understand the v2 pipeline.
2. **Baseline.** Create a venv, `pip install -e "./app[dev]"` and run the existing test suite in `app/`. Record the baseline (expected: **122 passing**; `app/skills/` is a copy of the top-level `skills/`, included so the skills-completeness test runs. The finished product keeps one `skills/` folder at the repo root).
3. **Contracts first.** Before dispatching any worker, write `docs/CONTRACTS.md` defining the shared data contracts in section 4. Every worker builds against these contracts. Do not let workers invent their own.
4. **Dispatch parallel workstreams** (section 6). Use subagents / agent teams if they are enabled, giving each worker its brief, the contracts, and its owned file paths. If subagents are not available, execute the workstreams yourself in the dependency order given in section 6.
5. **Integrate.** Merge the workstreams, resolve conflicts against the contracts, and make the whole thing run end to end.
6. **Verification gate.** Run every command in section 7. Nothing is "done" until all of them pass. Fix and re-run until they do.
7. **Report.** Write `docs/BUILD_REPORT.md`: what was built, test counts, command outputs of the gate, known limitations, and what is left for Phase 2.

Operating rules:
- **No paid APIs.** Never call Anthropic, OpenAI or any paid cloud API during the build or in tests. Do not read or require `ANTHROPIC_API_KEY`. Tests must run fully offline. The product's default model is local Ollama, with mock as the fallback.
- **Keep the core dependency-free.** Python 3.10+, standard library only for the core. pytest is the only dev dependency. Optional integrations are pip extras or separate Docker services.
- **Be honest.** Do not claim something works unless you ran it. If a live source cannot be reached, say so and rely on offline fixtures. Missing data is shown as missing ("—" / `null`), never invented.
- **Do not weaken safety rails** to make tests pass.
- **Do not push, publish, or send anything** anywhere. Work locally; the user decides when to commit or push.

## 2. File map of the starter pack

```
getem-starter/
├── CLAUDE_ORCHESTRATOR_PROMPT.md      ← this file
├── README_START_HERE.md               ← short guide for the human
├── app/                               ← angus-methods v2, the engine to evolve into getem
│   ├── README.md                      ← how v2 works: pipeline, providers, connectors, exit codes, safety rails
│   ├── COUNCIL_REVIEW.md              ← LLM-council review of v1: what was broken and what v2 fixed
│   ├── pyproject.toml                 ← package "angus-methods" 0.2.0, CLI "angus-methods"
│   ├── report_data.json               ← structured per-method data from the Angus report (verdicts, caveats, sources)
│   ├── angus_methods/
│   │   ├── __init__.py, __main__.py
│   │   ├── cli.py                     ← list / describe / example / run / doctor
│   │   ├── analyzers.py               ← deterministic analyzers registry (@analyzer)
│   │   ├── connectors/__init__.py     ← 13 free connectors registry (@connector)
│   │   ├── core/                      ← spec, schema, http (retry/cache), llm (providers), compliance,
│   │   │                                 pipeline, report, registry, base
│   │   ├── tools/                     ← m01_…py … m29_…py (29 generated tools + hooks)
│   │   └── examples/                  ← bundled example inputs
│   ├── examples/                      ← 29 example input JSON files
│   ├── tests/                         ← conftest.py, test_core.py, test_v2.py (offline; fake HTTP servers)
│   ├── skills/                        ← copy of top-level skills/ so the app's skills test runs
│   ├── tools_gen/                     ← generator (build.py, v2_patches.py, methods_a/b/c.py, helpers.py)
│   │                                     + a copy of the SOTA brief
│   ├── council/                       ← raw council review transcripts (reference only)
│   └── e2e/                           ← sample end-to-end run outputs (reference only)
├── skills/                            ← 29 Agent Skills: skills/<slug>/SKILL.md + references/ + assets/
│   └── README.md                      ← index with verdict and risk per skill
├── docs/
│   ├── Angus_Sewell_Methods_Report.md       ← source of truth for the 29 methods (verdicts, research, risks)
│   ├── Angus_Methods_SOTA_Brief.md          ← 2025–2026 state of the art per method, gaps
│   ├── Repo_Feasibility_Report.md           ← the 43 open-source repos: licences, tests, verdicts
│   ├── Rollup_Radar_Reel_and_Proposal.md    ← the "Roll-Up Radar" reel, data-source checks, getem proposal
│   └── future/
│       └── krypt_inspiration.md             ← PHASE 2 ONLY: krypt.cc UI style and Krypt app facet ideas
└── fixtures/rollup-radar/
    ├── reel_transcript.txt                  ← local Whisper transcript of the reel
    ├── reel_caption.txt                     ← reel caption
    ├── reel_metadata.json                   ← trimmed public metadata (CDN media URLs removed)
    └── nrd-2026-12-17-sample.txt            ← 198-line sample of the WhoisDS newly-registered-domain list
                                               for 2026-12-17, includes fremontelectriciangroup.com and
                                               unitedcapital-window.com
```

## 3. Product context (what we are combining)

- **The methods engine (angus-methods v2)** is the backbone. Each method is a `ToolSpec`: typed inputs, steps, compliance checks and report metadata. The Runner does: validate → fail-closed compliance → gather (input, hooks, free connectors, else *missing*) → deterministic analyzers → fenced LLM steps → output scan → Markdown/JSON report. Exit codes: 0 ok, 1 step error, 2 usage, 3 blocked by compliance, 4 invalid input, 5 partial.
- **The 29 Angus Sewell methods** each have a tool and a skill. Verdicts and risks come from `docs/Angus_Sewell_Methods_Report.md`.
- **The Roll-Up Radar reel** (Angus, 2026-12-17) becomes **method #30 `pe-rollup-radar`**, the flagship: pull the daily newly-registered-domain list, keep .com names that pair a local trade with group/partners/holdings/alliance/brands, check RDAP registration and site status, match SEC Form D filings, score 1–10, and track which trades show up week over week. Its on-screen prompt ends with "Never contact anyone yourself."
- **The 43-repo feasibility report** supplies optional integrations: Scrapling, Docling, changedetection.io, Activepieces, WhisperX, Impeccable. Some repos are excluded (see 5.5).
- **krypt.cc** inspired the "one engine, many surfaces" architecture (CLI, web UI, MCP, HTTP API, scheduler all calling one service layer). The visual style and Krypt apps are Phase 2.

## 4. Shared data contracts (write these into docs/CONTRACTS.md first)

Define, at minimum:
- **Run record:** `run_id`, `method`, `status` (ok | partial | blocked | invalid | error), `exit_code`, `provider`, `offline`/`dry_run`, `started_at`, `finished_at`, `input` (JSON), `result` (the existing schema_version 2 JSON), `report_md`.
- **Signal** (radar feeds, esp. #30): `signal_id`, `method`, `kind` (e.g. `domain`), `key` (e.g. the domain), `trade`, `score` (1–10), `reasons` (list of {factor, points, detail}), `evidence` (list of evidence refs), `first_seen`, `last_seen`, `outcome` (pending | confirmed | false).
- **Evidence / provenance:** every fetched fact carries `source` (connector name), `source_url`, `retrieved_at`.
- **Trade weekly counts:** `trade`, `iso_week`, `count`.
- **Approval:** `approval_id`, `kind`, `payload`, `status` (pending | approved | rejected | expired), `created_at`, `expires_at`. Anything outbound is a draft that waits here.
- **Service result envelope** returned by every `getem.service` call: `{ok, status, exit_code, data, errors, warnings}`. CLI, web UI, HTTP API, MCP and scheduler all return/render this same shape.
- **Settings:** data dir (`GETEM_HOME`, default `~/.local/share/getem`), DB path, provider selection, per-host network switches.

## 5. Core product spec — Phase 1

### 5.1 Rename and evolve the engine
- Move `app/angus_methods` to a top-level `getem/` package; `pyproject.toml` name `getem`, console script `getem`; keep `python -m getem`.
- Rename `tools/` to `methods/` if convenient, but keep the plugin registry and `ANGUS_METHODS_PLUGIN_PATH` behaviour (accept `GETEM_PLUGIN_PATH`, keep the old name as an alias).
- Rename env vars from `ANGUS_*` to `GETEM_*` with the old names still accepted. Rename cache dir to `getem`.
- All 122 existing tests must still pass after the rename (update imports/names only).
- Target layout:
```
getem/
  core/         pipeline, spec, schema, http, llm, compliance, report, registry
  connectors/   13 from v2 + nrd_feed, rdap_lookup, edgar_form_d, cert_transparency,
                scrapling_fetch*, docling_parse*   (*optional extras)
  methods/      30 method modules + analyzers
  store.py      SQLite schema, migrations, queries
  service.py    the single command layer used by every surface
  watch.py      scheduled/daily radar runs
  approvals.py  draft queue for anything outbound
  api.py        loopback HTTP JSON API + webhooks (+ serves the web UI)
  mcp_server.py stdio MCP server
  web/          templates/ + static/ (kept separate from service.py)
  cli.py        list describe example run watch history approve serve mcp doctor
skills/  examples/  tests/  fixtures/  docs/  integrations/
```

### 5.2 LLM providers
- `auto` (default): use **local Ollama** at `http://localhost:11434/v1` if a quick reachability probe (short timeout, e.g. `GET /api/tags`) succeeds; otherwise **mock**. Do **not** auto-select a cloud provider just because a key is present.
- Cloud providers (Anthropic, OpenAI-compatible remote) stay available only when explicitly requested (`--provider anthropic` / `openai` or `GETEM_ALLOW_CLOUD=1`). Never required.
- Default Ollama model: `GETEM_MODEL` or `qwen3` (configurable). Mock output keeps the DRY RUN banner.
- Deterministic logic (filters, scoring, arithmetic) never depends on an LLM.

### 5.3 Shared store and service layer
- `getem/store.py`: SQLite (stdlib `sqlite3`), versioned schema, tables for runs, signals, evidence, trade_weekly, approvals, outcomes, audit_log, and settings. Append-only runs.
- `getem/service.py`: functions such as `list_methods`, `describe_method`, `example_input`, `run_method`, `history`, `watch`, `doctor`, `list_approvals`, `decide_approval`. Each validates input and calls the existing pipeline; none re-implements it. Persist every run.
- CLI, `getem serve` (web UI + API), webhooks and `getem mcp` must all call `service.py`. Add a test that proves the same input gives the same status/result through each surface.

### 5.4 All 30 methods and 30 skills
- Port all 29 Angus methods and skills unchanged in behaviour; update names/commands from `angus-methods` to `getem`.
- Build **#30 `pe-rollup-radar`**:
  - `nrd_feed`: WhoisDS daily newly-registered-domain list (zip of a text file). Support `--offline` with a local file; use `fixtures/rollup-radar/nrd-2026-12-17-sample.txt`. Cache downloads; be polite (one fetch per day).
  - Filter in code: `.com` only; a trade keyword (roofing/roofer, garage, hvac, plumbing/plumber, pest, landscaping, fencing, pool, auto glass, dental, vet, electric/electrician, window, door, …; configurable list) **plus** group/partners/holdings/alliance/brands; drop parked/spam patterns. Record "why not flagged" reasons for near misses.
  - `rdap_lookup`: RDAP (e.g. `rdap.verisign.com` for .com) → registration date, registrar. Registrant identity is redacted; never try to unmask it.
  - Site liveness: simple HTTP GET/HEAD with timeout; record status. Optional `cert_transparency` (Cert Spotter) for newly issued certificates.
  - `edgar_form_d`: SEC EDGAR full-text search for Form D in the last 12 months by name or initials (e.g. "GGG I LLC" for Guild Garage Group). Send a compliant User-Agent with a real contact from `GETEM_CONTACT` (name + email) and **avoid the words "contact" and "github"** in the UA, which triggered SEC 403 "undeclared automated tool" in testing. Rate-limit politely.
  - **Deterministic 1–10 score in code**, with a transparent list of per-signal reasons (e.g. trade+suffix match, recently registered, site live/parked, matching Form D amount/date, PE/IB signals only if supplied as evidence). Works with zero LLM; an LLM may only add a summary.
  - SQLite week-over-week trade counts; `getem watch pe-rollup-radar` runs the daily radar and stores results; `getem history pe-rollup-radar [--weeks N]` prints runs, top signals and the trade trend.
  - Outputs: table + Markdown, JSON, CSV.
  - `examples/pe-rollup-radar.json` (offline fixture input) and `skills/pe-rollup-radar/SKILL.md` in the same format as the other 29 skills.
  - Not-financial-advice acknowledgement required (like #2 `jet-tracking-ma-signals`).

### 5.5 Integrations from the 43-repo report
- **Scrapling** → `scrapling_fetch` connector; **Docling** → `docling_parse` connector (PDF/Office → Markdown). Declare as optional extras in `pyproject.toml` (`[project.optional-dependencies] fetch = ["scrapling"]`, `docs = ["docling"]`, `all = [...]`). If not installed, fall back to the stdlib fetcher / a clear "Docling not installed" missing-evidence note. Respect robots.txt and site terms.
- `integrations/docker-compose.yml` for **changedetection.io** and **Activepieces**, bound to 127.0.0.1, with a short `integrations/README.md`. Optional `changedetection_diff` connector that talks to the local changedetection.io API when configured.
- Document optional hooks for **WhisperX** (transcription for clip/content methods) and **Impeccable** (site audit for outreach methods) in `docs/INTEGRATIONS.md`; no hard dependency.
- Webhook examples for n8n / Activepieces calling the loopback API.
- **Exclude:** licence traps (Dify, Invoice Ninja, Typebot, Voice Studio) and privacy-risky trackers (Traccar, Frigate, and staff monitoring like ActivityWatch). Do not vendor or depend on them.

### 5.6 Surfaces
- **CLI:** `getem list`, `describe`, `example`, `run`, `watch`, `history`, `approve`, `serve`, `mcp`, `doctor`. `getem list` shows 30 methods.
- **Local web UI (`getem serve`):** stdlib `http.server`, **127.0.0.1 only**. Phase 1 pages: method catalog (30, with verdict/risk badges), method run page (form from schema, example loader, dry-run/offline toggle, report view), runs & history, Roll-Up Radar feed + trade trend, approvals, doctor. Plain, clean CSS; no Node build.
- **Loopback HTTP JSON API:** `/api/methods`, `/api/run`, `/api/history`, `/api/signals`, `/api/health`, plus `/webhook/<method>` for n8n/Activepieces. Bearer token required for non-GET calls (generated locally on first start, stored in `GETEM_HOME`, never committed); Host/Origin checks against DNS-rebinding.
- **`getem mcp`:** stdio MCP server (JSON-RPC 2.0, stdlib) supporting `initialize`, `tools/list`, `tools/call` with tools such as `list_methods`, `describe_method`, `get_playbook`, `run_method` (dry-run by default), `history`, `search_signals`. Nothing that contacts people is exposed as an auto-action.

### 5.7 Phase 2 readiness (Krypt later — do not implement)
- Keep `getem/web/templates` and `getem/web/static` separate from `getem/service.py`; templates call service functions only through the API/JSON, never touch the DB directly.
- Keep sidebar/facet routing modular (a single nav/facet registry) so the krypt.cc dark-mode UI and standalone Krypt app facets described in `docs/future/krypt_inspiration.md` can be dropped in without touching backend logic.
- Do not copy Krypt code, and do not build Markets/Media facets or a launcher now.

### 5.8 Non-negotiable safety and compliance
- Keep all v2 fail-closed checks: unknown, crashing or unevaluable checks count as BLOCK.
- CASL and GDPR consent gating per record (basis, date, expiry, unsubscribes, blocked sources). Code-added unsubscribe footer and sender identification.
- Anti-deception / impersonation blocks (fake reviews, pretexting, posing as a customer or mystery shopper, burner accounts), including Unicode normalisation.
- Prompt-injection fencing of all user and connector data; output scanning after generation; deterministic disclaimers/footers.
- Not-financial-advice acknowledgements on **#2 `jet-tracking-ma-signals`** and **#30 `pe-rollup-radar`**; scan outputs for buy/sell directives.
- **Never automate cold pretexting emails to trade shops** (the reel's "email shops asking how many people tried to buy you"). At most, research notes; any outreach is a draft that waits in approvals and still needs consent.
- Local-first: no telemetry; UI/API on 127.0.0.1 only; logs scrubbed of secrets.

## 6. Parallel workstreams

Give each worker `docs/CONTRACTS.md` and its owned paths. Workers must not edit another worker's paths; shared files (`pyproject.toml`, `cli.py`) are edited only by the orchestrator or Worker 1.

| # | Workstream | Owns | Depends on |
|---|---|---|---|
| 1 | **Core engine, SQLite, CLI** | `getem/core/`, `getem/store.py`, `getem/service.py`, `getem/cli.py`, `getem/watch.py`, `getem/approvals.py`, provider auto-selection (Ollama → mock), rename to getem, port of the 29 methods | contracts |
| 2 | **Flagship #30 Roll-Up Radar + connectors** | `getem/methods/m30_pe_rollup_radar.py`, `nrd_feed`, `rdap_lookup`, `edgar_form_d`, `cert_transparency`, scoring analyzer, trade weekly tracking, `examples/pe-rollup-radar.json`, roll-up fixtures + offline tests | contracts; registers through Worker 1's registry |
| 3 | **43-repo optional connectors & Docker integrations** | `scrapling_fetch`, `docling_parse`, `changedetection_diff`, extras in `pyproject.toml` (coordinate), `integrations/`, `docs/INTEGRATIONS.md` | contracts |
| 4 | **Localhost web UI + loopback API + MCP server** | `getem/web/`, `getem/api.py`, `getem/mcp_server.py`, `serve`/`mcp` command wiring via service layer | contracts; service layer interface from Worker 1 (stub it until ready) |
| 5 | **30 skills + compliance audit + full offline test suite** | `skills/` (update 29 for getem, write #30), compliance regression tests, cross-surface consistency tests, secret scan script, `README.md` | contracts; final integration |

Dependency order without subagents: contracts → 1 → 2 and 3 → 4 → 5 → integration → verification gate.

Each worker must: add offline tests for its work, keep the stdlib-only rule, report what it ran and the results, and list anything it could not verify.

## 7. Definition of done and verification gate

All of these must pass from a clean checkout, offline, with no API keys set:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                   # 100% pass; count >= 122 plus new tests
getem doctor                                # providers (Ollama reachable? mock fallback), store, connectors, extras, spec lint
getem list                                  # shows 30 methods, including pe-rollup-radar
getem example pe-rollup-radar > /tmp/rr.json
getem run pe-rollup-radar -i examples/pe-rollup-radar.json --offline --provider mock   # exit 0 or 5 (partial), never a traceback
getem watch pe-rollup-radar --offline       # stores a daily radar run
getem history pe-rollup-radar               # shows runs, signals and week-over-week trade counts
for m in $(getem list --slugs); do getem run "$m" -i "examples/$m.json" --offline --provider mock; done   # every method runs; exit 0, 3 (expected block) or 5
getem serve --port 8765 &                   # then:
curl -fsS http://127.0.0.1:8765/            # UI loads
curl -fsS http://127.0.0.1:8765/api/health
curl -fsS http://127.0.0.1:8765/api/methods | python3 -c "import json,sys; d=json.load(sys.stdin); n=len(d['data'] if isinstance(d,dict) else d); assert n==30, n"
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"gate","version":"0"}}}' '{"jsonrpc":"2.0","method":"notifications/initialized"}' '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | getem mcp
# secret scan: must print nothing and find no .env files (patterns are split with '' so this file doesn't match itself)
grep -rInE 'sk-an''t-[A-Za-z0-9_-]{10,}|s''k-[A-Za-z0-9]{32,}|gh''p_[A-Za-z0-9]{20,}|github_p''at_|AKI''A[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KE''Y' --exclude-dir=.venv --exclude-dir=.git . ; find . -name '.env*' -not -path './.venv/*'
```

(If flag names differ, document the actual ones in `README.md` and `docs/BUILD_REPORT.md`.)

Also required:
- Compliance regression tests: CASL/GDPR consent blocks, deception blocks, NFA acknowledgement on #2 and #30, no automated outreach to trade shops.
- A test that CLI, web/API and MCP give the same result for the same input via `service.py`.
- Optional extras absent → graceful fallback, proven by a test.
- `README.md` for getem covering install, Ollama setup, CLI, UI, API, MCP, integrations and safety rails.
- `docs/BUILD_REPORT.md` with the gate outputs.

Only after every item passes may you declare Phase 1 done. Then list Phase 2 items (krypt.cc UI style, Krypt facets/launcher) without starting them.
