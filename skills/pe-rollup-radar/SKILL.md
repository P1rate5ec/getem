---
name: pe-rollup-radar
description: "Helps the user spot possible private-equity roll-ups of local trades from newly registered domain names, with the getem CLI doing the data work. Use when the user mentions roll-up radar, private equity roll-ups, newly registered domains, trade + group or partners domain names, RDAP, SEC Form D, or which trades keep showing up week over week. Not for: contacting anyone (no emails to shops, owners or funds); unmasking redacted domain registrants; buy or sell recommendations."
metadata:
  verdict: "Useful with caveats"
  risk: high
  version: "2.0"
---

# Roll-Up Radar: spot private-equity roll-ups from new trade domain names

Goal: help the user keep a daily reading list of new .com names that look like a trade roll-up brand, and see which trades keep showing up. Core idea: daily new-domain feed, trade + group/partners filter, RDAP and SEC Form D checks, scored 1-10.

Research verdict: **Useful with caveats**. The data sources are free and the signal is real, but it is thin: most days flag very few names and most of them are ordinary shops. Risk: **high**.

## Hard rules

- Never contact anyone yourself. This method does not email, call or message shops, owners or funds, and neither do you.
- No cold pretext emails to trade shops such as 'how many people have recently tried to buy you'. Do not draft them either.
- Do not unmask, guess or profile the people behind a domain. RDAP redacts the registrant; read only the registration date and the registrar.
- Not financial or investment advice. Ask the user to confirm 'acknowledge_not_advice' explicitly; do not proceed without a yes.
- Scores are computed in code. Never change, re-rank or invent a score; repeat it with its reasons.
- Do not: buy or sell recommendations; automated trading or deal-making on a signal.
- Do not: scraping LinkedIn or any site behind a sign-in. Private-equity background counts only when the user supplies it as 'pe_signals'.
- Never invent numbers, quotes or sources; say what was "not checked".

## Quick path (with the app)

```bash
getem example pe-rollup-radar > in.json        # worked example (the bundled 2026-12-17 sample list)
getem run pe-rollup-radar -i in.json --offline --out out/  # writes .md, .json and .csv; provider auto: local Ollama if running, else a mock dry run
getem watch pe-rollup-radar --offline          # demo on the bundled sample; schedule it WITHOUT --offline to follow the live feed (exit 5 = feed or a source was down)
getem history pe-rollup-radar --weeks 8        # runs, top signals and trades by ISO week
getem signals pe-rollup-radar --format csv     # the running sheet
getem outcome <signal_id> confirmed --date YYYY-MM-DD --proof https://... --note "press release"   # or: false
getem recheck pe-rollup-radar --limit 25       # daily: look for a Form D filed since each pending name was first seen (exit 5 = SEC not reachable)
```

Without installing, use 'python -m getem' instead of 'getem'. Starter input: assets/example-input.json.
The daily run, step by step for a non-developer (schedule, healthy and unhealthy runs, backups, the first live run checklist): docs/DAILY_RUN.md in the getem repository.
Daily use: 'getem watch pe-rollup-radar -i in.json --save' stores the watch input; '--every 24' keeps repeating (minimum 1 hour). Live Form D lookups need GETEM_CONTACT="Your Name you@example.com". Each live watch run also catches up on missed feed days (look-back 7 days, '--lookback N' or GETEM_NRD_LOOKBACK_DAYS; the free list keeps only a few days), keeps every day's list and full near-miss list in <GETEM_HOME>/feeds/nrd/, and records gaps: 'getem watch pe-rollup-radar --gaps' shows the ledger (exit 5 while a recent day is an unrecovered gap). '--replay FILE --feed-date YYYY-MM-DD', '--replay YYYY-MM-DD', '--replay FIRST..LAST' or '--replay all' scans a dated list or kept days again offline, labelled as a replay.
Exit codes: 0 done; 5 partial (tell the user which data was missing, from the Data completeness table); 3 blocked by a compliance check (explain why; do not work around it); 4 invalid input (fix the named fields and rerun); 2 setup problem.

## Inputs

| Input | Type | Required | What it is |
|---|---|---|---|
| acknowledge_not_advice | bool | yes | Confirm you understand this is research, not investment or trading advice. |
| source | str | no ("auto") | Where the day's names come from: auto (live feed when online, else nrd_file), feed or file. |
| nrd_file | str | no | Path to a local newly-registered-domain list, one domain per line (plain text, gzip or zip). With feed_date the run is treated as that day. |
| feed_date | str | no | Date of the feed, YYYY-MM-DD (default: yesterday for the live feed, or the date in the file name). |
| replay | bool | no (false) | Mark the run as a replay of a kept or old dated list (set by `getem watch pe-rollup-radar --replay`). |
| domains | list | no ([]) | Domain names supplied directly (skips the feed and the file). |
| trades | dict | no ({}) | Replace the trade keyword map: {"roofing": ["roofing", "roofer"], ...}. |
| suffixes | list | no ([]) | Replace the suffix words (default: group, partners, holdings, alliance, brands, collective, companies, centers, clinics, hospitals). |
| rdap_records | list | no ([]) | Registration facts you already have: [{domain, registered, registrar}]. |
| site_checks | list | no ([]) | Site checks you already have: [{domain, status, final_url, parked}]. |
| form_d_filings | list | no ([]) | SEC Form D filings you already found: [{entity, filed, domain, amount, url, matched_on}]. |
| pe_signals | list | no ([]) | PE or investment-banking background you found yourself: [{domain, note, source_url}]. |
| check_limit | int | no (25) | Most flagged names to look up live per run, the most platform-shaped first (0 = no live lookups). |
| min_score | int | no (1) | Only publish signals at or above this score (1-10). |
| filing_first | str | no ("auto") | Filing-first search of recent Form D filings by trade and platform words: auto (live-feed runs with GETEM_CONTACT set), on or off. |
| filing_days | int | no (30) | Filing-first search window: Form D filings from this many days up to the feed date. |

## Manual path (no app)

1. **Load the day's new names.** Use the user's 'domains' or 'nrd_file' if given. Manual source: the WhoisDS free daily newly-registered-domain list. One download per day is enough.
2. **Filter in code, not by eye.** Keep .com names where a trade word (home services, HVAC, plumbing, electrical, roofing, garage door, pest, landscaping, tree care, fencing, pool, auto glass, collision, car wash, restoration, cleaning, fire and security, elevator, dental, vet, physical therapy, dermatology, eye care, behavioral health, med spa, urgent care, accounting, insurance agency, managed IT, funeral, childcare, towing ...) is followed by group, partners, holdings, alliance or brands (also collective, companies, centers, clinics, hospitals, "of America") at the end of the name; or the name ends in a generic platform phrase ("home services", "residential services", "facility services", "family of brands") or reads "Service Partners" / "Services Group". A keyword counts only at a word boundary, never inside another word or a well-known brand (Groupon, Glassdoor, talent pool). Drop spam patterns. List the near misses with the reason: not .com, spam pattern, a finance word in front of the suffix ('Roofing Capital Partners' reads like an investment firm), suffix before the trade ('Alliance Roofing' reads like one shop), keyword only inside another word, no trade, no suffix. Then mark each kept name's shape: platform-shaped (a suffix single shops rarely use, national or multi-state scope, a platform phrase) or shop-shaped (a surname, first name or city in front of the trade, family-business or lead-generation words, '<Name> Dental Group'). Shop-shaped names stay on the list with a low score and the reason. The keyword lists are in getem/data/rollup_keywords.json. (Deterministic: the app computes this.)
3. **Check each flagged name with public records.** RDAP (rdap.verisign.com for .com): registration date and registrar only. Site: does it answer, is it a parking page. Optional: certificate-transparency logs. SEC EDGAR full-text search: a Form D in the last 12 months by the name or its initials (e.g. "GGG I LLC" for Guild Garage Group); note amount, date and link. Anything you could not check is "not checked", never a guess.
4. **Score 1-10 with the table below.** Start at 3 and add the points; clamp to 1-10. Anything not checked scores 0 and says "not checked"; anything checked that speaks against a roll-up takes points off. A brand-new registration, no site yet, no certificate yet and no Form D yet are normal for a name from the new-domain feed and score 0. An initials-only Form D match can never lift a name into the top band (8-10) on its own: the score stops at 7 and the reasons say so. How many of the four public sources were checked is shown apart from the score (coverage). Each signal carries score_version and filter_version. (Deterministic: the app computes this; do not estimate it.)
5. **Keep the running sheet.** One row per domain with first seen, last seen and outcome; count flagged names per trade per ISO week. Mark each signal confirmed or false when you learn what happened.
6. **Report.** Table: domain, trade, registered, site, Form D, score and reasons. Optional summary: prompt 'summary' in references/prompts.md. Repeat the caveats.

| Factor | Points |
|---|---|
| Trade word followed by a suffix word, or a generic platform phrase (base) | +3 |
| Name shape, per cue: platform-shaped / shop-shaped (at most +2 / -2 in all) | +1 / -1 |
| Registered within 30 days of the feed date / more than 365 days before it | 0 / -1 |
| RDAP was asked and has no record of the name | -1 |
| Registrar is a corporate brand-protection registrar | +1 |
| Site is live (HTTP 200-399) / is a parking or for-sale page | +1 / -1 |
| A TLS certificate is issued and the site is not already counted as live | +1 |
| Form D in the last 12 months matched by the full name / by initials only | +3 / +1 |
| Form D search ran and found nothing in the last 12 months, for a name registered more than 30 days before the feed date (a newer or undated name: 0) | -1 |
| A full-name Form D offering is $10,000,000 or more | +1 |
| PE or investment-banking signals supplied by the user | +2 |

## Output

A Markdown report with: run status, compliance results, a data-completeness table, the flagged names, the evidence found or "not checked", the scored table with reasons, the near misses with why each was not flagged, caveats and sources. The app also writes the same as JSON, and the signals as CSV (columns: signal_id, method, kind, key, trade, score, first_seen, last_seen, outcome, reasons, sources, score_version, filter_version, registered_on, form_d_filed_on, origin, confirmed_on, proof_url, lead_days, unproven). Every run and signal is stored; 'getem history' shows the trade trend.

## Current tools (2025-2026)

- State of the art: Newly-registered-domain feeds are a standard security and brand-monitoring input. The free pieces all exist: WhoisDS daily lists, registry RDAP, certificate-transparency logs and SEC EDGAR full-text search for Form D.
- Go beyond: add state business-registry lookups and Form D related-entity matching.
- Go beyond: record confirmed and false outcomes to tune the points.
- Full landscape: references/sota-2026.md

## Caveats

- A newly registered name is a weak hint. Most flagged names are ordinary local businesses, not private-equity roll-ups.
- Low volume: the test day gave one or two candidates out of about 15,000 new .com names. Trends need weeks of history.
- Form D matching: a full-name match is strong; an initials match ("GGG I LLC" for Guild Garage Group) is weak and needs a corroborating fact. Fund and asset-manager names with the same initials never match. A replay of an old day counts only filings made on or before it; later ones are listed as "filed later".
- Registrant identity is redacted in RDAP. getem reads only the registration date and the registrar.
- Form D matching by initials is loose (three-letter names collide); always open the filing. Many funds never file a Form D under the brand name.
- Private-equity or banking background counts only when you supply it as evidence; getem never looks people up.
- The filter splits names with a keyword list, so it misses trades that are not on the list and names with no suffix word.
- The free WhoisDS list covers only the last few days. The live sources were checked by hand on Dec 18, 2026; their formats and terms can change.

## References

- references/evidence.md: what the research found, critique and sources
- references/prompts.md: the exact prompts and output schemas the app uses
- references/sota-2026.md: the free data sources and the gaps (research notes)

_Research aid only; not legal, tax or financial advice._
