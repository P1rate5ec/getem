---
name: ai-search-visibility
description: "Helps the user get a product recommended more often by ChatGPT and other AI assistants using honest content, with the getem CLI doing the data work. Use when the user mentions GEO, AI search visibility, ChatGPT recommendations, LLM SEO, Perplexity. Not for: creating fake reddit threads, accounts, upvotes or reviews."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Get ChatGPT to recommend your product

Goal: help the user get a product recommended more often by ChatGPT and other AI assistants using honest content. Core idea: aI-search visibility: fake Reddit threads (then dropped) in favour of honest comparison pages and a real community.

Research verdict: **Useful with caveats**. Ends on solid advice after describing a banned tactic. Risk: **medium**.

## Hard rules

- Honest pages and disclosed participation only. No fake accounts, threads or reviews.
- Do not: creating fake Reddit threads, accounts, upvotes or reviews.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example ai-search-visibility > in.json        # worked example; edit it with the user's data
getem run ai-search-visibility -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| product | str | yes | Your product and category. |
| competitors | list | no ([]) | Competitors buyers compare you with. |
| buyer_questions | list | yes | Questions buyers ask AI assistants, e.g. 'best free form builder'. |
| ai_answers | list | no ([]) | Answers you captured from AI assistants: [{assistant, question, answer, cited_urls}]. |
| honest_differentiators | list | no ([]) | Verifiable facts about how you differ. |

## Manual path (no app)

1. **Collect what AI assistants currently say.** Use the user's 'ai_answers' if given. Otherwise the app fetches it from the configured AI model, asked each buyer question like a shopper would. Manual source: Ask each assistant by hand and save the answer and cited URLs. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Share of AI answers that mention you vs competitors.** Count the share of AI answers that name you and each competitor (whole-word, case-insensitive) and list the questions where you are missing. Settings: brand = input 'product'; competitors = input 'competitors'. (Deterministic: the app computes this; do not estimate it.)
3. **Find where you are missing and which sources the assistants cite.** Prompt 'gap_analysis' in references/prompts.md (structured JSON output).
4. **Plan honest pages and community participation.** Prompt 'content_plan' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [GEO: Generative Engine Optimization (Aggarwal et al., KDD 2024)](https://arxiv.org/abs/2311.09735)
- State of the art: Prompt-panel tracking across ChatGPT/Perplexity/Gemini/AI Overviews, share-of-voice and citation-source analysis, AI-crawler log analytics, and agent 'skills' that rewrite pages for citability. 2026 adds MCP servers so agents can query visibility data.
- Go beyond: Citation-graph mapper: for a category, collect which URLs each engine cites, then produce an outreach list of legitimate places to be included (reviews, comparisons, docs).
- Go beyond: Generate honest 'alternatives to X' and comparison pages with structured data and verifiable claims, then measure citation lift with a before/after prompt panel.
- Go beyond: Build a community Q&A presence with disclosed affiliation (FTC/Reddit rules).
- Full landscape: references/sota-2026.md

## Caveats

- The honest half (comparison pages, a real community) is good advice.
- Fake Reddit threads or sock-puppet accounts break platform rules and consumer-protection law; not implemented.
- The Tally figure in the video comes from a signup survey, so it is self-reported.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
