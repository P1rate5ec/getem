# angus-methods v2

A Python toolkit that turns 29 business methods from Angus Sewell's videos into research workflows you can run. Each tool carries the verdict, caveats, sources and legal notes from an independent critical review. The risky tools ship with blocking compliance checks.

v2 is a rewrite guided by an LLM-council review (Claude Opus, Sonnet and Haiku, with Opus as chairman). See [COUNCIL_REVIEW.md](COUNCIL_REVIEW.md) for what was found, verified, rejected and changed.

It uses the standard library only (Python 3.10+). pytest is the only dev dependency.

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

angus-methods list                                   # all 29 tools, verdicts, risk flags
angus-methods describe police-auction-arbitrage      # inputs (with item schemas), steps, connectors, compliance
angus-methods example police-auction-arbitrage > in.json      # bundled example (--skeleton for a blank one)
angus-methods doctor                                 # providers, connector keys, cache, spec lint

export ANTHROPIC_API_KEY=...                         # Claude is used automatically when this is set
angus-methods run police-auction-arbitrage -i in.json --out runs/        # writes .md + .json
angus-methods run ai-search-visibility -i in.json --model claude-haiku-5-5
angus-methods run review-tone-signal -i in.json --provider mock          # offline dry run, no key needed
pytest -q
```

You can also run it without installing: `python -m angus_methods ...`.

## How it works

Each tool is a **ToolSpec**: typed inputs, a list of steps, compliance checks and report metadata. The Runner executes it like this:

1. **Validate.** Types, choices, required fields, per-item schemas for list inputs and min_items are checked. Booleans are rejected in number fields. Bad input exits with code 4 and prints a one-line message, never a traceback.
2. **Compliance (pre-run).** Checks fail closed: an unknown check, a crashing check, or a `when` clause that can't be evaluated all count as **BLOCK**. Deception detection normalises text (curly quotes, zero-width characters, word boundaries, negation), and only "intent" fields are scanned. Corpus data such as reviews and posts is exempt. CASL/GDPR consent is checked per record: a basis, a date, expiry (express consent does not expire; implied consent lasts 24 months after a purchase or 6 months after an inquiry), unsubscribes, and blocked sources such as enrichment or de-anonymisation tools.
3. **Gather.** Data comes from your input first, then a code hook, then a **free connector**, and is otherwise marked *missing*. The report never pretends missing data exists.
4. **Analyze.** Deterministic code analyzers do all the arithmetic, such as margins, max bids, win rates with Wilson intervals, trends, outliers and mention rates, so the LLM never has to.
5. **LLM steps.** Prompts fence all user and connector data as `<data trust="untrusted">` (a prompt-injection defence), mask emails, and enforce a prompt budget. Steps that declare a JSON schema use native structured output and are re-validated. Independent steps run in parallel. A step whose evidence is all missing is skipped, and one with partial evidence is marked *degraded*.
6. **Output scan and report.** Generated text is scanned again for deceptive tactics and trade directives. The Markdown report and the JSON (schema_version 2) include a status banner, a data-completeness table, usage and cost, disclaimers, the state of the art for 2025–2026, and provenance (source_url and retrieved_at on every connector record).

## Providers

| --provider | Notes |
|---|---|
| `auto` (default) | Anthropic if ANTHROPIC_API_KEY is set, then OpenAI-compatible if OPENAI_API_KEY or OPENAI_BASE_URL is set, otherwise mock |
| `anthropic` | Native Messages API. The default model is claude-sonnet-5-5; override it with --model or ANGUS_ANTHROPIC_MODEL. Uses structured outputs (output_config json_schema), prompt caching on the system prompt, and refusal detection |
| `openai` | Any OpenAI-compatible endpoint. Uses json_schema strict mode with a json_object fallback and max_completion_tokens; temperature is sent only when set. Local endpoints such as Ollama or vLLM need no key |
| `mock` | Schema-shaped placeholder output with a DRY RUN banner |

All HTTP goes through one client. It retries 408, 425, 429, 5xx and 529 with exponential backoff, jitter and Retry-After, and has per-request timeouts. Key headers are not forwarded on redirects. LLM responses and connector results are cached on disk at ~/.cache/angus-methods, or ANGUS_CACHE_DIR if set. Turn the cache off with --no-cache or ANGUS_NO_CACHE=1. Connector results expire after 12 hours.

## Free and legal connectors

| Connector | Source (no key unless noted) | Used by |
|---|---|---|
| hn_search | Hacker News (Algolia API) | dying-app-replacement, angry-crowd-market-research |
| stackexchange_search | Stack Exchange API | available for custom specs and plugins |
| usaspending_awards, sbir_awards | USAspending.gov. The SBIR.gov API is tried first and falls back to SBIR/STTR-labelled USAspending awards | sbir-award-research |
| canadabuys_tenders | CanadaBuys open data (Government of Canada) | government-bid-arbitrage via gov_opportunities (jurisdiction CA) |
| sam_opportunities | SAM.gov (**SAM_API_KEY**) | government-bid-arbitrage via gov_opportunities (jurisdiction US) |
| osm_businesses, osm_nearby | OpenStreetMap Overpass with mirror fallback, and Nominatim (ODbL) | local-business-site-outreach, closed-business-lead-list |
| wikipedia_summary | Wikipedia REST API | celebrity-guest-pitch |
| fetch_pages | Public pages you list; robots.txt is respected | company-lingo-research |
| youtube_channel_videos | YouTube Data API v3 (**YOUTUBE_API_KEY**) | outlier-clip-analysis |
| llm_probe | Asks your configured model the buyer questions (it costs tokens and is counted in the run cost) | ai-search-visibility |

Use --offline to skip all connectors. Set ANGUS_CONTACT=you@example.com to put a contact address in the User-Agent, as OSM and SEC policies ask. Nothing scrapes sites that forbid it, and nothing logs into accounts.

## Exit codes

0 ok · 1 step error · 2 usage error · 3 blocked by compliance · 4 invalid input · 5 partial (some evidence missing or degraded)

## Safety rails that are not optional

- **CASL/GDPR consent gating.** Outreach tools refuse records without a valid basis and date. The unsubscribe footer and sender identification are added by code, not by the LLM.
- **No impersonation or deception.** Tactics such as fake reviews, pretexting, posing as a customer or a mystery shopper, and burner accounts are blocked before and after generation.
- **Not financial advice.** jet-tracking-ma-signals is rated high risk. It requires a not-an-insider attestation, and its output is scanned for buy and sell directives.
- Attestations such as clip rights, licences and reward disclosure are enforced as blocking checks where the law needs them.

## Layout

```
angus_methods/
  core/        spec, schema, http (retry/cache), llm (providers), compliance, pipeline, report, registry
  analyzers.py deterministic analyzers (registry: @analyzer)
  connectors/  free/open-data connectors (registry: @connector)
  tools/       29 generated tool modules (+ hand-written hooks)
  examples/    bundled example inputs
skills/        29 Agent Skills (SKILL.md + references/ + assets/), generated
tools_gen/     generator: build.py, v2_patches.py, SOTA brief
tests/         122 tests (no network; a fake HTTP server is used for the providers)
```

Rebuild the generated tools and skills with `python tools_gen/build.py`. The build lints every spec and fails if any analyzer, hook, connector or step reference is missing.

## Adding a tool or plugin

Drop a module that defines a `BaseTool` subclass with a `spec` into angus_methods/tools/, or into a package listed in ANGUS_PLUGINS. A broken plugin is reported by `doctor` and does not stop the other tools from loading. Use `@analyzer`, `@connector` and `register_check` to extend them. Built-in check names cannot be overridden.
