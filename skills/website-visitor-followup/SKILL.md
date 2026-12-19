---
name: website-visitor-followup
description: "Helps the user send segmented follow-up emails to opted-in website users based on behaviour, with the getem CLI doing the data work. Use when the user mentions behaviour-triggered email, PostHog, website visitor follow-up, CASL. Not for: de-anonymising website visitors; emailing people who did not give consent; buying or enriching emails for anonymous visitors."
metadata:
  verdict: "Risky"
  risk: high
  version: "2.0"
---

# Identify website visitors and email them automatically

Goal: help the user send segmented follow-up emails to opted-in website users based on behaviour. Core idea: install PostHog, group visitors into types, send each type an automatic follow-up email.

Research verdict: **Risky**. Fine for opted-in leads; risky for everyone else, especially in Canada. Risk: **high**.

## Hard rules

- RISKY in the original form. Only contacts with express or implied consent are processed; anonymous visitors are never identified or emailed.
- Commercial electronic messages to Canadians need express or implied consent (CASL). Implied consent lasts 24 months after a purchase or contract and 6 months after an inquiry; record consent_basis and consent_date. Every message must identify you and include a working unsubscribe. Every record in 'contacts' needs consent, consent_basis and consent_date.
- In the EU, 'implied' consent is not a lawful basis for marketing email: use express (opt-in) consent. Every record in 'contacts' needs consent, consent_basis and consent_date.
- CASL requires sender identification, a mailing address and a working unsubscribe. ('sender' needs name, mailing_address, unsubscribe_url.)
- Do not: de-anonymising website visitors.
- Do not: emailing people who did not give consent.
- Do not: buying or enriching emails for anonymous visitors.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example website-visitor-followup > in.json        # worked example; edit it with the user's data
getem run website-visitor-followup -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| segments | list | yes | Behaviour segments from your product analytics: [{segment, pages, events}]. |
| contacts | list | no ([]) | Known contacts who gave you their email: [{email, segment, consent, consent_date}] where consent is express or implied. |
| sender | dict | yes | Your identity for the footer: {name, business, mailing_address, unsubscribe_url}. |
| jurisdiction | str | no ("CA") | Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks. One of: CA, US, EU, OTHER. |

## Manual path (no app)

1. **Load behaviour segments (aggregated).** Use the user's 'segments' if given. Manual source: Product analytics (e.g. PostHog) cohorts of identified, opted-in users. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Prepare the send list (consented contacts only).** Keep contacts whose consent is valid today: express, or implied within 24 months of a purchase / 6 months of an inquiry (EU: express only). Drop unsubscribed, enriched or bought contacts and duplicates; report every exclusion. (Deterministic: the app computes this; do not estimate it.)
3. **Draft one helpful follow-up per segment.** Prompt 'segment_messages' in references/prompts.md.
4. **Attach the CASL footer in code and pair drafts with recipients.** Append the CASL footer (sender name, mailing address, unsubscribe link) in code and pair drafts with the consented recipients. A human reviews before sending. (Deterministic: the app computes this; do not estimate it.)
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [PostHog Workflows (behaviour-triggered email)](https://posthog.com/docs/workflows/email)
- State of the art: Behaviour-segmented lifecycle email for opted-in users; company-level (not person-level) reveal for B2B.
- Go beyond: Auto-cluster opted-in user behaviour into segments and draft one email per segment (his idea, done compliantly).
- Go beyond: Company-level intent alerts to sales, with no automated email to unidentified people.
- Full landscape: references/sota-2026.md

## Caveats

- Segmenting follow-ups for people who opted in is good practice.
- Emailing de-anonymised visitors is creepy and likely non-compliant under CASL or GDPR; not implemented.
- He says elsewhere he works with PostHog as a channel partner (paid relationship).

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
