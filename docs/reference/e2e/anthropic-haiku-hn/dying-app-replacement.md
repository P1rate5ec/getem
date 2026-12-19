# The 'foreclosure method': replace dying apps

> **Run: PARTIAL.** Completed with gaps: some data was missing, skipped or degraded. Read the notes per step.

**Tool:** `dying-app-replacement` | **Provider:** anthropic (claude-haiku-5-5) | **Started (UTC):** 2026-12-12T23:00:06+00:00 | **Took:** 28.6s | **LLM calls:** 2 (0 cached), 8580 in / 5170 out tokens, about 0.0344 USD

**Method verdict (from the research report):** Solid. Backed by a well-documented case.

_Not legal, tax or financial advice. Verify facts before acting._

## Compliance checks

| Check | Status | Detail |
|---|---|---|
| no-deception | pass | no deceptive tactics requested |
| community-rules | pass | Read and follow each community's self-promotion rules; always disclose you are the maker. |

## Data completeness

| Step | Kind | Status | Source / note |
|---|---|---|---|
| evidence | gather | missing | No data. Connect Official announcements, news, app-store rank history, or pass 'shutdown_evidence' in the input file. |
| posts | gather | ok | connector:hn_search fetched by connector 'hn_search' |
| pain_terms | analyze | ok | code analyzer 'keyword_frequency' |
| feature_map | llm | degraded | anthropic:claude-haiku-5-5 ran with partial evidence (missing: evidence); truncated: posts |
| launch_plan | llm | ok | anthropic:claude-haiku-5-5 |

## Steps

### 1. evidence (gather, missing)

_No data. Connect Official announcements, news, app-store rank history, or pass 'shutdown_evidence' in the input file._

```json
[]
```

### 2. posts (gather, ok)

_fetched by connector 'hn_search'_

| text | title | points | created_at | author_hash | source_url | retrieved_at | platform |
|---|---|---|---|---|---|---|---|
| (note: i'm not the author, but i believe he's welcoming help in taking it further) | Paperwork: An open source Evernote alternative | 477 | 2015-01-25T13:03:15Z | 036782 | https://news.ycombinator.com/item?id=8942823 | 2026-12-12T23:00:09+00:00 | hackernews |
| Show HN: Turtl – A secure, encrypted Evernote alternative | Show HN: Turtl – A secure, encrypted Evernote alternative | 236 | 2016-02-03T08:21:05Z | 440198 | https://news.ycombinator.com/item?id=11025382 | 2026-12-12T23:00:09+00:00 | hackernews |
| Laverna: Self-hosted Evernote alternative | Laverna: Self-hosted Evernote alternative | 180 | 2014-05-29T18:57:44Z | 658676 | https://news.ycombinator.com/item?id=7817934 | 2026-12-12T23:00:09+00:00 | hackernews |
| Hi, is there any good open source self-hosted evernote alternatives with sync and android support? | Any good open-source self-hosted evernote alternatives? | 103 | 2015-03-15T10:17:47Z | 162791 | https://news.ycombinator.com/item?id=9206002 | 2026-12-12T23:00:09+00:00 | hackernews |
| I do alot of research for both product/market evaluation and general interest type stuff. Evernote's tagging features have served me well for a long time and make it easy for me to find stuff. Their web-clipper is also an amazing tool that is super-useful, but not essential. I'm getting involved in a project where the nature of some of the data I'll be handling is such that I can't host it with Evernote. So I need an alternative. I use mostly Mac/iPhone. I don't like OneNote. Would prefer desktop software, but I'm fine with something with a server requirement. Open source is preferred. | Ask HN: Evernote alternatives for research? | 62 | 2016-01-31T23:15:05Z | 014746 | https://news.ycombinator.com/item?id=11008630 | 2026-12-12T23:00:09+00:00 | hackernews |
| WizNote – An Evernote alternative with an open source cross-platform client | WizNote – An Evernote alternative with an open source cross-platform client | 49 | 2016-05-12T10:53:11Z | 383233 | https://news.ycombinator.com/item?id=11682540 | 2026-12-12T23:00:09+00:00 | hackernews |
| Alternote: Alternative Evernote Client for Mac Goes Golden Master | Alternote: Alternative Evernote Client for Mac Goes Golden Master | 15 | 2015-03-27T21:37:45Z | 160022 | https://news.ycombinator.com/item?id=9279186 | 2026-12-12T23:00:09+00:00 | hackernews |
| Show HN: Self hosted Evernote alternative | Show HN: Self hosted Evernote alternative | 12 | 2016-01-03T00:07:22Z | 741138 | https://news.ycombinator.com/item?id=10828706 | 2026-12-12T23:00:09+00:00 | hackernews |
| Hey guys! We’re developing an alternative Evernote client for Mac. That’s why I wanted to know which features you would like to see in an ideal note-taking app? What’s bothering you most in Evernote? We’re launching really soon, so subscribe to our private beta at http://alternoteapp.com | Alternative Evernote Client for Mac OS X | 10 | 2014-09-06T20:00:24Z | 160022 | https://news.ycombinator.com/item?id=8279303 | 2026-12-12T23:00:09+00:00 | hackernews |
| Turtl: An open source, encrypted Evernote alternative | Turtl: An open source, encrypted Evernote alternative | 10 | 2018-04-08T17:13:56Z | 603801 | https://news.ycombinator.com/item?id=16787075 | 2026-12-12T23:00:09+00:00 | hackernews |
| MidiNote – Evernote Alternative | MidiNote – Evernote Alternative | 8 | 2021-07-24T09:42:12Z | 199869 | https://news.ycombinator.com/item?id=27939508 | 2026-12-12T23:00:09+00:00 | hackernews |
| First Evernote alternative client for Mac | First Evernote alternative client for Mac | 4 | 2014-09-06T12:07:29Z | 160022 | https://news.ycombinator.com/item?id=8278127 | 2026-12-12T23:00:09+00:00 | hackernews |
| Notesnook – open-source and private Evernote alternative | Notesnook – open-source and private Evernote alternative | 4 | 2023-07-06T10:04:21Z | 127207 | https://news.ycombinator.com/item?id=36613646 | 2026-12-12T23:00:09+00:00 | hackernews |
| Best Evernote alternatives on the market in 2019 | Best Evernote alternatives on the market in 2019 | 4 | 2019-12-12T17:12:37Z | 434986 | https://news.ycombinator.com/item?id=21773785 | 2026-12-12T23:00:09+00:00 | hackernews |
| Turtl: A secure, encrypted Evernote alternative | Turtl: A secure, encrypted Evernote alternative | 3 | 2017-06-29T15:54:36Z | 060749 | https://news.ycombinator.com/item?id=14664257 | 2026-12-12T23:00:09+00:00 | hackernews |
| Notesnook – The Evernote Alternative | Notesnook – The Evernote Alternative | 3 | 2022-11-16T18:35:46Z | 287809 | https://news.ycombinator.com/item?id=33628156 | 2026-12-12T23:00:09+00:00 | hackernews |
| Joplin, an open source Evernote alternative | Joplin, an open source Evernote alternative | 3 | 2018-03-12T02:38:09Z | 442827 | https://news.ycombinator.com/item?id=16565886 | 2026-12-12T23:00:09+00:00 | hackernews |
| 13 Best Evernote Alternative Note Taking Apps for Linux | 13 Best Evernote Alternative Note Taking Apps for Linux | 3 | 2017-12-29T07:35:14Z | 900871 | https://news.ycombinator.com/item?id=16028241 | 2026-12-12T23:00:09+00:00 | hackernews |
| Joplin – an open source Evernote alternative | Joplin – an open source Evernote alternative | 3 | 2017-12-19T14:37:53Z | 199869 | https://news.ycombinator.com/item?id=15960466 | 2026-12-12T23:00:09+00:00 | hackernews |
| Show HN: Five promising Evernote alternatives | Show HN: Five promising Evernote alternatives | 2 | 2017-03-22T19:07:57Z | 278000 | https://news.ycombinator.com/item?id=13933750 | 2026-12-12T23:00:09+00:00 | hackernews |
| Unlike most people who use Evernote for taking notes, I use Evernote for saving and organizing all kinds of things (images, web clips, bookmark links). Snippet Curator is something I built and have been using over last few months (over 7,000 notes now). It can import Evernote ENEX files and SingleFile HTMLs and help you rediscover old notes by ranking notes based on their rating, last view date, etc. It is offline only, has no AI, no ads. It only focuses on your notes. I'm providing it for free without any monthly subscriptions. | Show HN: Snippet Curator, Evernote alternative and SingleFile viewer for notes | 2 | 2025-06-30T18:40:36Z | 715495 | https://news.ycombinator.com/item?id=44426492 | 2026-12-12T23:00:09+00:00 | hackernews |
| An article listing over 70 Evernote alternatives | An article listing over 70 Evernote alternatives | 2 | 2020-07-28T13:34:06Z | 171734 | https://news.ycombinator.com/item?id=23975571 | 2026-12-12T23:00:09+00:00 | hackernews |
| Show HN: Security-centric Evernote alternative | Show HN: Security-centric Evernote alternative | 2 | 2018-12-26T18:21:09Z | 109649 | https://news.ycombinator.com/item?id=18763626 | 2026-12-12T23:00:09+00:00 | hackernews |
| An introduction to Joplin, an open source Evernote alternative | An introduction to Joplin, an open source Evernote alternative | 2 | 2017-12-20T16:32:29Z | 636465 | https://news.ycombinator.com/item?id=15971023 | 2026-12-12T23:00:09+00:00 | hackernews |
| Open source dark themed Evernote alternative desktop app | Open source dark themed Evernote alternative desktop app | 2 | 2017-08-26T11:36:32Z | 007550 | https://news.ycombinator.com/item?id=15105032 | 2026-12-12T23:00:09+00:00 | hackernews |

_15 more rows in the JSON output._

### 3. pain_terms (analyze, ok)

_analyzer 'keyword_frequency'_

```json
{
  "documents": 40,
  "top_terms": [
    [
      "evernote",
      82
    ],
    [
      "alternative",
      62
    ],
    [
      "open",
      22
    ],
    [
      "source",
      21
    ],
    [
      "paperwork",
      13
    ],
    [
      "alternatives",
      12
    ],
    [
      "notes",
      12
    ],
    [
      "hn",
      11
    ],
    [
      "self-hosted",
      11
    ],
    [
      "turtl",
      10
    ],
    [
      "show",
      9
    ],
    [
      "encrypted",
      9
    ],
    [
      "mac",
      9
    ],
    [
      "like",
      9
    ],
    [
      "client",
      8
    ],
    [
      "app",
      8
    ],
    [
      "any",
      7
    ],
    [
      "com",
      7
    ],
    [
      "i'm",
      6
    ],
    [
      "help",
      6
    ],
    [
      "secure",
      6
    ],
    [
      "open-source",
      6
    ],
    [
      "http",
      6
    ],
    [
      "joplin",
      6
    ],
    [
      "note",
      5
    ]
  ],
  "top_phrases": [
    [
      "evernote alternative",
      51
    ],
    [
      "open source",
      21
    ],
    [
      "source evernote",
      11
    ],
    [
      "self-hosted evernote",
      11
    ],
    [
      "evernote alternatives",
      11
    ],
    [
      "show hn",
      9
    ],
    [
      "encrypted evernote",
      8
    ],
    [
      "secure encrypted",
      6
    ],
    [
      "alternative evernote",
      5
    ],
    [
      "laverna self-hosted",
      4
    ],
    [
      "any good",
      4
    ],
    [
      "evernote client",
      4
    ],
    [
      "best evernote",
      4
    ],
    [
      "alternative show",
      3
    ],
    [
      "good open-source",
      3
    ],
    [
      "open-source self-hosted",
      3
    ],
    [
      "alternative turtl",
      3
    ],
    [
      "note taking",
      3
    ],
    [
      "check out",
      3
    ],
    [
      "hn turtl",
      2
    ],
    [
      "ask hn",
      2
    ],
    [
      "source cross-platform",
      2
    ],
    [
      "cross-platform client",
      2
    ],
    [
      "alternote alternative",
      2
    ],
    [
      "mac goes",
      2
    ]
  ]
}
```

### 4. feature_map (llm, degraded)

_ran with partial evidence (missing: evidence); truncated: posts_

```json
{
  "features": [
    {
      "feature": "Tagging and easy retrieval of notes",
      "user_pain": "Users depend on tags to find research later. One HN poster says 'Evernote's tagging features have served me well for a long time and make it easy for me to find stuff.'",
      "evidence_url": "https://news.ycombinator.com/item?id=11008630",
      "priority": "must"
    },
    {
      "feature": "Self-hosted option with sync and Android support",
      "user_pain": "Users ask for self-hosted alternatives that still sync and run on Android. One post asks: 'is there any good open source self-hosted evernote alternatives with sync and android support?'",
      "evidence_url": "https://news.ycombinator.com/item?id=9206002",
      "priority": "must"
    },
    {
      "feature": "Importer for Evernote ENEX and SingleFile HTML files",
      "user_pain": "A heavy user with over 7,000 notes built a tool to import 'Evernote ENEX files and SingleFile HTMLs', which shows that bulk migration out of Evernote is a real need.",
      "evidence_url": "https://news.ycombinator.com/item?id=44426492",
      "priority": "must"
    },
    {
      "feature": "Encryption and security for sensitive data",
      "user_pain": "Some users cannot host sensitive data on Evernote. One post says: 'the nature of some of the data I'll be handling is such that I can't host it with Evernote.' Encrypted alternatives such as Turtl are posted as 'A secure, encrypted Evernote alternative'.",
      "evidence_url": "https://news.ycombinator.com/item?id=11025382",
      "priority": "should"
    },
    {
      "feature": "Open source licensing",
      "user_pain": "Users say open source is preferred. One research user writes: 'Open source is preferred.'",
      "evidence_url": "https://news.ycombinator.com/item?id=11008630",
      "priority": "should"
    },
    {
      "feature": "Web clipper",
      "user_pain": "Users value web clipping for research. One post calls it 'an amazing tool that is super-useful, but not essential.'",
      "evidence_url": "https://news.ycombinator.com/item?id=11008630",
      "priority": "should"
    },
    {
      "feature": "Native Mac and iPhone clients",
      "user_pain": "A research user says: 'I use mostly Mac/iPhone.' Mac-native alternatives appear in the posts, such as 'Alternote: Alternative Evernote Client for Mac'.",
      "evidence_url": "https://news.ycombinator.com/item?id=9279186",
      "priority": "should"
    },
    {
      "feature": "Offline-first use with no ads or AI",
      "user_pain": "One builder says their tool is 'offline only, has no AI, no ads' and focuses on notes alone. This suggests some users want a notes-only tool without ads or AI features.",
      "evidence_url": "https://news.ycombinator.com/item?id=44426492",
      "priority": "could"
    }
  ],
  "migration_needs": [
    "Confirm whether Evernote offers a full ENEX export and what it contains (notes, tags, attachments, web clips, notebooks). Unknown from the input.",
    "Test ENEX import with tags and attachments preserved, using the open-source importers the posts mention as a reference. Their current quality is unknown.",
    "Provide a migration guide that covers SingleFile HTML web clips, since users who clip pages will need those kept.",
    "Plan sync and Android support for self-hosted options, since users ask for both together.",
    "Check whether encrypted alternatives can handle the data types users store, such as images and bookmarks.",
    "Map existing competitors and what they offer: Joplin, Laverna, Turtl, Notesnook, WizNote, Paperwork, and Snippet Curator. Their current features, pricing and status are unknown from the input and need checking against live sources."
  ],
  "unknowns": [
    "No shutdown evidence was supplied. The prompt says 'NO DATA' for evidence, so the Evernote shutdown is unconfirmed.",
    "Timing risk cannot be assessed: no official announcement, news, or app-store rank history was provided. If no shutdown happens, the foreclosure approach has no trigger and the workflow would need a different basis.",
    "The posts file was truncated at about 20,196 characters, so later posts were not reviewed and may change the findings.",
    "The HN posts are dated 2014 to 2025 and show interest in alternatives, not current switching behaviour or Evernote user counts.",
    "Points and post counts are not proof of demand. No data on Evernote's active users, churn, or pricing was provided.",
    "Current status, pricing and feature sets of the listed alternatives are unknown and need verification.",
    "Whether Evernote's export format changes or limits bulk export is unknown."
  ]
}
```

### 5. launch_plan (llm, ok)

#### 30-Day Plan: Honest Outreach to Former and Current Evernote Users

**Before you start: two gates that could change this plan**

1. **Shutdown status is unconfirmed.** The input contains no evidence that Evernote is shutting down. Do not write "Evernote is shutting down" or "your data is at risk" anywhere until you have a primary source (an official announcement or a dated, verifiable report). If there is no confirmed trigger, change the migration page to a neutral "Moving from Evernote" guide and drop urgency language.
2. **Your product may not match the top needs yet.** The feature map lists self-hosted sync with Android support as a "must," and encryption as a "should." Your stated strengths are fast offline-first sync and plain Markdown files. Confirm which of these you can actually deliver before you promise them. Say what you don't support.

##### Week 1 (Days 1–7): Verify and decide

- **Days 1–2:** Check Evernote's current export options directly from its help documentation. Record what an ENEX export contains (notes, tags, attachments, web clips, notebooks) and whether there are limits. Mark anything you cannot confirm as "unknown."
- **Days 2–3:** Test ENEX import on a sample export that includes tags, attachments, and at least one SingleFile HTML clip. Record what is lost or altered. Use the open-source importers mentioned in the posts only as reference points, not as proof of quality.
- **Days 3–4:** Decide the Markdown mapping. Proposed, not yet tested: tags become front matter, attachments go in a sibling folder with relative links, and web clips are kept as HTML with a Markdown index. Write down any data loss.
- **Days 5–7:** Read the rules for every community you plan to post in. Look for explicit self-promotion limits, required disclosure, and whether "Show"-style posts are allowed. Record the rule text and the date you checked it. If a community's rules are unclear or ban promotion, do not post there.

**Week 1 exit check:** You have a verified export description, a tested importer result, and a rules log. If the importer loses tags or attachments, fix that before any outreach.

##### Week 2 (Days 8–14): Build the migration page and importer

- **Migration page:** Title it neutrally, such as "Moving from Evernote to [Product]." Cover:
  - How to export from Evernote (linked to Evernote's own instructions, not paraphrased from memory)
  - What imports cleanly and what doesn't, based on your Week 1 tests
  - SingleFile HTML handling
  - What the product does not do (for example, any missing sync or Android support)
  - A clear disclosure at the top: "[Product] is made by [your name/team]. We are not affiliated with Evernote."
- **Importer:** Release a beta ENEX importer with a known-limitations list. Include a sample test file and a way to report failures.
- **Pricing and terms:** Keep them on the page with the date you verified them. Do not reference competitors' prices unless you have checked them live that week.

**Week 2 exit check:** A colleague who has never seen the page can complete an import using only the instructions.

##### Week 3 (Days 15–21): Post where allowed, with disclosure

Only post in communities where you have confirmed the rules in Week 1. For each post:

- Open with: "Disclosure: I'm the maker of [Product]."
- Answer the question the community is actually asking. Don't lead with a sales pitch.
- Link to the migration page and state the limitations plainly.
- Do not post testimonials, do not create accounts to post as users, and do not ask others to upvote or comment.
- Reply to every question for 48 hours after posting, including criticism.

Suggested channel types, to be verified against each community's current rules:
- Hacker News (check its self-promotion and "Show" guidance before posting)
- Relevant subreddits or forums that explicitly allow maker posts
- Your own blog or changelog, with an RSS feed

**Week 3 exit check:** Every post has the disclosure, every claim links to a verifiable source, and you have logged all replies.

##### Week 4 (Days 22–30): Measure, correct, decide

- **Days 22–25:** Collect feedback on the importer and the migration page. Fix the top three reported failures.
- **Days 26–28:** Track these measures, and avoid treating points or upvotes as proof of demand:
  - Import attempts and completion rate
  - Importer error types
  - Questions asked on the migration page
  - Retention at 14 days (only if you have an opt-in measure)
- **Days 29–30:** Review against the unknowns in the feature map. Decide whether to continue, adjust the product, or stop outreach.

##### Decision rules at Day 30

- **If there is a confirmed shutdown or official export restriction:** Continue outreach, citing the source directly.
- **If there is no confirmed trigger:** Keep the neutral migration page and continue feature-led outreach to people who have asked for the features you actually offer. Do not describe this as a foreclosure.
- **If import completion is low:** Pause outreach and fix the importer first.
- **If you cannot offer self-hosted sync with Android:** Say so on the page and in posts. Do not imply support.

##### Risks to track

- Community rules may change or may not allow promotion at all.
- The posts were truncated at about 20,196 characters, so later evidence is unreviewed.
- Points and post counts are not proof of demand, and the HN posts show interest in alternatives, not current switching behaviour.
- Competitor features and pricing (Joplin, Laverna, Turtl, Notesnook, WizNote, Paperwork, Snippet Curator) are unknown and must be checked live before you compare against them.

## Input

```json
{
  "product_name": "Evernote",
  "shutdown_evidence": [],
  "community_posts": [],
  "your_strengths": "Fast offline-first sync, plain Markdown files"
}
```

## Caveats

- Shutdown timing is hard to predict.
- Big rivals chase the same users (Monarch had years of product work before Mint closed).
- Promoting in another product's community can break its rules; disclose you are the maker.

## Deliberately not implemented

- Posting as a fake 'happy switcher' or undisclosed founder

## State of the art (2025-2026)

LLM clustering of complaints into pain themes, agent 'skills' that output an MVP spec, polite RSS-based collection after Reddit API pricing changes. Best existing implementation: [AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner) (★20, last push 2026-07-11). Go beyond: A 'product distress radar' combining sunset announcements, App Store/Play rating trends, layoffs news, pricing-page diffs and subreddit sentiment. Auto-generate the migration kit: parse the dying product's export format and build an importer + comparison page.

## Sources (from the research report)

- [Monarch at $100M ARR](https://sacra.com/research/monarch-money-at-100m-arr/)
- [Monarch on importing Mint data](https://x.com/monarch_money/status/1720151743131238758)

Original video: https://www.instagram.com/reel/Dgp1oI7NOXd/ (Dec 7, 2026)

_Research aid only. Not legal, tax or financial advice. Verify facts before acting._
