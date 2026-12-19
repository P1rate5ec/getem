# getem integrations

Everything on this page is optional. getem itself needs only Python's standard
library, and every integration below degrades to a clear "missing" note when it is
not there. Nothing is vendored: you install or start each tool yourself.

| Tool | Licence | How getem uses it | Needs |
|---|---|---|---|
| Scrapling | BSD-3-Clause | `scrapling_fetch` connector | `pip install "getem[fetch]"` |
| Docling | MIT | `docling_parse` connector | `pip install "getem[docs]"` |
| changedetection.io | Apache-2.0 | `changedetection_diff` connector | a local instance (compose file) |
| Activepieces (community) | MIT outside its `ee` folders | calls getem's webhook | a local instance (compose file) |
| n8n | fair-code (n8n's own licence) | calls getem's webhook | your own install; not bundled |
| WhisperX | BSD-2-Clause | documented hook: you pass its transcript in as input | your own install |
| Impeccable | Apache-2.0 | documented hook: you pass its findings in as input | `npx impeccable` |

`getem doctor` lists the three connectors and shows whether each extra is installed.

What was and was not verified when this was written (2026-12-19) is stated in each
section. In short: the connectors are covered by offline tests with stand-ins for
Scrapling, Docling and the changedetection.io API; the real packages were not
installed, and the Docker stack was validated with `docker compose config` but not started.

## 1. Connectors

A connector is used by a method's gather step. In a method or plugin spec:

```python
Step("pages", kind="gather", description="Read the listed pages.",
     from_input="documents", source_hint="public pages",
     connector="scrapling_fetch", connector_params={"urls": "$public_urls"})
```

or directly from Python:

```python
from getem.connectors import run_connector
rows, source = run_connector("docling_parse", {"paths": ["/home/me/rfps/tender-41.pdf"]}, {})
```

Every record carries `source` (the connector name), `source_url` and `retrieved_at`.
When a connector cannot run it raises `ConnectorUnavailable`; the gather step is then
marked `missing` with the reason, and the run finishes as `partial`. No record is
invented. Results are cached for 12 hours like every other connector
(`GETEM_NO_CACHE=1` turns the cache off).

### 1.1 `scrapling_fetch(urls, max_chars=15000)`

Fetches the public pages you list, at most 15 per call.

- With Scrapling installed it uses Scrapling's plain HTTP fetcher. Each record has
  `"fetcher": "scrapling"`.
- Without Scrapling it uses getem's standard-library fetcher (the same code as
  `fetch_pages`). Each record has `"fetcher": "stdlib"` and a `fetcher_note` saying why.
- If Scrapling is installed without its fetcher dependencies (`pip install scrapling`
  alone lacks `curl_cffi`), it also falls back and says so. `pip install "scrapling[fetchers]"` fixes that.

Rules it always follows:

- robots.txt is checked before every fetch, and again for the final address after a
  redirect. A disallowed page is reported with a note and never requested. If
  robots.txt cannot be checked, the page is not fetched.
- It sends getem's honest, generic User-Agent (`getem/<version> (research tool)`). Your `GETEM_CONTACT` is sent to `sec.gov` only, never to the sites you fetch.
- `GETEM_OFFLINE`, `GETEM_NET_DENY` and `GETEM_NET_ALLOW` apply.
- One second between two requests to the same site.
- It never uses Scrapling's stealth or browser fetchers, browser impersonation,
  generated browser headers, proxies, cookies or logins. getem does not get around
  anti-bot systems or sign in anywhere. If a site blocks the request, the record
  says so and that is the answer.

Robots.txt is a floor, not permission: read the site's terms before you collect
prices or listings from it.

Record: `source`, `source_url`, `retrieved_at`, `fetcher`, `title`, `text`, and when
relevant `status`, `final_url`, `note`, `fetcher_note`.

### 1.2 `docling_parse(paths, max_chars=60000, max_bytes=52428800)`

Turns local PDF and Office files into Markdown with Docling. Good for RFPs, SBIR
solicitations and long company documents.

- Docling handles `.pdf .docx .pptx .xlsx .html .htm .csv .adoc .asciidoc`.
- `.txt`, `.md` and `.markdown` are read directly and need no Docling.
- Without Docling, a file that needs it is reported with the note
  `Docling not installed: pip install "getem[docs]"`. If nothing in the list could
  be read, the connector is unavailable with that same message and the step is `missing`.

Path rules (local files only):

- No URLs. Use `scrapling_fetch` or `fetch_pages` for web pages.
- No `..` in the path. Symlinks are followed first and the real file is checked.
- Regular files only, with a known extension. No folders, no extensionless files.
- Hidden files and folders are refused (anything under a name starting with a dot,
  such as `~/.ssh` or `~/.config`), and so is getem's own data folder.
- Set `GETEM_DOCS_ROOT=/path/to/folder` to allow only files inside that folder.
  Recommended whenever the API or a flow can choose the paths.
- At most 10 files per call, 50 MB each (5 MB for plain text), 300 pages each.

Docling downloads its models on first use (about 1.6 GB installed with CPU torch per
the feasibility report) and has had parser security advisories: keep it up to date
and do not feed it files from people you do not trust. Check extracted tables and
figures against the original before relying on them.

Record: `source`, `source_url` (a `file://` address), `retrieved_at`, `path`, `title`,
`text`, `format`, `parser` (`docling` or `stdlib`), `bytes`, `truncated`, and `note`
when the file was skipped.

### 1.3 `changedetection_diff(watch=None, tag="", limit=10, max_chars=6000, only_changed=True)`

Reads the latest change for each page your own changedetection.io instance watches.
Use it as the always-on watcher for tender, auction and listing pages.

| Setting | Meaning |
|---|---|
| `GETEM_CHANGEDETECTION_URL` | Base address, for the bundled stack `http://127.0.0.1:5000`. No default: unset means the connector is unavailable. |
| `GETEM_CHANGEDETECTION_KEY` | The API key from changedetection.io, Settings > API. Sent as the `x-api-key` header and never forwarded on a redirect. |
| `GETEM_CHANGEDETECTION_ALLOW_REMOTE=1` | Only if the instance is on another machine. Without it any non-loopback address is refused. With it the address must be `https`. |

API calls made (changedetection.io REST API v1, from the project's `docs/api-spec.yaml`):

- `GET /api/v1/watch` (optionally `?tag=`): the watch list.
- `GET /api/v1/watch/<uuid>/history`: the snapshot timestamps.
- `GET /api/v1/watch/<uuid>/difference/previous/latest?format=text`: the diff, with
  `(added)` and `(removed)` line prefixes.

`watch` narrows the list: a UUID, part of the URL or title, or a list of those.
Watches are returned most recently changed first. A watch with fewer than two
snapshots is listed with empty text and a note, because there is nothing to compare.

Record: `source`, `source_url` (the watched page), `api_url` (the local call the diff
came from), `retrieved_at`, `watch_uuid`, `title`, `last_changed`, `last_checked`,
`snapshots`, `from`, `to`, `text`, `truncated`, `note`.

Not verified against a running changedetection.io: the endpoints and fields come
from its published API spec and the tests use a stand-in server.

### 1.4 Local services and the network rails

getem's HTTP client refuses loopback and private addresses by default (so a page fetch or
a probe can never reach a service on your machine or network). Two narrow exceptions:

- The configured changedetection.io URL (`GETEM_CHANGEDETECTION_URL`) and the configured
  Ollama URL (`GETEM_OLLAMA_URL`, default `http://localhost:11434`) are opened for their own
  connector or model calls only. Nothing else needs to be set for them.
- Any other local service, for example another OpenAI-compatible model server, must be
  named exactly in `GETEM_NET_ALLOW_LOCAL` as `host:port` pairs, comma-separated
  (`GETEM_NET_ALLOW_LOCAL=127.0.0.1:1234`). There is no wildcard, and link-local or
  cloud-metadata addresses cannot be opened at all.

`GETEM_OFFLINE`, `GETEM_NET_DENY` and `GETEM_NET_ALLOW` apply to every call, and are checked
again on every redirect hop.

## 2. The local Docker stack

`integrations/docker-compose.yml` runs changedetection.io and Activepieces (with the
Postgres and Redis that Activepieces needs). See `integrations/README.md` for start,
stop and the settings file.

- Every published port is bound to 127.0.0.1: changedetection.io on
  http://127.0.0.1:5000, Activepieces on http://127.0.0.1:8080. Postgres and Redis
  publish nothing.
- Images are pinned: `dgtlmoon/changedetection.io:0.71.4`,
  `activepieces/activepieces:0.95.0`, `pgvector/pgvector:0.8.0-pg14`, `redis:7.0.7`.
- Data lives in named volumes. Secrets come from a settings file you keep outside
  the repository; `integrations/env.example` is the empty template.
- Activepieces telemetry is switched off.

Both projects publish security fixes often (the feasibility report lists CSRF and
SSRF advisories for changedetection.io and a CVE plus a notice to self-hosters for
Activepieces). Keep them on loopback, set a password in changedetection.io, and raise
the image tags when fixes come out. Activepieces' community edition is free to run
for yourself or a client; single sign-on, audit logs and embedding it in your own
product are paid features.

## 3. Flows that call getem (n8n, Activepieces)

`getem serve` listens on 127.0.0.1:8765. A flow runs a method with:

```bash
curl -sS -X POST "http://127.0.0.1:8765/webhook/government-bid-arbitrage" \
  -H "Authorization: Bearer $(cat "${GETEM_HOME:-$HOME/.local/share/getem}/api_token")" \
  -H "Content-Type: application/json" \
  --data-binary @integrations/webhooks/payload-with-options.json
```

The body is the method's input, or `{"input": {...}, "offline": true, "dry_run": true}`.
The answer is the service envelope (`ok`, `status`, `exit_code`, `data`, `errors`,
`warnings`). HTTP 200 is ok or partial, 400 invalid input, 401 missing or wrong token,
403 blocked, 404 unknown method.

Webhooks take the bearer token only (a browser login does not work for them). Every other
route also needs a login or the token; only `GET /api/health` is open. So a flow that reads
results (`/api/signals`, `/api/history`, ...) sends the same `Authorization` header.

A webhook call to `pe-rollup-radar` is one run for one day. It does not catch up missed
days, keep the gap ledger or run the Form D re-check. For the daily radar use the job in
`integrations/schedule/` (see `docs/DAILY_RUN.md`), and let a flow react to its results.

Examples are in `integrations/webhooks/`: a shell script, two payloads, an n8n
workflow and the settings for an Activepieces HTTP step.

What a flow must not do:

- Retry or route around a 403. A blocked run means a consent, anti-deception or
  not-advice check failed. Show it to a person.
- Send anything on getem's behalf. getem has no sender. Outreach methods leave
  drafts in the approval queue; a flow may tell you drafts are waiting and no more.
- Carry the token in an exported flow. Keep it in the tool's credential store.

### Reaching getem from a container

getem binds 127.0.0.1 only and rejects a `Host` header that is not loopback. A
container has its own loopback, so a flow inside Docker cannot reach the host's
`127.0.0.1:8765` as is. Binding getem to 0.0.0.0 is not an option getem offers, and
you should not add one. The safe choices:

1. Run the automation tool on the host (for example `npx n8n` with
   `N8N_LISTEN_ADDRESS=127.0.0.1`). Nothing else is needed.
2. On Linux, run the automation container with `network_mode: host` and make the tool
   itself listen on 127.0.0.1. Only for tools that can be told to do that.
3. Keep the container on its bridge network and run a narrow forward on the host that
   listens on the Docker bridge address only (`socat` or `ssh -L`; commands in
   `integrations/README.md`). The flow calls `http://host.docker.internal:8765` and
   sends `Host: 127.0.0.1:8765`. Every container on that bridge can then reach the
   port, so the bearer token is the remaining guard. Stop the forward when idle.

Not verified: that Activepieces' HTTP step can override `Host` or reach a private
address. If it cannot, use choice 1 or 2.

## 4. Optional hooks (no connector, no dependency)

These two tools are not imported, installed or called by getem. You run them
yourself and pass their output in as ordinary method input. Extra fields on list
items are accepted by input validation and are fenced as untrusted data in prompts.

### 4.1 WhisperX: transcripts for the clip and content methods

Transcribe audio you have the right to use:

```bash
pip install whisperx            # in its own virtualenv; about 2.6 GB with CPU torch
whisperx clip.mp4 --model small.en --compute_type int8 --output_format json --output_dir transcripts/
```

That writes `transcripts/clip.json` with `segments: [{start, end, text}, ...]`. Join
the text and attach it to the matching item:

```python
import json
segs = json.load(open("transcripts/clip.json"))["segments"]
transcript = " ".join(s["text"].strip() for s in segs)

data = json.load(open("examples/outlier-clip-analysis.json"))
data["clips"][2]["transcript"] = transcript[:4000]
json.dump(data, open("my-clips.json", "w"), indent=2)
```

```bash
getem run outlier-clip-analysis --input my-clips.json
```

Where it goes:

| Method | Field | Effect |
|---|---|---|
| `outlier-clip-analysis` | `clips[].transcript` | Checked: the outlier clips reach the pattern and economics prompts with their transcript, so the notes can cite the spoken hook and not only the title. |
| `video-edit-taste-book` | `reference_videos[].transcript` (or put it in `notes`) | Checked: reaches the first prompt. |
| `content-format-arbitrage` | none | The method works on format counts, so a transcript is not read by it. Use transcripts beforehand to label each video's `format`. |

Notes from the feasibility report: the alignment step downloads NLTK data at run
time, so do the first run with normal internet; speaker diarization needs a Hugging
Face token. Recording or transcribing calls with customers falls under PIPEDA in
Canada (voice is sensitive personal information and needs meaningful consent).
Transcribe your own content, or content you have permission to use.

### 4.2 Impeccable: site audit findings for the outreach methods

Impeccable's detector lists concrete design problems on a page (low contrast, flat
type hierarchy, skipped heading levels and similar):

```bash
npx impeccable detect https://some-local-business.example
```

Copy the findings into a `site_audit` list on the matching item:

```json
{
  "closed_business": {"name": "Example Cafe", "category": "cafe", "address": "1 Main St",
                      "closed_date": "2026-11-30", "source_url": "https://news.example/closure"},
  "your_service": "Website refresh for local cafes",
  "nearby_competitors": [
    {"name": "Corner Coffee", "address": "9 Main St", "distance_m": 120,
     "website": "https://cornercoffee.example",
     "site_audit": ["Low contrast: grey text on the hero image", "Heading levels skip from h1 to h4"]}
  ]
}
```

| Method | Field | Effect |
|---|---|---|
| `closed-business-lead-list` | `nearby_competitors[].site_audit` | Checked: reaches the drafting prompt, so a note can name one specific, true finding. |
| `local-business-site-outreach` | `businesses[].site_audit` | Only prospects with no website are kept by this method, so an audit rarely applies. |

Whether `impeccable detect` has a machine-readable output flag was not checked: see
`npx impeccable detect --help`. The detector flags known patterns; it cannot judge
whether a design suits the business, so read each finding before you cite it. Audit
only the public page, and keep the note honest: say who you are and why you are
writing. Outreach rules do not change: consent checks run first, and any message is
a draft in the approval queue that you send yourself. getem never automates cold
emails to trade shops.

## Excluded on purpose

These were in the 43-repo report and are deliberately left out. getem does not
vendor them, depend on them, ship compose services for them or offer hooks for them.

Licence traps:

| Project | Licence | Why it is out |
|---|---|---|
| Dify | Apache-2.0 plus extra conditions | No multi-tenant service without written permission (one workspace is one tenant) and the logo and copyright must stay in the console. "One instance per client" is a licence requirement, not a tip. The report also notes cross-tenant bugs and a Dify Cloud plugin incident in December 2026. |
| Invoice Ninja | Elastic License 2.0 | No offering it to others as a hosted or managed service with substantial features, and no tampering with the licence-key features. White-labelling needs the paid licence. The report's verdict: not worth it. |
| Typebot | FSL-1.1 | No "Competing Use". Selling a managed Typebot to a client is a grey area that needs the vendor's confirmation. |
| Voice Studio | AGPL-3.0 code | A hands-on report says the default voice model's weights are non-commercial (CC-BY-NC), so paid dubbing built on it would breach the model licence. The report marks the business plan as blocked as described. Not confirmed for the newest version. |

Privacy-risky trackers:

| Project | What it tracks | Why it is out |
|---|---|---|
| Traccar | GPS location of vehicles and people | Tracking staff or anyone else engages privacy law (in Canada PIPEDA; see the Privacy Commissioner's case summary 2009-011 on GPS in company vehicles) and needs notice, purpose and consent processes getem cannot supply. |
| Frigate | Camera footage with object detection | Recording people at a business requires notice before they enter, a defined reasonable purpose and retention and disposal procedures. |
| ActivityWatch | App and window activity on a computer | Fine on your own machine for yourself. Used on staff it is employee monitoring. getem offers no import for it. |

The licences of Traccar (Apache-2.0), Frigate (MIT) and ActivityWatch (MPL-2.0) are
not the problem. What they collect about other people is. getem is a research
workbench for public information and your own data, not a monitoring tool.
