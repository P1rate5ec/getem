---
name: sbir-award-research
description: "Helps the user research past government R&D awards (SBIR, or IRAP/SR&ED in Canada) to shape a funding application, with the getem CLI doing the data work. Use when the user mentions SBIR, STTR, IRAP, SR&ED, grant application, R&D funding. Not for: fabricating results, team members or letters of support in an application."
metadata:
  verdict: "Useful with caveats"
  risk: low
  version: "2.0"
---

# Use AI to win government seed funding (SBIR)

Goal: help the user research past government R&D awards (SBIR, or IRAP/SR&ED in Canada) to shape a funding application. Core idea: mine past SBIR awards to shape your application.

Research verdict: **Useful with caveats**. The research step is solid, but the pitch oversells the odds and skips who can apply. Risk: **low**.

## Hard rules

- Do not: fabricating results, team members or letters of support in an application.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example sbir-award-research > in.json        # worked example; edit it with the user's data
getem run sbir-award-research -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| project_summary | str | yes | Plain description of your R&D project and the problem it solves. |
| topic_keywords | list | yes | Keywords to search past awards with, e.g. ['battery recycling']. |
| past_awards | list | no ([]) | Past award records you exported (title, abstract, agency, year, amount). |
| applicant_country | str | no ("CA") | Where your company is owned and based. |
| jurisdiction | str | no ("CA") | Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks. One of: CA, US, EU, OTHER. |

## Manual path (no app)

1. **Collect past funded awards on your topic.** Use the user's 'past_awards' if given. Otherwise the app fetches it from the SBIR.gov awards API (falls back to SBIR-labelled awards on USAspending.gov). Manual source: SBIR.gov award search export (CSV/JSON) or api.www.sbir.gov public API. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find the recurring language in funded abstracts.** Count the most frequent words and two-word phrases across the texts (ignore stop words); the top 25 show the recurring language. Settings: text key = "abstract". (Deterministic: the app computes this; do not estimate it.)
3. **Check who can apply and suggest programmes that fit your country.** Prompt 'eligibility' in references/prompts.md.
4. **Turn funded-award patterns into an honest proposal outline.** Prompt 'pattern_brief' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [SBIR.gov Data Resources & Awards API](https://www.sbir.gov/data-resources)
- State of the art: 2026 tools combine award-database retrieval with section-by-section drafting and commercialisation plans; MCP servers (Dec 2026) now expose SBIR/SAM data directly to agents. A notable side-trend: 'humanizer' tools such as AIScientists-Dev/academic-humanizer (★7.5K) aimed at stripping AI tells from proposals — a sign that agencies and reviewers are watching for AI-written text.
- Go beyond: Join SBIR award records → Phase II conversion → later SAM.gov contracts to estimate which topic/agency patterns actually lead to Phase II (a real 'survivor' signal, not just similarity).
- Go beyond: Reviewer-simulation agent that scores a draft against the published solicitation criteria and the NSF Project Pitch rubric.
- Go beyond: A Canadian edition (IRAP/SR&ED/Mitacs) — an obvious gap for Bobby.
- Full landscape: references/sota-2026.md

## Caveats

- SBIR/STTR is US-only: the business must be US-owned and US-based. Canadians should look at NRC IRAP or SR&ED instead.
- Pattern-matching funded abstracts helps framing; it does not 'jailbreak' review. Reviewers score innovation, team and commercial potential.
- Funding odds are low; the video oversells them.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
