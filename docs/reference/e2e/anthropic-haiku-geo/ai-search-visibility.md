# Get ChatGPT to recommend your product

> **Run: OK.** Completed.

**Tool:** `ai-search-visibility` | **Provider:** anthropic (claude-haiku-5-5) | **Started (UTC):** 2026-12-12T22:59:03+00:00 | **Took:** 49.3s | **LLM calls:** 4 (0 cached), 3552 in / 5891 out tokens, about 0.0330 USD

**Method verdict (from the research report):** Useful with caveats. Ends on solid advice after describing a banned tactic.

> **Risk level: MEDIUM**
> - Honest pages and disclosed participation only. No fake accounts, threads or reviews.

_Not legal, tax or financial advice. Verify facts before acting._

## Compliance checks

| Check | Status | Detail |
|---|---|---|
| no-deception | pass | no deceptive tactics requested |
| disclosed-participation | pass | Always disclose your affiliation when you mention your product in communities. |

## Data completeness

| Step | Kind | Status | Source / note |
|---|---|---|---|
| answers | gather | ok | connector:llm_probe fetched by connector 'llm_probe' |
| visibility | analyze | ok | code analyzer 'mention_rate' |
| gap_analysis | llm | ok | anthropic:claude-haiku-5-5 |
| content_plan | llm | ok | anthropic:claude-haiku-5-5 |

## Steps

### 1. answers (gather, ok)

_fetched by connector 'llm_probe'_

| question | answer | model | sampled_at | source |
|---|---|---|---|---|
| What is the best free form builder? | The best free form builder for most people is **Google Forms**. It's free with a Google account, has no limit on responses, and works well with Google Sheets for analyzing results. It's simple, though its design options are basic.  Other good free options depending on your needs:  - **Tally**: My top pick if you want good-looking forms. Its free plan includes unlimited forms and responses, and its builder is clean and easy to use, similar to a doc editor. - **Microsoft Forms**: A solid choice if you already use Microsoft 365 or Outlook. It's free with a Microsoft account and integrates with Excel. - **Jotform**: Best if you need advanced features like conditional logic, payment collection, or file uploads. The free plan is capped at around 100 submissions per month. - **Typeform**: Known for a polished, conversational one-question-at-a-time style. The free plan is limited, so it suits small surveys or testing. - **Zoho Forms**: A good free option for small businesses that already use other Zoho apps.  For most people, start with **Google Forms** for simplicity or **Tally** for nicer design. Free plan limits change often, so check current terms before committing. | claude-haiku-5-5 | 2026-12-12T22:59:07+00:00 | anthropic:claude-haiku-5-5 |
| Typeform alternatives | Here are some strong Typeform alternatives, grouped by what you might need:  **Best free or low-cost options** - **Tally**: Very generous free plan with unlimited forms and responses. Clean, Notion-like editor and a good pick if you want to replace Typeform cheaply. - **Google Forms**: Free, simple, and integrates with Google Sheets. It looks plainer and lacks Typeform's conversational style, but it's fine for basic surveys and sign-ups. - **Microsoft Forms**: Free with Microsoft 365, works well with Excel and Teams.  **Closest to Typeform's look and feel** - **Paperform**: Beautiful, highly customizable forms with payments, scheduling, and quizzes. Strong for branded client intake and order forms. - **Fillout**: Typeform-style one-question-at-a-time design, with good logic and integrations at a competitive price.  **Most features and integrations** - **Jotform**: Hundreds of templates, payment processing, e-signatures, and a large app integration library. Good for businesses that need a lot of automation. - **Formstack**: Built for business workflows, with approvals, compliance features, and HIPAA-ready options. - **Zoho Forms**: Affordable and integrates well with the Zoho suite and other business tools.  **Survey-focused** - **SurveyMonkey**: The go-to for market research and customer surveys, with robust analytics and panel options. - **Qualtrics**: Enterprise-grade research and experience management. Powerful but expensive, and overkill for most individuals.  **Quick picks** - Cheapest good option: **Tally** - Prettiest forms: **Paperform** - Closest to Typeform: **Fillout** or **Tally** - Most powerful for business: **Jotform** - Best for surveys: **SurveyMonkey**  Pricing changes often, so check each vendor's current plans. If you tell me your main use (lead generation, quizzes, client intake, research sur | claude-haiku-5-5 | 2026-12-12T22:59:12+00:00 | anthropic:claude-haiku-5-5 |

### 2. visibility (analyze, ok)

_analyzer 'mention_rate'_

| name | mentions | share_pct | is_you |
|---|---|---|---|
| Typeform | 2 | 100.0 | False |
| Google Forms | 2 | 100.0 | False |
| ExampleForms | 0 | 0.0 | True |

```json
{
  "answers": 2,
  "questions_missing_you": [
    "What is the best free form builder?",
    "Typeform alternatives"
  ],
  "warnings": []
}
```

### 3. gap_analysis (llm, ok)

```json
{
  "questions_missing_you": [
    {
      "question": "What is the best free form builder?",
      "who_is_named": [
        "Google Forms",
        "Tally",
        "Microsoft Forms",
        "Jotform",
        "Typeform",
        "Zoho Forms"
      ],
      "why_likely": "ExampleForms is not named in the captured answer. The answer ranks free tools by simplicity, design, and ecosystem fit, and ExampleForms does not appear in any of those groups. The captured data does not show whether ExampleForms has a free plan, so its absence may partly reflect missing public information about its pricing."
    },
    {
      "question": "Typeform alternatives",
      "who_is_named": [
        "Tally",
        "Google Forms",
        "Microsoft Forms",
        "Paperform",
        "Fillout",
        "Jotform",
        "Formstack",
        "Zoho Forms",
        "SurveyMonkey",
        "Qualtrics"
      ],
      "why_likely": "ExampleForms is not named in the captured answer, which lists ten alternatives across free, Typeform-style, feature-rich, and survey categories. The answer appears to be truncated at the end, so any later mention is unknown. Because the answer is a broad list, ExampleForms is missing from every category, which suggests a gap in public coverage that could be tested with more samples."
    }
  ],
  "cited_sources_to_earn": [
    {
      "url_or_site": "unknown: no URLs or cited sources appear in the captured answers",
      "how_to_earn_honestly": "Neither captured answer includes a link or named source, so the pages the model relies on cannot be identified from this data. Before pursuing any citation target, capture answers that include citations or source links, then record the URL and page type for each. Build honest, factual pages on the ExampleForms site, such as a transparent pricing and plan comparison and a Typeform or Google Forms alternatives page with accurate feature differences, and seek disclosed listings or reviews from independent sites that already cover the category."
    }
  ],
  "technical_checks": [
    "Confirm that the captured answers contain no citations or URLs, since none appear in the data provided, and re-run the queries with a setting that returns sources if one is available.",
    "Treat the mention share as a sample of two answers from one model at one timestamp, not a stable measure; sample each buyer question several times across models and dates before drawing conclusions.",
    "Verify every pricing and limit claim in the answers against each vendor's current public plans, including the Tally unlimited-plan claim, the Jotform cap of around 100 submissions per month, and the Typeform free-plan description, since the answers say plans change often.",
    "Check whether the Typeform alternatives answer was complete, because the captured text ends mid-sentence and a later mention of ExampleForms could be missing.",
    "Confirm ExampleForms' own public pricing and feature pages are crawlable and clearly state its free-plan status, since the model cannot describe what it cannot find, and the captured data contains no ExampleForms information.",
    "Keep the buyer-question set consistent across runs and log the model name, date, and provider for each capture so changes in mention share can be traced to specific runs."
  ]
}
```

### 4. content_plan (llm, ok)

#### ExampleForms: Honest Visibility Plan

**Scope note:** The captured data includes no ExampleForms pricing, plan terms, hosting details, or competitor pages. Every ExampleForms claim below is marked **[needs source]** until it is checked against ExampleForms' own current public pages. Competitor claims are also unverified. The Tally unlimited-plan claim and the Jotform cap of about 100 submissions per month come from the captured answers and need checking against each vendor's live pricing.

---

##### 1. Honest comparison pages

Build one page per competitor, plus a hub page. Each page should use the same criteria, so readers can compare them fairly.

**Competitors to cover (from the buyer questions):** Google Forms, Tally, Microsoft Forms, Jotform, Typeform, Zoho Forms, and, if the team wants them, Paperform, Fillout, Formstack, SurveyMonkey, and Qualtrics.

**Shared criteria for every page:**
- Free plan: what is included, what is capped, and the cap's exact wording.
- Response or submission limits on the free tier.
- Paid plan entry price and billing period, with the date checked.
- Data hosting location and whether it is stated publicly.
- Export options, integrations, and conditional logic.
- Who the tool suits best, and where the competitor is stronger.

**Claims table (fill in before publishing):**

| Claim | ExampleForms status | Source needed |
|---|---|---|
| Unlimited free responses | Captured as a differentiator; unverified | Yes: ExampleForms pricing page and plan terms, including any limits on forms, file uploads, or storage |
| EU data hosting | Captured as a differentiator; unverified | Yes: hosting region, provider, and whether backups and sub-processors are also in the EU |
| Free plan exists | Unknown | Yes: ExampleForms pricing page |
| Competitor free-plan limits | Unverified | Yes: each vendor's current public pricing page, with capture date |

**Rules for the pages:**
- Name the strengths of each competitor. Say where ExampleForms is not the best fit.
- Do not claim a competitor is worse on a point unless its public page supports that claim.
- Show the capture date on every pricing claim, and review the pages on a fixed schedule.
- Mark anything that is a judgement, such as "easier to set up", as opinion, and back it with a test a reader can repeat.

---

##### 2. Docs and FAQ pages that answer buyer questions directly

These pages should answer the questions the model is being asked, using facts a reader can verify.

**Priority pages:**

- **"What is the best free form builder?"** Answer with a decision guide by need: simplicity, design control, Microsoft or Google ecosystem fit, and data residency. Say the best choice depends on the need. Include where ExampleForms fits and where it does not. *Needs source for every ExampleForms feature cited.*
- **"Typeform alternatives"** Compare the main alternatives on the shared criteria above, with a short note on why someone might leave Typeform. Keep the tone neutral. *Needs source for Typeform's current free-plan terms.*
- **Free plan details.** State exactly what the free plan includes and excludes, with the limits in plain numbers. *Needs source: ExampleForms' own plan terms.*
- **Data hosting and GDPR.** State where data is hosted, which sub-processors are used, and where to find the data processing agreement. *Needs source: hosting details, sub-processor list, and DPA link.*
- **Export and data ownership.** Explain how users export responses and delete data. *Needs source: product documentation.*

**Format:** Short answers first, then detail. Each answer should link to the evidence it relies on, such as a pricing page or documentation section.

---

##### 3. Taking part in communities as a disclosed representative

Participation is only acceptable when it is open about who the person works for.

**Process:**
1. **Find communities that allow vendor participation.** Read each community's rules on self-promotion before posting. Some ban vendor posts entirely.
2. **Disclose in every post and reply.** Use a clear line such as "I work on ExampleForms." Use the company account or a named employee account, never a personal account that hides the link.
3. **Answer real questions with useful information.** Cover the tool's trade-offs, including competitors' strengths. Link to docs only when they directly answer the question.
4. **Never ask for upvotes, stars, or positive reviews** in a way that breaks the platform's rules.
5. **Reviews:** Only invite real customers to leave reviews on review platforms, following each platform's policy. Do not offer incentives unless the platform permits them and the offer is disclosed. Staff must not write reviews as customers.
6. **Log every interaction** (community, date, post link, and disclosure used) so the team can audit its own activity.

**Not permitted under this plan:** fake Reddit threads, accounts, upvotes, or reviews. Any of these would violate the honest-participation constraint and should not be started.

---

##### Next steps

1. Verify ExampleForms' free-plan terms, hosting details, and the two differentiators, and record the source URL and capture date for each.
2. Check the Tally, Jotform, and Typeform claims against live vendor pricing.
3. Re-run the buyer questions several times across models and dates, and log the model, date, and provider for each run, since the current sample of two answers is too small to show a trend.
4. Build the hub page and the first comparison pages, starting with Google Forms, Tally, and Typeform.

## Input

```json
{
  "product": "ExampleForms (online form builder)",
  "competitors": [
    "Typeform",
    "Google Forms"
  ],
  "buyer_questions": [
    "What is the best free form builder?",
    "Typeform alternatives"
  ],
  "ai_answers": [],
  "honest_differentiators": [
    "Unlimited free responses",
    "EU data hosting"
  ]
}
```

## Caveats

- The honest half (comparison pages, a real community) is good advice.
- Fake Reddit threads or sock-puppet accounts break platform rules and consumer-protection law; not implemented.
- The Tally figure in the video comes from a signup survey, so it is self-reported.

## Deliberately not implemented

- Creating fake Reddit threads, accounts, upvotes or reviews

## State of the art (2025-2026)

Prompt-panel tracking across ChatGPT/Perplexity/Gemini/AI Overviews, share-of-voice and citation-source analysis, AI-crawler log analytics, and agent 'skills' that rewrite pages for citability. 2026 adds MCP servers so agents can query visibility data. Best existing implementation: [GEO: Generative Engine Optimization (Aggarwal et al., KDD 2024)](https://arxiv.org/abs/2311.09735). Go beyond: Citation-graph mapper: for a category, collect which URLs each engine cites, then produce an outreach list of legitimate places to be included (reviews, comparisons, docs). Generate honest 'alternatives to X' and comparison pages with structured data and verifiable claims, then measure citation lift with a before/after prompt panel.

## Sources (from the research report)

- [It is trivially easy to use Reddit to manipulate AI search](https://www.404media.co/it-is-trivially-easy-to-use-reddit-to-manipulate-ai-search-research-suggests/)
- [Reddit: manipulated content and misleading behaviour](https://support.reddithelp.com/hc/en-us/articles/41180423371156-Manipulated-Content-and-Misleading-Behavior)
- [FTC rules on sock puppets and paid posts](https://yclcpa.com/en/insights/ftc-fake-review-rule-reddit-astroturfing-undisclosed-paid-posts)
- [Tally founder: 43% of new users find us through AI search](https://reddit.com/r/SaaS/comments/1y54kft/43_of_our_new_users_find_us_through_ai_search/)

Original video: https://www.instagram.com/reel/Dgc5GE1RmSs/ (Dec 2, 2026)

_Research aid only. Not legal, tax or financial advice. Verify facts before acting._
