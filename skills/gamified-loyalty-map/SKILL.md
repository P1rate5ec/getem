---
name: gamified-loyalty-map
description: "Helps the user design a collect-to-win loyalty game legally, including contest rules in Canada, with the getem CLI doing the data work. Use when the user mentions loyalty programme, collect-to-win, contest rules Canada. Not for: fake 'leaked' videos or other deceptive hype; messaging customers who did not opt in."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Gamified loyalty: the Prime 'treasure map'

Goal: help the user design a collect-to-win loyalty game legally, including contest rules in Canada. Core idea: codes on receipts unlock pieces of a map; nudge buyers when they're one piece away.

Research verdict: **Useful with caveats**. Real mechanic, legal fine print missing. Risk: **medium**.

## Hard rules

- Chance-based prizes tied to purchases need official rules, a no-purchase entry and (Canada) a skill-testing question.
- Prize draws need a no-purchase-necessary entry. Ask the user to confirm 'no_purchase_entry' explicitly; do not proceed without a yes.
- Canadian prize draws need a skill-testing question. Ask the user to confirm 'skill_testing_question' explicitly; do not proceed without a yes.
- Prize draws need published official rules. Ask the user to confirm 'official_rules_drafted' explicitly; do not proceed without a yes.
- Do not: fake 'leaked' videos or other deceptive hype.
- Do not: messaging customers who did not opt in.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example gamified-loyalty-map > in.json        # worked example; edit it with the user's data
getem run gamified-loyalty-map -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| business | str | yes | Your business. |
| pieces | int | no (5) | How many map pieces/codes complete the map. |
| prize_type | str | no ("free_gift") | Prize kind. One of: free_gift, discount, cash_or_prize_draw. |
| no_purchase_entry | bool | no (false) | Is there a free, no-purchase-necessary way to enter/collect? |
| skill_testing_question | bool | no (false) | Will winners answer a skill-testing question (required in Canada for prize draws)? |
| official_rules_drafted | bool | no (false) | Have official contest rules been drafted? |
| jurisdiction | str | no ("CA") | Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks. One of: CA, US, EU, OTHER. |

## Manual path (no app)

1. **Design the collect-to-win mechanic.** Prompt 'mechanic' in references/prompts.md.
2. **List the legal requirements for this prize type.** Prompt 'legal_checklist' in references/prompts.md.
3. **Pre-launch checklist.** Produce this checklist, ticking items the user has already confirmed: Official rules published; No-purchase entry method live; Skill-testing question for Canadian winners; Quebec rules checked; Reminder messages only to opted-in customers; Prize fulfilment plan.  (Deterministic: the app computes this; do not estimate it.)
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [amicalhq/refref](https://github.com/amicalhq/refref) (★255, last push 2026-12-10)
- State of the art: Branded mini-games and collect-to-win mechanics embedded in apps; pay-on-results re-engagement tokens (Xsolla, Dec 2026).
- Go beyond: Open-source 'collect-the-set' widget for Shopify/Stripe with built-in compliance (free entry route, skill-testing question for Canada, odds/rules page).
- Go beyond: Use guaranteed rewards (not chance) to avoid lottery rules entirely.
- Full landscape: references/sota-2026.md

## Caveats

- Collect-to-win mechanics work.
- Prize games tied to purchases are regulated: usually a no-purchase-necessary entry and, in Canada, a skill-testing question.
- A small free gift (no chance element) is simpler.
- The video's 'leak a fake video' joke is not implemented.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
