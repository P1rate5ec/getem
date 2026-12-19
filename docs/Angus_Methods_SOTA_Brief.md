# Angus Sewell's 29 methods: how the community already builds them (state-of-the-art brief)

*Prepared Dec 12, 2026 for Bobby. Source of truth for each method: the 29-video report (`Angus_Sewell_Methods_Report.md`). Research: GitHub repository search (stars and last-push dates read from the GitHub API on Dec 12, 2026), web search, YouTube search and one YouTube transcript. Only projects and pages actually found are listed; where little exists, the section says so.*

## How to read the scores

- **Community maturity (1–5):** how advanced the best existing implementations are. 5 = production SaaS + active open source (hundreds to thousands of stars) + research; 3 = several small tools or one strong product; 1 = almost nothing.
- **Gap (1–5):** how far the community's state of the art is beyond Angus's version as taught. 5 = his workflow is far behind what's already available or known; 1 = he is level with or ahead of the field.
- Star counts change daily; treat them as a snapshot.

## Executive summary

- **Most of Angus's methods are already tooled.** 15 of 29 score 4–5 on community maturity. For the hottest areas — AI-search visibility (GEO), AI clipping, account research, video-editing agents — there are open-source projects with thousands of stars and funded SaaS companies. Angus usually teaches the first, manual step of a workflow the market has already automated.
- **His originality is in the framing, not the tooling.** Several of his twists are genuinely absent from existing tools and are the best places to build: learning an editor's "taste" from outlier clips (#7, #16), detecting *dying* products rather than mining complaints (#4), format supply-vs-demand charts for short-form (#18), "true but unbelievable" fact scoring for ads (#13), company-lingo glossaries (#5), and semantic content-to-contact matching (#29).
- **Under-tooled areas with open space:** SMB decision engines (#22), closure-triggered sales (#21), RAM/teardown arbitrage (#20), celebrity booking research (#24). These score 2/5 on maturity; open-source options are thin or nonexistent.
- **Legal/ethical guardrails still apply.** The strongest community tools for the risky methods (#10 AI calls, #28 visitor ID, #6 fake Reddit) are increasingly shaped by regulation: AI-voice disclosure laws, the EU AI Act transparency duty (from Aug 2, 2026), RB2B pulling out of Germany (Nov 2026), FTC actions on location data brokers, and CASL in Canada. Every "beyond" idea below is a compliant version.
- **Best single finding:** Angus's "5 hits, 271 false alarms" jet-tracking numbers come from LosingLoonies' video *I Tracked Every Corporate Jet to Predict Mergers* (Nov 2026), which back-tested the idea with adsb.lol data and the FAA registry. The original report couldn't find this source.

## Summary table

| # | Method | Community maturity | Gap vs Angus | Best existing implementation |
|---:|---|:---:|:---:|---|
| 1 | Use AI to win government seed funding (SBIR) | 3/5 | 3/5 | [SBIR.gov Data Resources & Awards API](https://www.sbir.gov/data-resources) |
| 2 | Track CEOs' private jets to spot mergers | 3/5 | 4/5 | [I Tracked Every Corporate Jet to Predict Mergers (LosingLoonies, Nov 2026)](https://www.youtube.com/watch?v=ojHJRMPvOSU) |
| 3 | Sell boring products to the government via SAM.gov | 4/5 | 4/5 | [GovDash (capture-to-proposal platform, public API + MCP since Dec 2026)](https://www.govdash.com/blog/introducing-the-govdash-api-and-mcp-server) |
| 4 | The 'foreclosure method': replace dying apps | 3/5 | 3/5 | [AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner) (★20, last push 2026-07-11) |
| 5 | Learn a company's internal lingo before you reach out | 5/5 | 4/5 | [Clay Account Research Agents](https://university.clay.com/docs/account-research-agents) |
| 6 | Get ChatGPT to recommend your product (AI-search visibility / GEO) | 5/5 | 5/5 | [GEO: Generative Engine Optimization (Aggarwal et al., KDD 2024)](https://arxiv.org/abs/2311.09735) |
| 7 | AI clipping that 'steals taste' | 5/5 | 5/5 | [mutonby/openshorts](https://github.com/mutonby/openshorts) (★10,484, last push 2026-12-10) |
| 8 | An agent that builds websites for local businesses | 4/5 | 3/5 | [SitePitch (find businesses without websites, deploy demo sites)](https://sitepitch.live/lead-generation-for-web-agencies) |
| 9 | Copy an interior designer's taste with ElevenCreative (paid ad) | 4/5 | 2/5 | [Room AI interior-design model benchmark (Dec 2026)](https://roomai.com/models) |
| 10 | Have a robot call competitors to learn their prices | 4/5 | 3/5 | [Prisync (competitor price data, now exposed to AI assistants)](https://prisync.com/pricing-data-for-ai/) |
| 11 | Flip police-auction goods using Marketplace demand data | 3/5 | 3/5 | [GavelGap GovDeals statistics (217,502 sold auctions)](https://gavelgap.com/govdeals-statistics/) |
| 12 | Find dirty driveways from space | 4/5 | 5/5 | [Nearmap Property AI](https://www.nearmap.com/artificial-intelligence) |
| 13 | The 'Mad Men method' for ads | 4/5 | 3/5 | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (★65,904, last push 2026-12-11) |
| 14 | Borrow another platform's users (the Airbnb–Craigslist play) | 3/5 | 2/5 | [How Airbnb hacked Craigslist (Second Order Labs)](https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth) |
| 15 | Partner your way into another company's customer list | 4/5 | 3/5 | [Crossbeam (ecosystem intelligence, MCP)](https://www.crossbeam.com/what-is-crossbeam/crossbeam-mcp) |
| 16 | Give your AI video editor a 'taste book' | 4/5 | 4/5 | [hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) (★1,041, last push 2026-11-28) |
| 17 | Turn your saved videos into a mastery-learning course | 4/5 | 3/5 | [NotebookLM flashcards and quizzes (Google, Nov 2025)](https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/) |
| 18 | Format arbitrage: predict the next content trend | 4/5 | 4/5 | [1of10 (outlier scores on every YouTube video)](https://1of10.com/blog/1of10-chrome-extension/) |
| 19 | Gamified loyalty: the Prime 'treasure map' | 3/5 | 2/5 | [amicalhq/refref](https://github.com/amicalhq/refref) (★255, last push 2026-12-10) |
| 20 | An AI 'RAM dealer' | 2/5 | 2/5 | [uBuyFirst — PC RAM arbitrage](https://ubuyfirst.com/pc-ram-arbitrage/) |
| 21 | A closed Starbucks is a lead list | 2/5 | 2/5 | [Google Places BusinessStatus](https://developers.google.com/maps/documentation/places/android-sdk/reference/com/google/android/libraries/places/api/model/Place.BusinessStatus) |
| 22 | Build a 'Palantir-lite' decision engine | 2/5 | 3/5 | [Superdots: AI win/loss tools for SMB teams](https://superdots.sh/blog/ai-win-loss-analysis-tools/) |
| 23 | The 'Black Rifle method': launch a brand off an angry crowd | 3/5 | 2/5 | [obris-dev/openmagpie](https://github.com/obris-dev/openmagpie) (★127, last push 2026-12-12) |
| 24 | Bounty pages to book celebrities | 2/5 | 1/5 | [Podzay (guest matching & booking)](https://www.podzay.com/) |
| 25 | Predict a brand's slump from review tone | 3/5 | 3/5 | ['The customer knows best: The investment value of consumer opinions' (J. Financial Economics, 2018)](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266) |
| 26 | Vibe-code your job referrals | 3/5 | 3/5 | [FarzamHejaziK/claude-linkedin-assistant](https://github.com/FarzamHejaziK/claude-linkedin-assistant) (★244, last push 2026-06-09) |
| 27 | Replace a $15K coaching programme with AI | 3/5 | 2/5 | [Zafer-Liu/Data-Analysis-Agent](https://github.com/Zafer-Liu/Data-Analysis-Agent) (★2,646, last push 2026-12-07) |
| 28 | Identify website visitors and email them automatically | 4/5 | 2/5 | [PostHog Workflows (behaviour-triggered email)](https://posthog.com/docs/workflows/email) |
| 29 | Ryan Serhant's 'keep sending value' follow-up | 4/5 | 3/5 | [twentyhq/twenty](https://github.com/twentyhq/twenty) (★62,175, last push 2026-12-12) |

## Top 3 widest gaps

### 1. #6 Get ChatGPT to recommend your product (GEO): gap 5/5
Angus offers a single tactic: honest comparison pages plus a real subreddit, after spending half the video on a banned one. The community has a peer-reviewed framework ([GEO, KDD 2024](https://arxiv.org/abs/2311.09735), which reports up to 40% visibility gains on its benchmark) and paid platforms that track prompt panels across engines (Profound, Peec AI, Scrunch). Open-source tools like [elmohq/elmo](https://github.com/elmohq/elmo) (★854, last push 2026-12-11) and [yaojingang/GEOInflow](https://github.com/yaojingang/GEOInflow) (★901, last push 2026-12-10) were updated this week. **Where to go beyond:** map which third-party URLs each engine cites for a category and earn a legitimate place on them, then measure citation lift before and after.

### 2. #7 AI clipping that "steals taste": gap 5/5
Every step he describes (find moments, reframe, caption, post) is already automated by [mutonby/openshorts](https://github.com/mutonby/openshorts) (★10,484, last push 2026-12-10) and [Anil-matcha/AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) (★6,782, last push 2026-12-11). There's even a GTA-specific highlight detector ([ColinGPT9/Grand-Theft-Auto-6-Clips-Kitty-Plugin](https://github.com/ColinGPT9/Grand-Theft-Auto-6-Clips-Kitty-Plugin) (★72, last push 2026-12-05)). Creators have also published the economics (paid campaigns, ~US$1.50 per 1K views). **Where to go beyond:** his one original idea isn't in any tool. That idea is matching outlier clips back to source timestamps (for example with audio fingerprinting) and learning each clipper's editing choices as structured style rules. Use licensed campaigns only.

### 3. #12 Find dirty driveways from space: gap 5/5
Angus compares Google Earth images that can be 1–3 years old. The industry runs sub-3-inch, frequently refreshed imagery with 130+ AI property detections ([Nearmap](https://www.nearmap.com/property-intelligence)) and sells ready-made aerial-AI leads to roofers and pool companies ([NavGen](https://navgen.io/)). Open-source segmentation ([opengeos/segment-geospatial](https://github.com/opengeos/segment-geospatial) (★4,243, last push 2026-12-09)) and 2026 change-detection models ([chingheng0808/ChangeDINO](https://github.com/chingheng0808/ChangeDINO) (★90, last push 2026-01-21)) cover the vision side. **Where to go beyond:** driveways and hardscape aren't a standard commercial attribute. A segment-then-compare pipeline with shadow and vehicle masking, using municipal orthophotos, is an open niche.

*Runners-up (gap 4):* #16 taste-book video editing (Premiere Pro MCP servers and a 1.1M-view Claude Code walkthrough already exist), #2 jet tracking (the community has already built and disproved it), #3 SAM.gov (GovDash-class capture platforms), #5 company lingo (Clay account agents), #18 format arbitrage (1of10-style outlier scoring).

## Method-by-method (ranked from most to least advanced existing implementation)

### 1. #6 Get ChatGPT to recommend your product (AI-search visibility / GEO)

| | |
|---|---|
| **Community maturity** | ●●●●● 5/5: A full field: peer-reviewed research (KDD 2024), many paid platforms, and several open-source trackers with hundreds of stars updated this week. |
| **Gap vs Angus** | 5/5: Angus offers one tactic (comparison pages + a subreddit). The community measures visibility across engines and prompts, tracks AI crawlers, and has published, benchmarked optimisation methods. |
| **Best existing implementation** | [GEO: Generative Engine Optimization (Aggarwal et al., KDD 2024)](https://arxiv.org/abs/2311.09735) |
| **Legal/ethical flag** | Never use fake accounts or sock-puppet reviews (Reddit rules, FTC fake-review rule). |

**Existing projects, tools and workflows**

- Research: [GEO (arXiv 2311.09735, KDD 2024)](https://arxiv.org/abs/2311.09735) introduced GEO-bench and reports that GEO methods can boost visibility in generative-engine answers by up to 40%.
- Open source: [elmohq/elmo](https://github.com/elmohq/elmo) (★854, last push 2026-12-11) (open-source AEO/GEO platform), [yaojingang/GEOInflow](https://github.com/yaojingang/GEOInflow) (★901, last push 2026-12-10) (self-hosted AI-crawler analytics), [yaojingang/GEORank](https://github.com/yaojingang/GEORank) (★563, last push 2026-11-11), [ankurmans/caldrin-search-oss](https://github.com/ankurmans/caldrin-search-oss) (★715, last push 2026-12-03) (SEO + AI visibility with an MCP server), [onvoyage-ai/gtm-engineer-skills](https://github.com/onvoyage-ai/gtm-engineer-skills) (★1,394, last push 2026-10-11) (Claude Code skill for AEO), [amplifying-ai/awesome-generative-engine-optimization](https://github.com/amplifying-ai/awesome-generative-engine-optimization) (★552, last push 2026-04-14).
- Commercial: Profound, Peec AI, Scrunch, Otterly — compared in [NBound: Best GEO Software 2026](https://nboundmarketing.com/research/ai-visibility/best-geo-software/) and [Peec AI vs Profound](https://nboundmarketing.com/research/ai-visibility/peec-ai-vs-profound/).
- Courses: [Ahrefs — AI SEO course (AEO in 86 minutes)](https://www.youtube.com/watch?v=uza9GX0E2mw).

**State of the art (2025–2026)**: Prompt-panel tracking across ChatGPT/Perplexity/Gemini/AI Overviews, share-of-voice and citation-source analysis, AI-crawler log analytics, and agent 'skills' that rewrite pages for citability. 2026 adds MCP servers so agents can query visibility data.

**Gaps and weaknesses in existing approaches**

- Visibility tools measure but rarely tell you which specific third-party pages (Reddit threads, review sites, listicles) the engines are citing for your category and how to earn a place there honestly.
- Prompt panels are chosen by the user, so they can miss how real people ask.
- Same research (404 Media) shows engines are easy to manipulate, which invites spam — the honest route is under-tooled.

**How to go beyond**

- Citation-graph mapper: for a category, collect which URLs each engine cites, then produce an outreach list of legitimate places to be included (reviews, comparisons, docs).
- Generate honest 'alternatives to X' and comparison pages with structured data and verifiable claims, then measure citation lift with a before/after prompt panel.
- Build a community Q&A presence with disclosed affiliation (FTC/Reddit rules).

**Angus vs the community**: Angus ends on reasonable advice, but it is one tactic with no measurement. This is the widest gap of the 29.

### 2. #7 AI clipping that 'steals taste'

| | |
|---|---|
| **Community maturity** | ●●●●● 5/5: Two open-source clippers above ★6K, dozens of SaaS tools, and even a GTA-specific highlight detector. |
| **Gap vs Angus** | 5/5: Everything in his chain (find moments, cut vertical, caption, post) is already automated; the community also has real payout data showing the economics he skips. |
| **Best existing implementation** | [mutonby/openshorts](https://github.com/mutonby/openshorts) (★10,484, last push 2026-12-10) |

**Existing projects, tools and workflows**

- [mutonby/openshorts](https://github.com/mutonby/openshorts) (★10,484, last push 2026-12-10): open-source AI clip generator (long video → viral 9:16 shorts). [Anil-matcha/AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) (★6,782, last push 2026-12-11): open alternative to Opus Clip/Klap/SubMagic. [NaufalRizqullah/opensource-clipping](https://github.com/NaufalRizqullah/opensource-clipping) (★635, last push 2026-12-11), [Aashish-po/clip-grid](https://github.com/Aashish-po/clip-grid) (★77, last push 2026-12-12) (local-first, includes live streams).
- [ColinGPT9/Grand-Theft-Auto-6-Clips-Kitty-Plugin](https://github.com/ColinGPT9/Grand-Theft-Auto-6-Clips-Kitty-Plugin) (★72, last push 2026-12-05): unofficial GTA V/VI AI highlight detector — directly matches his GTA 6 example.
- Commercial: OpusClip and alternatives ([Auk: 7 AI clipping tools compared](https://www.auk.video/alternatives/best-ai-clipping-tools)), Twitch-specific [RipClip comparison](https://ripclip.org/twitch-clip-makers-compared), [StreamClipping AI](https://streamclipping.ai/), [Cutline](https://cutline.co/).
- Reality checks on YouTube: [Everygen AI — How To Actually Make Money AI Clipping](https://www.youtube.com/watch?v=_8qFChfsENQ) (234K views); [I Tried GTA 6 Clipping With Claude Code. I Made $0.](https://www.youtube.com/watch?v=QXI07FJ3Nqo).

**State of the art (2025–2026)**: Multimodal moment scoring (transcript + audio peaks + chat activity), auto-reframing, captions, scheduling, and direct posting; 2026 tools accept live Twitch/Kick links and score each moment.

**Gaps and weaknesses in existing approaches**

- Tools score 'virality' generically; none learns a specific successful clipper's editing choices from outlier clips (Angus's actual idea).
- Matching a viral clip back to its source timestamp is still mostly manual.
- Rights: random clipping without a campaign licence is the norm in tools and the main legal risk.

**How to go beyond**

- Clip-to-source matcher: audio fingerprinting (e.g. chromaprint-style) of a clip against the VOD audio to find the exact timestamp, then learn the editor's cut/zoom/caption choices as structured 'style rules'.
- Only clip from licensed campaigns (Whop/streamer programmes) and feed payout-per-1K data into which streams to clip.
- Outlier-relative ranking (views ÷ channel median) as the training label — it is cheap and works.

**Angus vs the community**: His one original element — learning taste from outlier clips — is not in any tool. Everything else in his pipeline is behind what open-source already does.

### 3. #5 Learn a company's internal lingo before you reach out

| | |
|---|---|
| **Community maturity** | ●●●●● 5/5: Account research is one of the most heavily built AI use cases (Clay, ~US$7.1B valuation; gpt-researcher ★31K). |
| **Gap vs Angus** | 4/5: Always-on account-research agents already do his manual 'download repos and guides' step at scale; his 'be wrong on purpose' trick has no place in those tools. |
| **Best existing implementation** | [Clay Account Research Agents](https://university.clay.com/docs/account-research-agents) |
| **Legal/ethical flag** | Avoid pretexting/insider impersonation (Mitnick-style). |

**Existing projects, tools and workflows**

- [assafelovic/gpt-researcher](https://github.com/assafelovic/gpt-researcher) (★31,151, last push 2026-11-28): autonomous deep-research agent; [guy-hartstein/company-research-agent](https://github.com/guy-hartstein/company-research-agent) (★2,328, last push 2026-12-11): LangGraph + Tavily company research; [tavily-ai/meeting-prep-agent](https://github.com/tavily-ai/meeting-prep-agent) (★208, last push 2026-11-12): company + attendee research notes; [DimiMikadze/Mira](https://github.com/DimiMikadze/Mira) (★110, last push 2026-02-25): multi-agent company research.
- Commercial: [Clay Account Agents](https://www.clay.com/account-agents) (always-on agents per account that synthesise CRM data, call transcripts and signals), [Claygent explained (Nov 2026)](https://runcockpit.co/blog/claygent/); [Clay valued at US$7.1bn (Nov 2026)](https://aimagazine.com/news/clay-ai-go-to-market-data-platform-valued-at-us-7-1bn).
- [zarif3624/gtm-skills](https://github.com/zarif3624/gtm-skills) (★3, last push 2026-10-24): evidence-first account-research skills for agents.

**State of the art (2025–2026)**: Agents that run continuously across every account, write structured fields back to the CRM, and cite sources.

**Gaps and weaknesses in existing approaches**

- Tools summarise firmographics and news; few extract a company's internal vocabulary (product codenames, team names, metrics) from docs, repos, job posts and talks — the exact thing Angus proposes.
- Outputs are rarely checked by a human before use, so tailored messages can get facts wrong.

**How to go beyond**

- A 'company glossary' extractor: crawl public docs, GitHub READMEs, engineering blogs, job descriptions and conference transcripts → term, meaning, team, source link.
- Use it honestly: to ask better questions and mirror language, not to pose as an insider (pretexting).

**Angus vs the community**: His lingo-mapping idea is a genuine niche the big tools under-serve, but the community is far ahead on automation. Drop the 'wrong guess' tactic.

### 4. #12 Find dirty driveways from space

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Commercial aerial-AI property intelligence is very advanced (roofs, pools, condition); open-source change detection is research-grade. |
| **Gap vs Angus** | 5/5: Angus compares stale Google Earth images by eye/AI. Industry uses sub-3-inch, frequently refreshed imagery with 130+ AI property detections and sells ready-made leads. |
| **Best existing implementation** | [Nearmap Property AI](https://www.nearmap.com/artificial-intelligence) |

**Existing projects, tools and workflows**

- Commercial: [Nearmap AI (130+ AI-derived property attributes, sub-3-inch imagery)](https://www.nearmap.com/property-intelligence), [NavGen roofing leads from aerial AI](https://navgen.io/), [Neighborhood Lead Agency satellite targeting](https://nlagrowth.com/services/ai-satellite-targeting).
- Open source: [opengeos/segment-geospatial](https://github.com/opengeos/segment-geospatial) (★4,243, last push 2026-12-09) (SAM for geospatial), [coolzhao/Geo-SAM](https://github.com/coolzhao/Geo-SAM) (★435, last push 2026-07-07) (QGIS plugin), change-detection models [chingheng0808/ChangeDINO](https://github.com/chingheng0808/ChangeDINO) (★90, last push 2026-01-21), [Meize0729/RSBuilding](https://github.com/Meize0729/RSBuilding) (★161, last push 2024-11-19); [yacine-benbaccar/Pool-Detection](https://github.com/yacine-benbaccar/Pool-Detection) (★18, last push 2026-02-18).
- Imagery age caveat: [Google Earth imagery updates](https://support.google.com/earth/community-guide/259934888/google-earth-imagery-updates-and-historical-imagery?hl=en).

**State of the art (2025–2026)**: Per-parcel AI detections (roof condition, pools, solar, debris, surfaces) over frequent high-res captures; DINOv3-based change detection in research (2026).

**Gaps and weaknesses in existing approaches**

- Driveway/hardscape staining is not a common off-the-shelf attribute; roofs and pools dominate.
- Shadows, cars and seasonal differences cause false changes.

**How to go beyond**

- Segment driveways with segment-geospatial on a licensed recent imagery source, then compare brightness within the driveway mask across two dates with shadow/vehicle masking.
- Pitch by neighbourhood ('homes on your street with stained driveways') rather than a photo of one person's property, to reduce creepiness.
- For Canada, municipal orthophotos (open data in many cities) can be cheaper than commercial imagery.

**Angus vs the community**: Creative, but the community (mostly commercial) is far ahead on data freshness and detection quality.

### 5. #3 Sell boring products to the government via SAM.gov

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: A crowded commercial market (GovDash, Sweetspot, Unanet, SamSearch) plus several open-source SAM.gov clients and MCP servers. |
| **Gap vs Angus** | 4/5: His 'scrape SAM.gov daily' step is a commodity; real tools now score fit and win probability and handle compliance — the part he calls 'bullshit'. |
| **Best existing implementation** | [GovDash (capture-to-proposal platform, public API + MCP since Dec 2026)](https://www.govdash.com/blog/introducing-the-govdash-api-and-mcp-server) |

**Existing projects, tools and workflows**

- [blen-labs/capture-mcp-server](https://github.com/blen-labs/capture-mcp-server) (★35, last push 2026-12-12) and [cliwant/mcp-sam-gov](https://github.com/cliwant/mcp-sam-gov) (★21, last push 2026-12-07): MCP servers putting SAM.gov (and state/local) opportunities in an agent's hands.
- [pretorin-ai/govbizops](https://github.com/pretorin-ai/govbizops) (★14, last push 2026-03-04): Python/Docker system for collecting and analysing SAM.gov opportunities; [MindPetal/sam-search](https://github.com/MindPetal/sam-search) (★8, last push 2026-12-09): query SAM.gov and post to a channel; [frys3333/Arrow-contract-intelligence-organization](https://github.com/frys3333/Arrow-contract-intelligence-organization) (★8, last push 2026-04-17): local-first ingest + analysis pipeline.
- Commercial: [GovDash](https://www.govdash.com/), [GovTender](https://www.govtender.us/), [SAM·AI](https://samai.dsm.promo/), [SamSearch](https://samsearch.co/federal-contract-search); comparisons [Top 7 tools (2026)](https://govconreviews.com/blog/top-7-tools-for-finding-federal-contract-opportunities), [Sweetspot vs GovDash](https://www.itechguides.com/compare/sweetspot-vs-govdash/).

**State of the art (2025–2026)**: Opportunity scoring against a company profile, early 'pre-RFP' signals, AI proposal generation validated for CUI/CMMC, DLA DIBBS coverage, and (Dec 2026) API/MCP access so agents can run capture workflows.

**Gaps and weaknesses in existing approaches**

- Tools find and write bids; none solves the reseller's core problem: supplier quotes, delivery risk, net terms and past performance.
- Most tools assume you're already a registered, capable contractor.
- Award-history analysis (who wins small commodity buys at what price) is underused for pricing.

**How to go beyond**

- Price-to-win model from public award data (FPDS/USAspending) for small commodity buys: what did the last 20 winners bid?
- Supplier-side agent: automatically request quotes from manufacturers with clear lead times and terms, and flag bids where delivery can't be guaranteed.
- Canadian angle: CanadaBuys has no comparable AI tool ecosystem.

**Angus vs the community**: Angus's version is the first 10% of what GovCon tools automate; he omits the compliance and delivery side, which is where both the tools and the risk are.

### 6. #16 Give your AI video editor a 'taste book'

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Premiere Pro MCP servers (★1K), transcript/silence-based editors, and a 1.1M-view walkthrough show this is now mainstream among creators. |
| **Gap vs Angus** | 4/5: The community already connects Claude to Premiere and automates edits; his 'taste book' remains a prompt, with no structured style extraction. |
| **Best existing implementation** | [hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) (★1,041, last push 2026-11-28) |

**Existing projects, tools and workflows**

- [hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP) (★1,041, last push 2026-11-28), [SysAdminDoc/OpenCut](https://github.com/SysAdminDoc/OpenCut) (★79, last push 2026-11-17) (local AI automation for Premiere), [MakeMyClip/editor](https://github.com/MakeMyClip/editor) (★103, last push 2026-12-11) (AI editor for Claude Code/MCP), [ronak-create/FableCut](https://github.com/ronak-create/FableCut) (★850, last push 2026-12-12) (browser editor agents drive via JSON), [WyattBlue/auto-editor](https://github.com/WyattBlue/auto-editor) (★6,404, last push 2026-12-08) (silence/motion-based cutting), [mfahsold/montage-ai](https://github.com/mfahsold/montage-ai) (★75, last push 2026-03-09).
- YouTube: [I Fully Automated My Video Editing Using Claude Code](https://www.youtube.com/watch?v=HzXD4GVqXwM) (1.1M views), [Claude Code + Premiere Pro MCP: full setup](https://www.youtube.com/watch?v=Iub_0TPMW9s), [I Taught AI to Edit Videos in My Style](https://www.youtube.com/watch?v=BvNljlKxnTI).
- Commercial: [PremiereCopilot MCP](https://www.premierecopilot.com/en/mcp), [Jumper](https://getjumper.io/ai-agents/premiere-pro).

**State of the art (2025–2026)**: Agents that cut by transcript, remove silences, add B-roll and zooms in Premiere via MCP; academic work on [long-video instructional editing (NeurIPS 2026)](https://jalammar.github.io/neurips_2026/p/151911/).

**Gaps and weaknesses in existing approaches**

- Style is described in prose; nobody extracts measurable style stats (shot length distribution, zoom frequency, caption style, B-roll ratio) from reference videos.
- No evaluation loop: rendered versions aren't scored against the reference style.

**How to go beyond**

- 'Taste book' as data: scene-detect reference videos (PySceneDetect-style), compute cut-rate, zoom events, caption timing, music cues → JSON style profile the agent must hit.
- Auto-score each render's style distance to the profile and keep the closest.

**Angus vs the community**: Right idea, but he is behind what creators are already shipping; the structured style profile is the unbuilt piece.

### 7. #18 Format arbitrage: predict the next content trend

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Outlier scoring is a mature product category on YouTube (1of10, ViewStats, vidIQ) with open-source agent skills; short-form format supply/demand is less developed. |
| **Gap vs Angus** | 4/5: His 'views vs followers' outlier rule is what 1of10 sells; his supply-vs-demand-by-format chart is the part tools don't do. |
| **Best existing implementation** | [1of10 (outlier scores on every YouTube video)](https://1of10.com/blog/1of10-chrome-extension/) |

**Existing projects, tools and workflows**

- [TubeLabHQ/youtube-research-skills](https://github.com/TubeLabHQ/youtube-research-skills) (★565, last push 2026-12-09) (outlier videos, niche finding), [pandich93/youtube-niche-finder](https://github.com/pandich93/youtube-niche-finder) (★59, last push 2026-12-11) (self-hosted NexLev/vidIQ alternative), [Mohcen56/ytb-research-skills](https://github.com/Mohcen56/ytb-research-skills) (★167, last push 2026-12-12).
- Commercial: [1of10](https://1of10.com/features/homepage-outliers), [outlier finder comparison](https://ytdiscovery.com/blog/youtube-outlier-finder-tools-compared); TikTok: [Creadar: TikTok trend tools 2026](https://creadar.io/blog/tiktok-trend-tools/).
- YouTube: [ViewStats — How To Use Outliers To Go Viral](https://www.youtube.com/watch?v=AeZf01wNNks).

**State of the art (2025–2026)**: Outlier multipliers (views ÷ channel median) shown inline; daily outlier feeds by niche.

**Gaps and weaknesses in existing approaches**

- Formats are not labelled consistently; tools surface videos, not format categories with supply counts.
- Instagram/TikTok data access is hard (I hit the same wall gathering Angus's own videos).

**How to go beyond**

- Format taxonomy via a vision-language model (hook type, layout, length, edit style), then weekly supply (posts per format) vs demand (median outlier score) — exactly Angus's chart, automated.
- Alert when a format's demand is rising while supply is flat.

**Angus vs the community**: His framework is smarter than the tools' raw outlier lists; the community is ahead on data and polish.

### 8. #8 An agent that builds websites for local businesses

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Open-source Google Maps lead scrapers (★2.8K) plus several SaaS products built exactly for 'find no-website businesses → demo site → pitch'. |
| **Gap vs Angus** | 3/5: The 'agent' he describes already exists as off-the-shelf products; his version adds a postcard, which is actually a legal plus in Canada. |
| **Best existing implementation** | [SitePitch (find businesses without websites, deploy demo sites)](https://sitepitch.live/lead-generation-for-web-agencies) |
| **Legal/ethical flag** | CASL for any electronic outreach; Google Maps ToS. |

**Existing projects, tools and workflows**

- [Mahanaicoach/google-maps-scraper-kit](https://github.com/Mahanaicoach/google-maps-scraper-kit) (★2,803, last push 2026-12-04), [userisaziz/google-maps-leads-scraper](https://github.com/userisaziz/google-maps-leads-scraper) (★357, last push 2026-12-12), [Anonym0usWork1221/GMapsScraper](https://github.com/Anonym0usWork1221/GMapsScraper) (★88, last push 2026-09-30): Google Maps lead scrapers. [andrijaivankovic/lead-finder-site-builder](https://github.com/andrijaivankovic/lead-finder-site-builder) (★3, last push 2026-11-07): finds local businesses without a website and generates one (tiny).
- Commercial: [SitePitch](https://sitepitch.live/lead-generation-for-web-agencies), [AutopilotAI](https://www.autopilotai.dev/), [Ironstone](https://www.toolify.ai/tool/ironstone), [PromptEarly](https://promptearly.ai/).
- Community builds: [Rundown University — daily agents that find local businesses without websites and send mockups](https://app.therundown.ai/community/posts/b43d7401-0ef4-4db4-8b23-e719965e17d2); [Hermes Agent: build AI websites you can sell](https://moelueker.com/blog/hermes-agent-ai-websites-for-local-businesses); YouTube [Lead Gen Jay — scrape Google Maps leads with Claude Code](https://www.youtube.com/watch?v=Zseu9D-7clg).

**State of the art (2025–2026)**: End-to-end: scrape → qualify (no site / bad site / low reviews) → generate a live demo on a subdomain → personalised outreach → hosting retainer.

**Gaps and weaknesses in existing approaches**

- Nearly all of it relies on scraping Google Maps (against its terms) and on cold email/DM (CASL in Canada).
- Conversion data is anecdotal; the US$8K/month type claims are unverified.
- Planning/permit-application triggers (his second idea) are barely tooled.

**How to go beyond**

- Use the official Places API for discovery and physical mail (postcard with a QR to the demo) for first contact — compliant in Canada.
- Permit-feed trigger: watch municipal open-data business-licence and building-permit feeds for businesses about to open (Toronto, Ottawa etc. publish these).

**Angus vs the community**: Thin video; the market already sells this as a product. The permit-trigger idea is the under-served part.

### 9. #10 Have a robot call competitors to learn their prices

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Voice-agent frameworks and price-intelligence platforms are mature; but using them to pose as a customer is legally and ethically constrained. |
| **Gap vs Angus** | 3/5: The community's state of the art is to scrape published prices or use disclosed AI callers; Angus's covert approach is behind both technically and on compliance. |
| **Best existing implementation** | [Prisync (competitor price data, now exposed to AI assistants)](https://prisync.com/pricing-data-for-ai/) |
| **Legal/ethical flag** | Deceptive AI calls: FCC/TCPA, state and EU disclosure rules. |

**Existing projects, tools and workflows**

- Voice frameworks: [pipecat-ai/pipecat](https://github.com/pipecat-ai/pipecat) (★17,752, last push 2026-12-12), [dograh-hq/dograh](https://github.com/dograh-hq/dograh) (★6,392, last push 2026-12-12) (self-hosted Vapi alternative), [AgentLineHQ/AgentLine](https://github.com/AgentLineHQ/AgentLine) (★66, last push 2026-10-21) (phone API for agents).
- Price tracking: [Cybrarist/Discount-Bandit](https://github.com/Cybrarist/Discount-Bandit) (★772, last push 2026-10-26), [techwithtim/Price-Tracking-Web-Scraper](https://github.com/techwithtim/Price-Tracking-Web-Scraper) (★1,295, last push 2024-10-17); commercial [Prisync](https://prisync.com/pricing-data-for-ai/), [price-intelligence alternatives](https://www.inferse.com/platforms/price-intelligence/alternatives/).
- Law: [Retell AI — State AI disclosure laws for voice agents (Dec 2026)](https://www.retellai.com/blog/state-ai-disclosure-laws-voice-agents), [AI voice disclosure in UK/US/EU/Canada](https://www.gend.co/blog/ai-voice-agent-disclosure-rules-uk-us-canada) (EU AI Act transparency duty from 2 Aug 2026).

**State of the art (2025–2026)**: Real-time voice agents with sub-second latency; price intelligence pipelines feeding AI assistants via API. Disclosure ('I'm an AI calling for X') is becoming a legal requirement in several jurisdictions.

**Gaps and weaknesses in existing approaches**

- For local services (plumbers, cleaners), prices are rarely published, so trackers miss them — this is the real gap Angus is pointing at.
- No good tool aggregates honestly obtained quotes (quote forms, public price lists, review mentions of prices).

**How to go beyond**

- Price-extraction from public reviews, Reddit and quote pages ('they charged me $X for Y') to build a local price map without calling anyone.
- If calling, disclose AI identity and purpose up front, or use a human mystery shopper.
- Tier design module: map competitor prices into bands and test good/better/best.

**Angus vs the community**: Goal is fine; the method is the riskiest way to do it, and technically trivial with today's voice stacks.

### 10. #13 The 'Mad Men method' for ads

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Voice-of-customer mining and AI ad generation are well served by skills libraries (marketingskills ★65.9K) and SaaS. |
| **Gap vs Angus** | 3/5: Mining reviews for copy is standard; his 'true but unbelievable' scoring is a nice twist few tools implement. |
| **Best existing implementation** | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (★65,904, last push 2026-12-11) |

**Existing projects, tools and workflows**

- [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (★65,904, last push 2026-12-11): marketing skills for Claude Code and agents (copywriting, CRO etc.). [minimaxir/facebook-ad-library-scraper](https://github.com/minimaxir/facebook-ad-library-scraper) (★146, last push 2019-11-11) and [2scraper/facebook-ads-scraper](https://github.com/2scraper/facebook-ads-scraper) (★9, last push 2026-12-02): Meta Ad Library collection.
- Commercial/skills: [Voice-of-Customer Miner skill](https://www.uplifted.ai/skills/voice-of-customer-miner), [ADWERK VoC for Meta ads](https://adwerk.ai/en/use-cases/voice-of-customer), [Sprites: ad ideas from Amazon reviews](https://www.sprites.ai/templates/amazon-bestseller-ad-idea-generator), [Single Grain: ad-copy skill that scores ads](https://www.singlegrain.com/ai-skills/ai-ad-copy-generator-skill/).
- Classic practice: [Joanna Wiebe on voice-of-customer copy (CXL)](https://www.youtube.com/watch?v=0sq978kp3DQ).

**State of the art (2025–2026)**: Pipelines that pull reviews, Reddit and competitor ads, extract pains/objections/phrases, generate variants and pre-score them before spend.

**Gaps and weaknesses in existing approaches**

- Tools extract pains and phrases, not verifiable surprising facts with a source attached.
- Generated claims are rarely substantiated, which is an advertising-law risk.

**How to go beyond**

- 'Surprising-fact miner': extract factual claims from specs, reviews and transcripts, score novelty × credibility, and keep the source quote for substantiation.
- Close the loop with ad-platform results so the scorer learns which kinds of facts win.

**Angus vs the community**: Aligned with best practice and adds a genuinely useful scoring lens.

### 11. #15 Partner your way into another company's customer list

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Technographic data and partner-ecosystem platforms are mature commercial categories; open source is thin. |
| **Gap vs Angus** | 3/5: Crossbeam-style account mapping (now with an MCP server) and technographic providers do what he describes, more precisely. |
| **Best existing implementation** | [Crossbeam (ecosystem intelligence, MCP)](https://www.crossbeam.com/what-is-crossbeam/crossbeam-mcp) |

**Existing projects, tools and workflows**

- Commercial: [Crossbeam ecosystem intelligence](https://www.crossbeam.com/what-is-crossbeam/ecosystem-intelligence), technographics compared in [BuiltWith vs HG Insights](https://www.itechguides.com/compare/builtwith-vs-hg-insights/) and [TechStackMap: best technographic tools](https://techstackmap.com/blog/best-technographic-data-tools).
- Open source: [Houseofmvps/opentechalyzer](https://github.com/Houseofmvps/opentechalyzer) (★18, last push 2026-07-27) (website tech detection), [PandiaWeb/builtwith-wappalyzer-alternatives](https://github.com/PandiaWeb/builtwith-wappalyzer-alternatives) (★16, last push 2026-05-22), [Kayvan-Zahiri/state-of-ats-2026](https://github.com/Kayvan-Zahiri/state-of-ats-2026) (★7, last push 2026-12-04) (open CSV of which ATS 738 employers use — a technographic dataset example).

**State of the art (2025–2026)**: Privacy-safe account mapping between partners (overlap without sharing full lists), partner signals in CRM, MCP access for agents.

**Gaps and weaknesses in existing approaches**

- Technographics only see front-end tags; back-office tools are invisible.
- Small companies can't afford HG/Crossbeam tiers.

**How to go beyond**

- Infer back-office stack from job posts, docs and integrations pages with an LLM.
- Lightweight partner-overlap tool for small agencies using hashed domain matching.

**Angus vs the community**: Practical and accurate; the community is ahead mainly on data quality.

### 12. #17 Turn your saved videos into a mastery-learning course

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: NotebookLM now has quizzes/flashcards/Learning Guide; large open-source NotebookLM alternatives exist; mastery gating is less common. |
| **Gap vs Angus** | 3/5: Course-from-videos tools exist (LearnPath), but few enforce mastery gates or ingest your own saved social videos. |
| **Best existing implementation** | [NotebookLM flashcards and quizzes (Google, Nov 2025)](https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/) |

**Existing projects, tools and workflows**

- [MODSetter/SurfSense](https://github.com/MODSetter/SurfSense) (★17,481, last push 2026-12-11) (open NotebookLM alternative), [run-llama/notebookllama](https://github.com/run-llama/notebookllama) (★1,984, last push 2026-03-02), [theaiautomators/insights-lm-public](https://github.com/theaiautomators/insights-lm-public) (★664, last push 2026-01-16), [souzatharsis/podcastfy](https://github.com/souzatharsis/podcastfy) (★6,890, last push 2026-05-04).
- [NotebookLM quizzes & flashcards](https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/), [Learning Guide mode explained](https://mefmobile.org/notebooklm-learning-guide-mode-how-tutor-prompts-and-quizzes-work/); [LearnPath: course from YouTube with quizzes and branching](https://learnwithpath.com/blog/how-learnpath-works-from-topic-to-learning-path).

**State of the art (2025–2026)**: Source-grounded tutors that quiz you from your own material; adaptive paths that branch on quiz results.

**Gaps and weaknesses in existing approaches**

- Nothing pulls your Instagram/TikTok saves automatically (no official API for saves).
- Quizzes test recall, not application; spaced repetition is rarely built in.

**How to go beyond**

- Saved-video ingester (manual export/share-sheet) → transcribe → cluster into skills → gap-fill with books/courses, not just more clips.
- Mastery gate + spaced repetition (FSRS-style scheduling) with practical tasks, not only multiple choice.

**Angus vs the community**: Reasonable; community tools cover most steps but not his social-saves input or strict mastery gating.

### 13. #29 Ryan Serhant's 'keep sending value' follow-up

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Big open-source CRMs (Twenty ★62K, Monica ★26K) and many AI nurture tools; relevance-ranked content matching is less common. |
| **Gap vs Angus** | 3/5: Nurture automation is mature; his 'small model scores article × contact relevance' step is a good idea most tools lack. |
| **Best existing implementation** | [twentyhq/twenty](https://github.com/twentyhq/twenty) (★62,175, last push 2026-12-12) |
| **Legal/ethical flag** | CASL consent for Canadian contacts. |

**Existing projects, tools and workflows**

- [twentyhq/twenty](https://github.com/twentyhq/twenty) (★62,175, last push 2026-12-12) (open CRM 'designed for AI') with [mhenry3164/twenty-crm-mcp-server](https://github.com/mhenry3164/twenty-crm-mcp-server) (★110, last push 2026-07-30); [monicahq/monica](https://github.com/monicahq/monica) (★26,010, last push 2026-12-12) (personal CRM, now 'backend for your agents'); [m-hannanfaisal/AI-CRM-lead-automation](https://github.com/m-hannanfaisal/AI-CRM-lead-automation) (★1, last push 2026-06-27) (n8n nurture).
- [Landbase: automated lead nurturing tools (2026)](https://www.landbase.com/blog/best-tools-automated-lead-nurturing), [Zapier personal CRM automations](https://zapier.com/automations/personal-productivity/personal-crm).

**State of the art (2025–2026)**: AI-drafted follow-ups triggered by inactivity; CRMs exposing MCP servers for agents.

**Gaps and weaknesses in existing approaches**

- Content-to-contact matching is usually by tag, not by semantic relevance to each contact's history.
- Over-sending and consent are poorly managed.

**How to go beyond**

- Embed each contact's notes/history and each new article; send only when similarity is high, with a per-contact cap.
- Built-in CASL consent status check before any send.

**Angus vs the community**: Good method; the semantic matching is the opportunity.

### 14. #9 Copy an interior designer's taste with ElevenCreative (paid ad)

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Many consumer AI interior tools plus active research on layout generation; scale-accurate planning is still weak. |
| **Gap vs Angus** | 2/5: Angus is advertising one product; the community has many alternatives and benchmarks. |
| **Best existing implementation** | [Room AI interior-design model benchmark (Dec 2026)](https://roomai.com/models) |

**Existing projects, tools and workflows**

- [siegblink/interior-designer-ai](https://github.com/siegblink/interior-designer-ai) (★236, last push 2026-11-17): upload a room photo, get a redesign. [Rumeasiyan/roomsmith](https://github.com/Rumeasiyan/roomsmith) (★43, last push 2026-08-27): open-source agent that turns room photos into scaled floor plans. Research: [LengSicong/Tell2Design](https://github.com/LengSicong/Tell2Design) (★87, last push 2025-03-14) (ACL 2023, language → floor plan).
- Commercial/benchmarks: [Room AI model benchmark](https://roomai.com/models), [Best AI for interior design 2026 (7 tools tested)](https://www.meltflexai.com/blog/best-ai-interior-design-tools-compared), [Top 12 AI room planners](https://3dcloud.com/top-ai-room-planners-review/).
- ElevenCreative context: [ElevenCreative review](https://www.stork.ai/en/elevencreative-by-elevenlabs).

**State of the art (2025–2026)**: Image-edit models that keep room geometry fixed while restyling; 'shop the look' linking to purchasable furniture; photo → scaled floor plan.

**Gaps and weaknesses in existing approaches**

- Most tools restyle a photo but don't respect measurements, so furniture often won't fit.
- 'Taste' from a mood board is rarely extracted into explicit rules (palette, materials, proportions).

**How to go beyond**

- Combine a scaled floor plan (from photo + tape measurements) with a furniture catalogue filtered by real dimensions, then render.
- Extract an explicit style spec from 10 saved rooms and use it as a constraint, not just an image prompt.

**Angus vs the community**: It's a sponsored post; the workflow is sensible but the community offers more choice and better fit-checking.

### 15. #28 Identify website visitors and email them automatically

| | |
|---|---|
| **Community maturity** | ●●●●○ 4/5: Visitor-ID SaaS (RB2B, Snitcher) and product-analytics messaging (PostHog Workflows) are mature; legal limits are tightening. |
| **Gap vs Angus** | 2/5: His stack is roughly what the market does; the gap is legal, not technical. |
| **Best existing implementation** | [PostHog Workflows (behaviour-triggered email)](https://posthog.com/docs/workflows/email) |
| **Legal/ethical flag** | CASL (Canada) / GDPR: no emails to people who haven't consented. Angus is a disclosed PostHog partner. |

**Existing projects, tools and workflows**

- [PostHog Workflows](https://posthog.com/workflows) (beta since Nov 2025) and [email docs](https://posthog.com/docs/workflows/email).
- Visitor ID: [How RB2B works](https://www.leadpipe.com/blog/how-does-rb2b-work/); [RB2B stops identifying visitors in Germany (Nov 2026)](https://affectgroup.com/blog/rb2b-stops-website-visitor-identification-in-germany/); [Snitcher: GDPR stance of 6 vendors](https://www.snitcher.com/blog/gdpr-compliant-visitor-identification-tools).
- Open source: [f0rest06/visitor-signal-engine](https://github.com/f0rest06/visitor-signal-engine) (★1, last push 2026-07-14) (consent-first visitor ID), [loootai/looot-reveal](https://github.com/loootai/looot-reveal) (★4, last push 2026-11-24) (company-level reveal).

**State of the art (2025–2026)**: Behaviour-segmented lifecycle email for opted-in users; company-level (not person-level) reveal for B2B.

**Gaps and weaknesses in existing approaches**

- Person-level de-anonymisation conflicts with CASL/GDPR consent rules.
- Segment definitions are hand-made.

**How to go beyond**

- Auto-cluster opted-in user behaviour into segments and draft one email per segment (his idea, done compliantly).
- Company-level intent alerts to sales, with no automated email to unidentified people.

**Angus vs the community**: Technically mainstream; legally the risky version.

### 16. #2 Track CEOs' private jets to spot mergers

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Hobbyist ADS-B infrastructure is excellent and mature; the trading signal on top of it is weak and only one commercial product (private beta) targets it. |
| **Gap vs Angus** | 4/5: The community has already built and back-tested this exact idea (and published the negative result Angus quotes). His prediction-market 'fix' is untested. |
| **Best existing implementation** | [I Tracked Every Corporate Jet to Predict Mergers (LosingLoonies, Nov 2026)](https://www.youtube.com/watch?v=ojHJRMPvOSU) |

**Existing projects, tools and workflows**

- [Jxck-S/plane-notify](https://github.com/Jxck-S/plane-notify) (★2,556, last push 2026-11-13): real-time ADS-B notifications for specific aircraft takeoffs/landings (the engine behind many 'jet tracker' accounts).
- [wiedehopf/tar1090](https://github.com/wiedehopf/tar1090) (★1,999, last push 2026-11-21), [wiedehopf/readsb](https://github.com/wiedehopf/readsb) (★717, last push 2026-11-30), [sdr-enthusiasts/docker-adsb-ultrafeeder](https://github.com/sdr-enthusiasts/docker-adsb-ultrafeeder) (★614, last push 2026-12-06): decoder + map stack for running your own receiver (relevant to Bobby's PortaPack/SDR hobby).
- [BigBodyCobain/Shadowbroker](https://github.com/BigBodyCobain/Shadowbroker) (★11,934, last push 2026-12-10): large OSINT dashboard that includes aircraft tracking. [abhinavb243/jetdeals](https://github.com/abhinavb243/jetdeals) (★0, last push 2026-11-08): tiny repo linking corporate-jet flights to M&A signals (0★).
- Source of Angus's numbers: [LosingLoonies — I Tracked Every Corporate Jet to Predict Mergers](https://www.youtube.com/watch?v=ojHJRMPvOSU) (331K views). He used nightly adsb.lol data + the FAA registry; found only 14 of the 40 biggest 2024–25 acquirers had a jet in their own name, ~half of ~7,000 jets are registered to LLCs/trusts (1,200 to Bank of Utah), and his back-test gave 5 hits vs ~3 expected by chance and 271 false triggers.
- Commercial: JetAlpha (search listings describe a 'private beta' corporate-aviation intelligence product; its site jetalpha.app returned 404 when checked on Dec 12, 2026, so treat it as unconfirmed); data vendors noted in the report (Neudata).
- Privacy counter-measures: [FAA ADS-B Privacy (PIA)](https://www.faa.gov/air_traffic/technology/equipadsb/privacy), [LADD and PIA explained](https://thetailsniffer.com/guides/aircraft-privacy-ladd-pia).

**State of the art (2025–2026)**: Open, nightly full-day ADS-B dumps (adsb.lol) and container stacks make collection trivial; the hard parts are ownership resolution (LLCs, trusts, PIA/LADD masking) and base-rate control. 2025–26 'innovation' is mostly packaging (n8n alerts, Discord bots, VPS collectors), not better signal.

**Gaps and weaknesses in existing approaches**

- Ownership linking is the bottleneck — the best public attempt resolved jets for only 17 of 40 deals, using SEC proxy-statement perquisite disclosures and FCC licences by hand.
- No public back-test uses a proper control (route baselines per jet, per city), so false-positive rates are huge.
- Privacy programmes (PIA/LADD) and, per the LosingLoonies video, a 2024 law letting owners ask the FAA to hide their names shrink coverage.

**How to go beyond**

- Automate the SEC-filing step: parse DEF 14A 'aircraft perquisite' and hangar-lease disclosures with an LLM to map tail numbers → issuers at scale (the manual step that limited the best attempt).
- Score each landing against that jet's own historical baseline (visits per week to that metro), not a raw 'unusual destination' flag.
- Treat it as a research/OSINT dataset (e.g. corporate travel patterns) rather than a retail trading signal; keep it public-data-only.

**Angus vs the community**: Angus is honest about the failure, but he is summarising the community's work, not extending it. The 'prediction markets first, jets to confirm' twist has no public evidence.

### 17. #1 Use AI to win government seed funding (SBIR)

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Paid AI grant writers and free award data/APIs exist; open-source SBIR-specific tooling is small and young. |
| **Gap vs Angus** | 3/5: Angus's 'find 30 similar awards' step is exactly what award search tools and the SBIR.gov API already support, but he skips eligibility and the reviewer criteria that tools now build in. |
| **Best existing implementation** | [SBIR.gov Data Resources & Awards API](https://www.sbir.gov/data-resources) |

**Existing projects, tools and workflows**

- [SBIR.gov API](https://www.sbir.gov/api) and [Data Resources](https://www.sbir.gov/data-resources): award data back to 1982 (solicitations, awards, companies), downloadable or via API. This is the raw input for his 'read every funded project' step.
- [cliwant/mcp-sam-gov](https://github.com/cliwant/mcp-sam-gov) (★21, last push 2026-12-07) — MCP server with ~150 tools over federal data (SAM.gov etc.); [pipeworx-io/mcp-sbir](https://github.com/pipeworx-io/mcp-sbir) (★0, last push 2026-11-09) wraps the SBIR.gov API as MCP (very new, 0★).
- [eseckel/ai-for-grant-writing](https://github.com/eseckel/ai-for-grant-writing) (★4,204, last push 2026-06-06): curated list of LLM grant-writing resources (the best-known list in this niche).
- [darylalim/grant-writer-agent](https://github.com/darylalim/grant-writer-agent) (★4, last push 2026-12-09): LangChain Deep Agents grant writer (finds opportunities, drafts). [avalonreset/legends-grant](https://github.com/avalonreset/legends-grant) (★4, last push 2026-12-10): Grants.gov/SBIR/STTR discovery and eligibility checking.
- Commercial: [Granted AI (SBIR writer)](https://grantedai.com/for/sbir), [ResearchGrants.ai SBIR tool](https://researchgrants.ai/sbir-sttr-grant-writing-tool), [Helikon (past-award search incl. STTR university partners)](https://helikonlabs.com/help/search-past-sbir-and-sttr-awards). Comparison: [Best AI Grant Tools for Startups (2026)](https://aitoolsbakery.com/blog/best-ai-grant-tools-for-startups/).
- Guide: [Draimo: write an NSF SBIR Phase I proposal with AI (Oct 2026)](https://www.draimo.com/blog/write-an-nsf-sbir-proposal-with-ai).

**State of the art (2025–2026)**: 2026 tools combine award-database retrieval with section-by-section drafting and commercialisation plans; MCP servers (Dec 2026) now expose SBIR/SAM data directly to agents. A notable side-trend: 'humanizer' tools such as AIScientists-Dev/academic-humanizer (★7.5K) aimed at stripping AI tells from proposals — a sign that agencies and reviewers are watching for AI-written text.

**Gaps and weaknesses in existing approaches**

- Almost no tool scores a draft against the actual NSF/NIH review criteria (intellectual merit, broader impacts, commercial potential) before submission.
- 'Drop the ones that failed' needs Phase II / follow-on outcome data, which few tools join to award records.
- Nothing is built for Canadians: no comparable tooling for NRC IRAP, SR&ED or provincial programmes.

**How to go beyond**

- Join SBIR award records → Phase II conversion → later SAM.gov contracts to estimate which topic/agency patterns actually lead to Phase II (a real 'survivor' signal, not just similarity).
- Reviewer-simulation agent that scores a draft against the published solicitation criteria and the NSF Project Pitch rubric.
- A Canadian edition (IRAP/SR&ED/Mitacs) — an obvious gap for Bobby.

**Angus vs the community**: His research step matches community best practice; the 'jailbreakable' framing does not. Tools are ahead on eligibility checks and drafting structure.

### 18. #4 The 'foreclosure method': replace dying apps

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Many small Reddit pain-mining tools; the market leader (GummySearch) shut down; nothing detects 'dying products' automatically. |
| **Gap vs Angus** | 3/5: Community tools cover the 'read their subreddit' step well; Angus adds the strongest part (switching/import tool) that the tools ignore. |
| **Best existing implementation** | [AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner) (★20, last push 2026-07-11) |

**Existing projects, tools and workflows**

- [AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner) (★20, last push 2026-07-11): community pain-point mining CLI + AI-agent skill for micro-SaaS ideas. [lefttree/reddit-pain-points](https://github.com/lefttree/reddit-pain-points) (★9, last push 2026-02-04): product ideas from Reddit pain points. [10xdev4u-alt/signal-engine](https://github.com/10xdev4u-alt/signal-engine) (★0, last push 2026-08-26): local-first Reddit audience research via RSS.
- [davidgamero/monarch-mint-backfill](https://github.com/davidgamero/monarch-mint-backfill) (★2, last push 2023-11-04): a community tool for moving Mint history into Monarch — a small real example of the 'easy switch-over' idea.
- GummySearch, the best-known Reddit audience-research SaaS, has shut down (sources disagree on the exact date); alternatives are listed in [Prospy: GummySearch alternatives](https://prospy.io/blog/gummysearch-alternatives) and [DEV: Reddit research alternatives](https://dev.to/wubingwx/gummysearch-shut-down-here-are-the-reddit-research-alternatives-for-indie-hackers-2akc).
- Tutorials: [Starter Story — How to Use AI to Find a $1M Idea [Reddit, Claude]](https://www.youtube.com/watch?v=L_FY6aW9cJ4) (591K views), [CodingEntrepreneurs — AI-assisted Reddit scraping pipeline](https://www.youtube.com/watch?v=XI-iP-qk_Vk).
- Scepticism from builders: [r/SaaS: 'Reddit lead gen tools (including mine) are all lying to you'](https://www.reddit.com/r/SaaS/comments/1qg2f5n/im_pivoting_my_saas_after_realizing_reddit_lead/).

**State of the art (2025–2026)**: LLM clustering of complaints into pain themes, agent 'skills' that output an MVP spec, polite RSS-based collection after Reddit API pricing changes.

**Gaps and weaknesses in existing approaches**

- Nobody detects the 'dying' signal itself: shutdown announcements, price hikes, acquisitions, app-store rating slides, stale changelogs.
- Tools stop at 'ideas'; none generates the importer/migration path, which was Monarch's actual wedge.
- Reddit access is fragile (API pricing, ToS); several tools have died.

**How to go beyond**

- A 'product distress radar' combining sunset announcements, App Store/Play rating trends, layoffs news, pricing-page diffs and subreddit sentiment.
- Auto-generate the migration kit: parse the dying product's export format and build an importer + comparison page.
- Respect subreddit rules: help mods/users with migration guides rather than promo posts.

**Angus vs the community**: His framing is stronger than most tools (he includes the switch-over tool); the community is ahead only on the scraping/clustering mechanics.

### 19. #11 Flip police-auction goods using Marketplace demand data

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Many small scrapers and a few consumer deal-finder apps; little that joins demand data to auction supply. |
| **Gap vs Angus** | 3/5: Angus's 'demand first' join is not productised; the parts (Marketplace alerts, auction stats) exist separately. |
| **Best existing implementation** | [GavelGap GovDeals statistics (217,502 sold auctions)](https://gavelgap.com/govdeals-statistics/) |
| **Legal/ethical flag** | Burner accounts break Meta's terms. |

**Existing projects, tools and workflows**

- [passivebot/facebook-marketplace-scraper](https://github.com/passivebot/facebook-marketplace-scraper) (★408, last push 2024-04-29, archived) (archived), [JustSxm/Deals-Scraper](https://github.com/JustSxm/Deals-Scraper) (★110, last push 2024-04-29) (Canadian deal finder), [bmckalip/govdeals_scraper](https://github.com/bmckalip/govdeals_scraper) (★3, last push 2026-11-04).
- Commercial: [Outpost Alerts (Marketplace tools)](https://outpostalerts.com/blog/best-facebook-marketplace-tools), [DealFlipAI](https://intelligenttools.co/tools/dealflipai), [Superflip: economics of AI arbitrage](https://www.superflip.ai/resources/ai-arbitrage-economics).
- Auction data: [GavelGap GovDeals stats](https://gavelgap.com/govdeals-statistics/), [BidProwl police auction ranking (premiums 0–16.5%)](https://bidprowl.com/guides/best-police-auction-sites), [PropertyRoom vs GovDeals](https://govauctions.app/compare/propertyroom-vs-govdeals).

**State of the art (2025–2026)**: Deal scores and resale-profit estimates on Marketplace listings; sold-price datasets for government auctions.

**Gaps and weaknesses in existing approaches**

- No tool computes 'landed margin' = expected resale − hammer − buyer's premium − shipping − platform fees − time.
- Marketplace data access is ToS-fragile.

**How to go beyond**

- Use eBay sold listings (official APIs where possible) as the demand signal and auction APIs/feeds as supply; alert only when net margin clears a threshold.
- Canadian sources: GCSurplus and provincial auction sites.

**Angus vs the community**: Good logic, no tooling. Skip his burner-account advice.

### 20. #25 Predict a brand's slump from review tone

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Strong academic evidence and commercial alt-data vendors; open-source review scrapers but no public end-to-end signal pipeline. |
| **Gap vs Angus** | 3/5: Academic work is more careful (controls, out-of-sample tests) than his chart-and-compare approach. |
| **Best existing implementation** | ['The customer knows best: The investment value of consumer opinions' (J. Financial Economics, 2018)](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266) |

**Existing projects, tools and workflows**

- Research: ['The customer knows best: The investment value of consumer opinions' — 14.5M Amazon reviews 2004–2015](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266), [Jin (2023) tone of product reviews and firm fundamentals](https://onlinelibrary.wiley.com/doi/10.1111/jbfa.12680), [Online reviews predict long-term stock returns (arXiv 1905.03189)](https://arxiv.org/abs/1905.03189), [Chinese e-commerce negative reviews and returns (2025)](https://link.springer.com/article/10.1186/s40854-024-00746-9), and a caution: [meta-analysis: sentiment–return effects are exaggerated](https://www.sciencedirect.com/science/article/pii/S1057521923002892).
- Data collection: [oxylabs/amazon-scraper](https://github.com/oxylabs/amazon-scraper) (★3,420, last push 2026-12-09), [philipperemy/amazon-reviews-scraper](https://github.com/philipperemy/amazon-reviews-scraper) (★136, last push 2024-11-21).

**State of the art (2025–2026)**: Hedge funds buy review-derived signals; LLM aspect-level sentiment beats lexicon tone.

**Gaps and weaknesses in existing approaches**

- Public pipelines don't map products → brands → listed companies cleanly.
- Signal is likely crowded and decays; scraping Amazon breaks its terms.

**How to go beyond**

- Aspect-level tone (quality, shipping, price) per brand, mapped to tickers, with an honest walk-forward back-test.
- Use it for brand-health monitoring (useful to marketers) rather than retail trading.

**Angus vs the community**: Well sourced for once; academia is ahead on rigour, and he says it's not financial advice.

### 21. #26 Vibe-code your job referrals

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Many LinkedIn automation/referral tools and some open-source assistants; all face LinkedIn's anti-automation rules. |
| **Gap vs Angus** | 3/5: Tools already find alumni/HR contacts and draft notes; Angus's personality typing is a light twist. |
| **Best existing implementation** | [FarzamHejaziK/claude-linkedin-assistant](https://github.com/FarzamHejaziK/claude-linkedin-assistant) (★244, last push 2026-06-09) |

**Existing projects, tools and workflows**

- [FarzamHejaziK/claude-linkedin-assistant](https://github.com/FarzamHejaziK/claude-linkedin-assistant) (★244, last push 2026-06-09) (track jobs + draft first DMs), [FujiwaraChoki/linkedin-bot](https://github.com/FujiwaraChoki/linkedin-bot) (★108, last push 2024-04-22); [feder-cr/Jobs_Applier_AI_Agent](https://github.com/feder-cr/Jobs_Applier_AI_Agent) (AIHawk, ★32,834, last push 2026-12-10).
- [LinkedOut — AI referral agent](https://www.linkedout.co.in/), [Bingle: AI LinkedIn outreach tools compared](https://bingle.dev/blog/best-ai-linkedin-outreach-tools).
- Rules: [Is LinkedIn automation allowed?](https://heymark.ai/en/guides/is-linkedin-automation-allowed/), [LinkedIn restrictions explained (Dec 2026)](https://www.joinvalley.co/blog/linkedin-account-restricted-2026).

**State of the art (2025–2026)**: RAG-personalised connection notes, alumni/HR finding, auto-send (risky).

**Gaps and weaknesses in existing approaches**

- Auto-sending gets accounts restricted; tools optimise volume over relevance.
- Personality typing (DISC-like) has weak evidence.

**How to go beyond**

- Work from your own LinkedIn data export (allowed) — rank contacts by closeness to target companies, draft messages, and send manually.
- Score each draft for specificity (mentions shared context) instead of personality type.

**Angus vs the community**: Good tactic; keep it manual-send.

### 22. #14 Borrow another platform's users (the Airbnb–Craigslist play)

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Mature for resellers (cross-listing tools); not productised as a general 'growth bridge' method. |
| **Gap vs Angus** | 2/5: It's a strategy, not a pipeline; the community documents it but doesn't tool it. |
| **Best existing implementation** | [How Airbnb hacked Craigslist (Second Order Labs)](https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth) |

**Existing projects, tools and workflows**

- Case write-ups: [Second Order Labs](https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth), [Strategy Breakdowns](https://strategybreakdowns.com/p/airbnb-users-autopilot).
- The closest productised form is cross-listing for resellers: [Vendoo vs List Perfectly vs Crosslist (2026)](https://underpricedai.com/blog/vendoo-vs-list-perfectly-vs-crosslist); [FLUF-io/awesome-reseller-tools](https://github.com/FLUF-io/awesome-reseller-tools) (★14, last push 2026-12-11).

**State of the art (2025–2026)**: Official integrations and APIs replace unofficial cross-posting; 'ecosystem-led growth' (see #15) formalises it.

**Gaps and weaknesses in existing approaches**

- Platforms now close unofficial bridges fast; Craigslist-style hacks rarely survive.
- No tool finds 'where do my customers already gather and what job are they doing there'.

**How to go beyond**

- Map platforms where your buyers already transact (marketplaces, directories, LinkedIn groups) and build integrations through official APIs/partner programmes.
- Agent that drafts the integration spec and checks platform ToS before you build.

**Angus vs the community**: Solid strategy; the community has nothing much more advanced for the general case.

### 23. #19 Gamified loyalty: the Prime 'treasure map'

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Commercial gamification platforms exist; open-source loyalty/referral options are few. |
| **Gap vs Angus** | 2/5: Simple mechanic; the community gap is legal compliance rather than tech. |
| **Best existing implementation** | [amicalhq/refref](https://github.com/amicalhq/refref) (★255, last push 2026-12-10) |

**Existing projects, tools and workflows**

- [amicalhq/refref](https://github.com/amicalhq/refref) (★255, last push 2026-12-10): open-source referral and affiliate platform.
- Commercial: [9 best gamification platforms for loyalty (2026)](https://flarie.com/insights/best-gamification-platforms-loyalty-programs).
- Canadian contest law: [CBC on skill-testing questions](https://www.cbc.ca/news/canada/edmonton/why-do-canadian-contests-require-a-skill-testing-question-1.7084888), [Gowling WLG on online prize competitions (2026)](https://gowlingwlg.com/en/insights-resources/articles/2026/online-prize-competitions).

**State of the art (2025–2026)**: Branded mini-games and collect-to-win mechanics embedded in apps; pay-on-results re-engagement tokens (Xsolla, Dec 2026).

**Gaps and weaknesses in existing approaches**

- Off-the-shelf tools rarely build in jurisdiction-specific contest rules (no-purchase entry, skill-testing question).
- Small shops lack a cheap 'collect pieces' widget.

**How to go beyond**

- Open-source 'collect-the-set' widget for Shopify/Stripe with built-in compliance (free entry route, skill-testing question for Canada, odds/rules page).
- Use guaranteed rewards (not chance) to avoid lottery rules entirely.

**Angus vs the community**: Fine mechanic; ignores the legal requirements; drop the fake viral video joke.

### 24. #23 The 'Black Rifle method': launch a brand off an angry crowd

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Self-hostable social listening tools exist; nothing specific to 'what do I buy instead' demand. |
| **Gap vs Angus** | 2/5: Listening tools cover his scraping step; the rest is brand strategy. |
| **Best existing implementation** | [obris-dev/openmagpie](https://github.com/obris-dev/openmagpie) (★127, last push 2026-12-12) |
| **Legal/ethical flag** | Influencer equity deals need disclosure (FTC / Ad Standards Canada). |

**Existing projects, tools and workflows**

- [obris-dev/openmagpie](https://github.com/obris-dev/openmagpie) (★127, last push 2026-12-12), [VladUZH/harken](https://github.com/VladUZH/harken) (★59, last push 2026-07-22), [Scognamiglio1969/radar-intelligence](https://github.com/Scognamiglio1969/radar-intelligence) (★31, last push 2026-09-17) (self-hosted social listening); [datou202307-design/trend-opportunity-radar](https://github.com/datou202307-design/trend-opportunity-radar) (★50, last push 2026-08-26) (agent skill for trend research).
- Case context: [Black Rifle Coffee closing stores as losses mount](https://www.thestreet.com/restaurants/black-rifle-coffee-company-closing-stores-as-losses-mount).

**State of the art (2025–2026)**: LLM-classified social listening with topic and intent tags.

**Gaps and weaknesses in existing approaches**

- Tools rarely tag 'switching intent' (what do I buy instead?) separately from anger.
- Outrage-driven demand fades; listening tools don't measure durability.

**How to go beyond**

- Switching-intent classifier on forum posts, tracked over months to see whether demand persists after the news cycle.
- Use it for unmet-need research, not to fuel polarisation.

**Angus vs the community**: Market-research core is valid; the brand case itself is shaky.

### 25. #27 Replace a $15K coaching programme with AI

| | |
|---|---|
| **Community maturity** | ●●●○○ 3/5: Data-analysis agents and 'AI cofounder' projects exist; evidence on AI vs human coaching is emerging. |
| **Gap vs Angus** | 2/5: Angus's version is a prompt; the community has agents but not much better evidence. |
| **Best existing implementation** | [Zafer-Liu/Data-Analysis-Agent](https://github.com/Zafer-Liu/Data-Analysis-Agent) (★2,646, last push 2026-12-07) |

**Existing projects, tools and workflows**

- [Zafer-Liu/Data-Analysis-Agent](https://github.com/Zafer-Liu/Data-Analysis-Agent) (★2,646, last push 2026-12-07) (conversational business-data analysis), [nityeshaga/claude-home-base](https://github.com/nityeshaga/claude-home-base) (★86, last push 2026-12-09) (always-on AI cofounder on a Mac), [AIDevGTM/gtm-cofounder](https://github.com/AIDevGTM/gtm-cofounder) (★352, last push 2026-12-07).
- Evidence: [RCT comparing human and AI chatbot coaching (HRDI 2026)](https://www.tandfonline.com/doi/full/10.1080/13678868.2026.2633990), [PLOS One: AI vs human coaching goal attainment](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0270255).

**State of the art (2025–2026)**: Agents connected to business systems that report issues; research suggests AI coaching can help with goal attainment but human coaching still leads on some outcomes.

**Gaps and weaknesses in existing approaches**

- No accountability loop: agents report problems but don't follow up on commitments.
- Data access and privacy controls are an afterthought.

**How to go beyond**

- Weekly check-in agent with commitments, follow-up and metrics, using least-privilege read-only connectors.
- Pair 'brutal truths' with sourced expert solutions (forums, talks) and track which were tried.

**Angus vs the community**: Reasonable prompt idea; community is modestly ahead on tooling, not on evidence.

### 26. #22 Build a 'Palantir-lite' decision engine

| | |
|---|---|
| **Community maturity** | ●●○○○ 2/5: Win/loss tools exist for SaaS sales; SMB quote-outcome engines are rare and mostly closed. |
| **Gap vs Angus** | 3/5: Community best practice (win/loss analysis, price-response curves) is more rigorous than his 'ask which prices won'. |
| **Best existing implementation** | [Superdots: AI win/loss tools for SMB teams](https://superdots.sh/blog/ai-win-loss-analysis-tools/) |

**Existing projects, tools and workflows**

- [Superdots: AI win/loss tools](https://superdots.sh/blog/ai-win-loss-analysis-tools/), [Sybill: AI for win-loss analysis](https://www.sybill.ai/blogs/how-to-use-ai-for-win-loss-analysis), [River: win/loss for small sales teams](https://rivereditor.com/blogs/ai-win-loss-analysis-small-sales-teams).
- Decision-intelligence vendors: [Solvimize (SMB decision tools)](https://solvimize.com/), [Graphite Note](https://graphite-note.com/no-code-machine-learning-pricing/).
- No notable open-source repo turned up for 'quote outcome → win-probability model' for small businesses.

**State of the art (2025–2026)**: Call-transcript-based win/loss synthesis; enterprise CPQ with win-probability scoring.

**Gaps and weaknesses in existing approaches**

- Small businesses have few quotes; naive models overfit and suffer survivorship bias.
- Few tools log 'what we knew at the time' (the decision context), which Angus rightly stresses.

**How to go beyond**

- Decision log (spreadsheet/CRM) + Bayesian win-probability by price band and job type that works with small samples.
- Recommend a price range with confidence, and track whether following it improved margins.

**Angus vs the community**: Good instinct; the open-source gap here is real and an opportunity.

### 27. #20 An AI 'RAM dealer'

| | |
|---|---|
| **Community maturity** | ●●○○○ 2/5: A few deal-alert tools and price trackers; nothing end-to-end. |
| **Gap vs Angus** | 2/5: Thin everywhere; Angus is roughly level with the community. |
| **Best existing implementation** | [uBuyFirst — PC RAM arbitrage](https://ubuyfirst.com/pc-ram-arbitrage/) |

**Existing projects, tools and workflows**

- [uBuyFirst PC RAM arbitrage](https://ubuyfirst.com/pc-ram-arbitrage/), price trackers [pcprice.watch RAM prices](https://www.pcprice.watch/ram-prices), [memoryindex DDR5 tracker](https://memoryindex.io/ddr5-price).
- [jbwashington/ebay-mcp](https://github.com/jbwashington/ebay-mcp) (★20, last push 2026-03-08) (eBay listing automation for Claude Code), [DannyRivasDev/Ebay-Sold-Listings-Scraper](https://github.com/DannyRivasDev/Ebay-Sold-Listings-Scraper) (★11, last push 2023-10-27).

**State of the art (2025–2026)**: Real-time eBay new-listing alerts and used-RAM price indices.

**Gaps and weaknesses in existing approaches**

- No tool reads a bulk-lot listing (photos, specs) and estimates the RAM inside plus residual value of the rest.
- Data-wiping and e-waste disposal costs are ignored.

**How to go beyond**

- Vision+spec parser that estimates per-lot RAM (model → typical configuration) and full teardown value, net of labour and recycling.
- Factor certified data destruction into the cost model.

**Angus vs the community**: Plausible but thin; community is equally thin.

### 28. #21 A closed Starbucks is a lead list

| | |
|---|---|
| **Community maturity** | ●●○○○ 2/5: Google exposes business status in the Places API, but there are known gaps; very little tooling uses closures as a trigger. |
| **Gap vs Angus** | 2/5: Little to compare against; the risky part (location data of visitors) is being restricted by regulators. |
| **Best existing implementation** | [Google Places BusinessStatus](https://developers.google.com/maps/documentation/places/android-sdk/reference/com/google/android/libraries/places/api/model/Place.BusinessStatus) |

**Existing projects, tools and workflows**

- [Places API BusinessStatus (CLOSED_PERMANENTLY etc.)](https://developers.google.com/maps/documentation/places/android-sdk/reference/com/google/android/libraries/places/api/model/Place.BusinessStatus); known issue: [Text Search (New) returning only OPERATIONAL](https://issuetracker.google.com/issues/471492279).
- [bkero/ClosedChecker](https://github.com/bkero/ClosedChecker) (★2, last push 2026-01-20) (tiny; detects permanently closed places), [philshem/gmaps_popular_times_scraper](https://github.com/philshem/gmaps_popular_times_scraper) (★120, last push 2022-06-02).
- Location-data limits: [FTC bans two data brokers from selling sensitive location data (Dec 2024)](https://techcrunch.com/2024/12/03/ftc-bans-two-data-brokers-from-collecting-and-selling-americans-sensitive-location-data/).

**State of the art (2025–2026)**: Mostly manual; geofencing vendors sell 'past visitors' audiences, increasingly under regulatory pressure.

**Gaps and weaknesses in existing approaches**

- Closure detection is unreliable and lagging in the API.
- Past-visitor targeting depends on data brokers now being restricted.

**How to go beyond**

- Closure-trigger monitor: periodic Places API checks on a watchlist + local news/permit data, then pitch nearby competitors on standard (non-sensitive) radius ads or local SEO.
- Skip device-level 'every phone that was inside' audiences.

**Angus vs the community**: Clever trigger, under-tooled; the data side he relies on is shrinking.

### 29. #24 Bounty pages to book celebrities

| | |
|---|---|
| **Community maturity** | ●●○○○ 2/5: Podcast guest-booking tools and transcript search exist; nothing for public referral bounties. |
| **Gap vs Angus** | 1/5: Angus's research step is about as advanced as what's out there. |
| **Best existing implementation** | [Podzay (guest matching & booking)](https://www.podzay.com/) |

**Existing projects, tools and workflows**

- [ZeroPointRepo/youtube-skills](https://github.com/ZeroPointRepo/youtube-skills) (★1,272, last push 2026-11-03) (transcript search skills for agents), [0xchamin/mcptube](https://github.com/0xchamin/mcptube) (★169, last push 2026-04-13) — useful for finding 'I've always wanted to…' quotes.
- [Podzay](https://www.podzay.com/), [veridive: guest-booking research](https://veridive.com/use-cases/podcast-guest-booking-research).

**State of the art (2025–2026)**: Transcript search across a person's interviews + AI-drafted pitches.

**Gaps and weaknesses in existing approaches**

- No tool mines a person's stated wishes across all their interviews and ranks them.
- Bounty mechanics are untested and can look desperate.

**How to go beyond**

- 'Stated-desire miner': search all public interviews for wishes/goals with timestamps, then build the episode pitch around one.
- Warm-intro path finder through your own network instead of a public bounty.

**Angus vs the community**: His research idea is about level with the field; skip the public bounty.

## Sources appendix

**Link checking.** All GitHub repositories came from the GitHub search API on Dec 12, 2026, with stars and last-push dates as returned. Every other link was requested on the same day. Links marked † returned a 403, 429 or 503 status to an automated request (a bot block or rate limit). They all appeared in live search results with page content, but they were not opened directly. One link was dropped because it returned 404 (jetalpha.app).

### GitHub repositories (100)

- [0xchamin/mcptube](https://github.com/0xchamin/mcptube)
- [10xdev4u-alt/signal-engine](https://github.com/10xdev4u-alt/signal-engine)
- [2scraper/facebook-ads-scraper](https://github.com/2scraper/facebook-ads-scraper)
- [Aashish-po/clip-grid](https://github.com/Aashish-po/clip-grid)
- [abhinavb243/jetdeals](https://github.com/abhinavb243/jetdeals)
- [AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner)
- [AgentLineHQ/AgentLine](https://github.com/AgentLineHQ/AgentLine)
- [AIDevGTM/gtm-cofounder](https://github.com/AIDevGTM/gtm-cofounder)
- [amicalhq/refref](https://github.com/amicalhq/refref)
- [amplifying-ai/awesome-generative-engine-optimization](https://github.com/amplifying-ai/awesome-generative-engine-optimization)
- [andrijaivankovic/lead-finder-site-builder](https://github.com/andrijaivankovic/lead-finder-site-builder)
- [Anil-matcha/AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator)
- [ankurmans/caldrin-search-oss](https://github.com/ankurmans/caldrin-search-oss)
- [Anonym0usWork1221/GMapsScraper](https://github.com/Anonym0usWork1221/GMapsScraper)
- [assafelovic/gpt-researcher](https://github.com/assafelovic/gpt-researcher)
- [avalonreset/legends-grant](https://github.com/avalonreset/legends-grant)
- [BigBodyCobain/Shadowbroker](https://github.com/BigBodyCobain/Shadowbroker)
- [bkero/ClosedChecker](https://github.com/bkero/ClosedChecker)
- [blen-labs/capture-mcp-server](https://github.com/blen-labs/capture-mcp-server)
- [bmckalip/govdeals_scraper](https://github.com/bmckalip/govdeals_scraper)
- [chingheng0808/ChangeDINO](https://github.com/chingheng0808/ChangeDINO)
- [cliwant/mcp-sam-gov](https://github.com/cliwant/mcp-sam-gov)
- [ColinGPT9/Grand-Theft-Auto-6-Clips-Kitty-Plugin](https://github.com/ColinGPT9/Grand-Theft-Auto-6-Clips-Kitty-Plugin)
- [coolzhao/Geo-SAM](https://github.com/coolzhao/Geo-SAM)
- [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills)
- [Cybrarist/Discount-Bandit](https://github.com/Cybrarist/Discount-Bandit)
- [DannyRivasDev/Ebay-Sold-Listings-Scraper](https://github.com/DannyRivasDev/Ebay-Sold-Listings-Scraper)
- [darylalim/grant-writer-agent](https://github.com/darylalim/grant-writer-agent)
- [datou202307-design/trend-opportunity-radar](https://github.com/datou202307-design/trend-opportunity-radar)
- [davidgamero/monarch-mint-backfill](https://github.com/davidgamero/monarch-mint-backfill)
- [DimiMikadze/Mira](https://github.com/DimiMikadze/Mira)
- [dograh-hq/dograh](https://github.com/dograh-hq/dograh)
- [elmohq/elmo](https://github.com/elmohq/elmo)
- [eseckel/ai-for-grant-writing](https://github.com/eseckel/ai-for-grant-writing)
- [f0rest06/visitor-signal-engine](https://github.com/f0rest06/visitor-signal-engine)
- [FarzamHejaziK/claude-linkedin-assistant](https://github.com/FarzamHejaziK/claude-linkedin-assistant)
- [feder-cr/Jobs_Applier_AI_Agent](https://github.com/feder-cr/Jobs_Applier_AI_Agent)
- [FLUF-io/awesome-reseller-tools](https://github.com/FLUF-io/awesome-reseller-tools)
- [frys3333/Arrow-contract-intelligence-organization](https://github.com/frys3333/Arrow-contract-intelligence-organization)
- [FujiwaraChoki/linkedin-bot](https://github.com/FujiwaraChoki/linkedin-bot)
- [guy-hartstein/company-research-agent](https://github.com/guy-hartstein/company-research-agent)
- [hetpatel-11/Adobe_Premiere_Pro_MCP](https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP)
- [Houseofmvps/opentechalyzer](https://github.com/Houseofmvps/opentechalyzer)
- [jbwashington/ebay-mcp](https://github.com/jbwashington/ebay-mcp)
- [JustSxm/Deals-Scraper](https://github.com/JustSxm/Deals-Scraper)
- [Jxck-S/plane-notify](https://github.com/Jxck-S/plane-notify)
- [Kayvan-Zahiri/state-of-ats-2026](https://github.com/Kayvan-Zahiri/state-of-ats-2026)
- [lefttree/reddit-pain-points](https://github.com/lefttree/reddit-pain-points)
- [LengSicong/Tell2Design](https://github.com/LengSicong/Tell2Design)
- [loootai/looot-reveal](https://github.com/loootai/looot-reveal)
- [m-hannanfaisal/AI-CRM-lead-automation](https://github.com/m-hannanfaisal/AI-CRM-lead-automation)
- [Mahanaicoach/google-maps-scraper-kit](https://github.com/Mahanaicoach/google-maps-scraper-kit)
- [MakeMyClip/editor](https://github.com/MakeMyClip/editor)
- [Meize0729/RSBuilding](https://github.com/Meize0729/RSBuilding)
- [mfahsold/montage-ai](https://github.com/mfahsold/montage-ai)
- [mhenry3164/twenty-crm-mcp-server](https://github.com/mhenry3164/twenty-crm-mcp-server)
- [MindPetal/sam-search](https://github.com/MindPetal/sam-search)
- [minimaxir/facebook-ad-library-scraper](https://github.com/minimaxir/facebook-ad-library-scraper)
- [MODSetter/SurfSense](https://github.com/MODSetter/SurfSense)
- [Mohcen56/ytb-research-skills](https://github.com/Mohcen56/ytb-research-skills)
- [monicahq/monica](https://github.com/monicahq/monica)
- [mutonby/openshorts](https://github.com/mutonby/openshorts)
- [NaufalRizqullah/opensource-clipping](https://github.com/NaufalRizqullah/opensource-clipping)
- [nityeshaga/claude-home-base](https://github.com/nityeshaga/claude-home-base)
- [obris-dev/openmagpie](https://github.com/obris-dev/openmagpie)
- [onvoyage-ai/gtm-engineer-skills](https://github.com/onvoyage-ai/gtm-engineer-skills)
- [opengeos/segment-geospatial](https://github.com/opengeos/segment-geospatial)
- [oxylabs/amazon-scraper](https://github.com/oxylabs/amazon-scraper)
- [PandiaWeb/builtwith-wappalyzer-alternatives](https://github.com/PandiaWeb/builtwith-wappalyzer-alternatives)
- [pandich93/youtube-niche-finder](https://github.com/pandich93/youtube-niche-finder)
- [passivebot/facebook-marketplace-scraper](https://github.com/passivebot/facebook-marketplace-scraper)
- [philipperemy/amazon-reviews-scraper](https://github.com/philipperemy/amazon-reviews-scraper)
- [philshem/gmaps_popular_times_scraper](https://github.com/philshem/gmaps_popular_times_scraper)
- [pipecat-ai/pipecat](https://github.com/pipecat-ai/pipecat)
- [pipeworx-io/mcp-sbir](https://github.com/pipeworx-io/mcp-sbir)
- [pretorin-ai/govbizops](https://github.com/pretorin-ai/govbizops)
- [ronak-create/FableCut](https://github.com/ronak-create/FableCut)
- [Rumeasiyan/roomsmith](https://github.com/Rumeasiyan/roomsmith)
- [run-llama/notebookllama](https://github.com/run-llama/notebookllama)
- [Scognamiglio1969/radar-intelligence](https://github.com/Scognamiglio1969/radar-intelligence)
- [sdr-enthusiasts/docker-adsb-ultrafeeder](https://github.com/sdr-enthusiasts/docker-adsb-ultrafeeder)
- [siegblink/interior-designer-ai](https://github.com/siegblink/interior-designer-ai)
- [souzatharsis/podcastfy](https://github.com/souzatharsis/podcastfy)
- [SysAdminDoc/OpenCut](https://github.com/SysAdminDoc/OpenCut)
- [tavily-ai/meeting-prep-agent](https://github.com/tavily-ai/meeting-prep-agent)
- [techwithtim/Price-Tracking-Web-Scraper](https://github.com/techwithtim/Price-Tracking-Web-Scraper)
- [theaiautomators/insights-lm-public](https://github.com/theaiautomators/insights-lm-public)
- [TubeLabHQ/youtube-research-skills](https://github.com/TubeLabHQ/youtube-research-skills)
- [twentyhq/twenty](https://github.com/twentyhq/twenty)
- [userisaziz/google-maps-leads-scraper](https://github.com/userisaziz/google-maps-leads-scraper)
- [VladUZH/harken](https://github.com/VladUZH/harken)
- [wiedehopf/readsb](https://github.com/wiedehopf/readsb)
- [wiedehopf/tar1090](https://github.com/wiedehopf/tar1090)
- [WyattBlue/auto-editor](https://github.com/WyattBlue/auto-editor)
- [yacine-benbaccar/Pool-Detection](https://github.com/yacine-benbaccar/Pool-Detection)
- [yaojingang/GEOInflow](https://github.com/yaojingang/GEOInflow)
- [yaojingang/GEORank](https://github.com/yaojingang/GEORank)
- [Zafer-Liu/Data-Analysis-Agent](https://github.com/Zafer-Liu/Data-Analysis-Agent)
- [zarif3624/gtm-skills](https://github.com/zarif3624/gtm-skills)
- [ZeroPointRepo/youtube-skills](https://github.com/ZeroPointRepo/youtube-skills)

### Web, research and video sources (122)

- [1of10 (outlier scores on every YouTube video)](https://1of10.com/blog/1of10-chrome-extension/)
- [1of10](https://1of10.com/features/homepage-outliers)
- [Top 12 AI room planners](https://3dcloud.com/top-ai-room-planners-review/)
- [ADWERK VoC for Meta ads](https://adwerk.ai/en/use-cases/voice-of-customer)
- [RB2B stops identifying visitors in Germany (Nov 2026)](https://affectgroup.com/blog/rb2b-stops-website-visitor-identification-in-germany/)
- [Clay valued at US$7.1bn (Nov 2026)](https://aimagazine.com/news/clay-ai-go-to-market-data-platform-valued-at-us-7-1bn) †
- [Best AI Grant Tools for Startups (2026)](https://aitoolsbakery.com/blog/best-ai-grant-tools-for-startups/)
- [Rundown University — daily agents that find local businesses without websites and send mockups](https://app.therundown.ai/community/posts/b43d7401-0ef4-4db4-8b23-e719965e17d2)
- [Online reviews predict long-term stock returns (arXiv 1905.03189)](https://arxiv.org/abs/1905.03189)
- [GEO: Generative Engine Optimization (Aggarwal et al., KDD 2024)](https://arxiv.org/abs/2311.09735)
- [BidProwl police auction ranking (premiums 0–16.5%)](https://bidprowl.com/guides/best-police-auction-sites)
- [Bingle: AI LinkedIn outreach tools compared](https://bingle.dev/blog/best-ai-linkedin-outreach-tools)
- [NotebookLM flashcards and quizzes (Google, Nov 2025)](https://blog.google/technology/google-labs/notebooklm-app-quizzes-flashcards/)
- [Creadar: TikTok trend tools 2026](https://creadar.io/blog/tiktok-trend-tools/)
- [Cutline](https://cutline.co/)
- [DEV: Reddit research alternatives](https://dev.to/wubingwx/gummysearch-shut-down-here-are-the-reddit-research-alternatives-for-indie-hackers-2akc)
- [Google Places BusinessStatus](https://developers.google.com/maps/documentation/places/android-sdk/reference/com/google/android/libraries/places/api/model/Place.BusinessStatus)
- [9 best gamification platforms for loyalty (2026)](https://flarie.com/insights/best-gamification-platforms-loyalty-programs)
- [GavelGap GovDeals statistics (217,502 sold auctions)](https://gavelgap.com/govdeals-statistics/)
- [Jumper](https://getjumper.io/ai-agents/premiere-pro)
- [PropertyRoom vs GovDeals](https://govauctions.app/compare/propertyroom-vs-govdeals)
- [Top 7 tools (2026)](https://govconreviews.com/blog/top-7-tools-for-finding-federal-contract-opportunities)
- [Gowling WLG on online prize competitions (2026)](https://gowlingwlg.com/en/insights-resources/articles/2026/online-prize-competitions)
- [Granted AI (SBIR writer)](https://grantedai.com/for/sbir)
- [Graphite Note](https://graphite-note.com/no-code-machine-learning-pricing/)
- [Helikon (past-award search incl. STTR university partners)](https://helikonlabs.com/help/search-past-sbir-and-sttr-awards)
- [Is LinkedIn automation allowed?](https://heymark.ai/en/guides/is-linkedin-automation-allowed/)
- [DealFlipAI](https://intelligenttools.co/tools/dealflipai) †
- [Text Search (New) returning only OPERATIONAL](https://issuetracker.google.com/issues/471492279)
- [long-video instructional editing (NeurIPS 2026)](https://jalammar.github.io/neurips_2026/p/151911/)
- [PLOS One: AI vs human coaching goal attainment](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0270255)
- [LearnPath: course from YouTube with quizzes and branching](https://learnwithpath.com/blog/how-learnpath-works-from-topic-to-learning-path)
- [Chinese e-commerce negative reviews and returns (2025)](https://link.springer.com/article/10.1186/s40854-024-00746-9)
- [Learning Guide mode explained](https://mefmobile.org/notebooklm-learning-guide-mode-how-tutor-prompts-and-quizzes-work/)
- [memoryindex DDR5 tracker](https://memoryindex.io/ddr5-price)
- [Hermes Agent: build AI websites you can sell](https://moelueker.com/blog/hermes-agent-ai-websites-for-local-businesses)
- [NavGen](https://navgen.io/)
- [NBound: Best GEO Software 2026](https://nboundmarketing.com/research/ai-visibility/best-geo-software/)
- [Peec AI vs Profound](https://nboundmarketing.com/research/ai-visibility/peec-ai-vs-profound/)
- [Neighborhood Lead Agency satellite targeting](https://nlagrowth.com/services/ai-satellite-targeting)
- [Jin (2023) tone of product reviews and firm fundamentals](https://onlinelibrary.wiley.com/doi/10.1111/jbfa.12680) †
- [Outpost Alerts (Marketplace tools)](https://outpostalerts.com/blog/best-facebook-marketplace-tools)
- [PostHog Workflows (behaviour-triggered email)](https://posthog.com/docs/workflows/email)
- [PostHog Workflows](https://posthog.com/workflows)
- [Prisync (competitor price data, now exposed to AI assistants)](https://prisync.com/pricing-data-for-ai/)
- [PromptEarly](https://promptearly.ai/)
- [Prospy: GummySearch alternatives](https://prospy.io/blog/gummysearch-alternatives)
- [ResearchGrants.ai SBIR tool](https://researchgrants.ai/sbir-sttr-grant-writing-tool)
- [RipClip comparison](https://ripclip.org/twitch-clip-makers-compared)
- [River: win/loss for small sales teams](https://rivereditor.com/blogs/ai-win-loss-analysis-small-sales-teams)
- [Room AI interior-design model benchmark (Dec 2026)](https://roomai.com/models)
- [Claygent explained (Nov 2026)](https://runcockpit.co/blog/claygent/)
- [SAM·AI](https://samai.dsm.promo/)
- [SamSearch](https://samsearch.co/federal-contract-search)
- [How Airbnb hacked Craigslist (Second Order Labs)](https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth) †
- [SitePitch (find businesses without websites, deploy demo sites)](https://sitepitch.live/lead-generation-for-web-agencies)
- [Solvimize (SMB decision tools)](https://solvimize.com/)
- [Strategy Breakdowns](https://strategybreakdowns.com/p/airbnb-users-autopilot)
- [StreamClipping AI](https://streamclipping.ai/)
- [Superdots: AI win/loss tools for SMB teams](https://superdots.sh/blog/ai-win-loss-analysis-tools/) †
- [Google Earth imagery updates](https://support.google.com/earth/community-guide/259934888/google-earth-imagery-updates-and-historical-imagery?hl=en)
- [FTC bans two data brokers from selling sensitive location data (Dec 2024)](https://techcrunch.com/2024/12/03/ftc-bans-two-data-brokers-from-collecting-and-selling-americans-sensitive-location-data/)
- [TechStackMap: best technographic tools](https://techstackmap.com/blog/best-technographic-data-tools)
- [LADD and PIA explained](https://thetailsniffer.com/guides/aircraft-privacy-ladd-pia)
- [uBuyFirst — PC RAM arbitrage](https://ubuyfirst.com/pc-ram-arbitrage/)
- [Vendoo vs List Perfectly vs Crosslist (2026)](https://underpricedai.com/blog/vendoo-vs-list-perfectly-vs-crosslist)
- [Clay Account Research Agents](https://university.clay.com/docs/account-research-agents)
- [veridive: guest-booking research](https://veridive.com/use-cases/podcast-guest-booking-research)
- [Auk: 7 AI clipping tools compared](https://www.auk.video/alternatives/best-ai-clipping-tools)
- [AutopilotAI](https://www.autopilotai.dev/)
- [CBC on skill-testing questions](https://www.cbc.ca/news/canada/edmonton/why-do-canadian-contests-require-a-skill-testing-question-1.7084888)
- [Clay Account Agents](https://www.clay.com/account-agents)
- [Crossbeam (ecosystem intelligence, MCP)](https://www.crossbeam.com/what-is-crossbeam/crossbeam-mcp)
- [Crossbeam ecosystem intelligence](https://www.crossbeam.com/what-is-crossbeam/ecosystem-intelligence)
- [Draimo: write an NSF SBIR Phase I proposal with AI (Oct 2026)](https://www.draimo.com/blog/write-an-nsf-sbir-proposal-with-ai)
- [FAA ADS-B Privacy (PIA)](https://www.faa.gov/air_traffic/technology/equipadsb/privacy) †
- [AI voice disclosure in UK/US/EU/Canada](https://www.gend.co/blog/ai-voice-agent-disclosure-rules-uk-us-canada)
- [GovDash](https://www.govdash.com/)
- [GovDash (capture-to-proposal platform, public API + MCP since Dec 2026)](https://www.govdash.com/blog/introducing-the-govdash-api-and-mcp-server)
- [GovTender](https://www.govtender.us/)
- [price-intelligence alternatives](https://www.inferse.com/platforms/price-intelligence/alternatives/)
- [BuiltWith vs HG Insights](https://www.itechguides.com/compare/builtwith-vs-hg-insights/)
- [Sweetspot vs GovDash](https://www.itechguides.com/compare/sweetspot-vs-govdash/)
- [LinkedIn restrictions explained (Dec 2026)](https://www.joinvalley.co/blog/linkedin-account-restricted-2026)
- [Landbase: automated lead nurturing tools (2026)](https://www.landbase.com/blog/best-tools-automated-lead-nurturing)
- [How RB2B works](https://www.leadpipe.com/blog/how-does-rb2b-work/)
- [LinkedOut — AI referral agent](https://www.linkedout.co.in/)
- [Best AI for interior design 2026 (7 tools tested)](https://www.meltflexai.com/blog/best-ai-interior-design-tools-compared)
- [Nearmap Property AI](https://www.nearmap.com/artificial-intelligence)
- [Nearmap](https://www.nearmap.com/property-intelligence)
- [pcprice.watch RAM prices](https://www.pcprice.watch/ram-prices)
- [Podzay (guest matching & booking)](https://www.podzay.com/)
- [PremiereCopilot MCP](https://www.premierecopilot.com/en/mcp)
- [r/SaaS: 'Reddit lead gen tools (including mine) are all lying to you'](https://www.reddit.com/r/SaaS/comments/1qg2f5n/im_pivoting_my_saas_after_realizing_reddit_lead/) †
- [Retell AI — State AI disclosure laws for voice agents (Dec 2026)](https://www.retellai.com/blog/state-ai-disclosure-laws-voice-agents)
- [SBIR.gov API](https://www.sbir.gov/api)
- [SBIR.gov Data Resources & Awards API](https://www.sbir.gov/data-resources)
- ['The customer knows best: The investment value of consumer opinions' (J. Financial Economics, 2018)](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266) †
- [meta-analysis: sentiment–return effects are exaggerated](https://www.sciencedirect.com/science/article/pii/S1057521923002892) †
- [Single Grain: ad-copy skill that scores ads](https://www.singlegrain.com/ai-skills/ai-ad-copy-generator-skill/) †
- [Snitcher: GDPR stance of 6 vendors](https://www.snitcher.com/blog/gdpr-compliant-visitor-identification-tools)
- [Sprites: ad ideas from Amazon reviews](https://www.sprites.ai/templates/amazon-bestseller-ad-idea-generator)
- [ElevenCreative review](https://www.stork.ai/en/elevencreative-by-elevenlabs)
- [Superflip: economics of AI arbitrage](https://www.superflip.ai/resources/ai-arbitrage-economics)
- [Sybill: AI for win-loss analysis](https://www.sybill.ai/blogs/how-to-use-ai-for-win-loss-analysis)
- [RCT comparing human and AI chatbot coaching (HRDI 2026)](https://www.tandfonline.com/doi/full/10.1080/13678868.2026.2633990) †
- [Black Rifle Coffee closing stores as losses mount](https://www.thestreet.com/restaurants/black-rifle-coffee-company-closing-stores-as-losses-mount) †
- [Ironstone](https://www.toolify.ai/tool/ironstone) †
- [Voice-of-Customer Miner skill](https://www.uplifted.ai/skills/voice-of-customer-miner)
- [Everygen AI — How To Actually Make Money AI Clipping](https://www.youtube.com/watch?v=_8qFChfsENQ) †
- [Joanna Wiebe on voice-of-customer copy (CXL)](https://www.youtube.com/watch?v=0sq978kp3DQ)
- [ViewStats — How To Use Outliers To Go Viral](https://www.youtube.com/watch?v=AeZf01wNNks)
- [I Taught AI to Edit Videos in My Style](https://www.youtube.com/watch?v=BvNljlKxnTI)
- [I Fully Automated My Video Editing Using Claude Code](https://www.youtube.com/watch?v=HzXD4GVqXwM)
- [Claude Code + Premiere Pro MCP: full setup](https://www.youtube.com/watch?v=Iub_0TPMW9s)
- [I Tracked Every Corporate Jet to Predict Mergers (LosingLoonies, Nov 2026)](https://www.youtube.com/watch?v=ojHJRMPvOSU) †
- [I Tried GTA 6 Clipping With Claude Code. I Made $0.](https://www.youtube.com/watch?v=QXI07FJ3Nqo) †
- [Ahrefs — AI SEO course (AEO in 86 minutes)](https://www.youtube.com/watch?v=uza9GX0E2mw)
- [CodingEntrepreneurs — AI-assisted Reddit scraping pipeline](https://www.youtube.com/watch?v=XI-iP-qk_Vk) †
- [Lead Gen Jay — scrape Google Maps leads with Claude Code](https://www.youtube.com/watch?v=Zseu9D-7clg)
- [outlier finder comparison](https://ytdiscovery.com/blog/youtube-outlier-finder-tools-compared)
- [Zapier personal CRM automations](https://zapier.com/automations/personal-productivity/personal-crm)

### Inputs
- `/workspace/angus-sewell/export/Angus_Sewell_Methods_Report.md` (29-video report; method descriptions and legal/ethical flags)
- `/workspace/angus-sewell/all.md` (transcripts)
