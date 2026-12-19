# getem

getem is a local-first "opportunity radar" workbench. It holds 30 research methods on one
engine: the 29 methods from Angus Sewell's videos, each with the verdict, caveats and
sources from an independent review, plus **#30 Roll-Up Radar** (`pe-rollup-radar`), which
reads the daily list of newly registered domains and flags names that look like the start
of a private-equity roll-up of a local trade.

Every method runs the same way: validate the input, run fail-closed compliance checks,
gather data (yours first, then free public sources), do the arithmetic and scoring in code,
let a local model write the prose, scan the output, and store the run. The same service
layer sits behind the CLI, a local web UI, a loopback HTTP API with webhooks, and an MCP
server for agents.

- Python 3.10+, standard library only. pytest is the only dev dependency.
- The default model is local [Ollama](https://ollama.com). If Ollama is not running, getem
  does a mock dry run. No cloud key is ever needed.
- Nothing is sent anywhere: no telemetry, the UI and API listen on 127.0.0.1 only, and
  getem has no code that sends email or messages.

Research aid only. Not legal, tax or financial advice.

## Install

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
getem doctor        # providers, store, connectors, optional extras, spec lint
getem list          # 30 methods with verdict and risk
```

Without installing the script, `python -m getem ...` does the same.

## Ollama setup (optional)

```bash
ollama serve                 # the local server, http://localhost:11434
ollama pull qwen3            # the default model
export GETEM_MODEL=qwen3     # or any model you have pulled; --model does the same per run
```

`--provider auto` (the default) asks Ollama's `/api/tags` with a short timeout. If it
answers, the run uses Ollama. If not, the run is a **mock dry run**: the report carries a
DRY RUN banner and the model sections are placeholders. Filters, scores and all arithmetic
are code, so they are real either way.

| `--provider` | What it does |
|---|---|
| `auto` (default) | Ollama if reachable, else mock |
| `ollama` | Local Ollama through its OpenAI-compatible endpoint. No key is sent |
| `mock` | Offline dry run (`--dry-run` forces it) |
| `anthropic`, `openai` | Cloud. Used only when you name one, or when `GETEM_ALLOW_CLOUD=1` lets `auto` pick one. A key in the environment on its own never selects a cloud provider. The web UI and the MCP server accept only `auto`, `ollama` and `mock`; an API call with the token can name any provider |

## CLI

```
getem list      [--json] [--slugs]
getem describe  <method> [--json]
getem example   <method> [--skeleton]
getem run       <method> [-i FILE|-] [--provider P] [--model M] [--offline] [--dry-run] [-q]
                [--max-tokens N] [--timeout SECONDS] [--concurrency N] [--no-cache] [--no-mask]
                [--format md|json|csv|envelope] [--out DIR]
getem watch     <method> [-i FILE] [--save] [--every HOURS] [--provider P] [--model M]
                [--offline] [--dry-run] [-q]
getem history   [method] [--weeks N] [--limit N] [--json]
getem signals   [method] [-q TEXT] [--trade T] [--min-score N] [--outcome pending|confirmed|false]
                [--limit N] [--format table|json|csv]
getem outcome   <signal_id> pending|confirmed|false [--note TEXT]
getem approve   [approval_id] [--reject] [--note TEXT] [--show] [--all] [--json]
getem serve     [--port 8765] [-q]
getem mcp
getem doctor    [--json]
getem --version      getem -v <command>   (show tracebacks)
```

Notes on the flags:

- `--offline` skips every public-data connector. `--dry-run` forces the mock provider.
- `run --out DIR` writes `<slug>.md` and `<slug>.json`, and `<slug>.csv` when the run
  produced signals. `--format envelope` prints the full service envelope.
- `--no-mask` sends email addresses to the model unmasked (they are masked by default).
- `watch` does one stored run. `--every HOURS` keeps repeating (never more often than
  hourly). Its input is, in order: `-i FILE`, the input saved with `-i FILE --save`, the
  method's bundled example.
- `approve` with no id lists pending drafts. Approving records the decision only.
- Two commands are not in the original build prompt and were added: `signals` and
  `outcome`. The prompt's gate commands work as written.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | ok |
| 1 | a step failed |
| 2 | usage or setup error (unknown method, unknown provider, bad argument) |
| 3 | blocked by a compliance check |
| 4 | invalid input |
| 5 | partial: it ran, but data was missing, skipped, degraded or flagged |

## Roll-Up Radar walkthrough

The idea, from the reel of Dec 17, 2026: firms that buy up small trade businesses often
register a brand domain ("Texas Roofing Group") before they announce anything. The radar
keeps `.com` names where a trade word is followed by group, partners, holdings, alliance
or brands, checks public records, and scores each name 1-10 in code.

```bash
# 1. One run on the bundled sample of the 2026-12-17 list, no network
getem example pe-rollup-radar > in.json
getem run pe-rollup-radar -i in.json --offline --out out/     # out/pe-rollup-radar.md, .json, .csv

# 2. The daily radar: one stored run of the latest feed day (yesterday, UTC).
#    Schedule THIS line with cron or a systemd timer:
getem watch pe-rollup-radar                  # live: WhoisDS list, RDAP, site check, certificates, SEC Form D
getem watch pe-rollup-radar --every 24       # or keep one process running
getem watch pe-rollup-radar --offline        # demo only: re-scans the bundled 2026-12-17 sample and says so
getem watch pe-rollup-radar -i in.json --save    # save your own input for later watch runs (leave feed_date out)

# 3. What has been seen
getem history pe-rollup-radar --weeks 8      # runs, top signals, trades by ISO week with the change
getem signals pe-rollup-radar --format csv > radar.csv       # the running sheet
getem signals pe-rollup-radar --min-score 6

# 4. Record what happened, so the false-alarm rate is known
getem outcome sig_0d70153b66503ebb confirmed --note "press release"
getem outcome sig_0d70153b66503ebb false --note "a single shop"
```

The daily run never looks healthy when it is not. It exits 5 (partial) and prints the
reason when the feed could not be fetched (`feed: MISSING`, nothing is scanned and the
bundled sample is not used in its place) or when RDAP, the site check or the SEC lookup
could not answer (`SOURCES DOWN`). It exits 1 when the run could not be saved. Exit 0
means the feed was read and every required source answered. Each day's raw list is kept
in `<GETEM_HOME>/feeds/nrd/<date>.txt`, because the free feed only goes back a few days.
Missed days are not fetched again automatically yet.

For live SEC lookups set `export GETEM_CONTACT="Your Name you@example.com"`. The SEC asks
automated clients for a real name and email. getem refuses to call EDGAR without it and
leaves the Form D column as "not checked".

How the score is built (every signal lists these reasons, and they add up to the score):

| Factor | Points |
|---|---|
| Trade word followed by a suffix word (base) | +3 |
| Registered within 30 days of the feed date / more than 365 days before it | +1 / -1 |
| Registrar is a corporate brand-protection registrar | +1 |
| Site is live / is a parking or for-sale page | +1 / -1 |
| A TLS certificate is issued and the site is not already counted as live | +1 |
| Form D in the last 12 months matched by name / by initials only | +3 / +2 |
| That offering is $10,000,000 or more | +1 |
| Private-equity or investment-banking signals **you** supplied as `pe_signals` | +2 |

The report also lists near misses with the reason each was not flagged (not `.com`, spam
pattern, suffix before the trade, keyword only inside another word, no trade, no suffix).
Inputs let you replace the trade list and suffix words and supply evidence you already
have (`rdap_records`, `site_checks`, `form_d_filings`, `pe_signals`). See
`getem describe pe-rollup-radar` and [skills/pe-rollup-radar/SKILL.md](skills/pe-rollup-radar/SKILL.md).

What the radar will not do: contact anyone, draft the reel's "how many people have tried
to buy you" email to shops, look up or guess who is behind a domain, or give buy or sell
advice. It requires `acknowledge_not_advice: true`.

## Web UI

```bash
getem serve                 # http://127.0.0.1:8765/   (--port to change it)
```

The server binds to 127.0.0.1 and has no option to listen anywhere else. Pages: Methods
(the catalog with verdict and risk), Run a method (a form built from the method's inputs,
an example loader, offline and dry-run switches, the report), Runs & history, Roll-Up
Radar (signals and the trade trend), Approvals, Doctor. Plain HTML, CSS and JavaScript:
there is no build step.

## HTTP API and webhooks

The same server answers JSON under `/api/` and `/webhook/`. Every body is the service
envelope:

```json
{"ok": true, "status": "ok", "exit_code": 0, "data": {}, "errors": [], "warnings": []}
```

GET routes need no token. Every other call needs `Authorization: Bearer <token>`. The
token is created on first start in `<GETEM_HOME>/api_token` (mode 600); `getem serve`
prints the path. Requests whose `Host` or `Origin` is not loopback are refused.

```bash
curl -fsS http://127.0.0.1:8765/api/health
curl -fsS http://127.0.0.1:8765/api/methods
curl -fsS "http://127.0.0.1:8765/api/signals?method=pe-rollup-radar&format=csv"

TOKEN="$(cat "${GETEM_HOME:-$HOME/.local/share/getem}/api_token")"
curl -sS -X POST http://127.0.0.1:8765/api/run \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"method": "pe-rollup-radar", "offline": true, "dry_run": true,
       "input": {"acknowledge_not_advice": true, "feed_date": "2026-12-17",
                 "nrd_file": "fixtures/rollup-radar/nrd-2026-12-17-sample.txt"}}'

# Webhook for n8n / Activepieces: the body is the method input,
# or {"input": {...}, "offline": true, "dry_run": false}
curl -sS -X POST http://127.0.0.1:8765/webhook/pe-rollup-radar \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"offline": true, "dry_run": true, "input": {"acknowledge_not_advice": true}}'
```

HTTP status: 200 ok or partial, 400 invalid input, 401 missing or wrong token, 403 blocked
by a compliance check, 404 unknown method or route, 422 other usage errors, 500 error.
Treat 403 as a result to show a person, not as something to retry. The full route table
is in [docs/CONTRACTS.md](docs/CONTRACTS.md), section 10.

## MCP

`getem mcp` is a stdio MCP server (JSON-RPC 2.0, protocol versions 2025-06-18, 2025-03-26
and 2024-11-05). Tools: `list_methods`, `describe_method`, `get_playbook`,
`example_input`, `run_method`, `history`, `search_signals`, `list_approvals`.

- `run_method` is a dry run unless the caller passes `dry_run: false`, and it accepts only
  local providers.
- There is no tool that approves, rejects or sends anything. `list_approvals` is read-only.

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
`ANGUS_*` name; the `GETEM_*` name wins.

| Variable | Default | What it is |
|---|---|---|
| `GETEM_HOME` | `~/.local/share/getem` | Data folder: the SQLite store and the API token |
| `GETEM_DB` | `<GETEM_HOME>/getem.db` | The SQLite file |
| `GETEM_CACHE_DIR` | `~/.cache/getem` | Download and model-response cache (`GETEM_NO_CACHE=1` or `--no-cache` turns it off) |
| `GETEM_PROVIDER` | `auto` | Default for `--provider` |
| `GETEM_MODEL` | `qwen3` for Ollama | Model id |
| `GETEM_OLLAMA_URL` | `http://localhost:11434/v1` | Where Ollama listens |
| `GETEM_ALLOW_CLOUD` | off | `1` lets `auto` pick a cloud provider when a key is set |
| `GETEM_CONTACT` | none | "Name email" for the SEC EDGAR and OpenStreetMap User-Agent |
| `GETEM_OFFLINE` | off | `1` refuses every non-loopback host |
| `GETEM_NET_DENY`, `GETEM_NET_ALLOW` | none | Comma-separated hosts to switch off, or the only hosts allowed. Loopback is always allowed |
| `GETEM_PLUGIN_PATH` | none | Folders with extra method files (old name `ANGUS_METHODS_PLUGIN_PATH`) |
| `GETEM_SKILLS_DIR` | `<checkout>/skills` | Where `get_playbook` reads `SKILL.md` |
| `YOUTUBE_API_KEY`, `SAM_API_KEY` | none | Free keys used by two connectors; without them those steps are marked missing |

## Safety rails

These are enforced in code and covered by `tests/test_compliance_regression.py`.

- **Fail closed.** Compliance checks run before any step. An unknown check, a check that
  crashes, or a `when` condition that cannot be evaluated counts as a block (exit 3).
- **Consent per record (CASL, GDPR).** Outreach methods need a consent basis for every
  contact. Express consent does not expire; implied consent lasts 24 months after a
  purchase or contract and 6 months after an inquiry, and needs a date. Unsubscribed
  contacts and addresses from enrichment, reverse-IP, bought or scraped sources are
  refused. In the EU only express consent passes. Error messages mask email addresses.
- **Footer and sender identification are added by code**, not by the model, and a missing
  sender name, mailing address or unsubscribe link blocks the run.
- **No deception.** Requests to pose as a customer, pretext, use fake reviews, burner or
  sock-puppet accounts, or hide that a caller is an AI are blocked. Text is normalised
  first (NFKC, case, curly quotes, zero-width characters, hyphens). Known gap: look-alike
  letters from other alphabets and some invisible format characters are not folded.
- **Not financial advice.** `jet-tracking-ma-signals` and `pe-rollup-radar` require an
  explicit acknowledgement, carry a disclaimer, and model output is scanned for buy or
  sell directives.
- **Prompt-injection fencing.** User and connector data goes into prompts inside
  `<data trust="untrusted">` blocks with emails masked, and the model is told to treat it
  as information only. Output is scanned after generation.
- **Nothing is sent.** getem has no mail or messaging code. Outreach text is a draft that
  waits in approvals (`getem approve`); approving records the decision and nothing else.
  Approvals expire after 14 days and cannot be decided through MCP.
- **No cold pretext emails to trade shops.** The reel's "email shops asking how many
  people tried to buy you" step is not built. The radar has no input, step or connector
  that drafts or sends a message, and its runs never create an approval.
- **Local only.** No telemetry. The server binds 127.0.0.1, checks `Host` and `Origin`,
  and needs a bearer token for every non-GET call. Secrets are scrubbed from the audit
  log. Runs are append-only.
- **Scores come from code.** A model can add a summary; it cannot change a score.

## Layout

```
getem/
  core/         spec, schema, pipeline, compliance, llm (providers), http, report, registry, env
  connectors/   free public-data connectors (21), incl. nrd_feed, rdap_lookup, site_status,
                cert_transparency, edgar_form_d and the optional scrapling / docling / changedetection ones
  methods/      m01 ... m30, one module per method; _rollup.py holds the radar filter and score
  analyzers.py  deterministic analyzers
  store.py      SQLite: runs, signals, evidence, trade_weekly, approvals, outcomes, audit_log, settings
  service.py    the single command layer behind every surface
  watch.py      scheduled runs        approvals.py   draft queue
  api.py        loopback HTTP API, webhooks, serves the web UI
  mcp_server.py stdio MCP server      cli.py         the getem command
  web/          templates/ and static/ for the UI
  examples/     bundled copies of examples/        data/   bundled sample domain list
skills/         30 Agent Skills
examples/       one example input per method
fixtures/       offline fixtures for the radar
integrations/   optional Docker Compose stack and webhook examples
docs/           CONTRACTS.md, INTEGRATIONS.md, the research reports, future/ (Phase 2 notes)
scripts/        secret_scan.sh
tests/          offline test suite
```

## Testing and the verification gate

```bash
pytest -q                      # offline; no keys; non-loopback network calls fail the test
bash scripts/secret_scan.sh    # prints nothing and exits 0 when clean
```

The gate from the build prompt, run from the repository root:

```bash
getem doctor
getem list
getem example pe-rollup-radar > /tmp/rr.json
getem run pe-rollup-radar -i examples/pe-rollup-radar.json --offline --provider mock
getem watch pe-rollup-radar --offline
getem history pe-rollup-radar
for m in $(getem list --slugs); do getem run "$m" -i "examples/$m.json" --offline --provider mock; done
getem serve --port 8765 &
curl -fsS http://127.0.0.1:8765/ ; curl -fsS http://127.0.0.1:8765/api/health ; curl -fsS http://127.0.0.1:8765/api/methods
# and the MCP handshake shown under "MCP"
```

In the per-method loop every example exits 0 except `content-format-arbitrage`, which
exits 5 (partial): its example has no `videos` sample, so that step is marked missing.

Use a scratch data folder for experiments: `GETEM_HOME=/tmp/getem-try getem ...`.

The recorded gate run is in [docs/BUILD_REPORT.md](docs/BUILD_REPORT.md).

## Limitations

- **The live sources were not reachable from the build sandbox.** WhoisDS, RDAP, SEC
  EDGAR, Cert Spotter and the other public APIs were checked by hand on Dec 18, 2026 (see
  [docs/Rollup_Radar_Reel_and_Proposal.md](docs/Rollup_Radar_Reel_and_Proposal.md)), but
  getem's parsers for them are tested only against hand-written fixtures in
  `fixtures/rollup-radar/` and fake loopback servers. Expect to adjust a parser the first
  time a live format differs.
- No real Ollama was available in the sandbox. Provider selection and a full run are
  tested against a fake loopback server that speaks `/api/tags` and
  `/v1/chat/completions`.
- The Docker Compose file was checked with `docker compose config` only; the stack was not
  started. The optional extras (Scrapling, Docling) were not installed; their fallback
  paths are what the tests cover.
- The MCP server was exercised with scripted JSON-RPC messages, not with a desktop client.
- The radar signal is thin. One test day gave one flagged name out of about 15,000 new
  `.com` names, and most flagged names are ordinary shops. Trends need weeks of history.
- The free WhoisDS list covers only the last few days, and source formats and terms can change.

## Phase 2 (not built)

The krypt.cc visual style, the standalone Krypt app facets and a launcher are described in
[docs/future/krypt_inspiration.md](docs/future/krypt_inspiration.md). None of it is built.
The UI keeps its navigation in one facet registry (`getem/web/facets.py`) and talks to the
backend only through the JSON API, so a new look can be added without touching the engine.
