from helpers import *

M = {}

M[21] = dict(
    slug="closed-business-lead-list",
    cls="ClosedBusinessLeadListTool",
    risk="medium",
    tags=["sales", "local", "advertising"],
    inputs=[
        I(
            "closed_business",
            "dict",
            "The business that closed: {name, category, address, closed_date, source_url}.",
        ),
        I(
            "nearby_competitors",
            "list",
            "Nearby businesses in the same category: [{name, address, distance_m, website}].",
            False,
            [],
        ),
        I("your_service", "str", "What you sell them (e.g. local ad campaigns)."),
    ],
    steps=[
        G(
            "competitors",
            "Collect nearby same-category businesses.",
            "nearby_competitors",
            "Google Places API Nearby Search (official, within its terms); not Maps scraping",
        ),
        A(
            "closest",
            "Rank competitors by distance.",
            "rank_by",
            source="competitors",
            key="distance_m",
            descending=False,
        ),
        L(
            "pitch",
            "Write a timely, honest pitch.",
            """
Closed business: {{closed_business}}
Closest competitors: {{closest}}
Our service: {{your_service}}
For the top 5, write a short pitch: the closure creates displaced customers nearby; offer a local campaign (e.g. radius targeting on mainstream ad platforms using their aggregated audiences). Do not promise to target 'every phone that was inside' the closed store. Include who we are and how to opt out.""",
        ),
    ],
    caveats=[
        "Clever trigger-based sales idea.",
        "'Every phone that was inside last month' relies on data brokers; location data is increasingly restricted and privacy-sensitive.",
        "Scraping Google Maps breaks its terms; use the official Places API.",
    ],
    warnings=[
        "Use only platform-native, aggregated ad targeting. No device-level location data purchases."
    ],
    compliance=[
        C(
            "location-privacy",
            "notice",
            "Offer only aggregated, platform-native geotargeting; never buy device-level location histories.",
            False,
        )
    ],
    excluded=["Scraping Google Maps", "Buying or using device-level location data on individuals"],
    example={
        "closed_business": {
            "name": "Example Coffee (King St)",
            "category": "cafe",
            "address": "100 King St W",
            "closed_date": "2026-11-20",
            "source_url": "https://example.com/news",
        },
        "nearby_competitors": [
            {"name": "Bean There", "address": "120 King St W", "distance_m": 150},
            {"name": "Daily Grind", "address": "300 Queen St", "distance_m": 600},
        ],
        "your_service": "Local paid-social campaigns for cafes",
    },
)

M[22] = dict(
    slug="decision-outcome-engine",
    cls="DecisionOutcomeEngineTool",
    risk="low",
    tags=["operations", "analytics", "sales"],
    inputs=[
        I(
            "decisions",
            "list",
            "Past decisions: [{id, category, context, price, outcome, notes}] where outcome is win/loss.",
            False,
            [],
        ),
        I("new_situation", "str", "The decision you face now."),
        I(
            "min_sample",
            "int",
            "Minimum decisions per category before trusting a pattern.",
            False,
            10,
        ),
    ],
    steps=[
        G("log", "Load the decision log.", "decisions", "Your CRM, quoting tool or a spreadsheet"),
        A(
            "rates",
            "Win rate by category.",
            "win_rate",
            source="log",
            group_key="category",
            outcome_key="outcome",
        ),
        L(
            "advice",
            "Use similar past decisions to guide the new one.",
            """
Decision log: {{log}}
Win rates: {{rates}}
New situation: {{new_situation}}
Find the most similar past decisions, say what they suggest, and how confident to be. Warn about small samples (<{{min_sample}}) and survivorship bias (lost deals are often under-recorded).""",
        ),
    ],
    caveats=[
        "Practical, low-risk habit close to basic win/loss analysis.",
        "Needs enough past decisions to see patterns.",
        "Survivorship bias is a risk.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "new_situation": "Quote a 2,400 sq ft roof replacement for a repeat customer",
        "min_sample": 10,
        "decisions": [
            {"id": 1, "category": "roof-repeat", "price": 14000, "outcome": "win"},
            {"id": 2, "category": "roof-repeat", "price": 16500, "outcome": "loss"},
            {"id": 3, "category": "roof-new", "price": 15000, "outcome": "win"},
        ],
    },
)

M[23] = dict(
    slug="angry-crowd-market-research",
    cls="AngryCrowdMarketResearchTool",
    risk="high",
    tags=["market-research", "brand"],
    inputs=[
        I("market", "str", "The product category."),
        I(
            "posts",
            "list",
            "Public posts showing frustration and 'what do I buy instead': [{text, source_url}].",
            False,
            [],
        ),
        I(
            "influencer_equity_planned",
            "bool",
            "Do you plan to give influencers equity or paid deals?",
            False,
            False,
        ),
        I(
            "disclosure_plan",
            "bool",
            "If yes: will every endorsement be clearly disclosed?",
            False,
            False,
        ),
    ],
    steps=[
        G(
            "complaints",
            "Collect public complaints and substitution questions.",
            "posts",
            "Public forums and reviews read by hand or via official APIs",
        ),
        A("themes", "Find repeated unmet needs.", "keyword_frequency", source="complaints"),
        L(
            "unmet_needs",
            "Translate anger into unmet product needs.",
            """
Posts: {{complaints}}
Repeated terms: {{themes}}
Market: {{market}}
List the unmet needs behind the frustration (quality, values, price, service), with quotes. Separate durable needs from short-lived outrage. Assess how fragile a brand built mainly on outrage would be, and how easy a white-label product is to copy.""",
        ),
        L(
            "positioning",
            "Position on the need, not the outrage.",
            """
Unmet needs: {{unmet_needs}}
Write a positioning statement and differentiators based on product quality and values customers hold, not attacks on a group. Influencer equity planned: {{influencer_equity_planned}}; disclosure plan: {{disclosure_plan}}. If influencers are paid or hold equity, list disclosure duties (Ad Standards in Canada, FTC in the US) and securities considerations for issuing equity.""",
        ),
    ],
    caveats=[
        "Spotting unmet demand from anger is valid market research.",
        "A brand built mainly on outrage is fragile and polarising.",
        "White-label products are easy to copy.",
        "Giving influencers equity has legal and disclosure duties.",
    ],
    warnings=[
        "RISKY in the original form. This tool is limited to market research and honest positioning: no outrage campaigns, no undisclosed endorsements."
    ],
    compliance=[
        C(
            "endorsement-disclosure",
            "attestation",
            "Paid or equity-holding influencers must clearly disclose the relationship.",
            field="disclosure_plan",
            when={"influencer_equity_planned": True},
        )
    ],
    excluded=[
        "Rage-bait or harassment campaigns",
        "Undisclosed influencer endorsements",
        "Astroturfed outrage",
    ],
    example={
        "market": "Outdoor apparel",
        "influencer_equity_planned": False,
        "posts": [
            {
                "text": "Their jackets used to last ten years, now the zipper breaks in one season. What do I buy instead?",
                "source_url": "https://example.com/t/1",
            },
            {
                "text": "Looking for a jacket brand that still repairs zippers for free",
                "source_url": "https://example.com/t/2",
            },
        ],
    },
)

M[24] = dict(
    slug="celebrity-guest-pitch",
    cls="CelebrityGuestPitchTool",
    risk="low",
    tags=["podcast", "outreach", "pr"],
    inputs=[
        I("guest", "str", "Person you want to book."),
        I(
            "public_interviews",
            "list",
            "Public interviews/posts: [{text, source_url}] showing what they care about.",
            False,
            [],
        ),
        I("show", "str", "Your show/channel and audience."),
        I(
            "referral_reward",
            "str",
            "Optional thank-you for a warm intro (keep it modest).",
            False,
            "",
        ),
    ],
    steps=[
        G(
            "research",
            "Collect what the guest has said publicly.",
            "public_interviews",
            "Podcasts, interviews, posts",
        ),
        L(
            "interests",
            "Find what they want to do or talk about.",
            """
Public material: {{research}}
List 5 things {{guest}} has said they want to do, try or talk about, each with a source URL. Say 'not found' rather than guess.""",
        ),
        L(
            "pitch",
            "Write an episode pitch built around their interests.",
            """
Interests: {{interests}}
Show: {{show}}
Write a short pitch to {{guest}}'s team proposing an episode built around one of those interests, with logistics and why the audience fits. Then a short note for mutual contacts asking for an intro. Referral thank-you: {{referral_reward}} (keep it private and modest; public 'bounties' can look desperate and annoy the guest's team).""",
        ),
    ],
    caveats=[
        "The research-and-tailor part is excellent.",
        "Public bounties can look desperate and annoy the celebrity's team.",
        "The Steven Bartlett/Althoff origin story is unverified.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "guest": "Example Chef",
        "show": "Maker Talk podcast, 20k listeners into DIY and 3D printing",
        "public_interviews": [
            {
                "text": "I've always wanted to 3D print my own cookie cutters and moulds.",
                "source_url": "https://example.com/int1",
            }
        ],
    },
)

M[25] = dict(
    slug="review-tone-signal",
    cls="ReviewToneSignalTool",
    risk="medium",
    tags=["investing", "sentiment", "research"],
    inputs=[
        I("brand", "str", "Brand or company."),
        I(
            "review_scores",
            "list",
            "Periodic tone scores: [{period, score, n_reviews}] (score -1..1 or average stars).",
            False,
            [],
        ),
        I("reviews", "list", "Raw review text for tone scoring: [{period, text}].", False, []),
        I(
            "acknowledge_not_advice",
            "bool",
            "Confirm this is research, not investment advice.",
            True,
        ),
    ],
    steps=[
        G(
            "series",
            "Load the review-tone time series.",
            "review_scores",
            "Licensed review datasets or your own customers' reviews; scraping Amazon breaks its terms",
        ),
        A("tone_trend", "Compute the trend.", "trend", source="series", y_key="score"),
        L(
            "interpretation",
            "Interpret the trend carefully.",
            """
Brand: {{brand}}
Tone series: {{series}}
Trend: {{tone_trend}}
Explain what the trend may say about product quality or customer satisfaction, what to compare it with (company filings, returns data), and why it is not a trading signal: funds already use such data, backtests overfit, and academic findings are weaker than 'almost always'.""",
        ),
    ],
    caveats=[
        "Accurately sourced in the video, which is rare for him.",
        "Hedge funds already use review data; backtests overfit easily.",
        "Scraping Amazon breaks its terms; use licensed data or your own reviews.",
        "'Almost always' overstates the academic findings.",
    ],
    warnings=["Not financial advice."],
    compliance=[
        NFA,
        C(
            "ack-not-advice",
            "attestation",
            "Acknowledge this is research, not investment advice.",
            field="acknowledge_not_advice",
        ),
    ],
    excluded=["Automated trading", "Scraping Amazon"],
    example={
        "brand": "Example Brand",
        "acknowledge_not_advice": True,
        "review_scores": [
            {"period": "2026-Q1", "score": 0.42, "n_reviews": 310},
            {"period": "2026-Q2", "score": 0.35, "n_reviews": 295},
            {"period": "2026-Q3", "score": 0.21, "n_reviews": 330},
        ],
    },
)

M[26] = dict(
    slug="referral-outreach",
    cls="ReferralOutreachTool",
    risk="medium",
    tags=["career", "networking"],
    inputs=[
        I("target_role", "str", "Role you want."),
        I("target_companies", "list", "Companies you are aiming for."),
        I(
            "connections",
            "list",
            "Your connections export: [{name, company, title, connected_on, notes}].",
            False,
            [],
        ),
        I("your_background", "str", "Two or three lines about you."),
    ],
    steps=[
        G(
            "network",
            "Load your own connections export.",
            "connections",
            "LinkedIn 'Download your data' Connections.csv (your own data; no scraping)",
        ),
        A("at_targets", "Keep connections at target companies.", None),
        L(
            "archetypes",
            "Suggest a message style per contact.",
            """
Contacts at target companies: {{at_targets}}
For each, suggest which of four broad communication styles may fit (direct/results, friendly/relationship, analytical/detail, big-picture/ideas) based only on their title and notes, marked as a guess.""",
        ),
        L(
            "messages",
            "Draft personal referral requests to send yourself.",
            """
Styles: {{archetypes}}
Role: {{target_role}}; background: {{your_background}}
Draft one short, personal message per contact asking for advice or a referral, adapted to the suggested style. These are drafts to edit and send by hand, one at a time.""",
        ),
    ],
    caveats=[
        "Referrals are one of the best-supported job-search tactics.",
        "Mass automation or scraping LinkedIn can get your account restricted.",
        "Personality 'archetypes' are rough guesses; keep messages personal and send them yourself.",
    ],
    warnings=["Send messages manually; no bulk automation on LinkedIn."],
    compliance=[
        C(
            "manual-send",
            "notice",
            "Drafts only; send each message yourself. No automated LinkedIn messaging or scraping.",
            False,
        )
    ],
    excluded=["Automated LinkedIn messaging or scraping"],
    example={
        "target_role": "Embedded firmware engineer",
        "target_companies": ["Example Robotics"],
        "your_background": "SDR and firmware hobbyist, 3D printing, Python.",
        "connections": [
            {
                "name": "Sam Lee",
                "company": "Example Robotics",
                "title": "Engineering Manager",
                "notes": "met at hackathon",
            },
            {"name": "Ana Ruiz", "company": "Other Co", "title": "Recruiter"},
        ],
    },
    hook="""
    def analyze_at_targets(self, ctx):
        targets = {c.lower() for c in ctx.get("target_companies") or []}
        keep = [c for c in ctx.get("network") or [] if isinstance(c, dict)
                and str(c.get("company", "")).lower() in targets]
        return {"count": len(keep), "contacts": keep}
""",
)

M[27] = dict(
    slug="business-blindspot-coach",
    cls="BusinessBlindspotCoachTool",
    risk="medium",
    tags=["business", "analytics", "coaching"],
    inputs=[
        I("business_summary", "str", "What the business does and its goals."),
        I(
            "metrics",
            "dict",
            "Key numbers you choose to share (revenue, churn, CAC, margins...). Remove personal data first.",
            False,
            {},
        ),
        I("known_problems", "list", "Problems you already know about.", False, []),
        I(
            "data_redacted",
            "bool",
            "Confirm you removed customer personal data before sharing.",
            True,
        ),
    ],
    steps=[
        L(
            "blind_spots",
            "Audit for blind spots.",
            """
Business: {{business_summary}}
Metrics: {{metrics}}
Known problems: {{known_problems}}
List the 5 biggest likely blind spots, each with the metric that reveals it, and the question to ask next. Say where data is missing.""",
        ),
        L(
            "expert_playbooks",
            "Find how others solved similar problems.",
            """
Blind spots: {{blind_spots}}
For each, describe well-known approaches experts use (by type, e.g. cohort analysis, pricing tests), and what to read next by topic. Do not invent book titles, people or case studies.""",
        ),
        A(
            "accountability",
            "Weekly accountability checklist.",
            "checklist",
            title="Weekly review",
            items=[
                "Review the 3 key metrics",
                "One experiment shipped",
                "Blind-spot question answered",
                "Note what changed and why",
            ],
        ),
    ],
    caveats=[
        "Reasonable use of AI as an analyst.",
        "Not a substitute for a coach who holds you accountable.",
        "Sharing all business data with an AI raises privacy and security questions.",
    ],
    warnings=["Remove customer personal data before sending anything to an LLM provider."],
    compliance=[
        C(
            "redaction",
            "attestation",
            "Customer personal data must be removed before analysis.",
            field="data_redacted",
        )
    ],
    excluded=[],
    example={
        "business_summary": "Two-person 3D printing service selling custom multicolour parts online.",
        "data_redacted": True,
        "metrics": {
            "monthly_revenue": 4200,
            "repeat_customer_pct": 18,
            "avg_order": 65,
            "failed_print_rate_pct": 9,
        },
        "known_problems": ["Slow quoting"],
    },
)

M[28] = dict(
    slug="website-visitor-followup",
    cls="WebsiteVisitorFollowupTool",
    risk="high",
    tags=["marketing", "email", "analytics"],
    inputs=[
        I(
            "segments",
            "list",
            "Behaviour segments from your product analytics: [{segment, pages, events}].",
        ),
        I(
            "contacts",
            "list",
            "Known contacts who gave you their email: [{email, segment, consent, consent_date}] where consent is express or implied.",
            False,
            [],
        ),
        I(
            "sender",
            "dict",
            "Your identity for the footer: {name, business, mailing_address, unsubscribe_url}.",
        ),
        JUR,
    ],
    steps=[
        G(
            "visitor_segments",
            "Load behaviour segments (aggregated).",
            "segments",
            "Product analytics (e.g. PostHog) cohorts of identified, opted-in users",
        ),
        L(
            "segment_messages",
            "Draft one helpful follow-up per segment.",
            """
Segments: {{visitor_segments}}
Write one short, useful follow-up email per segment for contacts who opted in. Do not mention tracking details ('we saw you visit page X'). Include sender identification: {{sender}} and a working unsubscribe link.""",
        ),
        A("send_list", "Prepare the send list (consented contacts only).", None),
    ],
    caveats=[
        "Segmenting follow-ups for people who opted in is good practice.",
        "Emailing de-anonymised visitors is creepy and likely non-compliant under CASL or GDPR; not implemented.",
        "He says elsewhere he works with PostHog as a channel partner (paid relationship).",
    ],
    warnings=[
        "RISKY in the original form. Only contacts with express or implied consent are processed; anonymous visitors are never identified or emailed."
    ],
    compliance=[
        CASL("contacts"),
        C(
            "sender-id",
            "notice",
            "CASL requires sender identification, contact info and an unsubscribe mechanism in every message.",
            False,
        ),
    ],
    excluded=[
        "De-anonymising website visitors",
        "Emailing people who did not give consent",
        "Buying or enriching emails for anonymous visitors",
    ],
    example={
        "jurisdiction": "CA",
        "segments": [
            {"segment": "pricing-viewers", "pages": ["/pricing"], "events": ["viewed_pricing"]},
            {"segment": "docs-readers", "pages": ["/docs"]},
        ],
        "contacts": [
            {
                "email": "jane@example.com",
                "segment": "pricing-viewers",
                "consent": "express",
                "consent_date": "2026-10-01",
            }
        ],
        "sender": {
            "name": "Bobby",
            "business": "Example Prints",
            "mailing_address": "123 Example St, Toronto ON",
            "unsubscribe_url": "https://example.com/unsub",
        },
    },
    hook="""
    def analyze_send_list(self, ctx):
        rows = [c for c in ctx.get("contacts") or [] if isinstance(c, dict)
                and c.get("consent") in ("express", "implied")]
        return {"count": len(rows), "contacts": [{"email": c.get("email"), "segment": c.get("segment"),
                "consent": c.get("consent")} for c in rows],
                "note": "Implied consent under CASL generally expires (e.g. 2 years after a purchase); re-check dates."}
""",
)

M[29] = dict(
    slug="value-based-followup",
    cls="ValueBasedFollowupTool",
    risk="medium",
    tags=["sales", "crm", "email"],
    inputs=[
        I(
            "contacts",
            "list",
            "Quiet CRM contacts: [{name, email, interests, last_contact, consent}] (consent: express or implied).",
        ),
        I("new_content", "list", "New things worth sharing: [{title, url, topic}]."),
        I("max_per_contact_per_month", "int", "Frequency cap.", False, 2),
        JUR,
    ],
    steps=[
        G("crm", "Load quiet contacts.", "contacts", "Your CRM export"),
        G(
            "content",
            "Load new content.",
            "new_content",
            "Your blog, videos, case studies, listings",
        ),
        A("matches", "Rank contact-content matches.", None),
        L(
            "messages",
            "Draft value-first messages.",
            """
Matches: {{matches}}
For each match write a 2-3 sentence note that leads with the useful thing (not 'just checking in'), says why it fits them, and includes an easy opt-out line. Cap: {{max_per_contact_per_month}} per contact per month.""",
        ),
    ],
    caveats=[
        "Value-based nurture beats 'just checking in' (matches proven sales practice).",
        "Mind consent rules (CASL for Canadian contacts) and don't over-send.",
        "The source transcript was partly cut off, so method details are thin.",
    ],
    warnings=[
        "Only message contacts with express or implied consent; include identification and unsubscribe."
    ],
    compliance=[CASL("contacts")],
    excluded=["Messaging contacts without consent"],
    example={
        "jurisdiction": "CA",
        "max_per_contact_per_month": 2,
        "contacts": [
            {
                "name": "Priya",
                "email": "priya@example.com",
                "interests": ["multicolour printing"],
                "last_contact": "2026-06-01",
                "consent": "implied",
            }
        ],
        "new_content": [
            {
                "title": "How we print 4-colour logos without bleed",
                "url": "https://example.com/blog/4colour",
                "topic": "multicolour printing",
            }
        ],
    },
    hook="""
    def analyze_matches(self, ctx):
        out = []
        for c in ctx.get("crm") or []:
            if not isinstance(c, dict):
                continue
            interests = {str(i).lower() for i in c.get("interests") or []}
            scored = []
            for item in ctx.get("content") or []:
                topic = str(item.get("topic", "")).lower() if isinstance(item, dict) else ""
                score = sum(1 for i in interests if i and (i in topic or topic in i))
                if score:
                    scored.append({"content": item, "relevance": score})
            scored.sort(key=lambda s: s["relevance"], reverse=True)
            if scored:
                out.append({"contact": c.get("name"), "email": c.get("email"), "best": scored[:2]})
        return {"matches": out, "unmatched_contacts": len(ctx.get("crm") or []) - len(out)}
""",
)
