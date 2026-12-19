---
name: value-based-followup
description: "Helps the user re-engage quiet CRM contacts by sending relevant new content instead of 'just checking in', with the getem CLI doing the data work. Use when the user mentions CRM nurture, re-engage cold contacts, value-first follow-up. Not for: messaging contacts without consent."
metadata:
  verdict: "Solid"
  risk: medium
  version: "2.0"
---

# Ryan Serhant's 'keep sending value' follow-up

Goal: help the user re-engage quiet CRM contacts by sending relevant new content instead of 'just checking in'. Core idea: use new content to re-engage quiet CRM contacts, ranked by relevance.

Research verdict: **Solid**. Matches proven sales practice. Risk: **medium**.

## Hard rules

- Only message contacts with express or implied consent; include identification and unsubscribe.
- Commercial electronic messages to Canadians need express or implied consent (CASL). Implied consent lasts 24 months after a purchase or contract and 6 months after an inquiry; record consent_basis and consent_date. Every message must identify you and include a working unsubscribe. Every record in 'contacts' needs consent, consent_basis and consent_date.
- In the EU, 'implied' consent is not a lawful basis for marketing email: use express (opt-in) consent. Every record in 'contacts' needs consent, consent_basis and consent_date.
- Do not: messaging contacts without consent.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example value-based-followup > in.json        # worked example; edit it with the user's data
getem run value-based-followup -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| contacts | list | yes | Quiet CRM contacts: [{name, email, interests, last_contact, consent}] (consent: express or implied). |
| new_content | list | yes | New things worth sharing: [{title, url, topic}]. |
| max_per_contact_per_month | int | no (2) | Frequency cap. |
| jurisdiction | str | no ("CA") | Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks. One of: CA, US, EU, OTHER. |

## Manual path (no app)

1. **Load quiet contacts.** Use the user's 'contacts' if given. Manual source: Your CRM export. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Load new content.** Use the user's 'new_content' if given. Manual source: Your blog, videos, case studies, listings. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
3. **Rank contact-content matches.** For each contact, score each content item by how many of the contact's interests match its topic; keep the top two matches. Contacts with no match get nothing. (Deterministic: the app computes this; do not estimate it.)
4. **Draft value-first messages.** Prompt 'messages' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [twentyhq/twenty](https://github.com/twentyhq/twenty) (★62,175, last push 2026-12-12)
- State of the art: AI-drafted follow-ups triggered by inactivity; CRMs exposing MCP servers for agents.
- Go beyond: Embed each contact's notes/history and each new article; send only when similarity is high, with a per-contact cap.
- Go beyond: Built-in CASL consent status check before any send.
- Full landscape: references/sota-2026.md

## Caveats

- Value-based nurture beats 'just checking in' (matches proven sales practice).
- Mind consent rules (CASL for Canadian contacts) and don't over-send.
- The source transcript was partly cut off, so method details are thin.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
