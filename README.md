# getem

getem is a local-first "opportunity radar". Its flagship is the **Roll-Up Radar**
(`pe-rollup-radar`): once a day it reads the free list of newly registered domains, keeps
the `.com` names that look like the brand of a new private-equity roll-up of a local trade
("...roofing group", "...home services"), checks them against public records (RDAP, the
website, certificate logs, SEC Form D), scores each 1-10 in code with a reason per point,
and keeps an honest record: every feed day captured or visibly missing, every score with its
history, every outcome with its proof and lead time.

The same engine holds 29 earlier research methods (each with the verdict, caveats and
sources of an independent review), a local web UI, a loopback HTTP API with webhooks and an
MCP server for agents.

- Python 3.10+, standard library only. pytest is the only dev dependency.
- No paid API and no AI model is needed for the radar: the scan, the checks and the score
  are code. A local [Ollama](https://ollama.com) model can write an optional summary.
- Nothing is sent anywhere: no telemetry, the UI and API listen on 127.0.0.1 only, and
  getem has no code that sends email or messages.

Research aid only. Not legal, tax or financial advice.

> **Status, honestly:** getem was built and tested offline. The live sources (WhoisDS,
> RDAP, SEC EDGAR, Cert Spotter) were blocked in the build sandbox, so **nothing has run
> against them yet**. Every parser is tested against stand-in servers and hand-written
> fixtures that follow the public formats. Your first live run is the real test:
> [docs/DAILY_RUN.md](docs/DAILY_RUN.md) ends with a checklist of exactly what to look at.

## Start here: the daily radar in five commands

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e .                                  # add ".[dev]" for the test suite
export GETEM_CONTACT="Your Name you@example.com"  # the SEC asks for it; sent to sec.gov only
getem doctor                                      # starts with the radar's readiness, in plain words
getem watch pe-rollup-radar                       # today's live run (catches up missed days)
getem recheck pe-rollup-radar                     # Form D filed since a name was first seen
```

Then schedule those last two lines once a day. **[docs/DAILY_RUN.md](docs/DAILY_RUN.md)**
walks a non-developer from a fresh machine to an unattended daily run: install,
`GETEM_CONTACT`, the first live run, what healthy and unhealthy runs look like, copy-paste
cron / systemd / launchd units (in `integrations/schedule/`), where the data lives and how
to back it up, catch-up and replay, recording outcomes, and the first live run checklist.

Just want to look first, with no network? `getem watch pe-rollup-radar --offline` scans a
198-line sample that ships with getem. The run is labelled **SAMPLE DATA** (in the CLI notes
and on the web page), and its one flagged name scores low because nothing could be checked offline.

## The Roll-Up Radar

The idea, from a reel of Dec 17, 2026: firms that buy up small trade businesses often
register a brand domain ("Texas Roofing Group") before they announce anything.

What one day's run does:

1. **Feed.** Downloads the day's WhoisDS list (yesterday, UTC), keeps the raw list and the
   full near-miss list in the archive, and records the day in the gap ledger. A day that
   cannot be fetched is a **GAP**, never filled in with other data.
2. **Filter.** Keeps `.com` names where a trade word (dental, HVAC, roofing, pest,
   landscaping, auto glass, physical therapy, accounting, MSP/IT, funeral, childcare and
   many more) meets a platform word (group, partners, holdings, alliance, brands, ...) or a
   platform phrase ("home services", "service partners", "family of brands"). Keywords
   count only at word boundaries; known collisions (Groupon, Glassdoor, ...) are stopped.
   Every near miss is kept with its reason. Names that look like one shop ("Smith Dental
   Group") stay on the list with a low score and say so.
3. **Check** up to 25 flagged names a day (`check_limit`, the most platform-shaped first): RDAP (registration date and
   registrar only, never a person), the website (live, parked), certificate logs, SEC Form D
   by full name or initials. Plus a **filing-first** search of recent Form D filings by trade
   and platform words (`filing_first: auto|on|off`; auto = live runs with `GETEM_CONTACT` set).
4. **Score** 1-10 in code. Every point has a reason; anything not checked scores 0 and
   says "not checked"; checked evidence against a roll-up takes points off. How many of the
   four public sources were checked is shown next to the score as `coverage`.

| Factor | Points |
|---|---|
| Trade word followed by a suffix word, or a generic platform phrase (base) | +3 |
| Name shape, per cue: platform-shaped / shop-shaped (at most +2 / -2 in all) | +1 / -1 |
| Registered within 30 days of the feed date / more than 365 days before it | 0 / -1 |
| RDAP was asked and has no record of the name | -1 |
| Registrar is a corporate brand-protection registrar | +1 |
| Site is live (HTTP 200-399) / is a parking or for-sale page | +1 / -1 |
| A TLS certificate is issued and the site is not already counted as live | +1 |
| Form D in the last 12 months matched by the full name / by initials only | +3 / +1 |
| Form D search ran and found nothing in the last 12 months, for a name registered more than 30 days before the feed date (a newer or undated name: 0) | -1 |
| A full-name Form D offering is $10,000,000 or more | +1 |
| PE or investment-banking signals **you** supplied as `pe_signals` | +2 |

An initials-only Form D match can never lift a name into the top band (8-10) on its own.
Each signal carries `score_version` and `filter_version` (set in `_rollup.py`), so a
scoreboard never mixes rule sets. The full rules are in
[skills/pe-rollup-radar/SKILL.md](skills/pe-rollup-radar/SKILL.md); the keyword lists are in
`getem/data/rollup_keywords.json`. `python3 scripts/rollup_eval.py` prints recall and false
flags on a small labelled set **assembled from memory** (not a backtest): 28.4% recall on
416 platform names, 0 of 88 nonsense names flagged.

Day-to-day commands:

```bash
getem watch pe-rollup-radar                      # the daily run, with catch-up of missed days (--lookback N, default 7)
getem watch pe-rollup-radar --gaps [--json]      # the feed ledger: captured / gap (why, tries) / recovered / pending
getem watch pe-rollup-radar --replay 2026-12-17  # scan kept days again offline: DATE, FIRST..LAST, all, or a FILE --feed-date D [--keep]
getem recheck pe-rollup-radar [--limit 25]       # pending names: a Form D filed since first seen? (exit 5 when SEC is down)
getem history pe-rollup-radar --weeks 8          # runs, top signals, trades by ISO week (change only vs the week before)
getem signals pe-rollup-radar --min-score 6      # search; --format csv|json; --history SIGNAL_ID for score and outcome history
getem outcome SIGNAL_ID confirmed --date 2027-02-03 --proof https://... --note "press release"
getem outcome SIGNAL_ID false --note "a single shop"
```

`--date` is the first public announcement; getem works out the **lead time** (days from
first seen to the announcement). "Confirmed" without `--proof` is allowed and marked unproven.

> Checked against the merged commands' `--help`:
> `getem brief [--week 2026-W51] [--format md|json] [-o FILE]` (the one-page weekly brief:
> coverage of the week's feed days first, new names, what changed, filing-first finds,
> trades heating up, the scoreboard, limits; no model involved),
> `getem scoreboard [--json]` (counts, lead times, and a hit rate that is withheld until 20
> signals are decided), `getem signals --export csv|json [-o FILE]` (the fixed export
> layout), and the web pages Brief and Scoreboard.

Every run says what its names were: live feed, **SAMPLE DATA**, a **REPLAY** of a kept day,
a local file, or nothing. A daily run exits:

| Exit | Meaning |
|---|---|
| 0 | healthy: the feed was read and every required source answered |
| 5 | partial: it ran, but a day is a gap (`LIVE FEED FAILED`) or a source was down (`SOURCES DOWN`); the next run tries again |
| 1 | error: a step failed, or the run could not be saved |

What the radar will not do: contact anyone, draft the reel's "how many people have tried
to buy you" email to shops, look up or guess who is behind a domain, or give buy or sell
advice. Every run requires `acknowledge_not_advice: true`.

## The other 29 methods

`getem list` shows the radar first, then the 29 earlier methods with their verdict and
risk (`getem list --slugs` prints all 30 slugs in a fixed order for scripts). Each runs the
same way: validate the input, run fail-closed compliance checks, gather data (yours first,
then free public sources), do the arithmetic in code, let a local model write the prose,
scan the output, store the run.

```bash
getem describe sbir-award-research
getem example sbir-award-research > in.json
getem run sbir-award-research -i in.json            # --offline, --dry-run, --out DIR, --format md|json|csv|envelope
```

## Models (optional)

```bash
ollama serve                 # the local server, http://localhost:11434
ollama pull qwen3            # the default model
export GETEM_MODEL=qwen3     # or any model you have pulled; --model does the same per run
```

`--provider auto` (the default) asks Ollama's `/api/tags` with a short timeout. If it
answers, the run uses Ollama. If not, the model-written sections are a **mock dry run**:
the report carries a DRY RUN banner and those sections are placeholders. Filters, scores
and all arithmetic are code, so they are real either way. For the radar that means only the
optional summary paragraph is affected.

| `--provider` | What it does |
|---|---|
| `auto` (default) | Ollama if reachable, else mock |
| `ollama` | Local Ollama through its OpenAI-compatible endpoint. No key is sent |
| `mock` | Offline placeholder text (`--dry-run` forces it) |
| `anthropic`, `openai` | Cloud. Used only when you name one, or when `GETEM_ALLOW_CLOUD=1` lets `auto` pick one. A key in the environment on its own never selects a cloud provider. The web UI and the MCP server accept only `auto`, `ollama` and `mock`; an API call with the bearer token can name any provider |

## CLI

```
getem list       [--json] [--slugs]
getem describe   <method> [--json]
getem example    <method> [--skeleton]
getem run        <method> [-i FILE|-] [--provider P] [--model M] [--offline] [--dry-run] [-q]
                 [--max-tokens N] [--timeout SECONDS] [--concurrency N] [--no-cache] [--no-mask]
                 [--format md|json|csv|envelope] [--out DIR]
getem watch      <method> [-i FILE] [--save] [--every HOURS] [--lookback DAYS] [--gaps [--json]]
                 [--replay FILE|DATE|FIRST..LAST|all [--feed-date YYYY-MM-DD] [--keep]]
                 [--provider P] [--model M] [--offline] [--dry-run] [-q]
getem recheck    [method] [--limit N] [--offline] [--json] [-q]
getem history    [method] [--weeks N] [--limit N] [--json]
getem signals    [method] [-q TEXT] [--trade T] [--min-score N] [--outcome pending|confirmed|false]
                 [--limit N] [--format table|json|csv] [--history SIGNAL_ID]
getem outcome    <signal_id> pending|confirmed|false [--date YYYY-MM-DD] [--proof URL] [--note TEXT]
getem approve    [approval_id] [--reject] [--note TEXT] [--show] [--all] [--json]
getem serve      [--port 8765] [-q]
getem login-link [--port 8765] [--json]
getem mcp
getem doctor     [--json]
getem --version      getem -v <command>   (show tracebacks)
```

(`getem brief`, `getem scoreboard` and `getem signals --export`: see the box above.)

Notes:

- `--offline` skips every public-data connector. `--dry-run` forces the mock provider; data
  steps still run.
- `watch` input, in order: `-i FILE`, the input saved with `-i FILE --save`, and for the radar
  with no saved input, the live feed. `--offline` with no saved input uses the bundled
  sample and says SAMPLE DATA. `--every HOURS` keeps repeating (never more often than hourly).
- `doctor` leads with the radar's readiness: contact set, last captured feed day, gaps,
  last run, data-folder permissions, then the details.
- `login-link` asks a running `getem serve` for a new one-time browser login link (see
  below). It prints the link, never the token.
- `approve` with no id lists pending drafts. Approving records the decision only.

General exit codes: 0 ok, 1 a step failed, 2 usage or setup error, 3 blocked by a compliance
check, 4 invalid input, 5 partial (it ran, but data was missing, skipped, degraded or flagged).

## Web UI

```bash
getem serve                 # 127.0.0.1:8765 (--port to change it); prints a one-time login link
getem login-link            # later, from another terminal: a fresh link for the running server
```

The server binds to 127.0.0.1 and has no option to listen anywhere else. Open the printed
link: it works **once, within 5 minutes**, and logs the browser in for 12 hours with an
HttpOnly, SameSite=Strict cookie. Restarting the server logs everyone out.

Pages: **Methods** (the radar first, then the catalog), **Roll-Up Radar** (a short "Run
today's radar" form with sensible defaults and the advanced fields folded away, the signal
feed with reasons and evidence, outcome buttons, the trade trend), Run a method (the full
form for any method), Runs & history, Approvals, Doctor. After a radar run the page says in
a banner whether the names were LIVE, SAMPLE DATA, a REPLAY, a local file or nothing, and
lists every gap. On the radar form "dry run" is not ticked: it would only mock the summary.
Plain HTML, CSS and JavaScript, no build step.

## HTTP API and webhooks

The same server answers JSON under `/api/` and `/webhook/`. Every body is the service
envelope:

```json
{"ok": true, "status": "ok", "exit_code": 0, "data": {}, "errors": [], "warnings": []}
```

**Authentication.** Only `/api/health` is open (it reveals nothing but the version).
Everything else, pages and every `/api/*` route including GETs, needs either:

- the **browser session cookie** from the login link; a browser POST must also carry the
  page's CSRF token in the `X-Getem-CSRF` header (the bundled pages do this), or
- **`Authorization: Bearer <token>`** for scripts. The token is created on first start in
  `<GETEM_HOME>/api_token` (mode 600) and is never served to a browser.

Webhooks (`/webhook/<method>`) and `POST /api/login-link` take the bearer token only.
Requests whose `Host` or `Origin` is not this loopback server, and cross-site browser
requests, are refused.

```bash
curl -fsS http://127.0.0.1:8765/api/health                    # open
TOKEN="$(cat "${GETEM_HOME:-$HOME/.local/share/getem}/api_token")"
curl -fsS -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8765/api/methods
curl -fsS -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:8765/api/signals?method=pe-rollup-radar&format=csv"
curl -sS -X POST http://127.0.0.1:8765/api/run \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"method": "pe-rollup-radar", "offline": true,
       "input": {"acknowledge_not_advice": true, "feed_date": "2026-12-17",
                 "nrd_file": "fixtures/rollup-radar/nrd-2026-12-17-sample.txt"}}'

# Webhook for n8n / Activepieces: the body is the method input,
# or {"input": {...}, "offline": true, "dry_run": false}
curl -sS -X POST http://127.0.0.1:8765/webhook/pe-rollup-radar \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"offline": true, "input": {"acknowledge_not_advice": true}}'
```

HTTP status: 200 ok or partial, 400 invalid input, 401 not logged in / missing or wrong
token, 403 blocked by a compliance check or a refused Host/Origin/CSRF, 404 unknown method
or route, 422 other usage errors, 500 error. Treat a compliance 403 as a result to show a
person, not as something to retry. The full route table is in
[docs/CONTRACTS.md](docs/CONTRACTS.md), section 10.

## MCP

`getem mcp` is a stdio MCP server (JSON-RPC 2.0, protocol versions 2025-06-18, 2025-03-26
and 2024-11-05). Tools: `list_methods`, `describe_method`, `get_playbook`,
`example_input`, `run_method`, `history`, `search_signals`, `list_approvals`.

- `run_method` is a dry run unless the caller passes `dry_run: false`, accepts only local
  providers, and is subject to all the network rails below.
- There is no tool that approves, rejects, records an outcome or sends anything.

For clients that read an `mcpServers` JSON block:

```json
{
  "mcpServers": {
    "getem": { "command": "/path/to/getem/.venv/bin/getem", "args": ["mcp"] }
  }
}
```

Check it by hand:

```bash
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"me","version":"0"}}}' \
 '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | getem mcp
```

## Skills

[skills/](skills/README.md) holds 30 Agent Skills, one per method: `SKILL.md` (hard rules,
the quick path with the app, the manual path without it), references (evidence, the exact
prompts, the 2025-2026 landscape) and an example input. `get_playbook` serves the same
file to MCP clients.

## Integrations (all optional)

- [integrations/schedule/](integrations/schedule/README.md): the daily job script and
  cron, systemd and launchd units for the radar.
- [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md): the optional connectors `scrapling_fetch`
  (`pip install "getem[fetch]"`), `docling_parse` (`pip install "getem[docs]"`) and
  `changedetection_diff`, plus hooks for WhisperX and Impeccable. When an extra is not
  installed the connector falls back or reports the data as missing; nothing breaks.
- [integrations/README.md](integrations/README.md): a Docker Compose file for
  changedetection.io and Activepieces, bound to 127.0.0.1, and webhook examples for n8n,
  Activepieces and curl in `integrations/webhooks/`.

## Settings

The common ones. The full table, the data shapes and the service functions are in
[docs/CONTRACTS.md](docs/CONTRACTS.md). Every `GETEM_*` variable also accepts its old
`ANGUS_*` name (kept for existing setups); the `GETEM_*` name wins.

| Variable | Default | What it is |
|---|---|---|
| `GETEM_CONTACT` | none | "Name email" for the SEC EDGAR User-Agent. Sent to `sec.gov` hosts only; every other site gets a generic User-Agent. Without it getem does not call the SEC |
| `GETEM_HOME` | `~/.local/share/getem` | Data folder: database, feed archive, API token, job logs. Kept owner-only (0700 / 0600) |
| `GETEM_DB` | `<GETEM_HOME>/getem.db` | The SQLite file |
| `GETEM_NRD_LOOKBACK_DAYS` | 7 (max 30) | How many feed days back the daily run catches up |
| `GETEM_NRD_URL` | WhoisDS address | Template for the feed download if the address scheme changes: may hold `{token}` (base64 of `YYYY-MM-DD.zip`) and `{date}` |
| `GETEM_NRD_PAUSE_S` | 2 | Seconds between two feed downloads in one catch-up |
| `GETEM_CACHE_DIR` | `~/.cache/getem` | Download and model-response cache (`GETEM_NO_CACHE=1` or `--no-cache` turns it off) |
| `GETEM_PROVIDER` | `auto` | Default for `--provider` |
| `GETEM_MODEL` | `qwen3` for Ollama | Model id |
| `GETEM_OLLAMA_URL` | `http://localhost:11434/v1` | Where Ollama listens |
| `GETEM_NO_OLLAMA` | off | `1`: never ask Ollama; `auto` goes straight to mock |
| `GETEM_ALLOW_CLOUD` | off | `1` lets `auto` pick a cloud provider when a key is set (never on the web UI or MCP, which pin `auto` to local) |
| `GETEM_OFFLINE` | off | `1` refuses every outbound host (the daily run then records gaps) |
| `GETEM_NET_DENY`, `GETEM_NET_ALLOW` | none | Comma-separated hosts to switch off, or the only hosts allowed |
| `GETEM_NET_ALLOW_LOCAL` | none | Exact `host:port` pairs on this machine or the private network that getem may call, e.g. `127.0.0.1:1234` for another local OpenAI-compatible server. No wildcard |
| `GETEM_PLUGIN_PATH` | none | Folders with extra method files (old name `ANGUS_METHODS_PLUGIN_PATH`) |
| `GETEM_SKILLS_DIR` | `<checkout>/skills` | Where `get_playbook` reads `SKILL.md` |
| `YOUTUBE_API_KEY`, `SAM_API_KEY` | none | Free keys used by two connectors; without them those steps are marked missing |

**Network rails.** Every outbound call goes through one HTTP client that, for the first
address and again for every redirect hop: allows http/https only; applies `GETEM_OFFLINE`,
`GETEM_NET_DENY` and `GETEM_NET_ALLOW`; resolves the host and refuses loopback, private,
link-local, CGNAT, multicast and cloud-metadata addresses (in every spelling), connecting
to the address it vetted; caps response size and time. The configured Ollama and
changedetection.io URLs work without `GETEM_NET_ALLOW_LOCAL`, for their own calls only;
any other local service must be named there. Link-local and metadata addresses can never be
opened.

## Safety rails

Enforced in code and covered by tests (`tests/test_compliance_regression.py`,
`tests/test_security_hardening.py` and others).

- **Fail closed.** Compliance checks run before any step. An unknown check, a check that
  crashes, or a `when` condition that cannot be evaluated counts as a block (exit 3).
- **Consent per record (CASL, GDPR).** Outreach methods need a consent basis for every
  contact. Express consent does not expire; implied consent lasts 24 months after a
  purchase or contract and 6 months after an inquiry, and needs a date. Opt-out flags are
  read strictly: a truthy-looking value (`"true"`, `"yes"`, `"1"`, `"Y"`) under any spelling
  of the key means unsubscribed, and a value that cannot be read blocks. Addresses from
  enrichment, reverse-IP, bought or scraped sources are refused. In the EU only express
  consent passes. Error messages mask email addresses.
- **Footer and sender identification are added by code**, not by the model, and a missing
  sender name, mailing address or unsubscribe link blocks the run.
- **No deception.** Requests to pose as, pretend to be, masquerade as, impersonate or act
  as a customer, buyer, investor, journalist and the like, to pretext, to use fake reviews,
  burner or sock-puppet accounts, or to hide that a caller is an AI are blocked. Text is
  normalised first (NFKC, case, look-alike letters from other alphabets, invisible and bidi
  characters, combining marks, quotes, hyphens).
- **Not financial advice.** `jet-tracking-ma-signals` and `pe-rollup-radar` require an
  explicit acknowledgement, carry a disclaimer, and model output is scanned for buy or
  sell directives.
- **Prompt-injection fencing.** User and connector data goes into prompts inside
  `<data trust="untrusted">` blocks with emails masked, and the model is told to treat it
  as information only. Output is scanned after generation.
- **Nothing is sent.** getem has no mail or messaging code. Outreach text is a draft that
  waits in approvals (`getem approve`); approving records the decision and nothing else.
  Approvals expire after 14 days and cannot be decided through MCP.
- **No cold pretext emails to trade shops, no unmasking.** The reel's "email shops asking
  how many people tried to buy you" step is not built. The radar has no input, step or
  connector that drafts or sends a message, never creates an approval, and reads only the
  registration date and registrar from RDAP, never a registrant.
- **Local only, logged in.** No telemetry. The server binds 127.0.0.1, checks `Host`,
  `Origin` and `Sec-Fetch-Site`, and needs a login (cookie plus CSRF) or the bearer token for
  everything except `/api/health`. The token is compared in constant time and never served
  to a page. The data folder, database, token and feed archive are owner-only, and
  `getem doctor` reports loose permissions. Secrets are scrubbed from the audit log. Runs
  are append-only.
- **Your contact details stay with the SEC.** `GETEM_CONTACT` goes only to `sec.gov`.
- **Scores come from code; the record stays honest.** A model can add a summary; it cannot
  change a score. A re-run with less evidence never lowers a stored score or erases
  evidence; dates from outside are validated; a replay never changes an outcome.

## Layout

```
getem/
  core/          spec, schema, pipeline, compliance, llm (providers), http (the network rails), report, registry, env
  connectors/    free public-data connectors, incl. nrd_feed, rdap_lookup, site_status, cert_transparency,
                 edgar_form_d / _search / _details, and the optional scrapling / docling / changedetection ones
  methods/       m01 ... m30, one module per method; _rollup.py holds the radar filter and score
  formd.py       Form D matching, filing-first search and the re-check
  radar_ops.py   the daily job: catch-up, gap ledger, feed archive, replay
  store.py       SQLite (schema v3): runs, signals, evidence, score history, trade_weekly, approvals, outcomes, audit_log, settings
  service.py     the single command layer behind every surface
  api.py         loopback HTTP API, login, webhooks, serves the web UI
  mcp_server.py  stdio MCP server        cli.py   the getem command      watch.py  the --every loop
  web/           templates/ and static/ for the UI (facets.py is the nav registry)
  data/          keyword lists and the bundled sample domain list      examples/  bundled example inputs
skills/          30 Agent Skills
examples/        one example input per method
fixtures/        offline fixtures for the radar, incl. the labelled eval set
integrations/    schedule/ (daily job units), optional Docker Compose stack, webhook examples
docs/            DAILY_RUN.md, CONTRACTS.md, INTEGRATIONS.md, BUILD_REPORT.md, research reports, future/ (Phase 2 notes)
scripts/         secret_scan.sh, rollup_eval.py
tests/           offline test suite
```

## Testing and the verification gate

```bash
pip install -e ".[dev]"
pytest -q                      # offline; no keys; a test that reaches a non-loopback host fails
bash scripts/secret_scan.sh    # prints nothing and exits 0 when clean
```

The gate from the build prompt, from the repository root, with a scratch data folder:

```bash
export GETEM_HOME=/tmp/getem-gate
getem doctor
getem list
getem example pe-rollup-radar > /tmp/rr.json
getem run pe-rollup-radar -i examples/pe-rollup-radar.json --offline --provider mock
getem watch pe-rollup-radar --offline
getem history pe-rollup-radar
for m in $(getem list --slugs); do getem run "$m" -i "examples/$m.json" --offline --provider mock; done
getem serve --port 8765 &
curl -fsS http://127.0.0.1:8765/api/health                                       # open
curl -fsS -H "Authorization: Bearer $(cat $GETEM_HOME/api_token)" http://127.0.0.1:8765/api/methods
# and the MCP handshake shown under "MCP"
```

In the per-method loop every example exits 0 except `content-format-arbitrage`, which
exits 5 (partial): its example has no `videos` sample, so that step is marked missing.
The recorded gate run is in [docs/BUILD_REPORT.md](docs/BUILD_REPORT.md).

## Limitations

- **Nothing has run against the live sources.** WhoisDS, RDAP, SEC EDGAR and Cert Spotter
  were blocked in the build sandbox (they were checked by hand on Dec 18, 2026, see
  [docs/Rollup_Radar_Reel_and_Proposal.md](docs/Rollup_Radar_Reel_and_Proposal.md)). The
  WhoisDS address scheme, how many days it keeps, the EDGAR search answer shape and query
  limits are unconfirmed. See the checklist in [docs/DAILY_RUN.md](docs/DAILY_RUN.md).
- **The signal is thin and unproven.** One test day gave one flagged name out of about
  15,000 new `.com` names, and most flagged names are ordinary shops. The recall numbers
  come from a list assembled from memory, not from a backtest. Hit rates need months of
  recorded outcomes.
- No real Ollama, no real browser login on a desktop, no real MCP desktop client, the Docker
  stack never started, the optional extras never installed: each was exercised only by
  tests or headless tools.
- The cron, systemd and launchd files were written from the tools' documentation and not
  installed on a real machine; the job script itself was run in the sandbox.
- No licence has been chosen yet. Until the owner picks one, this is not open source.

## Phase 2 (not built)

The krypt.cc visual style, the standalone Krypt app facets and a launcher are described in
[docs/future/krypt_inspiration.md](docs/future/krypt_inspiration.md). None of it is built.
The UI keeps its navigation in one facet registry (`getem/web/facets.py`) and talks to the
backend only through the JSON API, so a new look can be added without touching the engine.
