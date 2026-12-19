---
name: company-lingo-research
description: "Helps the user learn a target company's vocabulary from public material before a B2B pitch, with the getem CLI doing the data work. Use when the user mentions company jargon, account research, B2B pitch prep. Not for: 'wrong on purpose' elicitation tactics; pretexting or social engineering employees for internal information."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Learn a company's internal lingo before you reach out

Goal: help the user learn a target company's vocabulary from public material before a B2B pitch. Core idea: map a target team's vocabulary from public material, then write a tailored pitch.

Research verdict: **Useful with caveats**. Good research habit, framed in an ethically shaky way. Risk: **medium**.

## Hard rules

- Use public material and honest outreach only. No pretexting or social-engineering tactics.
- Do not: 'Wrong on purpose' elicitation tactics.
- Do not: pretexting or social engineering employees for internal information.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example company-lingo-research > in.json        # worked example; edit it with the user's data
getem run company-lingo-research -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| company | str | yes | Target company. |
| team | str | no ("") | Team or function you want to sell to. |
| public_urls | list | no ([]) | Public pages to read: careers posts, blog, investor pages. |
| public_documents | list | no ([]) | Public text you collected: job posts, docs, engineering blogs, talks, filings: [{text, source_url}]. |
| your_offer | str | yes | What you sell, in one or two sentences. |

## Manual path (no app)

1. **Collect the company's public writing.** Use the user's 'public_documents' if given. Otherwise the app fetches it from the public pages listed in public_urls (robots.txt respected). Manual source: Job postings, public docs, engineering blog, conference talks, annual reports. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Extract the terms and phrases the team uses.** Count the most frequent words and two-word phrases across the texts (ignore stop words); the top 25 show the recurring language. Settings: top = 30. (Deterministic: the app computes this; do not estimate it.)
3. **Build a glossary of their internal vocabulary.** Prompt 'glossary' in references/prompts.md.
4. **Write an honest, tailored outreach message.** Prompt 'pitch' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Clay Account Research Agents](https://university.clay.com/docs/account-research-agents)
- State of the art: Agents that run continuously across every account, write structured fields back to the CRM, and cite sources.
- Go beyond: A 'company glossary' extractor: crawl public docs, GitHub READMEs, engineering blogs, job descriptions and conference transcripts → term, meaning, team, source link.
- Go beyond: Use it honestly: to ask better questions and mirror language, not to pose as an insider (pretexting).
- Full landscape: references/sota-2026.md

## Caveats

- Mirroring a customer's language is standard, effective sales practice.
- The video's 'say it wrong on purpose so they correct you' trick is manipulative and is not implemented.
- Pumping junior staff for internal information can damage your reputation.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
