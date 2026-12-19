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
`reasons` and `evidence`, and keeps `first_seen` and `outcome`.

| Field | Type | Notes |
|---|---|---|
| `signal_id` | str | `sig_` + 16 hex of sha256(`method|kind|key`), so it is stable |
| `method` | str | method slug |
| `kind` | str | e.g. `domain` |
| `key` | str | e.g. the domain name, lower case |
| `trade` | str \| null | e.g. `electrical` |
| `score` | int | 1 to 10, computed in code, never by an LLM |
| `reasons` | list | `[{"factor": str, "points": number, "detail": str}]`, in the order applied |
| `evidence` | list | Evidence refs (section 4) |
| `first_seen`, `last_seen` | str | date of the feed or observation, `YYYY-MM-DD` |
| `outcome` | str | `pending` \| `confirmed` \| `false` |

`score = clamp(round(base + sum(points)), 1, 10)`. The base and every
adjustment appear in `reasons`, so the list always explains the number.

## 4. Evidence and provenance

Every fetched fact carries where it came from.

| Field | Type | Notes |
|---|---|---|
| `source` | str | connector name (`rdap_lookup`), or `input` / `fixture` for supplied data |
| `source_url` | str \| null | the URL fetched, or the file path for a fixture |
| `retrieved_at` | str | UTC |
| `fact` | str | short label of what was found (`registration`, `site_status`, `form_d`, …) |
| `data` | object | the fields found; missing fields are `null` |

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

- Outcome: `{outcome_id, signal_id, outcome (pending|confirmed|false), note, recorded_at}`.
  Recording one also updates `signals.outcome`.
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
history(method=None, *, limit=20, weeks=8)   -> data: {runs, top_signals, trade_trend}
search_signals(method=None, *, q=None, trade=None, min_score=None,
               outcome=None, limit=50)       -> data: [signal]
get_run(run_id)                              -> data: run record
watch(method, *, offline=False, data=None, provider="auto", surface="watch")
                                             -> data: run record (same as run_method)
list_approvals(status=None)                  -> data: [approval]
decide_approval(approval_id, decision, note=None, surface="python")   decision: approve | reject
record_outcome(signal_id, outcome, note=None, surface="python")
doctor()                                     -> data: {version, providers, store, connectors, extras, lint, ...}
signals_csv(method=None, **filters)          -> data: {csv}
```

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
| `/api/signals` | GET | `search_signals` — `?method=&q=&trade=&min_score=&outcome=&limit=&format=csv` |
| `/api/approvals` | GET | `list_approvals` — `?status=` |
| `/api/approvals/<id>` | POST | `decide_approval` — body `{decision, note?}` |
| `/api/outcome` | POST | `record_outcome` — body `{signal_id, outcome, note?}` |
| `/api/doctor` | GET | `doctor` |
| `/webhook/<method>` | POST | `run_method` — body is the method input, or `{input, offline?, dry_run?}` |

Every non-GET call needs `Authorization: Bearer <token>`. The server binds to
127.0.0.1 only and rejects a `Host` or `Origin` that is not loopback.
