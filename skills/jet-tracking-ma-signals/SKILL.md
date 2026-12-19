---
name: jet-tracking-ma-signals
description: "Helps the user study public private-jet flight data as a hobby signal of possible corporate deals, with the getem CLI doing the data work. Use when the user mentions private jet tracking, ADS-B, M&A signals, corporate flights. Not for: automated trading or prediction-market order placement; using non-public insider information; tracking private individuals' personal movements."
metadata:
  verdict: "Overhyped"
  risk: high
  version: "2.0"
---

# Track CEOs' private jets to spot mergers

Goal: help the user study public private-jet flight data as a hobby signal of possible corporate deals. Core idea: corporate jet tracking plus prediction markets as a trading signal.

Research verdict: **Overhyped**. A real idea with a weak edge for individuals. Risk: **high**.

## Hard rules

- Not financial advice. Treat outputs as hobby research, not trade signals.
- You must acknowledge this is not trading advice. Ask the user to confirm 'acknowledge_not_advice' explicitly; do not proceed without a yes.
- Trading on material non-public information is illegal. Public ADS-B data is not MNPI, but an insider using this tool is the real exposure. Ask the user to confirm 'not_an_insider' explicitly; do not proceed without a yes.
- Do not: automated trading or prediction-market order placement.
- Do not: using non-public insider information.
- Do not: tracking private individuals' personal movements.
- Do not: tracking aircraft on the FAA LADD/PIA privacy lists.
- Do not: buy or sell recommendations.
- Never invent numbers, quotes or sources; say what data is missing.

## Quick path (with the app)

```bash
getem example jet-tracking-ma-signals > in.json        # worked example; edit it with the user's data
getem run jet-tracking-ma-signals -i in.json --out out/  # provider auto: local Ollama if running, else a mock dry run
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| watchlist | list | yes | Companies to watch: [{company, ticker, hq_airport, known_tail_numbers}]. |
| flights | list | no ([]) | Public flight records you collected: [{tail, from, to, date}]. |
| baseline_days | int | no (90) | Days of history that count as 'normal' travel. |
| window_days | int | no (14) | Recent days to check for new destinations. |
| acknowledge_not_advice | bool | yes | Confirm you understand this is research, not trading advice. |
| not_an_insider | bool | yes | Confirm you are not an insider of any watched company and hold no material non-public information. |

## Manual path (no app)

1. **Collect public flight records for the watchlist.** Use the user's 'flights' if given. Manual source: OpenSky Network (free account), adsb.lol / airplanes.live, or your own ADS-B receiver; drop LADD/PIA-blocked aircraft. Stay within each site's terms; no logins you were not given, no scraping where terms forbid it.
2. **Find destinations that are new for each watched aircraft.** For each watched tail number, list destinations visited in the recent window that appeared at most once in the baseline period before it. Settings: watchlist = input 'watchlist'; baseline days = input 'baseline_days'; window days = input 'window_days'. (Deterministic: the app computes this; do not estimate it.)
3. **Turn unusual trips into testable hypotheses, with false-positive reasons.** Prompt 'hypotheses' in references/prompts.md.
4. **Report.** Summarise the outputs, list missing data and assumptions, and repeat the caveats that apply.

## Output

A Markdown report with: run status, compliance results, a data-completeness table, each step's result (tables for computed steps), caveats and sources. The app also writes the same as JSON.

## Current tools (2025-2026)

- Best existing implementation: [I Tracked Every Corporate Jet to Predict Mergers (LosingLoonies, Nov 2026)](https://www.youtube.com/watch?v=ojHJRMPvOSU)
- State of the art: Open, nightly full-day ADS-B dumps (adsb.lol) and container stacks make collection trivial; the hard parts are ownership resolution (LLCs, trusts, PIA/LADD masking) and base-rate control. 2025–26 'innovation' is mostly packaging (n8n alerts, Discord bots, VPS collectors), not better signal.
- Go beyond: Automate the SEC-filing step: parse DEF 14A 'aircraft perquisite' and hangar-lease disclosures with an LLM to map tail numbers → issuers at scale (the manual step that limited the best attempt).
- Go beyond: Score each landing against that jet's own historical baseline (visits per week to that metro), not a raw 'unusual destination' flag.
- Go beyond: Treat it as a research/OSINT dataset (e.g. corporate travel patterns) rather than a retail trading signal; keep it public-data-only.
- Full landscape: references/sota-2026.md

## Caveats

- Signals like this are already bought and priced in by funds; retail edge is weak.
- Owners can block or mask tail numbers, so data has gaps.
- Public flight data is legal to read; trading on material non-public information from insiders is not.
- Expect many false positives.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: existing implementations and gaps (research brief)

_Research aid only; not legal, tax or financial advice._
