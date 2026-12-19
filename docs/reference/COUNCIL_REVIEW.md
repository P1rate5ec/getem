# Council review of angus-methods (v1 to v2)

This review was run with a headless port of [karpathy/llm-council](https://github.com/karpathy/llm-council) to the Anthropic Messages API (`council/council_anthropic.py`). It uses the same 3 stages as the original:

1. Each member answers on its own.
2. Each member ranks the anonymised answers ("Response A/B/C"; the FINAL RANKING is parsed).
3. The chairman synthesises the answers and rankings.

Raw output for every stage is in `council/<area>/` (stage1.json, stage2.json, stage3.md, metadata.json, usage.json). It is also in /workspace/angus-methods-council/ on the box.

## Models

| Role | Model |
|---|---|
| Member | claude-opus-5-5 |
| Member | claude-sonnet-5-5 |
| Member | claude-haiku-5-5 |
| Chairman | claude-opus-5-5 (the strongest available) |

The models were listed through /v1/models first. claude-fable-5-2 was listed but failed a ping, so it was left out.

The work was batched into **4 queries**, one per review area, with the full source code included in each prompt (28–60 KB):

- (a) core runtime and providers;
- (b) compliance and safety;
- (c) the 29 tool plugins, the analyzers and free connectors;
- (d) the 29 Agent Skills.

### Peer rankings (average rank, lower is better)

| Area | Opus | Sonnet | Haiku |
|---|---|---|---|
| a core | 1.33 | 1.67 | 3.0 |
| b compliance | 2.0 | **1.0** | 3.0 |
| c tools | 2.0 | **1.0** | 3.0 |
| d skills | **1.33** | 1.67 | 3.0 |

### Tokens and approximate cost

These figures are estimated at list prices: Opus $5/$25, Sonnet $3/$15 and Haiku $1/$5 per million input/output tokens.

| Run | Input tokens | Output tokens | ≈ USD |
|---|---|---|---|
| Final council (4 areas, 7 calls each) | 711,692 | 207,048 | 5.69 |
| First attempt (truncated: thinking used up max_tokens, so it was discarded and rerun with higher limits) | 478,594 | 121,941 | 3.72 |
| v2 end-to-end runs (Sonnet, Haiku) | ≈ 20k | ≈ 19k | ≈ 0.12 |
| **Total** | | | **≈ $9.5** |

## Method

The chairman's prioritised lists (P0, P1, P2) were checked one claim at a time against v1. This was done by running v1, not just reading it (`council/verify_v1.py`). Claims that did not reproduce were dropped. Every fix in v2 has a regression test.

## Findings by area

### (a) Core runtime and providers

| Finding | Verified? | v2 change |
|---|---|---|
| `--model` crashed the mock provider (TypeError) | ✅ reproduced | get_provider filters out kwargs; MockProvider accepts **kw |
| Bad input (non-dict JSON, wrong types) gave tracebacks instead of exit 4 | ✅ | validate() rejects non-dict input; the CLI catches the error and returns exit 4 |
| Output not forced to UTF-8 (crashed on cp1252 consoles) | ✅ | stdout and files are written as UTF-8 |
| Stub or missing data was reported as "ok" | ✅ | gather order input → hook → connector → **missing**; statuses partial and degraded; Data completeness table |
| OpenAI provider: `temperature` rejected by reasoning models; json_object needs the word "JSON"; refusals and None content ignored; finish_reason ignored | ✅ | temperature only if set; max_completion_tokens; json_schema strict with a fallback; raises on refusal; length cut-off becomes degraded |
| JSON parse failures were labelled ok | ✅ | parse_json tolerates fences and prose; schema validation goes to schema_errors and the step is degraded |
| API key required even for local endpoints (Ollama, vLLM) | ✅ | no key needed for non-OpenAI endpoints |
| No retries, backoff, timeouts or caching | ✅ | core/http.py: retries on 408/409/425/429/5xx/529, backoff with jitter, Retry-After, timeouts, disk cache |
| No native Anthropic provider | ✅ (by design) | AnthropicProvider is the default when ANTHROPIC_API_KEY is set. It uses structured outputs (output_config json_schema, with a fallback to prompt-level JSON), cache_control on the system prompt, refusal handling and usage and cost tracking |
| Prompt injection: user data was pasted raw into prompts | ✅ | data is fenced as `<data trust="untrusted">` with `</data` escaped; emails masked; prompt budget |
| Silent truncation of long variables | ✅ | truncation is recorded in the step note |
| Template collisions (input name equal to step name) | ✅ | single-pass substitution, plus a spec lint for collisions |
| Registry fragility (one bad plugin broke everything; subclasses inherited spec) | ✅ | per-plugin errors are collected and shown by doctor; "spec" must be in the class __dict__; difflib suggestions |
| Exit codes were ad hoc | ✅ | IntEnum: 0 ok, 1 error, 2 usage, 3 blocked, 4 invalid, 5 partial |
| "Steps should run concurrently" | ✅ (improvement) | parallel waves of independent LLM steps, --concurrency |
| Mock output not clearly labelled | ✅ | DRY RUN banner; mock output follows the schema |

### (b) Compliance and safety

| Finding | Verified? | v2 change |
|---|---|---|
| `when` conditions failed **open** (a typo or missing key skipped the check) | ✅ | fail closed; supports in, not_in and present |
| Unknown check names or crashing checks were silently ignored | ✅ | they become BLOCK; crashes on unhashable values are fixed |
| register_check could overwrite built-in checks | ✅ | built-in names are refused |
| Deception regex bypassed by curly quotes, zero-width characters and rephrasing | ✅ | text normalisation, word boundaries, a wider pattern set, a negation window ("we never pose as…") |
| Corpus false positives (a review mentioning "fake" blocked the run) | ✅ | input roles; forbidden_terms scans only *intent* fields |
| Consent was a forgeable label: no expiry, provenance or unsubscribe | ✅ | consent_problem(): basis, date, CASL expiry (express never; implied 24 months after a purchase, 6 months after an inquiry), future dates, blocked sources (enrichment, RB2B, Apollo…), unsubscribed; GDPR/EU needs express consent |
| Inputs never enforced (rights_confirmed, sender ID, licence) | ✅ | blocking attestation checks; required_keys for sender identity |
| PII leaked into messages and reports | ✅ | emails masked in prompts and compliance messages; redact_report option |
| LLM output never checked | ✅ | scan_output() for deception and trade directives; flagged steps |
| Disclaimers left to the LLM | ✅ | stamped by code; the CASL footer is added by a hook, not the model |
| Risk ratings too low for jet tracking and referral rewards | ✅ | jet tracking is **high** (finance tags, not-an-insider attestation); referral is medium with reward disclosure |
| Bypass via `jurisdiction: "Canada"`, `prize_type: "raffle"` or `channel: "Email"` | ❌ **rejected**: choices validation already blocks these with exit 4 | none needed (a regression test was added) |
| _consent_required has a precedence bug (Haiku) | ❌ **rejected**: the chairman and a test run show the logic is correct | none |

### (c) Tool plugins and analyzers

| Finding | Verified? | v2 change |
|---|---|---|
| m11 police auction: no sell price per lot, no max bid, fees ignored | ✅ | join_demand matches lots to sold comps; margin handles unpriced rows, max_bid, shipping and roi_per_day; structured bid_plan |
| m28 website visitor: no consent expiry, jurisdiction or footer | ✅ | CONSENT_ITEM item schema, casl_rules, EU express rule, send_list → segment → final_drafts with the footer added in code |
| rank_by put missing values first | ✅ | missing values go last |
| outlier_ratio included the item in its own baseline | ✅ | leave-one-out, min_group 3 |
| ratio_gap divided by zero; no smoothing | ✅ | smoothed, zero supply ranked first |
| trend unsorted; no minimum points | ✅ | sorted, linear regression, at least 5 points, quarters and dates |
| _num failed on "$1,200", "3.5K", "N/A" | ✅ | parse_number |
| keyword_frequency was ASCII-only with English stopwords | ✅ | Unicode, French stopwords, multiple keys |
| filter_records could not express "missing or empty" | ✅ | missing_or_empty operator |
| win_rate case-sensitive; no confidence measure | ✅ | case-insensitive, Wilson CI, min_sample |
| Arithmetic left to the LLM (bids, mention rates) | ✅ | new analyzers bid_pricing, mention_rate, novel_destinations, verify_quotes, join_demand |
| Jet tracking flagged the return to HQ as "novel" | ✅ (found during v2 testing) | HQ airports from the watchlist count as known |
| Dead inputs (declared but never used) | ✅ | spec lint; inputs wired to steps or removed |
| Hand-written hooks overwritten by the generator | ✅ | the generator leaves hook files alone |
| No real data sources | ✅ | 13 free/legal connectors (see the README). Reddit returns 403 to unauthenticated clients and its terms forbid scraping, so it was left out. The SBIR.gov API returns 403, so that connector falls back to USAspending |

### (d) Agent Skills

| Finding | Verified? | v2 change |
|---|---|---|
| Jet skill said "count" (an LLM counting flights); police join and website consent steps broken | ✅ | regenerated; done by code analyzers |
| No build-time checks | ✅ | lint_all; the build exits 1 on any problem |
| Weak trigger descriptions | ✅ | "Helps the user…, with the angus-methods CLI… Use when the user mentions … Not for: …" |
| No progressive disclosure | ✅ | SKILL.md is short; references/evidence.md, prompts.md (with schemas) and sota-2026.md; assets/example-input.json |
| The CLI was never mentioned | ✅ | a "Quick path (with the app)" section, plus a manual path |
| Dict repr appearing in prose; UTF-8 issues in the generator | ✅ | fixed |
| Outdated GEO and other practice; vendor-sourced citations | ✅ | a "Current tools (2025–2026)" section from the SOTA brief; vendor sources labelled |
| `{{answers}}` vs ai_answers mismatch | ❌ **rejected**: the step name resolves correctly | none |
| One reviewer's max-bid formula | ❌ **rejected** as wrong; the implemented formula is max bid = (sell × (1 − fee) / (1 + min ROI) − fixed costs − shipping) / ((1 + buyer's premium) × (1 + tax)) | none |

## Verification of v2

- **Tests:** 122 passed (`pytest -q`). The tests make no network calls. A fake HTTP server tests the Anthropic and OpenAI wire formats, retries and caching. Other tests cover the CLI exit-code matrix, compliance bypass regressions, analyzers, the pipeline, connectors, spec lint and report injection.
- **Build:** `python tools_gen/build.py` reports "built 29 tools, examples and skills; spec lint ok". `angus-methods doctor` shows spec lint ok and 13 connectors.
- **Real end-to-end runs (Anthropic):**
  - police-auction-arbitrage on claude-sonnet-5-5: 1 call, about $0.014, **ok**. It returned a structured bid_plan with max_bid 70.12 and risk notes (stolen goods, thin comps, pickup).
  - ai-search-visibility on claude-haiku-5-5, with the live llm_probe connector: 4 calls, about $0.033, **ok**. mention_rate showed that ExampleForms is missing from both buyer questions.
  - dying-app-replacement on claude-haiku-5-5, with the live HN connector (40 real posts): 2 calls, about $0.034, **partial** (exit 5). This is correct: no shutdown evidence was supplied, so the step is honestly marked degraded.
- **Live connector runs with the mock LLM (free):**
  - sbir-award-research: 25 SBIR/STTR-labelled awards from the USAspending fallback.
  - local-business-site-outreach: OSM HVAC businesses in Hamilton, ON with no website. The first Overpass server returned 502 "at capacity", which led to adding the mirror fallback.
- Issues found while testing and fixed:
  - the connector cache path was fixed at import time;
  - `--no-cache` did not bypass the connector cache;
  - llm_probe tokens were missing from the run cost;
  - the SBIR fallback returned irrelevant large awards because USAspending ORs keywords.

## Not done or limitations

- The YouTube (YOUTUBE_API_KEY) and SAM.gov (SAM_API_KEY) connectors were tested only with a fake server, because no keys were available.
- The OpenSky, EDGAR, eBay and Podcast Index connectors suggested by the council were not implemented. They need keys or have terms that block bulk use.
- There is no persistent send ledger (sqlite) for unsubscribes across runs. Unsubscribes are honoured per input file.
- There are no automated trigger evals for the skill descriptions.
- Prices in core/llm.py are estimates. Check current Anthropic pricing.
