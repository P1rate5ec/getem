---
name: content-format-arbitrage
description: "Helps the user find under-supplied content formats by comparing demand (views) with supply (posts), with the getem CLI doing the data work. Use when the user mentions content format trends, demand vs supply, YouTube formats."
metadata:
  verdict: "Solid"
  risk: low
  version: "2.0"
---

# Format arbitrage: predict the next content trend

Goal: help the user find under-supplied content formats by comparing demand (views) with supply (posts). Core idea: track outlier videos on small accounts, label formats, chart demand (median views) against supply (posts per week).

Research verdict: **Solid**. Clear logic that matches common creator practice. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example content-format-arbitrage > in.json        # worked example; edit it with the user's data
getem run content-format-arbitrage -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| niche | str | yes | Your niche. |
| videos | list | no ([]) | Videos from small accounts: [{account, format, views, posted_week}]. |
| format_stats | list | no ([]) | Or pre-computed stats: [{format, demand (median views), supply (posts per week)}]. |

## Manual path (no app)

1. **Collect recent videos and label their formats.** Use the user's 'videos' if given. Manual source: Platform search/official APIs; label formats by hand with a fixed list. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Collect demand vs supply per format.** Use the user's 'format_stats' if given. Manual source: Compute median views and posts/week per format from the sample. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
3. **Rank formats by demand/supply gap.** For each row compute (demand + 1) / (supply + 1); zero supply with real demand ranks first. Sort descending. Settings: demand key = "demand"; supply key = "supply". (Deterministic: the app computes this; do not estimate it.)
4. **Pick formats to test.** Prompt 'recommendation' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [1of10 (outlier scores on every YouTube video)](https://1of10.com/blog/1of10-chrome-extension/)
- State of the art: Outlier multipliers (views ÷ channel median) shown inline; daily outlier feeds by niche.
- Go beyond: Format taxonomy via a vision-language model (hook type, layout, length, edit style), then weekly supply (posts per format) vs demand (median outlier score) — exactly the creator's chart, automated.
- Go beyond: Alert when a format's demand is rising while supply is flat.
- Full landscape: references/sota-2026.md

## Caveats

- Clear, actionable framework.
- Views are noisy and formats are hard to label consistently.
- The gap closes fast once others notice.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
