---
name: ram-resale-arbitrage
description: "Helps the user evaluate buying bulk office PCs to strip and resell the RAM, with the getem CLI doing the data work. Use when the user mentions RAM resale, bulk PCs, teardown arbitrage."
metadata:
  verdict: "Useful with caveats"
  risk: low
  version: "2.0"
---

# An AI 'RAM dealer'

Goal: help the user evaluate buying bulk office PCs to strip and resell the RAM. Core idea: scrape bulk sales of old office PCs, compare RAM resale prices, buy, strip and resell.

Research verdict: **Useful with caveats**. Real price signal, thin margins after work. Risk: **low**.

## Hard rules

- Wipe or destroy any storage drives; dispose of e-waste through certified recyclers.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example ram-resale-arbitrage > in.json        # worked example; edit it with the user's data
getem run ram-resale-arbitrage -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| lots | list | no ([]) | Bulk PC lots: [{lot, buy_price, machines, ram_gb_per_machine, ram_type, fixed_costs}]. |
| ram_prices | dict | no ({}) | Resale price per module type, e.g. {'DDR4-16GB': 25}. |
| hours_per_machine | float | no (0.5) | Labour to pull, test, wipe and list per machine. |
| hourly_value | float | no (25.0) | What your time is worth per hour. |
| selling_fee_pct | float | no (13.0) | Marketplace fees. |

## Manual path (no app)

1. **Collect bulk office-PC sales.** Use the user's 'lots' if given. Manual source: Government surplus (GCSurplus), liquidation auctions, IT asset disposal sellers. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Estimate RAM value per lot.** For each lot: modules = machines x modules per machine; net RAM revenue = modules x resale price x (1 - fee %); labour = machines x hours per machine x hourly value; profit after labour = revenue - (buy price + fixed costs) - labour. Leftover machines and disposal are not included. (Deterministic: the app computes this; do not estimate it.)
3. **Decide which lots are worth it.** Prompt 'plan' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [uBuyFirst — PC RAM arbitrage](https://ubuyfirst.com/pc-ram-arbitrage/)
- State of the art: Real-time eBay new-listing alerts and used-RAM price indices.
- Go beyond: Vision+spec parser that estimates per-lot RAM (model → typical configuration) and full teardown value, net of labour and recycling.
- Go beyond: Factor certified data destruction into the cost model.
- Full landscape: references/sota-2026.md

## Caveats

- Real price signal.
- Labour (pulling, testing, listing, shipping), leftover machines, safe disposal and data wiping eat the margin.
- The window closes when prices fall.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
