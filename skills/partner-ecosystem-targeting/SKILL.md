---
name: partner-ecosystem-targeting
description: "Helps the user find customers through a platform's partner ecosystem, integrations and technographic data, with the getem CLI doing the data work. Use when the user mentions partner ecosystem, integrations directory, technographics."
metadata:
  verdict: "Solid"
  risk: low
  version: "2.0"
---

# Partner your way into another company's customer list

Goal: help the user find customers through a platform's partner ecosystem, integrations and technographic data. Core idea: partner ecosystem targeting (integrations, certified partners, technographic data).

Research verdict: **Solid**. Proven B2B playbook. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example partner-ecosystem-targeting > in.json        # worked example; edit it with the user's data
getem run partner-ecosystem-targeting -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| your_product | str | yes | Your product. |
| platforms | list | yes | Platforms your buyers use (e.g. Shopify, HubSpot, Salesforce). |
| partner_directories | list | no ([]) | Partner/marketplace listings you collected: [{platform, partner, category, url}]. |
| technographics | list | no ([]) | Companies known to use those platforms: [{company, platform, size}]. |

## Manual path (no app)

1. **Collect certified partners and app-marketplace listings.** Use the user's 'partner_directories' if given. Manual source: Official partner directories and app marketplaces. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Collect companies using the platforms.** Use the user's 'technographics' if given. Manual source: Technographic data providers (BuiltWith, etc.) used under their terms. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
3. **Map who could co-sell or integrate with you.** Prompt 'ecosystem_map' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Crossbeam (ecosystem intelligence, MCP)](https://www.crossbeam.com/what-is-crossbeam/crossbeam-mcp)
- State of the art: Privacy-safe account mapping between partners (overlap without sharing full lists), partner signals in CRM, MCP access for agents.
- Go beyond: Infer back-office stack from job posts, docs and integrations pages with an LLM.
- Go beyond: Lightweight partner-overlap tool for small agencies using hashed domain matching.
- Full landscape: references/sota-2026.md

## Caveats

- Proven B2B playbook.
- Becoming a credible partner takes real effort.
- The video's aside about Jensen Huang's personal life is unsupported and is ignored.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
