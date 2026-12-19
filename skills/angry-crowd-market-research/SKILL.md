---
name: angry-crowd-market-research
description: "Helps the user research unmet demand from customer frustration in a market and position a brand honestly, with the getem CLI doing the data work. Use when the user mentions customer frustration research, brand positioning, unmet needs. Not for: rage-bait or harassment campaigns; undisclosed influencer endorsements; astroturfed outrage."
metadata:
  verdict: "Risky"
  risk: high
  version: "2.0"
---

# The 'Black Rifle method': launch a brand off an angry crowd

Goal: help the user research unmet demand from customer frustration in a market and position a brand honestly. Core idea: scrape forums for anger plus 'what do I buy instead', white-label a rival, recruit angry influencers with equity.

Research verdict: **Risky**. Real history, but an ethically and commercially fragile playbook. Risk: **high**.

## Hard rules

- RISKY in the original form. This tool is limited to market research and honest positioning: no outrage campaigns, no undisclosed endorsements.
- Paid or equity-holding influencers must clearly disclose the relationship. Ask the user to confirm 'disclosure_plan' explicitly; do not proceed without a yes.
- Do not: rage-bait or harassment campaigns.
- Do not: undisclosed influencer endorsements.
- Do not: astroturfed outrage.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example angry-crowd-market-research > in.json        # worked example; edit it with the user's data
getem run angry-crowd-market-research -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| market | str | yes | The product category. |
| posts | list | no ([]) | Public posts showing frustration and 'what do I buy instead': [{text, source_url}]. |
| influencer_equity_planned | bool | no (false) | Do you plan to give influencers equity or paid deals? |
| disclosure_plan | bool | no (false) | If yes: will every endorsement be clearly disclosed? |

## Manual path (no app)

1. **Collect public complaints and substitution questions.** Use the user's 'posts' if given. Otherwise the app fetches it from Hacker News via the free Algolia API. Manual source: Public forums and reviews read by hand or via official APIs. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find repeated unmet needs.** Count the most frequent words and two-word phrases across the texts (ignore stop words); the top 25 show the recurring language.  (Deterministic: the app computes this; do not estimate it.)
3. **Translate anger into unmet product needs.** Prompt 'unmet_needs' in references/prompts.md (structured JSON output).
4. **Position on the need, not the outrage.** Prompt 'positioning' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [obris-dev/openmagpie](https://github.com/obris-dev/openmagpie) (★127, last push 2026-12-12)
- State of the art: LLM-classified social listening with topic and intent tags.
- Go beyond: Switching-intent classifier on forum posts, tracked over months to see whether demand persists after the news cycle.
- Go beyond: Use it for unmet-need research, not to fuel polarisation.
- Full landscape: references/sota-2026.md

## Caveats

- Spotting unmet demand from anger is valid market research.
- A brand built mainly on outrage is fragile and polarising.
- White-label products are easy to copy.
- Giving influencers equity has legal and disclosure duties.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
