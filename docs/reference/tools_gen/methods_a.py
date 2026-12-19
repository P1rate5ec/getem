from helpers import *

M = {}

M[1] = dict(
    slug="sbir-award-research",
    cls="SbirAwardResearchTool",
    risk="low",
    tags=["funding", "grants", "research"],
    inputs=[
        I(
            "project_summary",
            "str",
            "Plain description of your R&D project and the problem it solves.",
        ),
        I(
            "topic_keywords",
            "list",
            "Keywords to search past awards with, e.g. ['battery recycling'].",
        ),
        I(
            "past_awards",
            "list",
            "Past award records you exported (title, abstract, agency, year, amount).",
            False,
            [],
        ),
        I("applicant_country", "str", "Where your company is owned and based.", False, "CA"),
        JUR,
    ],
    steps=[
        G(
            "awards",
            "Collect past funded awards on your topic.",
            "past_awards",
            "SBIR.gov award search export (CSV/JSON) or api.www.sbir.gov public API",
        ),
        A(
            "award_terms",
            "Find the recurring language in funded abstracts.",
            "keyword_frequency",
            source="awards",
            text_key="abstract",
        ),
        L(
            "eligibility",
            "Check who can apply and suggest programmes that fit your country.",
            """
Applicant country: {{applicant_country}}
Project: {{project_summary}}

1. State plainly whether this applicant can apply to US SBIR/STTR (it requires a US-owned, US-based small business; answer 'unknown' if ownership is unclear).
2. If the applicant is Canadian, list Canadian alternatives to check, such as NRC IRAP and the SR&ED tax credit, and say what to confirm on each official site.
3. List eligibility questions the applicant must answer before writing anything.
Do not quote dollar amounts or deadlines unless they appear in the input.""",
        ),
        L(
            "pattern_brief",
            "Turn funded-award patterns into an honest proposal outline.",
            """
Funded award records:
{{awards}}

Most common terms and phrases in funded abstracts:
{{award_terms}}

Our project: {{project_summary}}

Write a proposal outline that:
- names the 3-5 themes reviewers funded most often (cite award titles from the records, never invent any);
- maps each theme to a real strength of our project, or marks it 'gap: needs real R&D work';
- covers technical innovation, team and commercial potential, which reviewers score;
- warns where copying phrasing would not substitute for an actual R&D plan.""",
        ),
    ],
    caveats=[
        "SBIR/STTR is US-only: the business must be US-owned and US-based. Canadians should look at NRC IRAP or SR&ED instead.",
        "Pattern-matching funded abstracts helps framing; it does not 'jailbreak' review. Reviewers score innovation, team and commercial potential.",
        "Funding odds are low; the video oversells them.",
    ],
    warnings=[],
    compliance=[
        C(
            "eligibility-notice",
            "notice",
            "Confirm eligibility on the official programme site before applying.",
            False,
        )
    ],
    excluded=["Fabricating results, team members or letters of support in an application"],
    example={
        "project_summary": "Low-cost sensor that detects early bearing failure in small wind turbines.",
        "topic_keywords": ["bearing failure", "vibration sensing", "wind turbine"],
        "past_awards": [
            {
                "title": "Vibration analytics for predictive maintenance",
                "abstract": "Phase I will validate a low-cost vibration sensing platform for predictive maintenance of rotating equipment with commercial potential in energy.",
                "agency": "DOE",
                "year": 2024,
            },
            {
                "title": "Edge AI bearing fault detection",
                "abstract": "We propose edge machine learning for bearing fault detection in wind turbines, reducing maintenance cost.",
                "agency": "NSF",
                "year": 2023,
            },
        ],
        "applicant_country": "CA",
        "jurisdiction": "CA",
    },
)

M[2] = dict(
    slug="jet-tracking-ma-signals",
    cls="JetTrackingMaSignalsTool",
    risk="medium",
    tags=["investing", "osint", "research"],
    inputs=[
        I(
            "watchlist",
            "list",
            "Companies to watch: [{company, ticker, hq_airport, known_tail_numbers}].",
        ),
        I(
            "flights",
            "list",
            "Public flight records you collected: [{tail, from, to, date}].",
            False,
            [],
        ),
        I(
            "acknowledge_not_advice",
            "bool",
            "Confirm you understand this is research, not trading advice.",
            True,
        ),
    ],
    steps=[
        G(
            "flight_log",
            "Collect public flight records for the watchlist.",
            "flights",
            "Public ADS-B aggregators (e.g. ADS-B Exchange) or your own receiver; respect each site's terms",
        ),
        A(
            "unusual_routes",
            "Rank destinations by how often they appear.",
            "rank_by",
            source="flight_log",
            key="count",
        ),
        L(
            "hypotheses",
            "Turn unusual trips into testable hypotheses, with false-positive reasons.",
            """
Watchlist: {{watchlist}}
Flight records: {{flight_log}}

For each unusual destination, write:
- hypothesis (e.g. possible deal talks with a company headquartered nearby), clearly labelled as speculation;
- at least three innocent explanations (maintenance, customer visit, vacation, charter, conference);
- what public confirmation would look like (press release, filing) and where to check it.
State that tail numbers can be blocked or hidden (e.g. LADD/PIA programmes) and that funds already buy this data, so any edge is small.""",
        ),
    ],
    caveats=[
        "Signals like this are already bought and priced in by funds; retail edge is weak.",
        "Owners can block or mask tail numbers, so data has gaps.",
        "Public flight data is legal to read; trading on material non-public information from insiders is not.",
        "Expect many false positives.",
    ],
    warnings=["Not financial advice. Treat outputs as hobby research, not trade signals."],
    compliance=[
        NFA,
        C(
            "ack-not-advice",
            "attestation",
            "You must acknowledge this is not trading advice.",
            field="acknowledge_not_advice",
        ),
    ],
    excluded=[
        "Automated trading or prediction-market order placement",
        "Using non-public insider information",
        "Tracking private individuals' personal movements",
    ],
    example={
        "watchlist": [
            {
                "company": "Example Corp",
                "ticker": "EXMP",
                "hq_airport": "KSJC",
                "known_tail_numbers": ["N123EX"],
            }
        ],
        "flights": [
            {"tail": "N123EX", "from": "KSJC", "to": "KBED", "date": "2026-11-02", "count": 3},
            {"tail": "N123EX", "from": "KSJC", "to": "KLAS", "date": "2026-11-10", "count": 1},
        ],
        "acknowledge_not_advice": True,
    },
)

M[3] = dict(
    slug="government-bid-arbitrage",
    cls="GovernmentBidArbitrageTool",
    risk="medium",
    tags=["procurement", "b2g", "sales"],
    inputs=[
        I(
            "opportunities",
            "list",
            "Open bids you exported: [{id, title, agency, quantity, due_date, set_aside, description}].",
            False,
            [],
        ),
        I(
            "supplier_quotes",
            "list",
            "Quotes you received: [{opportunity_id, supplier, unit_cost, lead_time_days, payment_terms}].",
            False,
            [],
        ),
        I(
            "target_markup_pct",
            "float",
            "Markup you plan to add on top of supplier cost.",
            False,
            15.0,
        ),
        I(
            "registered_on_portal",
            "bool",
            "Are you registered on the procurement portal (SAM.gov / CanadaBuys)?",
            False,
            False,
        ),
        JUR,
    ],
    steps=[
        G(
            "bids",
            "Collect open opportunities.",
            "opportunities",
            "SAM.gov Contract Opportunities API (US) or CanadaBuys tender notices (Canada)",
        ),
        G(
            "quotes",
            "Collect supplier quotes.",
            "supplier_quotes",
            "Quotes from distributors you contact openly as a reseller",
        ),
        L(
            "feasibility",
            "Check each bid's real requirements and delivery risk.",
            """
Opportunities: {{bids}}
Supplier quotes: {{quotes}}
Registered on portal: {{registered_on_portal}}. Jurisdiction: {{jurisdiction}}.
Target markup: {{target_markup_pct}}%.

For each opportunity give: eligibility blockers (registration, set-asides, citizenship/ownership rules, Buy American/trade agreement limits), delivery and quality risk, cash-flow gap (government pays late; assume you pay the supplier first unless terms are confirmed in writing), and a go / no-go with reasons. Never assume net-60 terms from a new supplier.""",
        ),
        L(
            "checklist",
            "Produce the admin checklist the video calls 'the bullshit'.",
            """
Write a practical checklist for winning and delivering one small government order in {{jurisdiction}}: registration steps, required certifications, how to read the solicitation, pricing sheet, delivery proof, invoicing system, and payment timing. Keep it short and mark items to verify on the official portal.""",
        ),
    ],
    caveats=[
        "Registration, compliance, delivery risk, slow payment and thin margins are the actual business.",
        "Net-60 terms from a new supplier are unlikely; plan for cash-flow gaps.",
        "SAM.gov is US federal; most non-US firms cannot bid. Canadians should look at CanadaBuys.",
        "The idea is borrowed (he says so); many resellers already compete on these bids.",
    ],
    warnings=[
        "Check eligibility rules before quoting; misrepresenting size or ownership status on a bid is fraud."
    ],
    compliance=[
        C(
            "no-misrepresentation",
            "notice",
            "Never misrepresent business size, ownership or origin of goods on a bid.",
            False,
        )
    ],
    excluded=["Misrepresenting set-aside status or country of origin"],
    example={
        "opportunities": [
            {
                "id": "W123",
                "title": "Office chairs (40)",
                "agency": "Example Agency",
                "quantity": 40,
                "due_date": "2027-01-15",
                "set_aside": "Small business",
                "description": "Ergonomic chairs, delivery within 30 days.",
            }
        ],
        "supplier_quotes": [
            {
                "opportunity_id": "W123",
                "supplier": "Chair Wholesale Inc",
                "unit_cost": 180,
                "lead_time_days": 21,
                "payment_terms": "prepay",
            }
        ],
        "target_markup_pct": 15.0,
        "registered_on_portal": False,
        "jurisdiction": "CA",
    },
)

M[4] = dict(
    slug="dying-app-replacement",
    cls="DyingAppReplacementTool",
    risk="low",
    tags=["product", "startup", "research"],
    inputs=[
        I("product_name", "str", "The declining or shutting-down product you want to replace."),
        I(
            "shutdown_evidence",
            "list",
            "Public evidence it is dying: announcements, news links, status pages.",
            False,
            [],
        ),
        I(
            "community_posts",
            "list",
            "User complaints/requests you collected: [{text, source_url}].",
            False,
            [],
        ),
        I("your_strengths", "str", "What you can realistically build or offer.", False, ""),
    ],
    steps=[
        G(
            "evidence",
            "Collect evidence the product is in decline.",
            "shutdown_evidence",
            "Official announcements, news, app-store rank history",
        ),
        G(
            "posts",
            "Collect what its users say they need.",
            "community_posts",
            "Public forum/subreddit threads read by hand or via official APIs",
        ),
        A(
            "pain_terms",
            "Find the most repeated needs and complaints.",
            "keyword_frequency",
            source="posts",
        ),
        L(
            "feature_map",
            "List the must-have features and the switching blockers.",
            """
Product being replaced: {{product_name}}
Evidence of decline: {{evidence}}
User posts: {{posts}}
Repeated terms: {{pain_terms}}

Output:
1. Must-have features users will not switch without (quote the posts that show it).
2. Switching blockers (data export, habits, integrations) and an 'easy switch-over' plan (importer, migration guide).
3. Who else is chasing these users and what they already offer (say 'unknown' if not in the input).
4. Timing risk: how sure is the shutdown, and what happens if it does not happen.""",
        ),
        L(
            "launch_plan",
            "Draft an honest launch plan.",
            """
Using the feature map:
{{feature_map}}
Our strengths: {{your_strengths}}

Write a 30-day plan to reach former {{product_name}} users honestly: a migration page, an importer, posting only where community rules allow self-promotion (check each community's rules first), and disclosing that you are the maker whenever you mention your product.""",
        ),
    ],
    caveats=[
        "Shutdown timing is hard to predict.",
        "Big rivals chase the same users (Monarch had years of product work before Mint closed).",
        "Promoting in another product's community can break its rules; disclose you are the maker.",
    ],
    warnings=[],
    compliance=[
        C(
            "community-rules",
            "notice",
            "Read and follow each community's self-promotion rules; always disclose you are the maker.",
            False,
        )
    ],
    excluded=["Posting as a fake 'happy switcher' or undisclosed founder"],
    example={
        "product_name": "ExampleBudget (shutting down March 2027)",
        "shutdown_evidence": ["https://example.com/blog/sunset"],
        "community_posts": [
            {
                "text": "I need bank sync and CSV export before it shuts down",
                "source_url": "https://example.com/forum/1",
            },
            {
                "text": "What replaces the budget categories and bank sync?",
                "source_url": "https://example.com/forum/2",
            },
        ],
        "your_strengths": "Fast web app development, CSV import",
    },
)

M[5] = dict(
    slug="company-lingo-research",
    cls="CompanyLingoResearchTool",
    risk="medium",
    tags=["sales", "b2b", "research"],
    inputs=[
        I("company", "str", "Target company."),
        I("team", "str", "Team or function you want to sell to.", False, ""),
        I(
            "public_documents",
            "list",
            "Public text you collected: job posts, docs, engineering blogs, talks, filings: [{text, source_url}].",
            False,
            [],
        ),
        I("your_offer", "str", "What you sell, in one or two sentences."),
    ],
    steps=[
        G(
            "docs",
            "Collect the company's public writing.",
            "public_documents",
            "Job postings, public docs, engineering blog, conference talks, annual reports",
        ),
        A(
            "lingo",
            "Extract the terms and phrases the team uses.",
            "keyword_frequency",
            source="docs",
            top=30,
        ),
        L(
            "glossary",
            "Build a glossary of their internal vocabulary.",
            """
Company: {{company}}, team: {{team}}
Public documents: {{docs}}
Frequent terms/phrases: {{lingo}}

Build a glossary: term -> what it seems to mean -> source URL. Mark anything inferred as 'inferred'. List the team's stated priorities and problems in their own words.""",
        ),
        L(
            "pitch",
            "Write an honest, tailored outreach message.",
            """
Glossary and priorities: {{glossary}}
Our offer: {{your_offer}}

Write a short, honest outreach note to the {{team}} team at {{company}} that uses their vocabulary correctly, names one specific problem they publicly describe, and says who we are and why we are writing. Do not use deliberate mistakes, false pretexts or pretend familiarity.""",
        ),
    ],
    caveats=[
        "Mirroring a customer's language is standard, effective sales practice.",
        "The video's 'say it wrong on purpose so they correct you' trick is manipulative and is not implemented.",
        "Pumping junior staff for internal information can damage your reputation.",
    ],
    warnings=[
        "Use public material and honest outreach only. No pretexting or social-engineering tactics."
    ],
    compliance=[
        C(
            "honest-outreach",
            "notice",
            "Outreach must identify you and your purpose; no pretexts or deliberate errors to elicit information.",
            False,
        )
    ],
    excluded=[
        "'Wrong on purpose' elicitation tactics",
        "Pretexting or social engineering employees for internal information",
    ],
    example={
        "company": "Example Logistics",
        "team": "Fleet operations",
        "your_offer": "Route-planning software for regional delivery fleets.",
        "public_documents": [
            {
                "text": "Our fleet ops team owns dwell time reduction and first-attempt delivery rate across the lane network.",
                "source_url": "https://example.com/careers/123",
            },
            {
                "text": "We cut dwell time at cross-docks by re-sequencing lane assignments.",
                "source_url": "https://example.com/blog/dwell",
            },
        ],
    },
)

M[6] = dict(
    slug="ai-search-visibility",
    cls="AiSearchVisibilityTool",
    risk="medium",
    tags=["marketing", "seo", "geo"],
    inputs=[
        I("product", "str", "Your product and category."),
        I("competitors", "list", "Competitors buyers compare you with.", False, []),
        I(
            "buyer_questions",
            "list",
            "Questions buyers ask AI assistants, e.g. 'best free form builder'.",
        ),
        I(
            "ai_answers",
            "list",
            "Answers you captured from AI assistants: [{assistant, question, answer, cited_urls}].",
            False,
            [],
        ),
        I("honest_differentiators", "list", "Verifiable facts about how you differ.", False, []),
    ],
    steps=[
        G(
            "answers",
            "Collect what AI assistants currently say.",
            "ai_answers",
            "Ask each assistant by hand and save the answer and cited URLs",
        ),
        L(
            "gap_analysis",
            "Find where you are missing and which sources the assistants cite.",
            """
Product: {{product}}; competitors: {{competitors}}
Buyer questions: {{buyer_questions}}
Captured AI answers: {{answers}}

For each question: is {{product}} mentioned? Which URLs/sources are cited? What kind of page (comparison, review, docs, forum thread) gets cited? List the gaps.""",
        ),
        L(
            "content_plan",
            "Plan honest pages and community participation.",
            """
Gaps: {{gap_analysis}}
Verifiable differentiators: {{honest_differentiators}}

Propose: (1) honest comparison pages ({{product}} vs each competitor) with fair, checkable claims; (2) docs/FAQ pages that answer the buyer questions directly; (3) how to take part in real communities as a disclosed representative. Every claim must be checkable; flag any claim that needs a source.""",
        ),
    ],
    caveats=[
        "The honest half (comparison pages, a real community) is good advice.",
        "Fake Reddit threads or sock-puppet accounts break platform rules and consumer-protection law; not implemented.",
        "The Tally figure in the video comes from a signup survey, so it is self-reported.",
    ],
    warnings=[
        "Honest pages and disclosed participation only. No fake accounts, threads or reviews."
    ],
    compliance=[
        C(
            "disclosed-participation",
            "notice",
            "Always disclose your affiliation when you mention your product in communities.",
            False,
        )
    ],
    excluded=["Creating fake Reddit threads, accounts, upvotes or reviews"],
    example={
        "product": "ExampleForms (online form builder)",
        "competitors": ["Typeform", "Google Forms"],
        "buyer_questions": ["What is the best free form builder?", "Typeform alternatives"],
        "ai_answers": [
            {
                "assistant": "ChatGPT",
                "question": "What is the best free form builder?",
                "answer": "Google Forms, Typeform, Tally...",
                "cited_urls": ["https://example.com/review"],
            }
        ],
        "honest_differentiators": ["Unlimited free responses", "EU data hosting"],
    },
)

M[7] = dict(
    slug="outlier-clip-analysis",
    cls="OutlierClipAnalysisTool",
    risk="medium",
    tags=["content", "video", "analytics"],
    inputs=[
        I(
            "clips",
            "list",
            "Clip metrics you exported: [{channel, title, url, views, posted, duration_s}].",
            False,
            [],
        ),
        I(
            "outlier_threshold",
            "float",
            "Flag clips with views at least this many times their channel's median.",
            False,
            3.0,
        ),
        I(
            "rights_confirmed",
            "bool",
            "Confirm you have rights/permission (e.g. an official clipping campaign) for any footage you will edit.",
            False,
            False,
        ),
    ],
    steps=[
        G(
            "clip_data",
            "Collect clip performance data.",
            "clips",
            "Platform analytics exports or official APIs (YouTube Data API)",
        ),
        A(
            "outliers",
            "Find clips that beat their channel median.",
            "outlier_ratio",
            source="clip_data",
            value_key="views",
            group_key="channel",
            threshold="$outlier_threshold",
        ),
        L(
            "pattern_notes",
            "Describe the editing patterns of the outliers.",
            """
Outlier clips: {{outliers}}

For each outlier, list what can be checked from the title/duration/metadata: hook type, length, topic, caption style. Then write a reusable 'editing pattern' guide of 5-8 rules. Mark guesses as guesses; you cannot see the footage.""",
        ),
        L(
            "economics",
            "Check whether the clipping maths works.",
            """
Assume a payout rate the user must confirm (the video cites about US$1.50 per 1,000 views). Using the outliers {{outliers}}, estimate what volume of views is needed to earn a meaningful monthly income, and list costs (editing time, tools). Rights confirmed: {{rights_confirmed}}. If false, state that the footage cannot be monetised without permission.""",
        ),
    ],
    caveats=[
        "Outlier analysis is a smart way to learn what works.",
        "Matching clips back to hours of source footage is hard to automate.",
        "Footage belongs to the streamer or publisher; paid campaigns grant rights, random clipping does not.",
        "At about US$1.50 per 1,000 views the money only works at large volume.",
    ],
    warnings=["Only edit and post footage you have rights to."],
    compliance=[
        C(
            "rights-notice",
            "notice",
            "Clip only footage you have permission to use (official campaigns or licensed).",
            False,
        )
    ],
    excluded=["Downloading or reposting footage without permission"],
    example={
        "clips": [
            {"channel": "StreamerA", "title": "Clip 1", "views": 12000, "duration_s": 31},
            {"channel": "StreamerA", "title": "Clip 2", "views": 9000, "duration_s": 45},
            {"channel": "StreamerA", "title": "Insane comeback", "views": 210000, "duration_s": 28},
            {"channel": "StreamerA", "title": "Clip 4", "views": 11000, "duration_s": 52},
        ],
        "outlier_threshold": 3.0,
        "rights_confirmed": True,
    },
)

M[8] = dict(
    slug="local-business-site-outreach",
    cls="LocalBusinessSiteOutreachTool",
    risk="medium",
    tags=["agency", "local-business", "sales"],
    inputs=[
        I("niche", "str", "Business type, e.g. 'HVAC'."),
        I("area", "str", "City or region."),
        I(
            "businesses",
            "list",
            "Businesses you found: [{name, address, website, rating, reviews}].",
            False,
            [],
        ),
        I("channel", "str", "Outreach channel.", False, "postcard", ["postcard", "email", "phone"]),
        JUR,
    ],
    steps=[
        G(
            "prospects",
            "Collect local businesses with weak or no websites.",
            "businesses",
            "Google Places API (official) or local directories; do not scrape Maps",
        ),
        A(
            "no_site",
            "Keep businesses with no website listed.",
            "filter_records",
            source="prospects",
            key="website",
            equals="",
        ),
        L(
            "site_brief",
            "Draft a one-page site brief per prospect from public facts only.",
            """
Prospects without a website: {{no_site}}
Niche: {{niche}}, area: {{area}}

For each, write a short site outline (services, service area, call-to-action) using only facts in the input. Mark anything to confirm with the owner.""",
        ),
        L(
            "outreach",
            "Draft a compliant first contact.",
            """
Channel: {{channel}}. Jurisdiction: {{jurisdiction}}.
Write one short first-contact message offering the draft site, with your real business name, address and a clear opt-out line. If channel is email and jurisdiction is CA, note that CASL applies to unsolicited commercial email and suggest a postcard or a phone call instead unless the address is conspicuously published for business inquiries and the message relates to their business role.""",
        ),
    ],
    caveats=[
        "The income claim is unverified.",
        "Cold-pitching pre-built sites has low conversion.",
        "Postcards sidestep email anti-spam rules; in Canada CASL covers electronic messages.",
    ],
    warnings=[
        "Unsolicited commercial email to Canadians is restricted by CASL; prefer mail or a phone call."
    ],
    compliance=[
        C(
            "no-casl-email",
            "forbidden_choice",
            "Cold commercial email to Canadian businesses risks CASL; use postcard or phone.",
            field="channel",
            values=["email"],
            when={"jurisdiction": "CA"},
        )
    ],
    excluded=["Scraping Google Maps", "Bulk cold email without consent"],
    example={
        "niche": "HVAC",
        "area": "Hamilton, ON",
        "channel": "postcard",
        "jurisdiction": "CA",
        "businesses": [
            {
                "name": "Example Heating",
                "address": "1 Main St",
                "website": "",
                "rating": 4.7,
                "reviews": 38,
            },
            {
                "name": "Cool Air Co",
                "address": "2 King St",
                "website": "https://coolair.example",
                "rating": 4.2,
                "reviews": 12,
            },
        ],
    },
)

M[9] = dict(
    slug="interior-layout-planner",
    cls="InteriorLayoutPlannerTool",
    risk="low",
    tags=["home", "design"],
    inputs=[
        I(
            "room",
            "dict",
            "Room dimensions in cm: {name, length_cm, width_cm, height_cm, doors, windows}.",
        ),
        I("inspiration", "list", "Descriptions or links of ~10 rooms you like.", False, []),
        I("budget", "float", "Total budget.", False, None),
        I("must_keep", "list", "Furniture you already own and will keep, with sizes.", False, []),
    ],
    steps=[
        G(
            "refs",
            "Collect your inspiration rooms.",
            "inspiration",
            "Your saved images or Pinterest boards, described in text",
        ),
        L(
            "taste_profile",
            "Summarise the common style across your inspiration.",
            """
Inspiration: {{refs}}
Describe the shared style: palette, materials, furniture shapes, lighting, density. List 5 rules that define this taste.""",
        ),
        L(
            "layouts",
            "Propose 2-3 layouts that fit the measured room.",
            """
Room: {{room}}
Keep: {{must_keep}}
Taste rules: {{taste_profile}}
Propose 2-3 layouts with furniture sizes in cm and clearances (walkways about 90 cm). Check that everything fits the room dimensions and door swings; flag anything that does not fit.""",
        ),
        L(
            "shopping_list",
            "Build a shopping list within budget.",
            """
Layouts: {{layouts}}
Budget: {{budget}}
List items with target dimensions and a price range per item; do not invent specific product prices or stock. Note to measure before buying.""",
        ),
    ],
    caveats=[
        "The original video is a paid ad for ElevenCreative and the contest has ended.",
        "AI mock-ups can get scale and fit wrong; measure before you buy.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "room": {
            "name": "Living room",
            "length_cm": 480,
            "width_cm": 360,
            "height_cm": 250,
            "doors": 1,
            "windows": 2,
        },
        "inspiration": [
            "Warm minimalist, oak floors, linen sofa, black metal lamps",
            "Japandi with low furniture and plants",
        ],
        "budget": 3000.0,
        "must_keep": [{"item": "bookshelf", "w_cm": 80, "d_cm": 30}],
    },
)

M[10] = dict(
    slug="competitor-price-research",
    cls="CompetitorPriceResearchTool",
    risk="high",
    tags=["pricing", "competitive-intel"],
    inputs=[
        I("service", "str", "The service you price, e.g. 'residential gutter cleaning'."),
        I("area", "str", "Market area."),
        I(
            "public_prices",
            "list",
            "Prices from public sources: [{competitor, price, tier, source_url, date}].",
            False,
            [],
        ),
        I("own_price", "float", "Your current price.", False, None),
        I(
            "method",
            "str",
            "How prices were collected.",
            False,
            "public_listings",
            ["public_listings", "quote_form_identified", "human_mystery_shopper_disclosed_later"],
        ),
        I(
            "caller_identifies_self",
            "bool",
            "Confirm anyone contacting competitors states who they are (or uses public channels only).",
            True,
        ),
    ],
    steps=[
        G(
            "prices",
            "Collect competitor prices from public sources.",
            "public_prices",
            "Competitor websites, published price lists, directories, quote forms you submit as yourself",
        ),
        A(
            "tiers",
            "Compute the market's price range and your position.",
            "price_tiers",
            source="prices",
            price_key="price",
        ),
        L(
            "positioning",
            "Recommend tiered pricing.",
            """
Price data: {{prices}}
Summary: {{tiers}}
Our price: {{own_price}}

Recommend good/better/best tiers for {{service}} in {{area}}. Explain why, noting that 'avoid the middle' is a heuristic, not a rule. Mark gaps where data is thin.""",
        ),
    ],
    caveats=[
        "The goal (know the market price) is fine.",
        "The video's method, automated AI calls posing as a customer, is deceptive, legally grey (AI-voice and robocall rules) and wastes competitors' staff time. Not implemented.",
        "Use public price lists, quote forms submitted as yourself, or a human mystery shopper.",
        "'Avoid the middle' is a heuristic, not a law.",
    ],
    warnings=[
        "RISKY in the original form. This tool only supports public data and identified contact. No automated or AI-voice calls posing as customers."
    ],
    compliance=[
        C(
            "identify-self",
            "attestation",
            "Anyone contacting competitors must identify themselves, or use public sources only.",
            field="caller_identifies_self",
        )
    ],
    excluded=[
        "Automated AI voice calls to competitors",
        "Posing as a customer or impersonating anyone",
        "Call scripts that hide that the caller is an AI",
    ],
    example={
        "service": "Residential gutter cleaning",
        "area": "Ottawa, ON",
        "own_price": 189.0,
        "method": "public_listings",
        "caller_identifies_self": True,
        "public_prices": [
            {
                "competitor": "A",
                "price": 149,
                "tier": "basic",
                "source_url": "https://a.example/pricing",
                "date": "2026-12-01",
            },
            {
                "competitor": "B",
                "price": 199,
                "source_url": "https://b.example",
                "date": "2026-12-01",
            },
            {
                "competitor": "C",
                "price": 249,
                "source_url": "https://c.example",
                "date": "2026-12-02",
            },
        ],
    },
)
