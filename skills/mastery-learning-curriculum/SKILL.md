---
name: mastery-learning-curriculum
description: "Helps the user turn saved social clips into a mastery-learning curriculum with quizzes, with the getem CLI doing the data work. Use when the user mentions learning plan from saved videos, quizzes, mastery learning."
metadata:
  verdict: "Useful with caveats"
  risk: low
  version: "2.0"
---

# Turn your saved videos into a mastery-learning course

Goal: help the user turn saved social clips into a mastery-learning curriculum with quizzes. Core idea: mastery learning: cluster saved content into 2–3 skills, fill gaps, build NotebookLM quizzes, don't move on until you pass.

Research verdict: **Useful with caveats**. A sound learning principle with an overhyped example. Risk: **low**.

## Hard rules

- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example mastery-learning-curriculum > in.json        # worked example; edit it with the user's data
getem run mastery-learning-curriculum -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| saved_items | list | no ([]) | Saved posts/videos/notes: [{title, text}]. |
| goal | str | yes | What you want to be able to do. |
| hours_per_week | float | no (5.0) | Study time available. |
| pass_mark_pct | int | no (80) | Quiz score needed before moving on. |

## Manual path (no app)

1. **Collect your saved material.** Use the user's 'saved_items' if given. Manual source: Your saved Instagram/TikTok/YouTube items, bookmarks, notes. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find the most common topics.** Count the most frequent words and two-word phrases across the texts (ignore stop words); the top 25 show the recurring language. Settings: text key = "text". (Deterministic: the app computes this; do not estimate it.)
3. **Cluster into 2-3 core skills and find gaps.** Prompt 'skills' in references/prompts.md.
4. **Build a mastery-learning plan with quizzes.** Prompt 'curriculum' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [NotebookLM flashcards and quizzes (Google, Nov 2025)](https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/)
- State of the art: Source-grounded tutors that quiz you from your own material; adaptive paths that branch on quiz results.
- Go beyond: Saved-video ingester (manual export/share-sheet) → transcribe → cluster into skills → gap-fill with books/courses, not just more clips.
- Go beyond: Mastery gate + spaced repetition (FSRS-style scheduling) with practical tasks, not only multiple choice.
- Full landscape: references/sota-2026.md

## Caveats

- Mastery learning (Bloom) is a sound principle; his 'it's about discipline' point is right.
- Social clips are a shallow source; add books or courses.
- Quizzes generated from your own sources still need checking.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
