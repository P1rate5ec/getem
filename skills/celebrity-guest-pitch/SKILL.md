---
name: celebrity-guest-pitch
description: "Helps the user research and pitch a well-known guest for a podcast or show, with the getem CLI doing the data work. Use when the user mentions podcast guest pitch, booking a celebrity guest."
metadata:
  verdict: "Useful with caveats"
  risk: medium
  version: "2.0"
---

# Bounty pages to book celebrities

Goal: help the user research and pitch a well-known guest for a podcast or show. Core idea: research what a celebrity wants to do, pitch an episode around it, offer a referral bounty to whoever connects you.

Research verdict: **Useful with caveats**. Good pitching tactics, unverified origin story. Risk: **medium**.

## Hard rules

- Paid or rewarded referrals must be disclosed and must not imply an endorsement. Ask the user to confirm 'reward_will_be_disclosed' explicitly; do not proceed without a yes.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example celebrity-guest-pitch > in.json        # worked example; edit it with the user's data
getem run celebrity-guest-pitch -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| guest | str | yes | Person you want to book. |
| public_interviews | list | no ([]) | Public interviews/posts: [{text, source_url}] showing what they care about. |
| show | str | yes | Your show/channel and audience. |
| referral_reward | str | no ("") | Optional thank-you for a warm intro (keep it modest). |
| reward_will_be_disclosed | bool | no (false) | If you offer a referral reward, confirm it will be disclosed (Competition Act / FTC). |

## Manual path (no app)

1. **Collect what the guest has said publicly.** Use the user's 'public_interviews' if given. Otherwise the app fetches it from the guest's public Wikipedia summary. Manual source: Podcasts, interviews, posts. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find what they want to do or talk about.** Prompt 'interests' in references/prompts.md.
3. **Write an episode pitch built around their interests.** Prompt 'pitch' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [Podzay (guest matching & booking)](https://www.podzay.com/)
- State of the art: Transcript search across a person's interviews + AI-drafted pitches.
- Go beyond: 'Stated-desire miner': search all public interviews for wishes/goals with timestamps, then build the episode pitch around one.
- Go beyond: Warm-intro path finder through your own network instead of a public bounty.
- Full landscape: references/sota-2026.md

## Caveats

- The research-and-tailor part is excellent.
- Public bounties can look desperate and annoy the celebrity's team.
- The Steven Bartlett/Althoff origin story is unverified.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
