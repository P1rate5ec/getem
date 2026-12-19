# An agent that builds websites for local businesses

> **Run: OK.** Completed.

**Tool:** `local-business-site-outreach` | **Provider:** mock | **Started (UTC):** 2026-12-12T23:01:38+00:00 | **Took:** 47.7s | **LLM calls:** 2 (0 cached), 457 in / 77 out tokens

> **DRY RUN.** The mock provider wrote the LLM sections. Set ANTHROPIC_API_KEY (or use --provider openai) for real analysis.

**Method verdict (from the research report):** Overhyped. Unverified income claim and a thin method.

> **Risk level: MEDIUM**
> - Unsolicited commercial email to Canadians is restricted by CASL; prefer mail or a phone call.

_Not legal, tax or financial advice. Verify facts before acting._

## Compliance checks

| Check | Status | Detail |
|---|---|---|
| no-deception | pass | no deceptive tactics requested |
| no-casl-email | pass | 'channel' ok |

## Data completeness

| Step | Kind | Status | Source / note |
|---|---|---|---|
| prospects | gather | ok | connector:osm_businesses fetched by connector 'osm_businesses' |
| no_site | analyze | ok | code analyzer 'filter_records' |
| site_brief | llm | ok | mock:mock |
| outreach | llm | ok | mock:mock |

## Steps

### 1. prospects (gather, ok)

_fetched by connector 'osm_businesses'_

| name | address | website | phone | category | lat | lon | source_url | retrieved_at | licence |
|---|---|---|---|---|---|---|---|---|---|
| Adam's Air Systems |  |  |  | craft=hvac | 43.2538892 | -79.8256939 | https://www.openstreetmap.org/node/8140447483 | 2026-12-12T23:02:25+00:00 | OpenStreetMap contributors, ODbL |
| Braneida Mechanical Service | 114 Easton Road Brantford |  |  | craft=hvac | 43.1790014 | -80.2424625 | https://www.openstreetmap.org/way/446161782 | 2026-12-12T23:02:25+00:00 | OpenStreetMap contributors, ODbL |
| Cahill Heating | 118 Easton Road Brantford |  |  | craft=hvac | 43.1792586 | -80.2423235 | https://www.openstreetmap.org/way/797105455 | 2026-12-12T23:02:25+00:00 | OpenStreetMap contributors, ODbL |

### 2. no_site (analyze, ok)

_analyzer 'filter_records'_

| name | address | website | phone | category | lat | lon | source_url | retrieved_at | licence |
|---|---|---|---|---|---|---|---|---|---|
| Adam's Air Systems |  |  |  | craft=hvac | 43.2538892 | -79.8256939 | https://www.openstreetmap.org/node/8140447483 | 2026-12-12T23:02:25+00:00 | OpenStreetMap contributors, ODbL |
| Braneida Mechanical Service | 114 Easton Road Brantford |  |  | craft=hvac | 43.1790014 | -80.2424625 | https://www.openstreetmap.org/way/446161782 | 2026-12-12T23:02:25+00:00 | OpenStreetMap contributors, ODbL |
| Cahill Heating | 118 Easton Road Brantford |  |  | craft=hvac | 43.1792586 | -80.2423235 | https://www.openstreetmap.org/way/797105455 | 2026-12-12T23:02:25+00:00 | OpenStreetMap contributors, ODbL |

```json
{
  "filter": {
    "key": "website",
    "equals": null,
    "min": null,
    "max": null,
    "missing_or_empty": true
  },
  "kept": 3
}
```

### 3. site_brief (llm, ok)

[mock:site_brief:b57bc147] Dry-run response. The prompt began: "Prospects without a website: {". Set ANTHROPIC_API_KEY (or OPENAI_API_KEY) for real output.

### 4. outreach (llm, ok)

[mock:outreach:2a2927c9] Dry-run response. The prompt began: "Channel: postcard. Jurisdiction: CA.". Set ANTHROPIC_API_KEY (or OPENAI_API_KEY) for real output.

## Input

```json
{
  "niche": "hvac",
  "area": "Hamilton, Ontario",
  "businesses": [],
  "channel": "postcard",
  "jurisdiction": "CA"
}
```

## Caveats

- The income claim is unverified.
- Cold-pitching pre-built sites has low conversion.
- Postcards sidestep email anti-spam rules; in Canada CASL covers electronic messages.

## Deliberately not implemented

- Scraping Google Maps
- Bulk cold email without consent

## State of the art (2025-2026)

End-to-end: scrape → qualify (no site / bad site / low reviews) → generate a live demo on a subdomain → personalised outreach → hosting retainer. Best existing implementation: [SitePitch (find businesses without websites, deploy demo sites)](https://sitepitch.live/lead-generation-for-web-agencies). Go beyond: Use the official Places API for discovery and physical mail (postcard with a QR to the demo) for first contact — compliant in Canada. Permit-feed trigger: watch municipal open-data business-licence and building-permit feeds for businesses about to open (Toronto, Ottawa etc. publish these).

## Sources (from the research report)

- [CASL: getting consent to send email](https://ised-isde.canada.ca/site/canada-anti-spam-legislation/en/getting-consent-send-email)

Original video: https://www.instagram.com/reel/DgXplbuRZBs/ (Nov 30, 2026)

_Research aid only. Not legal, tax or financial advice. Verify facts before acting._
