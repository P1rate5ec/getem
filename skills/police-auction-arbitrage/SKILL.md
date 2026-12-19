---
name: police-auction-arbitrage
description: "Helps the user flip police or government surplus auction items using local resale demand data, with the getem CLI doing the data work. Use when the user mentions police auction, PropertyRoom, GovDeals, GCSurplus, flipping, resale. Not for: burner or multiple marketplace accounts; automated scraping of facebook marketplace."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Flip police-auction goods using Marketplace demand data

Goal: help the user flip police or government surplus auction items using local resale demand data. Core idea: start from what sells (Facebook Marketplace), then buy matching items at police auctions.

Research verdict: **Useful with caveats**. A sound idea, but watch the fees and the scraping tactics. Risk: **medium**.

## Hard rules

- Use your real accounts; burner accounts break marketplace terms.
- Do not: burner or multiple marketplace accounts.
- Do not: automated scraping of Facebook Marketplace.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example police-auction-arbitrage > in.json        # worked example; edit it with the user's data
getem run police-auction-arbitrage -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| demand_items | list | no ([]) | What sells locally: [{item, sold_price, days_to_sell, source_url}]. |
| auction_lots | list | no ([]) | Auction lots: [{lot, item, buy_price, condition, fixed_costs, shipping}]. buy_price = expected hammer price; sell_price is filled from demand_items. |
| buyer_premium_pct | float | no (16.5) | Auction buyer's premium (the video's site charges 16.5%). |
| selling_fee_pct | float | no (5.0) | Marketplace/payment fees when you resell. |
| sales_tax_pct | float | no (13.0) | Sales tax on the hammer price plus premium (e.g. 13 for Ontario HST). |
| min_roi_pct | float | no (30.0) | Skip lots below this return. |

## Manual path (no app)

1. **Collect what actually sells nearby, with sold prices.** Use the user's 'demand_items' if given. Manual source: Sold listings you record by hand from Marketplace/Kijiji/eBay sold search; no bots or burner accounts. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Collect matching auction lots.** Use the user's 'auction_lots' if given. Manual source: Police/municipal surplus auction sites (e.g. PropertyRoom, GCSurplus in Canada). Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
3. **Match each lot to resale evidence (median sold price, days to sell).** Match each lot to demand records with overlapping item names; attach the median sold price, median days to sell and the number of comparables (under 3 = thin evidence). Settings: demand = "demand". (Deterministic: the app computes this; do not estimate it.)
4. **Compute all-in cost and profit per lot.** All-in cost = buy x (1 + premium) x (1 + tax) + fixed costs + shipping; net sale = sell x (1 - selling fee); ROI = (net - cost) / cost; max bid = (net / (1 + min ROI) - fixed - shipping) / ((1 + premium) x (1 + tax)). Lots without a sell price are 'unpriced', not -100%. Settings: buy key = "buy_price"; sell key = "sell_price"; fee pct = input 'selling_fee_pct'; premium pct = input 'buyer_premium_pct'; tax pct = input 'sales_tax_pct'; min roi pct = input 'min_roi_pct'. (Deterministic: the app computes this; do not estimate it.)
5. **Set maximum bids and risks.** Prompt 'bid_plan' in references/prompts.md (structured JSON output). Skip it if demand, lots has no data.
6. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [GavelGap GovDeals statistics (217,502 sold auctions)](https://gavelgap.com/govdeals-statistics/)
- State of the art: Deal scores and resale-profit estimates on Marketplace listings; sold-price datasets for government auctions.
- Go beyond: Use eBay sold listings (official APIs where possible) as the demand signal and auction APIs/feeds as supply; alert only when net margin clears a threshold.
- Go beyond: Canadian sources: GCSurplus and provincial auction sites.
- Full landscape: references/sota-2026.md

## Caveats

- 'Demand first, then supply' is sound resale practice.
- Margins shrink fast after the buyer's premium (16.5% on the site cited), tax, shipping and platform fees.
- Condition is uncertain; items are often sold as-is.
- The video's burner-account advice is not implemented.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
