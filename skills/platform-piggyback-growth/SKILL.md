---
name: platform-piggyback-growth
description: "Helps the user grow by giving value to users on a bigger platform where customers already gather, with the getem CLI doing the data work. Use when the user mentions Craigslist play, platform growth, community marketing. Not for: mass unsolicited dms; scraping contact details from platforms."
metadata:
  verdict: "Solid"
  risk: medium
  version: "2.0"
---

# Borrow another platform's users (the Airbnb–Craigslist play)

Goal: help the user grow by giving value to users on a bigger platform where customers already gather. Core idea: find where your customers already gather, build a tool that gets them what they want there.

Research verdict: **Solid**. Based on a real, studied case. Risk: **medium**.

## Hard rules

- Use official APIs and stay within each platform's terms; no mass unsolicited DMs.
- Do not: mass unsolicited DMs.
- Do not: scraping contact details from platforms.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example platform-piggyback-growth > in.json        # worked example; edit it with the user's data
getem run platform-piggyback-growth -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| product | str | yes | What you offer. |
| platforms | list | yes | Places your customers already gather: [{platform, audience_size, rules_url, notes}]. |
| customer_goal | str | yes | What those customers are trying to get done. |

## Manual path (no app)

1. **Collect platforms and their rules.** Use the user's 'platforms' if given. Manual source: Each platform's terms, API docs and community rules. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find ways to give value on each platform within its rules.** Prompt 'value_ideas' in references/prompts.md.
3. **Rank ideas and plan a test.** Prompt 'plan' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [How Airbnb hacked Craigslist (Second Order Labs)](https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth)
- State of the art: Official integrations and APIs replace unofficial cross-posting; 'ecosystem-led growth' (see #15) formalises it.
- Go beyond: Map platforms where your buyers already transact (marketplaces, directories, LinkedIn groups) and build integrations through official APIs/partner programmes.
- Go beyond: Agent that drafts the integration spec and checks platform ToS before you build.
- Full landscape: references/sota-2026.md

## Caveats

- Based on a real, studied case (Airbnb's Craigslist cross-posting).
- Platforms police this harder today (APIs, terms of service).
- Mass DMs get flagged as spam; the best version gives real value on the platform.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
