---
name: outlier-clip-analysis
description: "Helps the user analyse which short-form clips outperform and turn their editing patterns into rules, with the getem CLI doing the data work. Use when the user mentions viral clips, outlier videos, clipping, short-form editing patterns. Not for: downloading or reposting footage without permission."
metadata:
  verdict: "Overhyped"
  risk: medium
  version: "2.0"
---

# AI clipping that 'steals taste'

Goal: help the user analyse which short-form clips outperform and turn their editing patterns into rules. Core idea: find outlier clips, trace them to the source stream, turn the editing patterns into reusable AI skills.

Research verdict: **Overhyped**. A good analysis idea inside an ambitious pipeline. Risk: **medium**.

## Hard rules

- Only edit and post footage you have rights to.
- Only clip and post creators' content with permission (e.g. an official clipping programme). Ask the user to confirm 'rights_confirmed' explicitly; do not proceed without a yes.
- Do not: downloading or reposting footage without permission.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example outlier-clip-analysis > in.json        # worked example; edit it with the user's data
getem run outlier-clip-analysis -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| clips | list | no ([]) | Clip metrics you exported: [{channel, title, url, views, posted, duration_s}]. |
| channels | list | no ([]) | YouTube channel IDs or @handles (needs YOUTUBE_API_KEY). |
| outlier_threshold | float | no (3.0) | Flag clips with views at least this many times their channel's median. |
| rights_confirmed | bool | no (false) | Confirm you have rights/permission (e.g. an official clipping campaign) for any footage you will edit. |

## Manual path (no app)

1. **Collect clip performance data.** Use the user's 'clips' if given. Otherwise the app fetches it from the YouTube Data API (needs YOUTUBE_API_KEY). Manual source: Platform analytics exports or official APIs (YouTube Data API). Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find clips that beat their channel median.** For each 'channel', compare each item's 'views' with the median of the other items in its group (leave-one-out); flag items at or above the threshold multiple. Groups with fewer than 3 items are reported, not scored. Settings: value key = "views"; group key = "channel"; threshold = input 'outlier_threshold'; min group = 3. (Deterministic: the app computes this; do not estimate it.)
3. **Describe the editing patterns of the outliers.** Prompt 'pattern_notes' in references/prompts.md.
4. **Check whether the clipping maths works.** Prompt 'economics' in references/prompts.md.
5. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [mutonby/openshorts](https://github.com/mutonby/openshorts) (★10,484, last push 2026-12-10)
- State of the art: Multimodal moment scoring (transcript + audio peaks + chat activity), auto-reframing, captions, scheduling, and direct posting; 2026 tools accept live Twitch/Kick links and score each moment.
- Go beyond: Clip-to-source matcher: audio fingerprinting (e.g. chromaprint-style) of a clip against the VOD audio to find the exact timestamp, then learn the editor's cut/zoom/caption choices as structured 'style rules'.
- Go beyond: Only clip from licensed campaigns (Whop/streamer programmes) and feed payout-per-1K data into which streams to clip.
- Go beyond: Outlier-relative ranking (views ÷ channel median) as the training label — it is cheap and works.
- Full landscape: references/sota-2026.md

## Caveats

- Outlier analysis is a smart way to learn what works.
- Matching clips back to hours of source footage is hard to automate.
- Footage belongs to the streamer or publisher; paid campaigns grant rights, random clipping does not.
- At about US$1.50 per 1,000 views the money only works at large volume.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
