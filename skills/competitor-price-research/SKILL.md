---
name: competitor-price-research
description: "Helps the user research competitor prices and set tiered pricing using public or identified sources, with the getem CLI doing the data work. Use when the user mentions competitor pricing, price tiers, pricing strategy. Not for: automated ai voice calls to competitors; posing as a customer or impersonating anyone; call scripts that hide that the caller is an ai."
metadata:
  verdict: "Risky"
  risk: high
  version: "2.0"
---

# Have a robot call competitors to learn their prices

Goal: help the user research competitor prices and set tiered pricing using public or identified sources. Core idea: aI voice calls posing as a customer to map competitor prices, then price in tiers.

Research verdict: **Risky**. A sensible goal reached by a legally grey method. Risk: **high**.

## Hard rules

- RISKY in the original form. This tool only supports public data and identified contact. No automated or AI-voice calls posing as customers.
- When you contact a competitor you must say who you are; no AI voice calls or pretend customers. Ask the user to confirm 'caller_identifies_self' explicitly; do not proceed without a yes.
- Undisclosed mystery shopping of competitors is not supported; use public listings or identified quote requests. ('method': not human_mystery_shopper_disclosed_later.)
- Do not: automated AI voice calls to competitors.
- Do not: posing as a customer or impersonating anyone.
- Do not: call scripts that hide that the caller is an AI.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example competitor-price-research > in.json        # worked example; edit it with the user's data
getem run competitor-price-research -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| service | str | yes | The service you price, e.g. 'residential gutter cleaning'. |
| area | str | yes | Market area. |
| public_prices | list | no ([]) | Prices from public sources: [{competitor, price, tier, source_url, date}]. |
| own_price | float | no (null) | Your current price. |
| method | str | no ("public_listings") | How prices were collected. One of: public_listings, quote_form_identified, human_mystery_shopper_disclosed_later. |
| caller_identifies_self | bool | yes | Confirm anyone contacting competitors states who they are (or uses public channels only). |

## Manual path (no app)

1. **Collect competitor prices from public sources.** Use the user's 'public_prices' if given. Manual source: Competitor websites, published price lists, directories, quote forms you submit as yourself. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Compute the market's price range and your position.** Compute min, median and max of competitor prices and the percentile of your own price. Settings: price key = "price". (Deterministic: the app computes this; do not estimate it.)
3. **Recommend tiered pricing.** Prompt 'positioning' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Prisync (competitor price data, now exposed to AI assistants)](https://prisync.com/pricing-data-for-ai/)
- State of the art: Real-time voice agents with sub-second latency; price intelligence pipelines feeding AI assistants via API. Disclosure ('I'm an AI calling for X') is becoming a legal requirement in several jurisdictions.
- Go beyond: Price-extraction from public reviews, Reddit and quote pages ('they charged me $X for Y') to build a local price map without calling anyone.
- Go beyond: If calling, disclose AI identity and purpose up front, or use a human mystery shopper.
- Go beyond: Tier design module: map competitor prices into bands and test good/better/best.
- Full landscape: references/sota-2026.md

## Caveats

- The goal (know the market price) is fine.
- The video's method, automated AI calls posing as a customer, is deceptive, legally grey (AI-voice and robocall rules) and wastes competitors' staff time. Not implemented.
- Use public price lists, quote forms submitted as yourself, or a human mystery shopper.
- 'Avoid the middle' is a heuristic, not a law.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
