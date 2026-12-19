---
name: fact-mining-ad-copy
description: "Helps the user mine true, surprising, provable facts from reviews and transcripts to write ads, with the getem CLI doing the data work. Use when the user mentions ad copy, customer reviews, proof points, Mad Men."
metadata:
  verdict: "Solid"
  risk: low
  version: "2.0"
---

# The 'Mad Men method' for ads

Goal: help the user mine true, surprising, provable facts from reviews and transcripts to write ads. Core idea: mine true-but-unbelievable facts from transcripts and reviews, then write ads around them.

Research verdict: **Solid**. Matches long-standing copywriting practice. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example fact-mining-ad-copy > in.json        # worked example; edit it with the user's data
getem run fact-mining-ad-copy -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| product | str | yes | Product or service. |
| source_texts | list | no ([]) | Transcripts, reviews, founder interviews, specs: [{text, source_url}]. |
| audience | str | no ("") | Who the ad is for. |

## Manual path (no app)

1. **Collect raw material about the product.** Use the user's 'source_texts' if given. Manual source: Customer reviews, sales-call transcripts, founder interviews, spec sheets. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Extract true-but-surprising facts with their source.** Prompt 'facts' in references/prompts.md (structured JSON output).
3. **Drop facts whose quote is not in the sources.** Keep only facts whose quote appears verbatim in the source texts; list the rejected ones. Settings: corpus = "texts". (Deterministic: the app computes this; do not estimate it.)
4. **Write ads around the strongest facts.** Prompt 'ads' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (★65,904, last push 2026-12-11)
- State of the art: Pipelines that pull reviews, Reddit and competitor ads, extract pains/objections/phrases, generate variants and pre-score them before spend.
- Go beyond: 'Surprising-fact miner': extract factual claims from specs, reviews and transcripts, score novelty × credibility, and keep the source quote for substantiation.
- Go beyond: Close the loop with ad-platform results so the scorer learns which kinds of facts win.
- Full landscape: references/sota-2026.md

## Caveats

- Strong, low-risk method that matches long-standing copywriting practice.
- Claims must be true and provable (Competition Act in Canada, FTC in the US).
- Creativity still matters; facts alone do not make the ad.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
