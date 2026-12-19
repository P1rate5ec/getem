---
name: referral-outreach
description: "Helps the user get job referrals by finding contacts at target companies and drafting personal messages, with the getem CLI doing the data work. Use when the user mentions job referrals, LinkedIn outreach, warm intros. Not for: automated linkedin messaging or scraping."
metadata:
  verdict: "Solid"
  risk: medium
  version: "2.0"
---

# Vibe-code your job referrals

Goal: help the user get job referrals by finding contacts at target companies and drafting personal messages. Core idea: analyse LinkedIn connections and new hires, sort them into four personality types, tailor outreach for referrals.

Research verdict: **Solid**. Well-supported core idea. Risk: **medium**.

## Hard rules

- Send messages manually; no bulk automation on LinkedIn.
- Do not: automated LinkedIn messaging or scraping.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example referral-outreach > in.json        # worked example; edit it with the user's data
getem run referral-outreach -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| target_role | str | yes | Role you want. |
| target_companies | list | yes | Companies you are aiming for. |
| connections | list | no ([]) | Your connections export: [{name, company, title, connected_on, notes}]. |
| your_background | str | yes | Two or three lines about you. |

## Manual path (no app)

1. **Load your own connections export.** Use the user's 'connections' if given. Manual source: LinkedIn 'Download your data' Connections.csv (your own data; no scraping). Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Keep connections at target companies.** Keep only connections whose company matches one of the target companies. (Deterministic: the app computes this; do not estimate it.)
3. **Suggest a message style per contact.** Prompt 'archetypes' in references/prompts.md.
4. **Draft personal referral requests to send yourself.** Prompt 'messages' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [FarzamHejaziK/claude-linkedin-assistant](https://github.com/FarzamHejaziK/claude-linkedin-assistant) (★244, last push 2026-06-09)
- State of the art: RAG-personalised connection notes, alumni/HR finding, auto-send (risky).
- Go beyond: Work from your own LinkedIn data export (allowed) — rank contacts by closeness to target companies, draft messages, and send manually.
- Go beyond: Score each draft for specificity (mentions shared context) instead of personality type.
- Full landscape: references/sota-2026.md

## Caveats

- Referrals are one of the best-supported job-search tactics.
- Mass automation or scraping LinkedIn can get your account restricted.
- Personality 'archetypes' are rough guesses; keep messages personal and send them yourself.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
