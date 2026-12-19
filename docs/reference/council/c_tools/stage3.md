# Chairman (claude-opus-5-5) synthesis: c_tools

# Council verdict on review area (c): tool plugins and analyzers

**Bottom line.** The plugin architecture is clean, but the data contract between gather, analyze and prompt steps exists only in prose descriptions. Nothing enforces it. `_num()` turns missing or garbled values into `0`, so broken wiring produces plausible-looking reports instead of errors. Mock mode with default `[]` inputs proves only that nothing crashes.

The flagship resale tool cannot pass a single lot. At least five analyzers misrank or drop exactly the rows the tool exists to find. Every `gather` step is a pass-through of an input, so no tool actually fetches data yet.

**Council agreement.** All three reviewers independently found the same core bugs (m11 sell price, `_num` coercion, `ratio_gap`, `filter_records`, `trend`, the self-inclusive median, `win_rate`, m28 consent expiry). They unanimously ranked the most thorough review first. Disagreements are marked **⚖**.

---

## P0: broken (wrong output on realistic input)

**P0-1. `tools/m11_police_auction_arbitrage.py` → step `margins` → `analyzers.margin()`**
- **Problem:** `sell_key="sell_price"`, but the `auction_lots` schema is `{lot, item, buy_price, condition, fixed_costs}`. The sell price lives in `demand_items[].sold_price`, and nothing joins the two. `_num(None)=0` gives `net_sale=0`, `roi_pct=-100` and `passing: 0` for every input. The `bid_plan` prompt ("for each passing lot") then gets nothing usable, and a real LLM will invent prices.
- **Why it matters:** This is the tool's whole purpose. It looks like it works in mock mode, which is why it shipped.
- **Fix:**
  - Add a join analyzer before `margin`. It normalises `item` (lowercase plus token-set or Jaccard match) and writes the median `sold_price`, the median `days_to_sell` (currently gathered and unused), `comps` (count) and `thin_evidence = comps < 3` onto each lot.
  - Add dotted-path sources to `_records` (`source="priced.records"`).
  - In `margin()`, rows with no sell price get `passes=None, reason="no_sell_price"` and are listed as `unpriced`. They should not be scored at -100%.

**P0-2. `margin()` has no max-bid output**
- **Problem:** The bid is the most useful number this tool can produce, and it is left for the LLM to guess.
- **⚖ Disagreement:** One reviewer proposed `(net − fixed − ship)/((1+p)(1+t)(1+r))`. That formula is **wrong**, because it divides fixed costs by (1+r). The other two reviewers and the council agree on the correct version.
- **Derivation:** ROI ≥ r means all-in cost ≤ net/(1+r). So:
  ```python
  net = sell * (1 - fee/100) - resale_fixed_fee
  max_bid = (net / (1 + r/100) - fixed - shipping) / ((1 + prem/100) * (1 + tax/100))
  ```
  (If shipping is taxed, move it inside the tax factor.)
- **Fix:**
  - Add `shipping_key`. PropertyRoom sells shipping-based, and shipping often exceeds the premium.
  - Add a fixed per-sale resale fee.
  - Add a `tax_recoverable` flag, since HST registrants claim input tax credits.
  - Note that the 13% Ontario HST default is wrong for cross-border buys, which incur duties, GST/HST and brokerage instead.

**P0-3. `tools/m28_website_visitor_followup.py` → `analyze_send_list`**
- **Problems:**
  - **Expired consent is sent.** `consent_date` is in the schema but never checked. CASL implied consent lasts about 2 years from a purchase or contract and about 6 months from an inquiry, so expired contacts go on the send list. This is a legal exposure for a tool labelled "Risky".
  - **`jurisdiction` is dead,** even though its description says "Drives legal checks". EU "implied" consent is not a GDPR lawful basis. The US (CAN-SPAM) is opt-out but still requires an address and an unsubscribe link.
  - **The consent tuple is duplicated** between the hook and `ComplianceRule.params.allowed`, and the check is case-sensitive.
  - **There is no email normalisation, dedupe or suppression list.**
- **Fix:**
  - Add `consent_basis: express|purchase|inquiry` and compute `expires`. Report `excluded_expired` and `excluded_no_consent`.
  - Read the allowed values from `self.spec.compliance`.
  - Branch on `jurisdiction`; EU requires `express` or a recorded lawful basis.
  - Add a `suppressed` input. Lowercase and strip emails, then dedupe.

**P0-4. m28 sender identification and footer**
- **Problem:** The `sender-id` rule is `blocking=False`, and nothing validates `sender.mailing_address` or `sender.unsubscribe_url`. The prompt asks the LLM to "include a working unsubscribe link", so it will invent URLs.
- **Fix:**
  - Validate the required sender keys before any LLM call and exit 4 if they are missing.
  - Strip footers from LLM output and append a deterministic footer template built from `sender`.

**P0-5. m28 step order and join**
- **Problem:** `segment_messages` (LLM) runs before `send_list`, so it drafts emails for segments that have zero consented contacts. The drafts and recipients are never joined.
- **Fix:** Run `send_list` first, draft only for non-empty segments, and emit `{email, segment, draft}`. Flag `unmatched_segment`.
- **⚖ Unverified:** One reviewer argues that the `consent_required` rule probably blocks the whole run (exit 3) while the hook filters, which would be contradictory designs. This depends on core code nobody could see. Check `core/compliance`. The council recommends **filter and report**, not block-all, for list hygiene.

**P0-6. Analyzers that misrank or drop exactly the target rows**

| Function | Bug | Tool hit | Fix |
|---|---|---|---|
| `filter_records(equals="")` | A missing `website` key gives `None != ""`, so the record is **dropped**. These are exactly the no-site prospects the tool wants. `equals=None` means "no filter", so "is missing" cannot be expressed. | local-business-site-outreach | Add `missing_or_empty=True`, treating `None`, whitespace and "N/A" as empty. |
| `rank_by(descending=False)` | A missing `distance_m` becomes 0, so the record ranks **closest**. | closed-business-lead-list | Sort missing values last in both directions. Add a `haversine` analyzer using `closed_business.lat/lon`. |
| `ratio_gap` | `supply=0, demand>0` gives `None`, which sorts **last**. That is the strongest signal. | content-format-arbitrage | Treat it as infinite and rank it first with a flag, or use a smoothed `(d+1)/(s+1)` with a minimum-demand guard. |
| `trend` | `x_key` is accepted but ignored. It uses the enumerate index and never sorts, so unsorted periods give the wrong slope sign. | review-tone-signal | Sort by parsed `x_key` and use `statistics.linear_regression` on ordinal dates. Report `n` and require at least 5 points before claiming "up" or "down". |
| `outlier_ratio` | Each item counts in its own group median. With 1 clip the ratio is 1. With 2 clips the max is 2x/(x+y) < 2, so the default threshold of 3.0 **can never fire**. Most hand exports have few clips per channel. | outlier-clip-analysis | Use a leave-one-out median, `min_group=5`, and report `insufficient_groups`. |
| `_num` | `"1,234"`, `"1.2K"`, `"$1,200"` and `"N/A"` all become 0. `price_tiers` filters on `is not None` and then zeroes `"N/A"`, so `min` becomes 0. | m07, competitor-price, all numeric tools | Add `_count()` and `_money()` parsers (commas, currency, K/M/B). Return `None` for unparseable values and report `excluded_n` by reason. |

---

## P1: important

**P1-1. Systemic: there is no key contract (`tools_gen/build.py`, `core/spec.InputField`)**
- **Problem:** Item schemas exist only in prose.
- **Fix:**
  - Add `InputField(item_schema={"item":"str","sold_price":"float",...})` and validate it at input (exit 4).
  - Have `build.py` fail when any of the following is true:
    - an analyzer key param (`key`, `*_key`) is not in the schema of its `source`;
    - a `$param` has no matching `InputField`;
    - a `{{x}}` has no earlier step or input;
    - an input is never referenced.
  - Have every analyzer emit `warnings` (for example, "sell_price missing in 12/12 records") and render them prominently in the report. This alone would have caught P0-1.

**P1-2. Evidence gating before LLM steps (runner)**
- **Problem:** Empty gathers still feed `[]` into prompts, and real providers hallucinate from them.
- **Fix:** Add `Step(requires=[...], min_records=1)`. If the requirement is not met, emit `{"skipped":"insufficient data: add auction_lots"}`.

**P1-3. Dead or cosmetic inputs.** Each of these should be wired in or removed:
- **Definitely dead:**
  - `decision-outcome-engine.min_sample`: `win_rate` hard-codes `n<10`.
  - `website-visitor-followup.jurisdiction`.
  - `content-format-arbitrage.videos`: gathered, never analysed.
- **⚖ Probably dead (prompts are truncated in the summary, so verify):**
  - `review-tone-signal.reviews`.
  - `sbir-award-research.topic_keywords`.
- **Placebo booleans:** `rights_confirmed`, `caller_identifies_self`, `data_redacted` and `acknowledge_not_advice` only appear in prompt text. Gate deterministically instead. For example, when `rights_confirmed=False`, the m07 `economics` step returns a fixed "cannot be monetised without permission" result.

**P1-4. Arithmetic and joins are left to LLMs.** Move them into analyzers:
- **m07 `economics`:** add a `payout_per_1k` input (no baked-in US$1.50) and a `projection` analyzer for views needed per month. Base it on channel **medians**, not survivorship-biased outliers.
- **government-bid-arbitrage:** join quotes to bids, then reuse `margin` with `target_markup_pct`.
- **sbir-award-research:** applicant country ≠ US should be a deterministic warning or block, not LLM prose.
- **jet-tracking-ma-signals:** `rank_by(key="count")` reads a key that flight legs don't have, so the output is input order. Add `group_count(dest)` and a baseline-versus-window ratio. The `watchlist` only reaches the prompt and is never used for matching.
- **ai-search-visibility:** add a `mention_rate` analyzer (string match over `ai_answers`).
- **fact-mining-ad-copy, celebrity-guest-pitch, company-lingo-research:** add `verify_quotes` and `verify_urls` checks. Every quote or URL in the output must appear in the gathered input; drop those that don't.

**P1-5. `win_rate`.** Make the comparison case-insensitive. Pass `min_sample` through. Add Wilson intervals.

**P1-6. `keyword_frequency`.** It has four defects:
- The regex is ASCII-only, so French and Québécois text breaks, and this is a Canada-first app.
- `min_len=3` drops "AI", "UX" and "B2B".
- Bigrams are built after stopword removal, which invents phrases such as "price service".
- A wrong `text_key` silently returns 0 terms.

Fix: use the `[^\W\d_][\w'\-]*` pattern with `re.UNICODE`, build bigrams on the raw token stream, accept a list of text keys (`text`/`body`/`selftext`/`abstract`), and warn when zero terms are found.

**P1-7. Hooks are written into generated files.**
- **Problem:** The file headers say "edit freely", but a rebuild from `report_data.json` overwrites the hooks (`analyze_send_list`, `analyze_lot_values`, `analyze_matches`, `analyze_at_targets`).
- **Fix:** Move hooks to `hooks/<slug>.py`, and add a hash header so `build.py` refuses to overwrite a modified file. Hooks should call shared analyzers (`margin`, `join`) rather than re-implement them.

**P1-8. Prompt hygiene.**
- Wrap gathered data in `<data source="posts" trust="untrusted">…</data>`. Scraped posts and reviews are a prompt-injection path.
- Cap interpolated JSON to the top N rows plus counts ("showing 20 of 500").
- Render only the needed fields of `{{sender}}`.

**P1-9. Golden fixtures.** Add `examples/<slug>.json` with deliberately dirty rows (commas, missing keys, "call for quote"). Tests should assert non-empty analysis, for example m11 `passing >= 1` and m07 `outliers` non-empty.

**P1-10. `value-based-followup` frequency cap.** `max_per_contact_per_month` cannot be enforced statelessly. Add a stdlib `sqlite3` send ledger plus suppression list, shared with m28.

---

## P2: nice to have / cutting edge

- **Structured outputs:** Steps that feed later steps (`bid_plan`, `facts`, `gap_analysis`, `feature_map`) should use JSON-Schema structured outputs and validate the result. The mock provider should return schema-valid fixtures.
- **m07 analysis quality:**
  - Normalise views by age (`views_per_day` from `posted`).
  - Group by `channelId`, not the display name.
- **`checklist`:** `done` is always `False`. Map items to input booleans (gamified-loyalty `no_purchase_entry`, `skill_testing_question`). Make the Canadian contest-law items a blocking rule when a prize is involved.
- **Other analyzer upgrades:**
  - `price_tiers`: handle ties and add IQR and outlier trimming.
  - `keyword_frequency`: use TF-IDF or log-odds against a baseline for company-lingo and angry-crowd.
  - `interior-layout-planner`: add a footprint and 90 cm clearance check.
  - `video-edit-taste-book`: stop asking the LLM for "cuts per minute" from footage it cannot see. Accept scene-detect or cut-timestamp JSON instead.
- **⚖ Raised by one reviewer only:**
  - Using `Decimal` in `margin()` is low priority at these magnitudes.
  - CASL B2B implied-consent checks for `local-business-site-outreach` and `closed-business-lead-list` cold outreach. Whether these tools lack a consent rule is unverifiable from the summary; audit them.
- **Research sourcing:** m11 cites vendor blogs (bidprowl, govauctions.app, facebookscraperapi.com). Cite primary sources instead: platform terms, the Meta v. Bright Data docket, and CRTC text.

---

## Free and legal connectors

All connectors should be stdlib `urllib`, opt-in (`--fetch`), disk-cached with a TTL, rate-limited, and send a polite User-Agent. Each record should carry `source_url` and `retrieved_at`. Every connector should fall back to the manual input: `Step(connector="sbir_awards", fallback_input="past_awards")`.

| Tool | Connector | Notes |
|---|---|---|
| sbir-award-research | SBIR.gov awards API (no key), NIH RePORTER, NSF Awards | The API is flaky, so cache it and fall back to the bulk CSV. `abstract` already matches `text_key`. Verify the program's authorization status (reported lapsed 30 Sep 2025). |
| government-bid-arbitrage | SAM.gov Opportunities v2 (free key, low quota), USAspending (no key), CanadaBuys open-data CSV, TED (EU) | Route by `jurisdiction`. |
| outlier-clip, content-format | YouTube Data API v3 | Use `channels.list` → `playlistItems.list` → `videos.list` (1 unit each, 50 IDs per call). Avoid `search.list` (100 units against a 10k/day quota). TikTok Research API is academic-only. |
| local-business-site-outreach, closed-business | OSM Overpass (`[!"website"]`, `disused:`/`was:` tags, ODbL attribution), Nominatim (1 req/s) | Google Places (New) has only per-SKU free caps since 2025, and `websiteUri` sits in a pricier tier. |
| jet-tracking | OpenSky REST (OAuth2 client credentials), FAA Releasable Aircraft DB | Drop LADD/PIA-blocked aircraft and do not work around them. Say so in the report. |
| angry-crowd, dying-app | HN Algolia (no key), Reddit Data API (free tier is non-commercial), Stack Exchange, App Store RSS, GitHub issues, Wayback CDX | Flag commercial use for Reddit. |
| company-lingo-research | SEC EDGAR (requires a UA with contact), Greenhouse/Lever public job-board JSON | Job posts are the best free source of a team's vocabulary. |
| demand proxies (replacing Google Trends) | Wikimedia Pageviews, GDELT DOC API | pytrends is unofficial and breaks. Google's official Trends API is limited-access. |
| police-auction, ram-resale | eBay Browse API (**active** listings only) | Label these as asking prices. Sold comps (Marketplace Insights) are gated. PropertyRoom, GovDeals and GCSurplus have no API, so keep manual CSV. |
| website-visitor-followup | PostHog persons/cohorts API filtered on `consent=express` | Anonymous visitors stay excluded. |
| ai-search-visibility | The app's own configured provider (Responses API with web search) | Actually captures `ai_answers`. Store model and date. |
| celebrity-guest-pitch | Podcast Index API, Wikidata | Supplies the source URLs the prompt demands. |
| referral-outreach | User's own LinkedIn data-export CSV | The only consent-clean path. |

**Never automate:** Facebook Marketplace, burner accounts, visitor de-anonymisation, aerial-imagery scoring from Google Maps (its terms forbid deriving data), or technographics scraping.

---

## Fix order

1. m11 join, `unpriced` handling and correct `max_bid` (P0-1, P0-2).
2. `_num` parsers and analyzer warnings, then the P0-6 table.
3. m28 consent expiry, jurisdiction, sender validation, deterministic footer and step order.
4. `build.py` key-contract lint, evidence gating and golden fixtures.
5. Hook relocation, deterministic gates for placebo booleans, structured outputs.
6. Connectors in this order: SBIR.gov, YouTube, Overpass, SAM.gov, HN Algolia, OpenSky.
