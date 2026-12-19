---
name: closed-business-lead-list
description: "Helps the user turn a nearby business closure into a timely sales lead list for competitors, with the getem CLI doing the data work. Use when the user mentions store closure leads, nearby competitors, local sales leads. Not for: scraping google maps; buying or using device-level location data on individuals."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# A closed Starbucks is a lead list

Goal: help the user turn a nearby business closure into a timely sales lead list for competitors. Core idea: spot closed businesses on Google Maps, pitch nearby competitors geofenced ads.

Research verdict: **Useful with caveats**. Good timing idea, but the data source is fragile. Risk: **medium**.

## Hard rules

- Use only platform-native, aggregated ad targeting. No device-level location data purchases.
- Do not: scraping Google Maps.
- Do not: buying or using device-level location data on individuals.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example closed-business-lead-list > in.json        # worked example; edit it with the user's data
getem run closed-business-lead-list -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| closed_business | dict | yes | The business that closed: {name, category, address, closed_date, source_url}. |
| nearby_competitors | list | no ([]) | Nearby businesses in the same category: [{name, address, distance_m, website}]. |
| your_service | str | yes | What you sell them (e.g. local ad campaigns). |

## Manual path (no app)

1. **Collect nearby same-category businesses.** Use the user's 'nearby_competitors' if given. Otherwise the app fetches it from OpenStreetMap businesses near the closed location, with distances. Manual source: Google Places API Nearby Search (official, within its terms); not Maps scraping. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Rank competitors by distance.** Sort the records by 'distance_m' (ascending); records without a value go last; keep the top 20. Settings: key = "distance_m"; descending = false. (Deterministic: the app computes this; do not estimate it.)
3. **Write a timely, honest pitch.** Prompt 'pitch' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Google Places BusinessStatus](https://developers.google.com/maps/documentation/places/android-sdk/reference/com/google/android/libraries/places/api/model/Place.BusinessStatus)
- State of the art: Mostly manual; geofencing vendors sell 'past visitors' audiences, increasingly under regulatory pressure.
- Go beyond: Closure-trigger monitor: periodic Places API checks on a watchlist + local news/permit data, then pitch nearby competitors on standard (non-sensitive) radius ads or local SEO.
- Go beyond: Skip device-level 'every phone that was inside' audiences.
- Full landscape: references/sota-2026.md

## Caveats

- Clever trigger-based sales idea.
- 'Every phone that was inside last month' relies on data brokers; location data is increasingly restricted and privacy-sensitive.
- Scraping Google Maps breaks its terms; use the official Places API.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
