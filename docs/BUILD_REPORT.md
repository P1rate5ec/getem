# getem Phase 1 build report

Built 2026-12-19 from the starter pack (angus-methods v2 plus the research docs).
Everything below was run from a clean clone in a fresh virtualenv, offline for the
product (no API keys set, no Ollama running), on Python 3.13.

## Result

The verification gate in section 7 of `CLAUDE_ORCHESTRATOR_PROMPT.md` passes:

| Gate item | Result |
|---|---|
| `pytest -q` | 675 passed (baseline was 122) |
| `getem doctor` | exit 0; auto provider resolves to mock because Ollama is not running here |
| `getem list` | 30 methods, including `pe-rollup-radar` |
| `getem run pe-rollup-radar … --offline --provider mock` | exit 0, one signal stored |
| `getem watch pe-rollup-radar --offline` | exit 0, run stored |
| `getem history pe-rollup-radar` | runs, top signals, trade count for 2026-W51 |
| every method with its example | 29 exit 0; `content-format-arbitrage` exits 5 (partial, as in v2) |
| `getem serve` + curl `/`, `/api/health`, `/api/methods` | UI loads, health ok, 30 methods |
| `getem mcp` handshake | initialize + tools/list answer; the notification gets no reply |
| secret scan | clean, no `.env*` files |

## What was built

- **Engine.** `angus_methods` became the `getem` package (`getem/core`, `getem/methods`,
  `getem/connectors`, `getem/analyzers.py`). Every `GETEM_*` setting still accepts its
  `ANGUS_*` name, and `ANGUS_METHODS_PLUGIN_PATH` still works.
- **Providers.** `auto` is local Ollama if `GET /api/tags` answers, otherwise the mock
  dry run. A cloud key on its own never selects a cloud provider; that needs
  `--provider anthropic|openai` or `GETEM_ALLOW_CLOUD=1`.
- **Store** (`getem/store.py`). SQLite, schema v2: runs (append-only, enforced by
  triggers), signals, evidence, trade_weekly, approvals, outcomes, audit_log, settings.
- **Service layer** (`getem/service.py`). The one command layer. CLI, web UI, HTTP API,
  webhooks, MCP and `watch` all call it and return its envelope. A test runs the same
  input through all five surfaces and compares the results.
- **Method #30 Roll-Up Radar** (`pe-rollup-radar`). NRD feed, filter, RDAP, site status,
  Cert Spotter, SEC Form D search, a 1–10 score computed in code with reasons, weekly
  trade counts, table / Markdown / JSON / CSV output. Scoring table: see
  `skills/pe-rollup-radar/SKILL.md`.
- **Connectors.** 21: the 13 from v2, five for the radar, and `scrapling_fetch`,
  `docling_parse`, `changedetection_diff` (optional; they fall back or report missing
  evidence when the extra is not installed).
- **Integrations.** `integrations/docker-compose.yml` (changedetection.io, Activepieces,
  loopback only), webhook examples, `docs/INTEGRATIONS.md`.
- **Surfaces.** CLI (`list describe example run watch history signals outcome approve
  serve mcp doctor`), web UI and JSON API on 127.0.0.1, stdio MCP server with 8 tools.
- **Skills.** 30 Agent Skills; `skills/pe-rollup-radar/` is new.
- **Docs.** `README.md`, `docs/CONTRACTS.md`, `docs/INTEGRATIONS.md`, this report.

## Differences from the prompt, on purpose

- `test_provider_selection` was changed, not only renamed: v2 asserted that
  `ANTHROPIC_API_KEY` alone selects Anthropic, which section 5.2 forbids.
- `getem/analyzers.py` stays a top-level module instead of moving under `methods/`.
- Two extra commands: `getem signals` and `getem outcome`. `getem run` also takes
  `--dry-run` and `--format csv|envelope`.
- The generator (`tools_gen/`), council transcripts and sample runs moved to
  `docs/reference/`. The method modules are now the source of truth; the generator is
  kept for history and was not updated for the new layout.
- `unitedcapital-window.com` from the sample is reported as a near miss, not a signal:
  it has a trade word but none of group / partners / holdings / alliance / brands.

## Fixed during integration

Found by the new regression tests and fixed before the gate:

1. Analyzer output reached LLM prompts without the untrusted-data fence. All analyze
   steps are now fenced (this also covers the original 29 methods).
2. `REPLACE INTO runs` could overwrite a stored run. A second migration blocks it.
3. The deception normaliser missed Cyrillic/Greek look-alike letters, bidi and other
   invisible format characters, combining marks, the minus sign and the modifier
   apostrophe. It now folds them.
4. The reel's pretext email ("how many people tried to buy you") was not a blocked
   intent. It is now.
5. `local-business-site-outreach` and `referral-outreach` drafted outreach without
   queueing an approval. They are tagged `outreach` now, so all five outreach methods do.
6. CSV cells with a formula behind a leading tab or carriage return are neutralised.

## After the council review (2026-12-19)

The LLM council found that the documented daily job was not trustworthy. Fixed:

1. `getem watch pe-rollup-radar` no longer re-scans the bundled 2026-12-17 sample. With
   no saved watch input it follows the live feed (latest day, no pinned date, no
   stand-in file). `--offline` still uses the sample and now says "SAMPLE DATA". A saved
   input that pins `feed_date` is called out on every run.
2. A run whose feed failed is no longer `[ok]`. With the feed down nothing is scanned
   and the run ends partial (exit 5) with `LIVE FEED FAILED`. `getem run` with
   `source: auto` may still use a local file when the feed is down, but the step is
   `degraded` and the run is partial. RDAP, site check or SEC lookups that could not
   answer also make the run partial (`SOURCES DOWN`). Certificates stay optional.
3. A watch run that could not be saved exits 1, and `--every` survives a crashing run.
4. Each day's raw list is kept in `<GETEM_HOME>/feeds/nrd/` instead of the cache.

Tests: 684 pass (9 new in `tests/test_daily_job.py`). Still open from the review:
catch-up for missed days, the name filter, the score, Form D matching, and the rest.
A live run on a machine with open network access has still not been done.

## Known limitations

- **Live sources were not reachable from the build sandbox.** WhoisDS, Verisign RDAP,
  Cert Spotter and SEC EDGAR were blocked by the sandbox proxy. Their parsers are
  tested against hand-written fixtures shaped from the public documentation, not live
  captures. The WhoisDS download URL scheme
  (`…/newly-registered-domains/<base64("YYYY-MM-DD.zip")>/nrd`) should be confirmed on
  the first online run.
- **No real Ollama run.** Provider selection and a full run are tested against a fake
  loopback server only.
- **Docker stack not started.** The compose file passes `docker compose config`; it was
  not brought up. Image tags are pinned to the versions current on 2026-12-17.
- **Optional extras not installed.** Real Scrapling was tried once in a throwaway
  virtualenv against a loopback server; real Docling was not.
- **MCP** was driven by tests and the gate command, not by a desktop client.
- **Web UI** was checked in headless Chromium only. It is served from the package
  folder, so it needs a normal or editable install, not a zipped one.
- With the bearer token, `/api/run` accepts `provider: anthropic|openai` like the CLI
  does. The web UI and MCP are limited to auto, ollama and mock.
- Offline, the sample flags one name with score 3 (the base only), because every lookup
  is "not checked". Scores rise only with live or supplied evidence.

## Phase 2 (not started)

- krypt.cc dark-mode UI style on top of `getem/web` (the nav registry in
  `getem/web/facets.py` is the hook).
- Krypt app facets (Markets, Media) and the launcher from `docs/future/krypt_inspiration.md`.

## Gate output

```text
$ pip install -e ".[dev]"

[exit 0]

$ pytest -q
........................................................................ [ 96%]
...........................                                              [100%]
675 passed in 20.58s

$ getem doctor
getem 0.3.0 on Python 3.13.18
methods: 30; plugin files: none
provider for --provider auto: mock
  ollama: not reachable at http://localhost:11434/v1 (model qwen3)
  mock: always available (offline dry run)
  cloud (anthropic, openai): only with --provider or GETEM_ALLOW_CLOUD=1 (currently off); never required
  GETEM_CONTACT: not set
  GETEM_MODEL: not set
  GETEM_OFFLINE: not set
  GETEM_NET_DENY: not set
  GETEM_NET_ALLOW: not set
  YOUTUBE_API_KEY: not set
  SAM_API_KEY: not set
  GETEM_CHANGEDETECTION_URL: not set
  GETEM_CHANGEDETECTION_KEY: not set
  GETEM_CHANGEDETECTION_ALLOW_REMOTE: not set
  GETEM_DOCS_ROOT: not set
store: $GETEM_HOME/getem.db (schema v2; 0 runs, 0 signals, 0 approvals)
cache: $GETEM_HOME/cache (enabled)
connectors (21): canadabuys_tenders, cert_transparency, changedetection_diff, docling_parse, edgar_form_d, fetch_pages, gov_opportunities, hn_search, llm_probe, nrd_feed, osm_businesses, osm_nearby, rdap_lookup, sam_opportunities, sbir_awards, scrapling_fetch, site_status, stackexchange_search, usaspending_awards, wikipedia_summary, youtube_channel_videos
optional extras: scrapling: not installed (pip install "getem[fetch]"); docling: not installed (pip install "getem[docs]")
skills: <checkout>/skills (found)
spec lint: ok
note: Ollama is not reachable: --provider auto falls back to the mock dry run
note: GETEM_CONTACT is not set: SEC EDGAR and OpenStreetMap ask for a name and email (export GETEM_CONTACT="Your Name you@example.com")
[exit 0]

$ getem list
aerial-driveway-direct-mail   Useful with caveats  Find dirty driveways from space [RISK: MEDIUM]
ai-search-visibility          Useful with caveats  Get ChatGPT to recommend your product [RISK: MEDIUM] [fetches data]
angry-crowd-market-research   Risky                The 'Black Rifle method': launch a brand off an angry crowd [RISK: HIGH] [fetches data]
business-blindspot-coach      Useful with caveats  Replace a $15K coaching programme with AI [RISK: MEDIUM]
celebrity-guest-pitch         Useful with caveats  Bounty pages to book celebrities [RISK: MEDIUM] [fetches data]
closed-business-lead-list     Useful with caveats  A closed Starbucks is a lead list [RISK: MEDIUM] [fetches data]
company-lingo-research        Useful with caveats  Learn a company's internal lingo before you reach out [RISK: MEDIUM] [fetches data]
competitor-price-research     Risky                Have a robot call competitors to learn their prices [RISK: HIGH]
content-format-arbitrage      Solid                Format arbitrage: predict the next content trend
decision-outcome-engine       Solid                Build a 'Palantir-lite' decision engine
dying-app-replacement         Solid                The 'foreclosure method': replace dying apps [fetches data]
fact-mining-ad-copy           Solid                The 'Mad Men method' for ads
gamified-loyalty-map          Useful with caveats  Gamified loyalty: the Prime 'treasure map' [RISK: MEDIUM]
government-bid-arbitrage      Overhyped            Sell boring products to the government via SAM.gov [RISK: MEDIUM] [fetches data]
interior-layout-planner       Useful with caveats  Copy an interior designer's taste with ElevenCreative (paid ad)
jet-tracking-ma-signals       Overhyped            Track CEOs' private jets to spot mergers [RISK: HIGH]
local-business-site-outreach  Overhyped            An agent that builds websites for local businesses [RISK: MEDIUM] [fetches data]
mastery-learning-curriculum   Useful with caveats  Turn your saved videos into a mastery-learning course
outlier-clip-analysis         Overhyped            AI clipping that 'steals taste' [RISK: MEDIUM] [fetches data]
partner-ecosystem-targeting   Solid                Partner your way into another company's customer list
pe-rollup-radar               Useful with caveats  Roll-Up Radar: spot private-equity roll-ups from new trade domain names [RISK: HIGH]
platform-piggyback-growth     Solid                Borrow another platform's users (the Airbnb–Craigslist play) [RISK: MEDIUM]
police-auction-arbitrage      Useful with caveats  Flip police-auction goods using Marketplace demand data [RISK: MEDIUM]
ram-resale-arbitrage          Useful with caveats  An AI 'RAM dealer'
referral-outreach             Solid                Vibe-code your job referrals [RISK: MEDIUM]
review-tone-signal            Useful with caveats  Predict a brand's slump from review tone [RISK: MEDIUM]
sbir-award-research           Useful with caveats  Use AI to win government seed funding (SBIR) [fetches data]
value-based-followup          Solid                Ryan Serhant's 'keep sending value' follow-up [RISK: MEDIUM]
video-edit-taste-book         Useful with caveats  Give your AI video editor a 'taste book'
website-visitor-followup      Risky                Identify website visitors and email them automatically [RISK: HIGH]

30 methods
[exit 0]

$ getem example pe-rollup-radar > /tmp/rr.json
[exit 0]
{
  "acknowledge_not_advice": true,
  "source": "auto",
  "nrd_file": "fixtures/rollup-radar/nrd-2026-12-17-sample.txt",
  "feed_date": "2026-12-17"
}

$ getem run pe-rollup-radar -i examples/pe-rollup-radar.json --offline --provider mock  (first 40 lines)
[ok] run run_2054f59b91a26b46 saved; 1 signal(s) stored; mock: 1 LLM call(s), 0 cached, 415+44 tokens
[exit 0]
# Roll-Up Radar: spot private-equity roll-ups from new trade domain names

> **Run: OK.** Completed.

**Tool:** `pe-rollup-radar` | **Provider:** mock | **Started (UTC):** 2026-12-19T02:19:27+00:00 | **Took:** 0.0s | **LLM calls:** 1 (0 cached), 415 in / 44 out tokens

> **DRY RUN.** The mock provider wrote the LLM sections. Start Ollama (ollama serve) for real local analysis.

**Method verdict (from the research report):** Useful with caveats. The data sources are free and the signal is real, but it is thin: most days flag very few names and most of them are ordinary shops.

> **Risk level: HIGH**
> - Not financial or investment advice. Treat the score as a reading list for manual research.
> - Never contact anyone yourself: this method does not email, call or message shops, owners or funds.
> - Do not try to identify or unmask the people behind a domain.

_Research aid only. Not financial or investment advice._
_Not legal, tax or financial advice. Verify facts before acting._

## Compliance checks

| Check | Status | Detail |
|---|---|---|
| no-deception | pass | no deceptive tactics requested |
| not-financial-advice | pass | Research aid only, not financial or investment advice. |
| ack-not-advice | pass | confirmed: You must acknowledge this is not investment or trading advice. |

## Data completeness

| Step | Kind | Status | Source / note |
|---|---|---|---|
| feed | gather | ok | hook |
| candidates | analyze | ok | hook |
| evidence | gather | ok | hook |
| radar | analyze | ok | hook |
| shortlist | analyze | ok | hook |
| summary | llm | ok | mock:mock |

## Steps

### 1. feed (gather, ok)

$ getem watch pe-rollup-radar --offline
note: Ollama is not reachable, so this is a mock dry run (start it with: ollama serve)
[ok] pe-rollup-radar run run_59f519272719a85a at 2026-12-19T02:19:27+00:00: 1 signal(s) stored
SCORE  KEY                          TRADE       FIRST SEEN
3      fremontelectriciangroup.com  electrical  2026-12-17
[exit 0]

$ getem history pe-rollup-radar
Runs for pe-rollup-radar (latest first)
STARTED (UTC)              METHOD           STATUS  PROVIDER  NET      SURFACE  RUN
2026-12-19T02:19:27+00:00  pe-rollup-radar  ok      mock      offline  watch    run_59f519272719a85a
2026-12-19T02:19:27+00:00  pe-rollup-radar  ok      mock      offline  cli      run_2054f59b91a26b46

Top signals
SCORE  KEY                          TRADE       FIRST SEEN  LAST SEEN   OUTCOME
3      fremontelectriciangroup.com  electrical  2026-12-17  2026-12-17  pending

Trades by week (last 8 week(s) with data)
TRADE       2026-W51  CHANGE
electrical  1         —
[exit 0]

$ for m in $(getem list --slugs); do getem run "$m" -i "examples/$m.json" --offline --provider mock; done
0  aerial-driveway-direct-mail
0  ai-search-visibility
0  angry-crowd-market-research
0  business-blindspot-coach
0  celebrity-guest-pitch
0  closed-business-lead-list
0  company-lingo-research
0  competitor-price-research
5  content-format-arbitrage
0  decision-outcome-engine
0  dying-app-replacement
0  fact-mining-ad-copy
0  gamified-loyalty-map
0  government-bid-arbitrage
0  interior-layout-planner
0  jet-tracking-ma-signals
0  local-business-site-outreach
0  mastery-learning-curriculum
0  outlier-clip-analysis
0  partner-ecosystem-targeting
0  pe-rollup-radar
0  platform-piggyback-growth
0  police-auction-arbitrage
0  ram-resale-arbitrage
0  referral-outreach
0  review-tone-signal
0  sbir-award-research
0  value-based-followup
0  video-edit-taste-book
0  website-visitor-followup

$ getem serve --port 8765 &
$ curl -fsS http://127.0.0.1:8765/ | head -5
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
[exit 0]

$ curl -fsS http://127.0.0.1:8765/api/health
{"ok": true, "status": "ok", "exit_code": 0, "data": {"service": "getem", "version": "0.3.0"}, "errors": [], "warnings": []}[exit 0]

$ curl -fsS http://127.0.0.1:8765/api/methods | python3 -c "... assert n==30"
methods: 30
[exit 0]
getem 0.3.0 is serving on http://127.0.0.1:8765  (this computer only)
  web UI : http://127.0.0.1:8765/
  API    : http://127.0.0.1:8765/api/health
  token  : $GETEM_HOME/api_token  (needed for POST calls; keep it private)
  stop   : Ctrl-C
GET / 200
GET /api/health 200
GET /api/methods 200

$ printf ... | getem mcp
1 protocolVersion=2025-06-18 server=getem
2 tools=list_methods, describe_method, get_playbook, example_input, run_method, history, search_signals, list_approvals
[exit 0]

$ secret scan (grep ... ; find . -name .env*)
[scan done: no lines above means clean]
```
