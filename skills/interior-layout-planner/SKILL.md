---
name: interior-layout-planner
description: "Helps the user plan a room layout and shopping list from inspiration photos and real measurements, with the getem CLI doing the data work. Use when the user mentions room layout, interior design, furniture shopping list."
metadata:
  verdict: "Useful with caveats"
  risk: low
  version: "2.0"
---

# Copy an interior designer's taste with ElevenCreative (paid ad)

Goal: help the user plan a room layout and shopping list from inspiration photos and real measurements. Core idea: save 10 rooms you like, give AI your dimensions, get layouts, a video walkthrough and a shopping list.

Research verdict: **Useful with caveats**. A handy workflow, but it's a sponsored post and the offer has ended. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example interior-layout-planner > in.json        # worked example; edit it with the user's data
getem run interior-layout-planner -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| room | dict | yes | Room dimensions in cm: {name, length_cm, width_cm, height_cm, doors, windows}. |
| inspiration | list | no ([]) | Descriptions or links of ~10 rooms you like. |
| budget | float | no (null) | Total budget. |
| must_keep | list | no ([]) | Furniture you already own and will keep, with sizes. |

## Manual path (no app)

1. **Collect your inspiration rooms.** Use the user's 'inspiration' if given. Manual source: Your saved images or Pinterest boards, described in text. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Summarise the common style across your inspiration.** Prompt 'taste_profile' in references/prompts.md.
3. **Propose 2-3 layouts that fit the measured room.** Prompt 'layouts' in references/prompts.md.
4. **Build a shopping list within budget.** Prompt 'shopping_list' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Room AI interior-design model benchmark (Dec 2026)](https://roomai.com/models)
- State of the art: Image-edit models that keep room geometry fixed while restyling; 'shop the look' linking to purchasable furniture; photo → scaled floor plan.
- Go beyond: Combine a scaled floor plan (from photo + tape measurements) with a furniture catalogue filtered by real dimensions, then render.
- Go beyond: Extract an explicit style spec from 10 saved rooms and use it as a constraint, not just an image prompt.
- Full landscape: references/sota-2026.md

## Caveats

- The original video is a paid ad for ElevenCreative and the contest has ended.
- AI mock-ups can get scale and fit wrong; measure before you buy.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
