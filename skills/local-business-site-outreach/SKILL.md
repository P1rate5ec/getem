---
name: local-business-site-outreach
description: "Helps the user pitch pre-built websites to local businesses that lack one, with the getem CLI doing the data work. Use when the user mentions businesses without websites, web design leads, local SEO outreach. Not for: scraping google maps; bulk cold email without consent."
metadata:
  verdict: "Overhyped"
  risk: medium
  version: "2.0"
---

# An agent that builds websites for local businesses

Goal: help the user pitch pre-built websites to local businesses that lack one. Core idea: autonomous agent finds local HVAC firms, builds them a website, mails a postcard.

Research verdict: **Overhyped**. Unverified income claim and a thin method. Risk: **medium**.

## Hard rules

- Unsolicited commercial email to Canadians is restricted by CASL; prefer mail or a phone call.
- Cold commercial email or SMS to Canadian businesses needs consent under CASL; use postcards or an identified phone call. ('channel': only postcard, phone.)
- Do not: scraping Google Maps.
- Do not: bulk cold email without consent.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example local-business-site-outreach > in.json        # worked example; edit it with the user's data
getem run local-business-site-outreach -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| niche | str | yes | Business type, e.g. 'HVAC'. |
| area | str | yes | City or region. |
| businesses | list | no ([]) | Businesses you found: [{name, address, website, rating, reviews}]. |
| channel | str | no ("postcard") | Outreach channel. One of: postcard, email, phone. |
| jurisdiction | str | no ("CA") | Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks. One of: CA, US, EU, OTHER. |

## Manual path (no app)

1. **Collect local businesses with weak or no websites.** Use the user's 'businesses' if given. Otherwise the app fetches it from OpenStreetMap (Overpass API), businesses in the area with no website tag. Manual source: Google Places API (official) or local directories; do not scrape Maps. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Keep businesses with no website listed.** Keep records where 'website' matches the filter (missing or blank counts as empty when asked). Settings: key = "website"; missing or empty = true. (Deterministic: the app computes this; do not estimate it.)
3. **Draft a one-page site brief per prospect from public facts only.** Prompt 'site_brief' in references/prompts.md.
4. **Draft a compliant first contact.** Prompt 'outreach' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [SitePitch (find businesses without websites, deploy demo sites)](https://sitepitch.live/lead-generation-for-web-agencies)
- State of the art: End-to-end: scrape → qualify (no site / bad site / low reviews) → generate a live demo on a subdomain → personalised outreach → hosting retainer.
- Go beyond: Use the official Places API for discovery and physical mail (postcard with a QR to the demo) for first contact — compliant in Canada.
- Go beyond: Permit-feed trigger: watch municipal open-data business-licence and building-permit feeds for businesses about to open (Toronto, Ottawa etc. publish these).
- Full landscape: references/sota-2026.md

## Caveats

- The income claim is unverified.
- Cold-pitching pre-built sites has low conversion.
- Postcards sidestep email anti-spam rules; in Canada CASL covers electronic messages.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
