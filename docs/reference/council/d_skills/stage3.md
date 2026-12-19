# Chairman (claude-opus-5-5) synthesis: d_skills

# Council verdict: area (d), the 29 Agent Skills

**Bottom line.** The frontmatter is valid and the guardrails and research framing are worth keeping. But the generator turns out research write-ups rather than operational skills:

- There is no progressive disclosure.
- Descriptions are poor triggers.
- No `scripts/`, `references/` or `assets/` folders exist.
- No skill mentions the companion CLI.

At least three sampled procedures cannot run as written. The cause is drift between `skill_md()` prose and the analyzer metadata. Assume the same bug class exists in the 25 skills not shown.

Disagreements among council members are marked **⚖**.

---

## P0: broken

**1. `jet-tracking-ma-signals`, step `unusual_routes` (`top_n` analyzer, key `count`)**
- **Problem:** `flights` records are `{tail, from, to, date}`, so there is no `count` field. No aggregation step creates one, so the sort is undefined or crashes.
  - Ranking by frequency is also the opposite of "unusual". Head office, hubs and home airports dominate.
  - `watchlist.known_tail_numbers` is never joined to `flights`.
- **Why it matters:** The core analytic step of the method produces nothing, or produces the wrong thing.
- **Fix:** Add a `novel_destinations` analyzer that:
  - filters flights to watchlist tails;
  - groups by `(tail, to)`;
  - flags destinations seen ≤1 time in a trailing `baseline_days` window;
  - excludes a known-airports list.

**2. `police-auction-arbitrage`, step `margins` (`sell_key: sell_price`)**
- **Problem:** `auction_lots` has no `sell_price`. Sale prices live in `demand_items.sold_price`, and no step joins lots to demand.
  - The logic is circular: `buy_price` is defined as "your max bid", ROI is computed from it, and then `bid_plan` asks the LLM to recommend a max bid.
  - `days_to_sell` is collected but never used.
- **Why it matters:** The margin table cannot be computed by the tool, an agent or a human.
- **Fix:**
  - Add a `match_demand` step that joins on `item` and takes the median `sold_price` and `days_to_sell`.
  - Compute the maximum bid deterministically: `max_bid = (sale·(1−fee) − fixed) / ((1+prem)(1+tax)(1+min_roi))`.
  - Rank lots by ROI per day.
  - Limit the LLM to condition, stolen-goods and pickup risk.
  - State that `min_roi_pct` is a percentage.
  - Either add shipping to the formula or remove it from the prompt. Today the two disagree.

**3. `website-visitor-followup`, consent handling**
- **Problem 1:** The skill says two different things. The `consent_required` check blocks the whole run (exit 3) if any contact lacks consent. Step `send_list` instead filters non-consented contacts out silently. An agent following the skill behaves differently from the CLI.
- **Problem 2:** "Check implied consent has not expired" gives no rule. The schema has `consent_date` but no `consent_basis`, so the check cannot be done.
- **Fix:**
  - Pick one behaviour (recommended: block, and list the offending records).
  - Add `consent_basis ∈ {express, purchase, inquiry}`.
  - Encode the CASL rule: implied consent lasts 2 years from a purchase or contract and 6 months from an inquiry; express consent lasts until withdrawn.
  - Compute expiry in a script.
- ⚖ One member said drafting (step 2) comes before the consent gate. Another replied that the blocking check already precedes the procedure. The council's resolution: the gate is fine for the block path, but the filter step should run before drafting.

**4. `build.py` `main()`: no schema-flow validation or end-to-end test**
- **Problem:** The only check is `assert len(set(slugs)) == 29`. Nothing verifies that analyzer keys (`key`, `sell_key`, `buy_key`, `group_key`) exist in the source step's records, that `{{placeholders}}` resolve, or that examples run.
- **Why it matters:** This is how P0 #1–#3 shipped.
- **Fix:** Add `build.py --check` for CI that:
  - asserts every `*_key` exists in `s["example"]` records for its source;
  - asserts every `{{x}}` is an input name or an earlier step name;
  - fails on `Settings: {`;
  - runs every `examples/*.json` through `angus-methods run --provider mock` and asserts exit 0 with non-empty analyzer output;
  - asserts that blocking fixtures exit 3.

---

## P1: important

**5. `skill_md()` description template (the trigger surface)**
- **Problem:**
  - It leads with the video's tactic. `ai-search-visibility` opens with "fake Reddit threads"; `website-visitor-followup` opens with "Install PostHog". This routes abusive requests into the skill.
  - It spends tokens on "Verdict from research", which does not help selection.
  - It yields the redundant "Risky (risky; compliance limits apply)".
  - It has no user phrasings and no "Not for" clauses, so the five outreach and lead-gen skills overlap.
- **Fix:** Use this template: capability in third person, then `Use when <task>; triggers: <user phrases, e.g. PropertyRoom, GovDeals, GEO, LLM SEO>`, then `Not for <refused or adjacent cases, which skill to use instead>`. Drop the verdict. Lint `name == dir`, `^[a-z0-9-]{1,64}$` and description ≤1024 characters.

**6. No progressive disclosure (`skill_md()` body)**
- **Problem:** Each file inlines research, sources, the video's "readability" score and critical analysis. The verdict appears three times and the do-not-do list four times. Roughly half the body is not instructions.
- **Fix:** Generate this layout:
  - `SKILL.md`, ≤ about 120 lines: when to use, hard rules, quick path, manual path, output contract.
  - `references/{evidence,prompts,compliance-<jurisdiction>}.md`, loaded only when needed.
  - `assets/example-input.json`.
  - `scripts/`.
  - Move verdict, risk and version into the frontmatter `metadata` field.

**7. The companion CLI is never mentioned (`skill_md()`, `skills/README.md` "need no code")**
- **Fix:** Add a Quick path section to every skill:
  - The command: `angus-methods run <slug> --input in.json --provider auto|mock --format json --out out/`.
  - The fallback: `python -m angus_methods`.
  - Exit codes:
    - 0: summarise the output.
    - 3: blocked; explain why and do not work around it.
    - 4: invalid input; fix the fields named in stderr and rerun.
  - Add `allowed-tools: Bash(angus-methods:*) Read Write`.
  - Generate the input schema from `describe <slug>` so it cannot drift.

**8. Arithmetic left to the LLM (margins, ranking, grouping, consent expiry)**
- **Fix:** Ship the existing stdlib analyzers as `scripts/*.py`. Anthropic's skill guidance is to use code for deterministic work.

**9. The "prompt templates" abstraction (`GUARD`, "Use this system prompt for all of them")**
- **Problem:** Inside a skill, the agent is the model and cannot set its own system prompt. Steps marked "(ask for JSON output)" have no schema, and the final report has no template.
- **Fix:** Turn `GUARD` into a "Hard rules" section and turn the prompts into "Produce X from Y" instructions. Keep the raw prompts in `references/prompts.md` for API use. Add a JSON schema per step and a Markdown report skeleton that matches the CLI output.

**10. `jurisdiction` input is unused (`website-visitor-followup`)**
- **Fix:** Branch the guidance by jurisdiction:
  - **CA:** CASL, PIPEDA, Quebec Law 25. Unsubscribes must be honoured within 10 business days, and the mechanism must stay valid for 60 days.
  - **US:** CAN-SPAM and state privacy laws.
  - **EU:** GDPR plus ePrivacy consent for the PostHog capture itself.
  - **All:** the 2024 Gmail/Yahoo bulk-sender rules (SPF/DKIM/DMARC, one-click `List-Unsubscribe`, spam rate under 0.3%).
  - **All:** the skill only drafts; a human reviews before anything is sent. The original video auto-sends.

**11. Python dict repr leaks into prose (`skill_md()`, `how += f" Settings: {ref}."`)**
- **Fix:** Render the settings as a sentence, or omit them. Lint for `Settings: {`.

**12. Gather steps are ambiguous or infeasible**
- **Problem:**
  - "Collect it from Marketplace" sits next to a ban on scraping, and the skills never say which tools the agent has.
  - Facebook Marketplace has no public sold-price search.
  - ADS-B Exchange has been owned by JETNET since 2023 and now restricts reuse.
- **Fix:**
  - Default to "ask the user to paste or export the data".
  - Use eBay sold listings and Kijiji for demand data.
  - Point to OpenSky, adsb.fi / airplanes.live, or the user's own receiver, and note LADD/PIA masking in the gather step.

**13. `ai-search-visibility` is behind 2025–26 GEO practice**
- **Fix:**
  - Sample each question 3–10 times per assistant with web search on, and log the model and date.
  - Report mention rate and cited domains instead of yes/no.
  - Check robots.txt for `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `ClaudeBot` and `Google-Extended`.
  - Check Bing indexing (it feeds ChatGPT search) and IndexNow, server-rendered content and schema.org markup.
  - Mention `llms.txt` only as unproven.

**14. Source quality and provenance (`report_data.json`)**
- **Problem:**
  - Legal and fee claims rest on vendor and SEO pages: facebookscraperapi.com, bidprowl.com, govauctions.app, snitcher.com, and an accounting-firm blog for the FTC rule.
  - Video dates of Oct–Dec 2026 may postdate the build.
  - Some URLs look mangled (the neudata slug, Reddit IDs).
- **Fix:**
  - Cite primary sources: 16 CFR Part 465, the CRTC CASL guidance, PropertyRoom's own terms, and the Meta v. Bright Data ruling. That ruling was a single N.D. Cal. decision on logged-out scraping (Jan 2024; Meta dropped the case in Feb 2024) and is not binding precedent.
  - Add a `source_quality` field and tag vendor sources as such.
  - Assert `date <= build date`.
  - Add an opt-in link check in CI.

**15. Generator I/O (`main()`)**
- **Fix:** Use `write_text(..., encoding="utf-8", newline="\n")`. Without it, Windows cp1252 raises errors or produces mojibake on "–" and curly quotes.
- ⚖ On `json.dumps(desc)`: one member called the default `ensure_ascii=True` harmless; another said non-BMP characters become surrogate-pair escapes that some YAML parsers reject. The council sides with the second view for emoji and other non-BMP text. Either way, the fix is `ensure_ascii=False`.

---

## P2: nice to have

16. **Boilerplate.**
    - The "Stay within each site's terms" line is appended even to the user's own data, and doubles up in jet-tracking.
    - The generic impersonation refusal appears in skills where it is irrelevant.
    - Fix: emit the terms line only for third-party sources, and make refusals skill-specific.
17. **Narrative voice in instructions.** Lines like "not implemented", "He says elsewhere he works with PostHog…" and readability scores are commentary about the creator. Move them to `references/evidence.md`. Commentary on the creator's commercial relationships is also a reputational risk.
18. **Internal step IDs in headings.** Headings like "**bid_plan: …**" expose internal names. Use human-readable step names.
19. **Hard-coded "Canadian English".** Make it "match the user's locale; default Canadian".
20. **Placeholder conventions.**
    - State that `{{name}}` means an input or an earlier step name.
    - State how lists and dicts are serialised (e.g. `{{sender}}` as JSON).
    - ⚖ One member flagged `{{answers}}` vs `ai_answers` as a P0 bug. The council majority disagrees: `answers` is the gather step's name, so the placeholder resolves. It is a documentation gap, not a bug.
21. **Attestations.** For checks such as `acknowledge_not_advice`, add: "Ask the user explicitly; do not proceed without a yes."
22. **`> [!WARNING]` syntax.** This is GitHub alert syntax. Prefer a plain "Hard rules" list.
    - ⚖ Members disagreed on whether models misread it. The change is low cost either way.
23. **Packaging and output hygiene.**
    - Generate `skills/README.md` instead of maintaining it by hand.
    - Delete orphaned `skills/<old-slug>/` directories on rebuild.
    - Add `metadata: {version, verdict, risk, sources_checked, cli_version}`.
    - Distribute via pipx or a `.claude-plugin/marketplace.json`, not a zip.
24. **Trigger evals.** For each skill, write 3–5 prompts that should trigger it and 3–5 that should not, with emphasis on the overlapping outreach skills. Run them whenever `build.py` changes.
25. **High-risk skills.** For `competitor-price-research`, `angry-crowd-market-research` and `website-visitor-followup`:
    - Name the safe variant in the description and slug.
    - Give the user-facing wording for each refusal and the compliant alternative.
    - Consider dropping skills whose only safe form is a different product.
26. **Police-auction defaults.** They mix a US site (16.5% premium, prices in US$) with Ontario HST on the hammer price. Model FX, cross-border shipping and duties/GST. Set the selling fee to 0% for local-pickup Marketplace sales.

---

## Order of work

1. P0 #1–#3: fix the data flow.
2. P0 #4: add `--check` and golden runs, then sweep all 29 skills for the same bug class.
3. P1 #5–#7: descriptions, file layout, CLI quick path.
4. P1 #8–#15.
5. P2 as time allows.

The single most valuable structural change is to generate skill steps from the same analyzer metadata the CLI executes, so the skill and the tool cannot drift apart again.
