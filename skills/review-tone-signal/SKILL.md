---
name: review-tone-signal
description: "Helps the user track the tone of product reviews over time as a research signal on a brand, with the getem CLI doing the data work. Use when the user mentions review sentiment trend, brand health signal. Not for: automated trading; scraping amazon."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Predict a brand's slump from review tone

Goal: help the user track the tone of product reviews over time as a research signal on a brand. Core idea: score the tone of Amazon reviews over time and compare it with filings and stock moves.

Research verdict: **Useful with caveats**. Evidence-backed, but hard to turn into an edge. Risk: **medium**.

## Hard rules

- Not financial advice.
- Acknowledge this is research, not investment advice. Ask the user to confirm 'acknowledge_not_advice' explicitly; do not proceed without a yes.
- Do not: automated trading.
- Do not: scraping Amazon.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example review-tone-signal > in.json        # worked example; edit it with the user's data
getem run review-tone-signal -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| brand | str | yes | Brand or company. |
| review_scores | list | no ([]) | Periodic tone scores: [{period, score, n_reviews}] (score -1..1 or average stars). |
| reviews | list | no ([]) | Raw review text for tone scoring: [{period, text}]. |
| acknowledge_not_advice | bool | yes | Confirm this is research, not investment advice. |

## Manual path (no app)

1. **Load the review-tone time series.** Use the user's 'review_scores' if given. Manual source: Licensed review datasets or your own customers' reviews; scraping Amazon breaks its terms. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Compute the trend.** Sort by period, fit a least-squares slope of score over time, and report direction only with at least 5 points. Settings: y key = "score"; x key = "period". (Deterministic: the app computes this; do not estimate it.)
3. **Interpret the trend carefully.** Prompt 'interpretation' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: ['The customer knows best: The investment value of consumer opinions' (J. Financial Economics, 2018)](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266)
- State of the art: Hedge funds buy review-derived signals; LLM aspect-level sentiment beats lexicon tone.
- Go beyond: Aspect-level tone (quality, shipping, price) per brand, mapped to tickers, with an honest walk-forward back-test.
- Go beyond: Use it for brand-health monitoring (useful to marketers) rather than retail trading.
- Full landscape: references/sota-2026.md

## Caveats

- Accurately sourced in the video, which is rare for him.
- Hedge funds already use review data; backtests overfit easily.
- Scraping Amazon breaks its terms; use licensed data or your own reviews.
- 'Almost always' overstates the academic findings.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
