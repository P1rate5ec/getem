# getem shared data contracts (Phase 1)

Every part of getem builds against these shapes. `getem/service.py` is the only
command layer: the CLI, the web UI, the HTTP API, webhooks, the MCP server and the
scheduler all call it and return or render its envelope unchanged.

All timestamps are UTC ISO 8601 with seconds (`2026-12-17T14:03:11+00:00`). Dates
are `YYYY-MM-DD`. ISO weeks are `YYYY-Www` (`2026-W51`). Missing data is `null`
in JSON and "—" in tables and pages. It is never invented.

## 1. Service result envelope

Returned by every public function in `getem.service`.

```json
{"ok": true, "status": "ok", "exit_code": 0, "data": {}, "errors": [], "warnings": []}
```

| Field | Type | Meaning |
|---|---|---|
| `ok` | bool | `true` when `status` is `ok` or `partial` |
| `status` | str | `ok` \| `partial` \| `blocked` \| `invalid` \| `error` \| `usage` |
| `exit_code` | int | `0` ok, `1` error, `2` usage, `3` blocked, `4` invalid, `5` partial |
| `data` | any | the payload, or `null` when the call failed before producing one |
| `errors` | list[str] | why it failed or was blocked |
| `warnings` | list[str] | non-blocking notes |

`usage` (exit 2) covers an unknown method, an unknown provider and bad arguments.
A blocked or invalid run still returns `data` (the run record) so every surface
can show the compliance table.

Surface mapping:

- CLI: process exit code = `exit_code`.
- HTTP: `200` for ok and partial, `400` invalid, `403` blocked, `404` unknown
  method or route, `422` other usage errors, `500` error. The body is always the envelope.
- MCP `tools/call`: `structuredContent` is the envelope, `isError` is `not ok`.

## 2. Run record

One row in `runs`. Runs are append-only: the store rejects UPDATE and DELETE.

| Field | Type | Notes |
|---|---|---|
| `run_id` | str | `run_` + 16 hex chars |
| `method` | str | method slug |
| `status` | str | `ok` \| `partial` \| `blocked` \| `invalid` \| `error` |
| `exit_code` | int | as in the envelope |
| `provider` | str | `mock` \| `ollama` \| `anthropic` \| `openai` |
| `model` | str | model id (`mock` for mock) |
| `offline` | bool | connectors were skipped |
| `dry_run` | bool | the mock provider was forced |
| `surface` | str | `cli` \| `api` \| `web` \| `webhook` \| `mcp` \| `watch` \| `python` |
| `started_at`, `finished_at` | str | UTC |
| `input` | object | the cleaned input, emails masked |
| `result` | object | the pipeline JSON, `schema_version: 2`, unchanged from v2 (`tool`, `status`, `run`, `input`, `errors`, `warnings`, `disclaimers`, `compliance`, `steps`) |
| `report_md` | str | the Markdown report |

`service.run_method` returns the run record as `data`, plus two counters:
`signals_stored` (int) and `approvals_created` (list of `approval_id`).

Two runs of the same input are "the same" when `status`, `exit_code` and `result`
match after removing the volatile fields: `result.run.started_at`,
`result.run.finished_at`, `result.run.seconds`, every `steps[].seconds`, and any
`retrieved_at` value. `service.stable_view(record)` does exactly this, and the
cross-surface test uses it.

## 3. Signal

A scored item from a radar method. A step publishes signals by returning a dict
with a `signals` list; the service layer stores them. Unique on
(`method`, `kind`, `key`): a repeat sighting updates `last_seen`, `score`,
`reasons` and `evidence` under the rules below, and never changes `outcome`.

| Field | Type | Notes |
|---|---|---|
| `signal_id` | str | `sig_` + 16 hex of sha256(`method|kind|key`), so it is stable |
| `method` | str | method slug |
| `kind` | str | e.g. `domain` |
| `key` | str | e.g. the domain name, lower case |
| `trade` | str \| null | e.g. `electrical` |
| `score` | int | 1 to 10, computed in code, never by an LLM |
| `reasons` | list | `[{"factor": str, "points": number, "detail": str, "checked": bool}]`, in the order applied (`checked` optional; the Roll-Up Radar sets it on every reason) |
| `evidence` | list | Evidence refs (section 4) |
| `first_seen`, `last_seen` | str | date of the feed or observation, `YYYY-MM-DD` |
| `outcome` | str | `pending` \| `confirmed` \| `false` |
| `score_version` | str \| null | version of the scoring rules (`_rollup.SCORE_VERSION`); the latest run's value |
| `filter_version` | str \| null | version of the keyword/filter lists (`_rollup.FILTER_VERSION`); the latest run's value |
| `registered_on` | str \| null | domain registration date from RDAP, `YYYY-MM-DD` (1985-01-01 to tomorrow) |
| `form_d_filed_on` | str \| null | filing date of the earliest matched Form D, `YYYY-MM-DD` |
| `origin` | str \| null | `domain` (found in the domain feed) or `filing` (found by filing-first Form D search); how it was FIRST found, never overwritten |
| `confirmed_on` | str \| null | latest outcome's announcement date (section 7) |
| `proof_url` | str \| null | latest outcome's proof link (section 7) |
| `lead_days` | int \| null | `confirmed_on - first_seen` in days; null when `confirmed_on` is missing. May be negative |
| `unproven` | bool | derived, not stored: `outcome == "confirmed"` and no `proof_url` |

The last nine fields were added in schema v3 / export layout v2. They are null
when unknown (including every signal stored before v3), never invented.
`Store.upsert_signal(method, signal, run_id=None)` and `upsert_signals` copy
`score_version`, `filter_version`, `registered_on`, `form_d_filed_on` and
`origin` from the signal dict when present and non-empty; absent keys keep what
is stored. The outcome fields are only ever written by `record_outcome`: if a
signal dict carries `outcome`, `confirmed_on`, `proof_url` or `lead_days`, they are ignored.

`score = clamp(round(base + sum(points)), 1, 10)`. The base and every
adjustment appear in `reasons`, so the list always explains the number.

`signal_id` is pinned by a test (`pe-rollup-radar|domain|texasroofinggroup.com`
→ `sig_1c6dc19c4f412ade`). The key is stripped and lower-cased first. It must
never change for an existing key.

### 3.1 Re-runs keep the best evidence (`store.merge_best`)

A re-run where a source was not checked must not lower a score or erase what an
earlier run found; a re-run with real, checked evidence may lower it.

- A reason is *unchecked* when it has `"checked": false`, or (with no `checked`
  flag) has 0 points and a `detail` starting with `not checked`, `not run`,
  `unavailable`, `skipped` or `none supplied`. Any reason with non-zero points
  is checked. Emitters may set `"checked": true|false` explicitly.
- Factor by factor, a checked new reason replaces the old one (so a parked site
  or "no Form D matched" can lower the score). An unchecked new reason keeps the
  earlier checked reason. A follow-on factor missing from the new run
  (`registrar` after `registration`, `form_d_amount` after `form_d`) travels with
  the carried factor before it.
- When anything was carried, the score is recomputed from the merged reasons if
  both the old and new reasons add up to their scores; otherwise the higher of
  the two scores is kept. A re-run with no reasons at all can raise the score but
  never lower it.
- Evidence of a carried factor is kept; evidence of a factor the new run checked
  and replaced is dropped from `evidence`; facts unrelated to any factor (e.g.
  `newly_registered` feed sightings) are always kept. Evidence is de-duplicated
  on (`source`, `source_url`, `fact`), newest wins.

### 3.2 Dates from input are validated (`store.valid_day`)

- A date is accepted only as a real calendar date (`YYYY-MM-DD`, or a timestamp
  whose first 10 chars are one) between `MIN_DAY` (2000-01-01;
  `MIN_REGISTERED_DAY` 1985-01-01 for `registered_on`) and tomorrow UTC
  (`FUTURE_SLACK_DAYS = 1`, for time zones).
- An unbelievable `first_seen`/`last_seen` is not stored: today's date is used
  and a note is returned (`upsert_signals_detailed` → `{stored, notes}`;
  `run_method` copies up to five notes into `warnings`). A bad
  `registered_on`/`form_d_filed_on` leaves the stored value as it was, with a note.
- `first_seen` only moves earlier, and only when the sighting carries a real
  dated feed date; it never moves into the future. `last_seen` only moves later.
  A record with `first_seen > last_seen` is put in order. A bad date stored
  before v3 is replaced on the next sighting.

### 3.3 Score history (`signal_scores`)

`{score_id, signal_id, at (UTC), run_id, score, score_version, filter_version,
incoming_score, change}`, oldest first. `score` is the stored score after the
merge, `incoming_score` what the run itself computed. `change` is `new`,
`raised`, `lowered`, `rescored` (same score, new `score_version`), `held` (the
run would have lowered it but missing evidence was carried; logged once per
streak, not every day) or `migrated` (one row per signal written by the v3
migration, `at` = its `last_seen`). An unchanged re-run adds no row.

### 3.4 Export layout (`service.EXPORT_LAYOUT_VERSION = 2`)

Columns and fields are only ever APPENDED: never renamed, removed or reordered.
To add one, append it to both tuples, raise the version and document it here.

CSV (`service.SIGNAL_CSV_COLUMNS`, `signals_csv`, `getem signals --format csv`, `/api/signals?format=csv`):

```
v1: signal_id, method, kind, key, trade, score, first_seen, last_seen, outcome, reasons, sources
v2: + score_version, filter_version, registered_on, form_d_filed_on, origin,
      confirmed_on, proof_url, lead_days, unproven
```

`reasons` is `factor (+points)` joined by `; `, `sources` the distinct evidence
URLs (sorted) joined by a space, `unproven` is `yes`/`no`, unknown is an empty cell. Any
cell starting with `=`, `+`, `-` or `@` (after leading whitespace) is prefixed
with `'` so a spreadsheet reads it as text.

JSON (`service.SIGNAL_JSON_FIELDS`): every stored signal returned by any
surface has exactly these fields in this order: `signal_id, method, kind, key,
trade, score, reasons, evidence, first_seen, last_seen, outcome` (v1) then the
nine v2 fields above. `service.signals_export(method=None, **filters)` returns
`{layout_version, fields, signals}`.

## 4. Evidence and provenance

Every fetched fact carries where it came from.

| Field | Type | Notes |
|---|---|---|
| `source` | str | connector name (`rdap_lookup`), or `input` / `fixture` for supplied data |
| `source_url` | str \| null | the URL fetched, or the file path for a fixture |
| `retrieved_at` | str | UTC |
| `fact` | str | short label of what was found (`registration`, `site_status`, `form_d`, …) |
| `data` | object | the fields found; missing fields are `null` |

Names and roles of people listed in a public Form D (`related_persons`) are kept in the
local store only. `run_method`, `get_run`, `history`, `search_signals`, `signals_export`,
`signal_history` and `record_outcome` leave the field out on every surface. The opt-in is
`include_people=True` on `search_signals` / `signals_export` (`getem signals
--include-people`, `/api/signals?people=1`, `/api/signals/export?people=1`) and on the weekly
brief. MCP has no opt-in.

The `evidence` table (an audit mirror of what each run supplied) holds one row
per (`signal_id`, `source`, `source_url`, `fact`), enforced by a unique index.
A re-run that supplies the same evidence refreshes that row's `run_id`,
`retrieved_at` and `data` instead of adding a row. The v3 migration kept the
newest copy of each duplicate and moved the older copies to
`evidence_v2_duplicates` (nothing was deleted outright).

Connector records keep the v2 rule (`source_url` and `retrieved_at` on every
record) and add `source`. A connector that could not run does not return a fake
record: the gather step is marked `missing` with the reason.

## 5. Trade weekly counts

| Field | Type | Notes |
|---|---|---|
| `method` | str | method slug |
| `trade` | str | trade label |
| `iso_week` | str | `YYYY-Www`, from the signal's `first_seen` |
| `count` | int | distinct signals first seen that week |

Derived from `signals`, so re-running the same day's feed never double counts.

Week-over-week change (`Store.trade_change`, `history(...)["trade_change"]`, the
CHANGE column of `getem history`): one row per trade
`{method, trade, iso_week, count, previous_week, previous_count, change}`.
`iso_week` is the latest week with data for the method, `previous_week` the ISO
week immediately before it (`2027-W01` → `2026-W53`). When the method has no
data in `previous_week`, `previous_count` and `change` are null ("—"): weeks
months apart are never compared as if adjacent. A trade absent from a week that
has data counts 0.

## 6. Approval

Anything outbound is a draft that waits here. getem has no sender: approving a
draft records the decision and nothing else. The person sends it themselves.

| Field | Type | Notes |
|---|---|---|
| `approval_id` | str | `apr_` + 16 hex |
| `kind` | str | e.g. `outreach_draft` |
| `payload` | object | `{method, run_id, title, drafts, consent_note}` |
| `status` | str | `pending` \| `approved` \| `rejected` \| `expired` |
| `created_at`, `expires_at` | str | UTC; default expiry 14 days |
| `decided_at` | str \| null | UTC |
| `note` | str \| null | the reviewer's note |

Only a pending approval can be decided. A pending approval past `expires_at`
becomes `expired` and can no longer be approved. An approval is created for every
ok or partial run of a method tagged `outreach` or carrying a `consent_required`
check. Consent gating still runs first: a blocked run creates no approval.

## 7. Outcome and audit log

- Outcome: `{outcome_id, signal_id, outcome (pending|confirmed|false), note, recorded_at,
  confirmed_on, proof_url, lead_days}`. Append-only (triggers reject UPDATE and
  DELETE on `outcomes`); `Store.outcome_history(signal_id)` lists them oldest
  first. Recording one copies `outcome`, `confirmed_on`, `proof_url` and
  `lead_days` onto the signal, so the signal carries the latest (a later
  `false` or `pending` clears the confirmation date). A re-run never changes them;
  if `first_seen` later moves earlier, the signal's `lead_days` is recomputed.
  - `confirmed_on`: date of the first public announcement, strict `YYYY-MM-DD`,
    2000-01-01 to tomorrow; only with `confirmed`.
  - `proof_url`: an `http://` or `https://` link with a host, no spaces or
    control characters, at most 2000 chars; with `confirmed` or `false`.
  - `lead_days`: `confirmed_on - first_seen` in days, null without `confirmed_on`.
  - `confirmed` without `proof_url` is accepted, flagged `unproven: true`, with a warning.
  - Bad details return `usage` and nothing is written.
- Audit log: `{id, at, surface, action, detail}`. Written for every run, approval
  decision, outcome and settings change. Secrets are scrubbed before writing.

## 7a. Scoreboard

`service.scoreboard(method="pe-rollup-radar")` (`method=None` = every method)
counts how stored signals turned out. Shape of `data`:

```json
{"method": "pe-rollup-radar", "min_decided": 20,
 "total": 27, "pending": 4, "confirmed": 17, "false": 6, "decided": 23,
 "confirmed_unproven": 2, "sample_too_small": false, "hit_rate": 0.7391,
 "lead_days": {"n": 5, "median": 20, "min": 5, "max": 40},
 "by_version": [{"score_version": null, "filter_version": null, "origin": null, "total": 1, ...same keys...},
                {"score_version": "score-1", "filter_version": "filter-1", "origin": "domain", ...}]}
```

- `decided = confirmed + false`; `hit_rate = confirmed / decided`, rounded to 4
  places. While `decided < SCOREBOARD_MIN_DECIDED` (20), `sample_too_small` is
  true and `hit_rate` is null: withheld, not zero. The same rule applies per
  `by_version` group.
- `lead_days` summarises confirmed signals that have a `lead_days` (median may be
  a .5 float); all null when `n` is 0.
- `by_version` groups by (`score_version`, `filter_version`, `origin`), sorted with
  nulls (signals stored before versions existed) first; each group carries its
  `origin` (`"domain"`, `"filing"` or null), so filing-first signals are never
  pooled with domain signals.
- `confirmed_unproven` counts confirmed signals without a proof link; unproven
  confirmations still count in the hit rate. Warnings say when the sample is too
  small and when proofs are missing.
- Audit log: `{id, at, surface, action, detail}`. Written for every run, approval
  decision, outcome and settings change. Secrets are scrubbed before writing.

## 8. Settings

Resolved in this order: environment, then the `settings` table, then the default.
Every `GETEM_*` variable also accepts its old `ANGUS_*` name.

| Setting | Env | Default |
|---|---|---|
| Data dir | `GETEM_HOME` | `~/.local/share/getem` |
| Database | `GETEM_DB` | `<GETEM_HOME>/getem.db` |
| Cache dir | `GETEM_CACHE_DIR` | `~/.cache/getem` |
| Provider | `--provider` / `GETEM_PROVIDER` | `auto`: Ollama if reachable, else mock |
| Model | `GETEM_MODEL` | `qwen3` for Ollama |
| Ollama URL | `GETEM_OLLAMA_URL` | `http://localhost:11434/v1` |
| Allow cloud in `auto` | `GETEM_ALLOW_CLOUD=1` | off |
| Contact for User-Agent | `GETEM_CONTACT` | none ("Name email") |
| All network off | `GETEM_OFFLINE=1` | off |
| Host switches | `GETEM_NET_DENY`, `GETEM_NET_ALLOW` | none (comma-separated hosts) |
| changedetection.io | `GETEM_CHANGEDETECTION_URL`, `GETEM_CHANGEDETECTION_KEY`, `GETEM_CHANGEDETECTION_ALLOW_REMOTE=1` | not configured; loopback only unless remote is allowed |
| Folder `docling_parse` may read | `GETEM_DOCS_ROOT` | any local file the user names |
| Plugins | `GETEM_PLUGIN_PATH` (alias `ANGUS_METHODS_PLUGIN_PATH`) | none |
| API token file | — | `<GETEM_HOME>/api_token` (mode 600, never committed) |

Loopback hosts are always allowed, so local Ollama and local Docker services keep
working with the network switched off.

## 9. Service functions

```
list_methods()                               -> data: [{slug, title, verdict, risk, tags, fetches_data}]
describe_method(slug)                        -> data: describe dict (v2 shape)
example_input(slug, skeleton=False)          -> data: input object
get_playbook(slug)                           -> data: {slug, skill_md}   (skills/<slug>/SKILL.md)
run_method(slug, data, *, provider="auto", model=None, offline=False,
           dry_run=False, surface="python", persist=True, **llm_opts)
                                             -> data: run record
history(method=None, *, limit=20, weeks=8)   -> data: {runs, top_signals, trade_trend, trade_change}
search_signals(method=None, *, q=None, trade=None, min_score=None,
               outcome=None, limit=50, include_people=False)
                                             -> data: [signal]
get_run(run_id)                              -> data: run record
watch(method, *, offline=False, data=None, provider="auto", surface="watch")
                                             -> data: run record (same as run_method)
list_approvals(status=None)                  -> data: [approval]
decide_approval(approval_id, decision, note=None, surface="python")   decision: approve | reject
record_outcome(signal_id, outcome, note=None, surface="python", *,
               confirmed_on=None, proof_url=None)
                                             -> data: signal (with outcome details)
signal_history(signal_id)                    -> data: {signal, scores: [score row], outcomes: [outcome]}
scoreboard(method="pe-rollup-radar")         -> data: section 7a
doctor()                                     -> data: {version, providers, store, connectors, extras, lint, ...}
signals_csv(method=None, **filters)          -> data: {csv}          (layout: section 3.4)
signals_export(method=None, **filters)       -> data: {layout_version, fields, signals}
```

`surface` in `record_outcome` may still be passed positionally (the pre-v3
call), and is accepted as a keyword, which is what the shared contract uses.

CLI: `getem outcome <signal_id> confirmed|false|pending [--date YYYY-MM-DD]
[--proof URL] [--note TEXT]`; `getem signals --history <signal_id>` prints
`signal_history` as JSON; `getem history` shows the CHANGE column from
`trade_change`.

Schema version is 3 (`PRAGMA user_version`). Migration v3 runs in one
transaction: a failure leaves the v2 database untouched.

`history` returns run summaries (no `result` or `report_md`); use `get_run` for
the full record.

## 10. HTTP API (loopback only)

| Route | Method | Service call |
|---|---|---|
| `/api/health` | GET | liveness + version |
| `/api/methods` | GET | `list_methods` |
| `/api/methods/<slug>` | GET | `describe_method` |
| `/api/example/<slug>` | GET | `example_input` |
| `/api/playbook/<slug>` | GET | `get_playbook` |
| `/api/run` | POST | `run_method` — body `{method, input, provider?, model?, offline?, dry_run?}` |
| `/api/runs/<run_id>` | GET | `get_run` |
| `/api/history` | GET | `history` — `?method=&limit=&weeks=` |
| `/api/signals` | GET | `search_signals` — `?method=&q=&trade=&min_score=&outcome=&limit=&people=1&format=csv` (names of people listed in Form Ds only with `people=1`) |
| `/api/approvals` | GET | `list_approvals` — `?status=` |
| `/api/approvals/<id>` | POST | `decide_approval` — body `{decision, note?}` |
| `/api/outcome` | POST | `record_outcome` — body `{signal_id, outcome, note?}` |
| `/api/doctor` | GET | `doctor` |
| `/webhook/<method>` | POST | `run_method` — body is the method input, or `{input, offline?, dry_run?}` |

Every non-GET call needs `Authorization: Bearer <token>`. The server binds to
127.0.0.1 only and rejects a `Host` or `Origin` that is not loopback.
