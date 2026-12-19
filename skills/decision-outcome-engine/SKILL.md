---
name: decision-outcome-engine
description: "Helps the user log past decisions and outcomes (e.g. quotes) and use them to guide the next decision, with the getem CLI doing the data work. Use when the user mentions decision log, win/loss analysis, quoting decisions."
metadata:
  verdict: "Solid"
  risk: low
  version: "2.0"
---

# Build a 'Palantir-lite' decision engine

Goal: help the user log past decisions and outcomes (e.g. quotes) and use them to guide the next decision. Core idea: log past decisions (e.g. quotes) with context and outcomes, then use them to guide the next one.

Research verdict: **Solid**. A practical, low-risk habit. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example decision-outcome-engine > in.json        # worked example; edit it with the user's data
getem run decision-outcome-engine -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| decisions | list | no ([]) | Past decisions: [{id, category, context, price, outcome, notes}] where outcome is win/loss. |
| new_situation | str | yes | The decision you face now. |
| min_sample | int | no (10) | Minimum decisions per category before trusting a pattern. |

## Manual path (no app)

1. **Load the decision log.** Use the user's 'decisions' if given. Manual source: Your CRM, quoting tool or a spreadsheet. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Win rate by category.** Group decisions by 'category' and compute wins / total with a 95% Wilson interval; flag groups below the minimum sample. Settings: group key = "category"; outcome key = "outcome"; min sample = input 'min_sample'. (Deterministic: the app computes this; do not estimate it.)
3. **Use similar past decisions to guide the new one.** Prompt 'advice' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Superdots: AI win/loss tools for SMB teams](https://superdots.sh/blog/ai-win-loss-analysis-tools/)
- State of the art: Call-transcript-based win/loss synthesis; enterprise CPQ with win-probability scoring.
- Go beyond: Decision log (spreadsheet/CRM) + Bayesian win-probability by price band and job type that works with small samples.
- Go beyond: Recommend a price range with confidence, and track whether following it improved margins.
- Full landscape: references/sota-2026.md

## Caveats

- Practical, low-risk habit close to basic win/loss analysis.
- Needs enough past decisions to see patterns.
- Survivorship bias is a risk.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
