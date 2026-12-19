---
name: aerial-driveway-direct-mail
description: "Helps the user find properties with dirty driveways from aerial imagery and send a direct-mail offer, with the getem CLI doing the data work. Use when the user mentions pressure washing leads, aerial imagery, direct mail postcards. Not for: printing aerial images of the recipient's home on mailers."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Find dirty driveways from space

Goal: help the user find properties with dirty driveways from aerial imagery and send a direct-mail offer. Core idea: compare old and new aerial photos, then mail before/after postcards.

Research verdict: **Useful with caveats**. Works in principle, but the image data is the weak link. Risk: **medium**.

## Hard rules

- Respect imagery licence terms; do not put aerial photos of a recipient's home on the mailer.
- Imagery terms often forbid deriving data; use licensed imagery. Postcards must not mention observed property condition. Ask the user to confirm 'imagery_licence_permits_analysis' explicitly; do not proceed without a yes.
- Do not: printing aerial images of the recipient's home on mailers.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example aerial-driveway-direct-mail > in.json        # worked example; edit it with the user's data
getem run aerial-driveway-direct-mail -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| service_area | str | yes | Neighbourhoods or postal codes you serve. |
| candidates | list | no ([]) | Properties you reviewed: [{address, imagery_date_old, imagery_date_new, stain_score, notes}]. |
| min_stain_score | float | no (6.0) | Minimum 0-10 score to include. |
| own_job_photos | bool | no (true) | Do you have before/after photos of your own past jobs? |
| imagery_licence_permits_analysis | bool | yes | Confirm your imagery licence allows analysis (e.g. Nearmap, your own drone; not Google Maps screenshots). |

## Manual path (no app)

1. **Collect properties with visible driveway staining.** Use the user's 'candidates' if given. Manual source: Licensed aerial imagery (e.g. Google Static Maps under its terms, Nearmap) reviewed by a person or model. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Keep properties above the stain threshold.** Keep records where 'stain_score' matches the filter (missing or blank counts as empty when asked). Settings: key = "stain_score"; min = input 'min_stain_score'. (Deterministic: the app computes this; do not estimate it.)
3. **Flag unreliable detections.** Prompt 'imagery_check' in references/prompts.md.
4. **Draft a respectful postcard.** Prompt 'postcard' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Nearmap Property AI](https://www.nearmap.com/artificial-intelligence)
- State of the art: Per-parcel AI detections (roof condition, pools, solar, debris, surfaces) over frequent high-res captures; DINOv3-based change detection in research (2026).
- Go beyond: Segment driveways with segment-geospatial on a licensed recent imagery source, then compare brightness within the driveway mask across two dates with shadow/vehicle masking.
- Go beyond: Pitch by neighbourhood ('homes on your street with stained driveways') rather than a photo of one person's property, to reduce creepiness.
- Go beyond: For Canada, municipal orthophotos (open data in many cities) can be cheaper than commercial imagery.
- Full landscape: references/sota-2026.md

## Caveats

- Imagery is often stale; shadows and cars hide driveways.
- Mailing someone an aerial photo of their home is creepy; use your own job photos.
- A plain neighbourhood mail-drop may convert just as well.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
