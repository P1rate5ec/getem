# Flip police-auction goods using Marketplace demand data

> **Run: OK.** Completed.

**Tool:** `police-auction-arbitrage` | **Provider:** anthropic (claude-sonnet-5-5) | **Started (UTC):** 2026-12-12T22:56:38+00:00 | **Took:** 6.3s | **LLM calls:** 1 (0 cached), 1426 in / 631 out tokens, about 0.0137 USD

**Method verdict (from the research report):** Useful with caveats. A sound idea, but watch the fees and the scraping tactics.

> **Risk level: MEDIUM**
> - Use your real accounts; burner accounts break marketplace terms.

_Not legal, tax or financial advice. Verify facts before acting._

## Compliance checks

| Check | Status | Detail |
|---|---|---|
| no-deception | pass | no deceptive tactics requested |
| platform-terms | pass | Collect marketplace data by hand or via official tools; no burner accounts or bots. |

## Data completeness

| Step | Kind | Status | Source / note |
|---|---|---|---|
| demand | gather | ok | input:demand_items |
| lots | gather | ok | input:auction_lots |
| priced | analyze | ok | code analyzer 'join_demand'; 1 lot(s) matched no demand evidence |
| margins | analyze | ok | code analyzer 'margin'; 1 record(s) had no sell price |
| bid_plan | llm | ok | anthropic:claude-sonnet-5-5 |

## Steps

### 1. demand (gather, ok)

| item | sold_price | days_to_sell |
|---|---|---|
| DeWalt 20V drill kit | 140 | 3 |

### 2. lots (gather, ok)

| lot | item | buy_price | condition | fixed_costs | shipping |
|---|---|---|---|---|---|
| A12 | DeWalt 20V drill kit | 60 | used | 10 | 0 |
| A13 | Bike | 120 | unknown | 20 | 0 |

### 3. priced (analyze, ok)

_analyzer 'join_demand'; 1 lot(s) matched no demand evidence_

| lot | item | buy_price | condition | fixed_costs | shipping | sell_price | comps | median_days_to_sell | thin_evidence |
|---|---|---|---|---|---|---|---|---|---|
| A12 | DeWalt 20V drill kit | 60 | used | 10 | 0 | 140.0 | 1 | 3.0 | True |
| A13 | Bike | 120 | unknown | 20 | 0 |  | 0 | None | True |

```json
{
  "warnings": [
    "1 lot(s) matched no demand evidence"
  ]
}
```

### 4. margins (analyze, ok)

_analyzer 'margin'; 1 record(s) had no sell price_

```json
{
  "assumptions": {
    "selling_fee_pct": 5.0,
    "buyer_premium_pct": 16.5,
    "tax_pct": 13.0,
    "min_roi_pct": 30.0
  },
  "rows": [
    {
      "lot": "A12",
      "item": "DeWalt 20V drill kit",
      "buy_price": 60,
      "condition": "used",
      "fixed_costs": 10,
      "shipping": 0,
      "sell_price": 140.0,
      "comps": 1,
      "median_days_to_sell": 3.0,
      "thin_evidence": true,
      "all_in_cost": 88.99,
      "net_sale": 133.0,
      "profit": 44.01,
      "roi_pct": 49.5,
      "max_bid": 70.12,
      "roi_per_day": 16.49,
      "passes": true
    }
  ],
  "passing": 1,
  "unpriced": [
    {
      "lot": "A13",
      "item": "Bike",
      "buy_price": 120,
      "condition": "unknown",
      "fixed_costs": 20,
      "shipping": 0,
      "comps": 0,
      "median_days_to_sell": null,
      "thin_evidence": true,
      "reason": "no 'sell_price' (add demand evidence)"
    }
  ],
  "warnings": [
    "1 record(s) had no sell price"
  ]
}
```

### 5. bid_plan (llm, ok)

| lot | max_bid | sell_speed | decision |
|---|---|---|---|
| A12 | 70.12 | Likely fast: 1 comp sold in 3 days, but this is a single data point (thin evidence), so the pace is uncertain. | bid |

```json
{
  "notes": [
    "Only lot A12 passed and had demand evidence; its max_bid of 70.12 is kept as computed, not recomputed.",
    "Lot A13 (Bike) was dropped: no demand evidence (0 comps, no sell price, condition unknown). To evaluate it, you would need sold or active comparable listings for the same make, model, size and condition, plus days-to-sell.",
    "A12 is flagged thin_evidence (1 comp). Add more sold comps before raising the bid.",
    "Demand data should be gathered by hand through your own real account; no burner accounts or automated scraping of Facebook Marketplace."
  ]
}
```

## Input

```json
{
  "demand_items": [
    {
      "item": "DeWalt 20V drill kit",
      "sold_price": 140,
      "days_to_sell": 3
    }
  ],
  "auction_lots": [
    {
      "lot": "A12",
      "item": "DeWalt 20V drill kit",
      "buy_price": 60,
      "condition": "used",
      "fixed_costs": 10,
      "shipping": 0
    },
    {
      "lot": "A13",
      "item": "Bike",
      "buy_price": 120,
      "condition": "unknown",
      "fixed_costs": 20,
      "shipping": 0
    }
  ],
  "buyer_premium_pct": 16.5,
  "selling_fee_pct": 5.0,
  "sales_tax_pct": 13.0,
  "min_roi_pct": 30.0
}
```

## Caveats

- 'Demand first, then supply' is sound resale practice.
- Margins shrink fast after the buyer's premium (16.5% on the site cited), tax, shipping and platform fees.
- Condition is uncertain; items are often sold as-is.
- The video's burner-account advice is not implemented.

## Deliberately not implemented

- Burner or multiple marketplace accounts
- Automated scraping of Facebook Marketplace

## State of the art (2025-2026)

Deal scores and resale-profit estimates on Marketplace listings; sold-price datasets for government auctions. Best existing implementation: [GavelGap GovDeals statistics (217,502 sold auctions)](https://gavelgap.com/govdeals-statistics/). Go beyond: Use eBay sold listings (official APIs where possible) as the demand signal and auction APIs/feeds as supply; alert only when net margin clears a threshold. Canadian sources: GCSurplus and provincial auction sites.

## Sources (from the research report)

- [PropertyRoom FAQ: fees and how it works](https://bidprowl.com/guides/propertyroom-faq)
- [PropertyRoom vs GovDeals](https://govauctions.app/compare/propertyroom-vs-govdeals)
- [Is scraping Facebook legal?](https://facebookscraperapi.com/blog/is-scraping-facebook-legal)

Original video: https://www.instagram.com/reel/DgK-cRWxtAx/ (Nov 25, 2026)

_Research aid only. Not legal, tax or financial advice. Verify facts before acting._
