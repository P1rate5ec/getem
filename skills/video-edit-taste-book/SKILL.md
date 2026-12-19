---
name: video-edit-taste-book
description: "Helps the user build a style guide from reference videos to direct AI or human video editing, with the getem CLI doing the data work. Use when the user mentions editing style guide, taste book, AI video editor."
metadata:
  verdict: "Useful with caveats"
  risk: low
  version: "2.0"
---

# Give your AI video editor a 'taste book'

Goal: help the user build a style guide from reference videos to direct AI or human video editing. Core idea: break down reference videos into a style guide, have AI edit in Premiere using it.

Research verdict: **Useful with caveats**. Realistic, but the setup is harder than it looks. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example video-edit-taste-book > in.json        # worked example; edit it with the user's data
getem run video-edit-taste-book -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| reference_videos | list | yes | Videos whose editing you admire: [{url, notes, cut_rate_per_min, caption_style, music}]. |
| your_footage | str | no ("") | What you are editing (type, length). |
| editor | str | no ("Premiere Pro") | Your editing software. |

## Manual path (no app)

1. **Collect breakdowns of reference edits.** Use the user's 'reference_videos' if given. Manual source: Your own shot-by-shot notes on each reference. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Write a style guide (the 'taste book').** Prompt 'taste_book' in references/prompts.md.
3. **Turn the taste book into editor instructions.** Prompt 'edit_instructions' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) (★1,041, last push 2026-11-28)
- State of the art: Agents that cut by transcript, remove silences, add B-roll and zooms in Premiere via MCP; academic work on [long-video instructional editing (NeurIPS 2026)](https://jalammar.github.io/neurips_2026/p/151911/).
- Go beyond: 'Taste book' as data: scene-detect reference videos (PySceneDetect-style), compute cut-rate, zoom events, caption timing, music cues → JSON style profile the agent must hit.
- Go beyond: Auto-score each render's style distance to the profile and keep the closest.
- Full landscape: references/sota-2026.md

## Caveats

- Using reference edits as a style guide matches how human editors learn.
- AI cannot replace taste (he says so too).
- The setup (AI driving Premiere) is more technical than shown.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
