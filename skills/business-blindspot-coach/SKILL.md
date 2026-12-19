---
name: business-blindspot-coach
description: "Helps the user use AI to audit business metrics for blind spots and find how experts tackle them, with the getem CLI doing the data work. Use when the user mentions business metrics audit, blind spots, AI business coach."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Replace a $15K coaching programme with AI

Goal: help the user use AI to audit business metrics for blind spots and find how experts tackle them. Core idea: have AI audit your business data for blind spots, then find how experts solved the same problems.

Research verdict: **Useful with caveats**. Sensible, but vague. Risk: **medium**.

## Hard rules

- Remove customer personal data before sending anything to an LLM provider.
- Customer personal data must be removed before analysis. Ask the user to confirm 'data_redacted' explicitly; do not proceed without a yes.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example business-blindspot-coach > in.json        # worked example; edit it with the user's data
getem run business-blindspot-coach -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| business_summary | str | yes | What the business does and its goals. |
| metrics | dict | no ({}) | Key numbers you choose to share (revenue, churn, CAC, margins...). Remove personal data first. |
| known_problems | list | no ([]) | Problems you already know about. |
| data_redacted | bool | yes | Confirm you removed customer personal data before sharing. |

## Manual path (no app)

1. **Audit for blind spots.** Prompt 'blind_spots' in references/prompts.md.
2. **Find how others solved similar problems.** Prompt 'expert_playbooks' in references/prompts.md.
3. **Weekly accountability checklist.** Produce this checklist, ticking items the user has already confirmed: Review the 3 key metrics; One experiment shipped; Blind-spot question answered; Note what changed and why.  (Deterministic: the app computes this; do not estimate it.)
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Zafer-Liu/Data-Analysis-Agent](https://github.com/Zafer-Liu/Data-Analysis-Agent) (★2,646, last push 2026-12-07)
- State of the art: Agents connected to business systems that report issues; research suggests AI coaching can help with goal attainment but human coaching still leads on some outcomes.
- Go beyond: Weekly check-in agent with commitments, follow-up and metrics, using least-privilege read-only connectors.
- Go beyond: Pair 'brutal truths' with sourced expert solutions (forums, talks) and track which were tried.
- Full landscape: references/sota-2026.md

## Caveats

- Reasonable use of AI as an analyst.
- Not a substitute for a coach who holds you accountable.
- Sharing all business data with an AI raises privacy and security questions.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
