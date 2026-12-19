---
name: government-bid-arbitrage
description: "Helps the user assess reselling products to government buyers through SAM.gov or CanadaBuys tenders, with the getem CLI doing the data work. Use when the user mentions SAM.gov, CanadaBuys, government tenders, public procurement, bid on government contracts. Not for: misrepresenting set-aside status or country of origin."
metadata:
  verdict: "Overhyped"
  risk: medium
  version: "2.0"
---

# Sell boring products to the government via SAM.gov

Goal: help the user assess reselling products to government buyers through SAM.gov or CanadaBuys tenders. Core idea: government bid arbitrage (find bids, get supplier quotes, mark up).

Research verdict: **Overhyped**. A real channel, but much harder than it sounds. Risk: **medium**.

## Hard rules

- Check eligibility rules before quoting; misrepresenting size or ownership status on a bid is fraud.
- Do not: misrepresenting set-aside status or country of origin.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example government-bid-arbitrage > in.json        # worked example; edit it with the user's data
getem run government-bid-arbitrage -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| product_keywords | list | no ([]) | What you could supply, e.g. ['janitorial supplies']. |
| opportunities | list | no ([]) | Open bids you exported: [{id, title, agency, quantity, due_date, set_aside, description}]. |
| supplier_quotes | list | no ([]) | Quotes you received: [{opportunity_id, supplier, unit_cost, lead_time_days, payment_terms}]. |
| target_markup_pct | float | no (15.0) | Markup you plan to add on top of supplier cost. |
| registered_on_portal | bool | no (false) | Are you registered on the procurement portal (SAM.gov / CanadaBuys)? |
| jurisdiction | str | no ("CA") | Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks. One of: CA, US, EU, OTHER. |

## Manual path (no app)

1. **Collect open opportunities.** Use the user's 'opportunities' if given. Otherwise the app fetches it from CanadaBuys open tenders (CA), SAM.gov with SAM_API_KEY, or USAspending past awards (US). Manual source: SAM.gov Contract Opportunities API (US) or CanadaBuys tender notices (Canada). Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Collect supplier quotes.** Use the user's 'supplier_quotes' if given. Manual source: Quotes from distributors you contact openly as a reseller. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
3. **Join supplier quotes to each opportunity and price the bid.** Join supplier quotes to each opportunity, take the cheapest, and price the bid at cost x (1 + markup); compute totals and gross profit. Settings: quotes = "quotes"; markup pct = input 'target_markup_pct'. (Deterministic: the app computes this; do not estimate it.)
4. **Check each bid's real requirements and delivery risk.** Prompt 'feasibility' in references/prompts.md.
5. **Produce the admin checklist the video calls 'the bullshit'.** Prompt 'checklist' in references/prompts.md.
6. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [GovDash (capture-to-proposal platform, public API + MCP since Dec 2026)](https://www.govdash.com/blog/introducing-the-govdash-api-and-mcp-server)
- State of the art: Opportunity scoring against a company profile, early 'pre-RFP' signals, AI proposal generation validated for CUI/CMMC, DLA DIBBS coverage, and (Dec 2026) API/MCP access so agents can run capture workflows.
- Go beyond: Price-to-win model from public award data (FPDS/USAspending) for small commodity buys: what did the last 20 winners bid?
- Go beyond: Supplier-side agent: automatically request quotes from manufacturers with clear lead times and terms, and flag bids where delivery can't be guaranteed.
- Go beyond: Canadian angle: CanadaBuys has no comparable AI tool ecosystem.
- Full landscape: references/sota-2026.md

## Caveats

- Registration, compliance, delivery risk, slow payment and thin margins are the actual business.
- Net-60 terms from a new supplier are unlikely; plan for cash-flow gaps.
- SAM.gov is US federal; most non-US firms cannot bid. Canadians should look at CanadaBuys.
- The idea is borrowed (he says so); many resellers already compete on these bids.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
