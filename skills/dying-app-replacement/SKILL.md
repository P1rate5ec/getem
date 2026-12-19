---
name: dying-app-replacement
description: "Helps the user build a replacement for a product that is shutting down or declining and win its users honestly, with the getem CLI doing the data work. Use when the user mentions app shutting down, sunset product, replacement product, migration. Not for: posting as a fake 'happy switcher' or undisclosed founder."
metadata:
  verdict: "Solid"
  risk: low
  version: "2.0"
---

# The 'foreclosure method': replace dying apps

Goal: help the user build a replacement for a product that is shutting down or declining and win its users honestly. Core idea: find dying products, mine their communities, build the replacement with an easy switch-over.

Research verdict: **Solid**. Backed by a well-documented case. Risk: **low**.

## Hard rules

- Do not: posting as a fake 'happy switcher' or undisclosed founder.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example dying-app-replacement > in.json        # worked example; edit it with the user's data
getem run dying-app-replacement -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| product_name | str | yes | The declining or shutting-down product you want to replace. |
| shutdown_evidence | list | no ([]) | Public evidence it is dying: announcements, news links, status pages. |
| community_posts | list | no ([]) | User complaints/requests you collected: [{text, source_url}]. |
| your_strengths | str | no ("") | What you can realistically build or offer. |

## Manual path (no app)

1. **Collect evidence the product is in decline.** Use the user's 'shutdown_evidence' if given. Manual source: Official announcements, news, app-store rank history. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Collect what its users say they need.** Use the user's 'community_posts' if given. Otherwise the app fetches it from Hacker News via the free Algolia API. Manual source: Public forum/subreddit threads read by hand or via official APIs. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
3. **Find the most repeated needs and complaints.** Count the most frequent words and two-word phrases across the texts (ignore stop words); the top 25 show the recurring language.  (Deterministic: the app computes this; do not estimate it.)
4. **List the must-have features and the switching blockers.** Prompt 'feature_map' in references/prompts.md (structured JSON output).
5. **Draft an honest launch plan.** Prompt 'launch_plan' in references/prompts.md.
6. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner) (★20, last push 2026-07-11)
- State of the art: LLM clustering of complaints into pain themes, agent 'skills' that output an MVP spec, polite RSS-based collection after Reddit API pricing changes.
- Go beyond: A 'product distress radar' combining sunset announcements, App Store/Play rating trends, layoffs news, pricing-page diffs and subreddit sentiment.
- Go beyond: Auto-generate the migration kit: parse the dying product's export format and build an importer + comparison page.
- Go beyond: Respect subreddit rules: help mods/users with migration guides rather than promo posts.
- Full landscape: references/sota-2026.md

## Caveats

- Shutdown timing is hard to predict.
- Big rivals chase the same users (Monarch had years of product work before Mint closed).
- Promoting in another product's community can break its rules; disclose you are the maker.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
