from helpers import *

M = {}

M[11] = dict(
    slug="police-auction-arbitrage",
    cls="PoliceAuctionArbitrageTool",
    risk="medium",
    tags=["resale", "auctions"],
    inputs=[
        I(
            "demand_items",
            "list",
            "What sells locally: [{item, sold_price, days_to_sell, source_url}].",
            False,
            [],
        ),
        I(
            "auction_lots",
            "list",
            "Auction lots: [{lot, item, buy_price, condition, fixed_costs}] (buy_price = your max bid).",
            False,
            [],
        ),
        I(
            "buyer_premium_pct",
            "float",
            "Auction buyer's premium (the video's site charges 16.5%).",
            False,
            16.5,
        ),
        I("selling_fee_pct", "float", "Marketplace/payment fees when you resell.", False, 5.0),
        I(
            "sales_tax_pct",
            "float",
            "Sales tax on the hammer price plus premium (e.g. 13 for Ontario HST).",
            False,
            13.0,
        ),
        I("min_roi_pct", "float", "Skip lots below this return.", False, 30.0),
    ],
    steps=[
        G(
            "demand",
            "Collect what actually sells nearby, with sold prices.",
            "demand_items",
            "Sold listings you record by hand from Marketplace/Kijiji/eBay sold search; no bots or burner accounts",
        ),
        G(
            "lots",
            "Collect matching auction lots.",
            "auction_lots",
            "Police/municipal surplus auction sites (e.g. PropertyRoom, GCSurplus in Canada)",
        ),
        A(
            "margins",
            "Compute all-in cost and profit per lot.",
            "margin",
            source="lots",
            buy_key="buy_price",
            sell_key="sell_price",
            fee_pct="$selling_fee_pct",
            premium_pct="$buyer_premium_pct",
            tax_pct="$sales_tax_pct",
            min_roi_pct="$min_roi_pct",
        ),
        L(
            "bid_plan",
            "Set maximum bids and risks.",
            """
Demand evidence: {{demand}}
Margin table: {{margins}}

For each passing lot, recommend a max bid, list condition risks (untested, missing parts, stolen-goods checks), shipping/pickup costs and how fast it is likely to sell. Drop lots with no demand evidence.""",
        ),
    ],
    caveats=[
        "'Demand first, then supply' is sound resale practice.",
        "Margins shrink fast after the buyer's premium (16.5% on the site cited), tax, shipping and platform fees.",
        "Condition is uncertain; items are often sold as-is.",
        "The video's burner-account advice is not implemented.",
    ],
    warnings=["Use your real accounts; burner accounts break marketplace terms."],
    compliance=[
        C(
            "platform-terms",
            "notice",
            "Collect marketplace data by hand or via official tools; no burner accounts or bots.",
            False,
        )
    ],
    excluded=[
        "Burner or multiple marketplace accounts",
        "Automated scraping of Facebook Marketplace",
    ],
    example={
        "demand_items": [{"item": "DeWalt 20V drill kit", "sold_price": 140, "days_to_sell": 3}],
        "auction_lots": [
            {
                "lot": "A12",
                "item": "DeWalt 20V drill kit",
                "buy_price": 60,
                "sell_price": 140,
                "condition": "used",
                "fixed_costs": 10,
            },
            {
                "lot": "A13",
                "item": "Bike",
                "buy_price": 120,
                "sell_price": 150,
                "condition": "unknown",
                "fixed_costs": 20,
            },
        ],
        "buyer_premium_pct": 16.5,
        "selling_fee_pct": 5.0,
        "sales_tax_pct": 13.0,
        "min_roi_pct": 30.0,
    },
)

M[12] = dict(
    slug="aerial-driveway-direct-mail",
    cls="AerialDrivewayDirectMailTool",
    risk="medium",
    tags=["local-services", "direct-mail"],
    inputs=[
        I("service_area", "str", "Neighbourhoods or postal codes you serve."),
        I(
            "candidates",
            "list",
            "Properties you reviewed: [{address, imagery_date_old, imagery_date_new, stain_score, notes}].",
            False,
            [],
        ),
        I("min_stain_score", "float", "Minimum 0-10 score to include.", False, 6.0),
        I(
            "own_job_photos",
            "bool",
            "Do you have before/after photos of your own past jobs?",
            False,
            True,
        ),
    ],
    steps=[
        G(
            "properties",
            "Collect properties with visible driveway staining.",
            "candidates",
            "Licensed aerial imagery (e.g. Google Static Maps under its terms, Nearmap) reviewed by a person or model",
        ),
        A(
            "targets",
            "Keep properties above the stain threshold.",
            "filter_records",
            source="properties",
            key="stain_score",
            min="$min_stain_score",
        ),
        L(
            "imagery_check",
            "Flag unreliable detections.",
            """
Targets: {{targets}}
For each, flag issues: imagery older than 12 months, shadows, parked cars, tree cover. Recommend which to drop.""",
        ),
        L(
            "postcard",
            "Draft a respectful postcard.",
            """
Service area: {{service_area}}. Own job photos available: {{own_job_photos}}.
Write postcard copy offering driveway cleaning. Use before/after photos of OUR OWN past jobs, not aerial photos of the recipient's home. Include business name, phone and a line to opt out of future mail.""",
        ),
    ],
    caveats=[
        "Imagery is often stale; shadows and cars hide driveways.",
        "Mailing someone an aerial photo of their home is creepy; use your own job photos.",
        "A plain neighbourhood mail-drop may convert just as well.",
    ],
    warnings=[
        "Respect imagery licence terms; do not put aerial photos of a recipient's home on the mailer."
    ],
    compliance=[
        C(
            "imagery-licence",
            "notice",
            "Use imagery only under its licence terms; Canada Post neighbourhood mail is a simple alternative.",
            False,
        )
    ],
    excluded=["Printing aerial images of the recipient's home on mailers"],
    example={
        "service_area": "Kanata, ON",
        "min_stain_score": 6.0,
        "own_job_photos": True,
        "candidates": [
            {
                "address": "10 Example Cres",
                "imagery_date_old": "2023-06",
                "imagery_date_new": "2025-07",
                "stain_score": 8,
            },
            {"address": "12 Example Cres", "imagery_date_new": "2025-07", "stain_score": 3},
        ],
    },
)

M[13] = dict(
    slug="fact-mining-ad-copy",
    cls="FactMiningAdCopyTool",
    risk="low",
    tags=["copywriting", "marketing"],
    inputs=[
        I("product", "str", "Product or service."),
        I(
            "source_texts",
            "list",
            "Transcripts, reviews, founder interviews, specs: [{text, source_url}].",
            False,
            [],
        ),
        I("audience", "str", "Who the ad is for.", False, ""),
    ],
    steps=[
        G(
            "texts",
            "Collect raw material about the product.",
            "source_texts",
            "Customer reviews, sales-call transcripts, founder interviews, spec sheets",
        ),
        L(
            "facts",
            "Extract true-but-surprising facts with their source.",
            """
Material: {{texts}}
Extract up to 15 facts about {{product}} that are specific, surprising and verifiable. For each: fact, exact source quote, source URL, how to prove it. Exclude opinions and anything you cannot trace to the material.""",
            json=False,
        ),
        L(
            "ads",
            "Write ads around the strongest facts.",
            """
Facts: {{facts}}
Audience: {{audience}}
Write 5 short ads, each built on one fact (Ogilvy-style: specific claims beat adjectives). Note the proof needed for each claim before it runs.""",
        ),
    ],
    caveats=[
        "Strong, low-risk method that matches long-standing copywriting practice.",
        "Claims must be true and provable (Competition Act in Canada, FTC in the US).",
        "Creativity still matters; facts alone do not make the ad.",
    ],
    warnings=[],
    compliance=[
        C("substantiation", "notice", "Every ad claim needs proof on file before it runs.", False)
    ],
    excluded=[],
    example={
        "product": "Example Coffee Grinder",
        "audience": "home espresso beginners",
        "source_texts": [
            {
                "text": "Review: it grinds 18 g in 9 seconds and I measured retention under 0.1 g.",
                "source_url": "https://example.com/r1",
            },
            {
                "text": "Founder: the burrs are made in the same factory as our commercial line.",
                "source_url": "https://example.com/i1",
            },
        ],
    },
)

M[14] = dict(
    slug="platform-piggyback-growth",
    cls="PlatformPiggybackGrowthTool",
    risk="medium",
    tags=["growth", "marketing"],
    inputs=[
        I("product", "str", "What you offer."),
        I(
            "platforms",
            "list",
            "Places your customers already gather: [{platform, audience_size, rules_url, notes}].",
        ),
        I("customer_goal", "str", "What those customers are trying to get done."),
    ],
    steps=[
        G(
            "venues",
            "Collect platforms and their rules.",
            "platforms",
            "Each platform's terms, API docs and community rules",
        ),
        L(
            "value_ideas",
            "Find ways to give value on each platform within its rules.",
            """
Product: {{product}}; customer goal: {{customer_goal}}
Platforms: {{venues}}
For each platform: what users want there, an idea that helps them get it while pointing to {{product}} (e.g. a cross-posting tool, a useful free resource), and what its terms/API allow. Flag anything that would need mass DMs, scraping or automation the rules forbid.""",
        ),
        L(
            "plan",
            "Rank ideas and plan a test.",
            """
Ideas: {{value_ideas}}
Rank by expected reach x rule-safety x effort. Plan a two-week test for the top one with a success metric.""",
        ),
    ],
    caveats=[
        "Based on a real, studied case (Airbnb's Craigslist cross-posting).",
        "Platforms police this harder today (APIs, terms of service).",
        "Mass DMs get flagged as spam; the best version gives real value on the platform.",
    ],
    warnings=["Use official APIs and stay within each platform's terms; no mass unsolicited DMs."],
    compliance=[
        C(
            "platform-terms",
            "notice",
            "Stay within platform terms; no unsolicited mass messaging.",
            False,
        )
    ],
    excluded=["Mass unsolicited DMs", "Scraping contact details from platforms"],
    example={
        "product": "ExampleRentals booking site",
        "customer_goal": "rent out a cottage for summer weekends",
        "platforms": [
            {
                "platform": "Kijiji",
                "audience_size": "large",
                "rules_url": "https://www.kijiji.ca/",
                "notes": "cottage rental listings",
            },
            {
                "platform": "Facebook groups",
                "audience_size": "medium",
                "notes": "local cottage owner groups",
            },
        ],
    },
)

M[15] = dict(
    slug="partner-ecosystem-targeting",
    cls="PartnerEcosystemTargetingTool",
    risk="low",
    tags=["b2b", "partnerships", "sales"],
    inputs=[
        I("your_product", "str", "Your product."),
        I("platforms", "list", "Platforms your buyers use (e.g. Shopify, HubSpot, Salesforce)."),
        I(
            "partner_directories",
            "list",
            "Partner/marketplace listings you collected: [{platform, partner, category, url}].",
            False,
            [],
        ),
        I(
            "technographics",
            "list",
            "Companies known to use those platforms: [{company, platform, size}].",
            False,
            [],
        ),
    ],
    steps=[
        G(
            "partners",
            "Collect certified partners and app-marketplace listings.",
            "partner_directories",
            "Official partner directories and app marketplaces",
        ),
        G(
            "accounts",
            "Collect companies using the platforms.",
            "technographics",
            "Technographic data providers (BuiltWith, etc.) used under their terms",
        ),
        L(
            "ecosystem_map",
            "Map who could co-sell or integrate with you.",
            """
Product: {{your_product}}
Platforms: {{platforms}}
Partners: {{partners}}
Accounts using the platforms: {{accounts}}
Output: best integration to build first, 5 partner types to approach and the value for them, and target account segments. Be explicit about the effort to become a credible partner (certification, integration quality, support).""",
        ),
    ],
    caveats=[
        "Proven B2B playbook.",
        "Becoming a credible partner takes real effort.",
        "The video's aside about Jensen Huang's personal life is unsupported and is ignored.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "your_product": "Example returns-management app",
        "platforms": ["Shopify"],
        "partner_directories": [
            {
                "platform": "Shopify",
                "partner": "Example Agency",
                "category": "Plus partner",
                "url": "https://www.shopify.com/partners/directory",
            }
        ],
        "technographics": [
            {"company": "Example Apparel", "platform": "Shopify Plus", "size": "50-200"}
        ],
    },
)

M[16] = dict(
    slug="video-edit-taste-book",
    cls="VideoEditTasteBookTool",
    risk="low",
    tags=["video", "editing", "ai"],
    inputs=[
        I(
            "reference_videos",
            "list",
            "Videos whose editing you admire: [{url, notes, cut_rate_per_min, caption_style, music}].",
        ),
        I("your_footage", "str", "What you are editing (type, length).", False, ""),
        I("editor", "str", "Your editing software.", False, "Premiere Pro"),
    ],
    steps=[
        G(
            "refs",
            "Collect breakdowns of reference edits.",
            "reference_videos",
            "Your own shot-by-shot notes on each reference",
        ),
        L(
            "taste_book",
            "Write a style guide (the 'taste book').",
            """
References: {{refs}}
Write a taste book: pacing (cuts per minute), hook structure, b-roll rules, captions, sound design, colour, what to never do. Each rule cites the reference(s) it came from.""",
        ),
        L(
            "edit_instructions",
            "Turn the taste book into editor instructions.",
            """
Taste book: {{taste_book}}
Footage: {{your_footage}}; editor: {{editor}}
Write step-by-step edit instructions an assistant or automation could follow (markers, cut list rules, caption presets). Note what still needs a human taste check.""",
        ),
    ],
    caveats=[
        "Using reference edits as a style guide matches how human editors learn.",
        "AI cannot replace taste (he says so too).",
        "The setup (AI driving Premiere) is more technical than shown.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "reference_videos": [
            {
                "url": "https://example.com/v1",
                "notes": "fast jump cuts, big captions, no music under talking",
                "cut_rate_per_min": 28,
                "caption_style": "bold yellow",
            }
        ],
        "your_footage": "10-minute talking-head about 3D printing",
        "editor": "Premiere Pro",
    },
)

M[17] = dict(
    slug="mastery-learning-curriculum",
    cls="MasteryLearningCurriculumTool",
    risk="low",
    tags=["learning", "education"],
    inputs=[
        I("saved_items", "list", "Saved posts/videos/notes: [{title, text}].", False, []),
        I("goal", "str", "What you want to be able to do."),
        I("hours_per_week", "float", "Study time available.", False, 5.0),
        I("pass_mark_pct", "int", "Quiz score needed before moving on.", False, 80),
    ],
    steps=[
        G(
            "saved",
            "Collect your saved material.",
            "saved_items",
            "Your saved Instagram/TikTok/YouTube items, bookmarks, notes",
        ),
        A(
            "themes",
            "Find the most common topics.",
            "keyword_frequency",
            source="saved",
            text_key="text",
        ),
        L(
            "skills",
            "Cluster into 2-3 core skills and find gaps.",
            """
Goal: {{goal}}
Saved material: {{saved}}
Common terms: {{themes}}
Group the material into 2-3 core skills. For each skill, list gaps the clips do not cover and suggest deeper sources to add (books, courses, documentation) by type; do not invent titles.""",
        ),
        L(
            "curriculum",
            "Build a mastery-learning plan with quizzes.",
            """
Skills: {{skills}}
Hours per week: {{hours_per_week}}; pass mark: {{pass_mark_pct}}%.
Write a week-by-week plan. For each unit: objective, practice task, a 5-question quiz with answers, and the rule: do not move on until you score {{pass_mark_pct}}%. Remind the learner to check AI-generated quiz answers against the source.""",
        ),
    ],
    caveats=[
        "Mastery learning (Bloom) is a sound principle; his 'it's about discipline' point is right.",
        "Social clips are a shallow source; add books or courses.",
        "Quizzes generated from your own sources still need checking.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "goal": "Design and print multi-colour functional parts on a Bambu X1",
        "hours_per_week": 4.0,
        "pass_mark_pct": 80,
        "saved_items": [
            {
                "title": "AMS colour tips",
                "text": "Use purge towers and flush volumes to avoid colour bleed in multicolour prints",
            },
            {
                "title": "Tolerances",
                "text": "Print-in-place hinges need 0.3 mm clearance on most printers",
            },
        ],
    },
)

M[18] = dict(
    slug="content-format-arbitrage",
    cls="ContentFormatArbitrageTool",
    risk="low",
    tags=["content", "analytics", "trends"],
    inputs=[
        I("niche", "str", "Your niche."),
        I(
            "videos",
            "list",
            "Videos from small accounts: [{account, format, views, posted_week}].",
            False,
            [],
        ),
        I(
            "format_stats",
            "list",
            "Or pre-computed stats: [{format, demand (median views), supply (posts per week)}].",
            False,
            [],
        ),
    ],
    steps=[
        G(
            "sample",
            "Collect recent videos and label their formats.",
            "videos",
            "Platform search/official APIs; label formats by hand with a fixed list",
        ),
        G(
            "stats",
            "Collect demand vs supply per format.",
            "format_stats",
            "Compute median views and posts/week per format from the sample",
        ),
        A(
            "gaps",
            "Rank formats by demand/supply gap.",
            "ratio_gap",
            source="stats",
            demand_key="demand",
            supply_key="supply",
        ),
        L(
            "recommendation",
            "Pick formats to test.",
            """
Niche: {{niche}}
Gap table: {{gaps}}
Recommend 2-3 under-supplied formats to test, with a 4-week test plan and a stop rule. Note that views are noisy, labels must be consistent, and gaps close quickly once others notice.""",
        ),
    ],
    caveats=[
        "Clear, actionable framework.",
        "Views are noisy and formats are hard to label consistently.",
        "The gap closes fast once others notice.",
    ],
    warnings=[],
    compliance=[],
    excluded=[],
    example={
        "niche": "3D printing",
        "format_stats": [
            {"format": "timelapse + voiceover", "demand": 42000, "supply": 30},
            {"format": "failed print autopsy", "demand": 38000, "supply": 6},
            {"format": "unboxing", "demand": 9000, "supply": 50},
        ],
    },
)

M[19] = dict(
    slug="gamified-loyalty-map",
    cls="GamifiedLoyaltyMapTool",
    risk="medium",
    tags=["loyalty", "marketing", "promotions"],
    inputs=[
        I("business", "str", "Your business."),
        I("pieces", "int", "How many map pieces/codes complete the map.", False, 5),
        I(
            "prize_type",
            "str",
            "Prize kind.",
            False,
            "free_gift",
            ["free_gift", "discount", "cash_or_prize_draw"],
        ),
        I(
            "no_purchase_entry",
            "bool",
            "Is there a free, no-purchase-necessary way to enter/collect?",
            False,
            False,
        ),
        I(
            "skill_testing_question",
            "bool",
            "Will winners answer a skill-testing question (required in Canada for prize draws)?",
            False,
            False,
        ),
        I(
            "official_rules_drafted",
            "bool",
            "Have official contest rules been drafted?",
            False,
            False,
        ),
        JUR,
    ],
    steps=[
        L(
            "mechanic",
            "Design the collect-to-win mechanic.",
            """
Business: {{business}}; pieces: {{pieces}}; prize type: {{prize_type}}.
Design the game: how codes are issued, how pieces unlock, the 'one piece away' reminder (only to customers who opted in to messages), rarity, and fraud controls.""",
        ),
        L(
            "legal_checklist",
            "List the legal requirements for this prize type.",
            """
Jurisdiction: {{jurisdiction}}; prize type: {{prize_type}}.
No-purchase entry: {{no_purchase_entry}}; skill-testing question: {{skill_testing_question}}; rules drafted: {{official_rules_drafted}}.
List what the official rules must cover (eligibility, odds, prize value, dates, how to enter without buying). For Canada note the Competition Act disclosure duties, the Criminal Code lottery rules (no-purchase entry + skill-testing question) and Quebec's extra rules. Recommend a lawyer review. Do not state law as certain.""",
        ),
        A(
            "launch_checklist",
            "Pre-launch checklist.",
            "checklist",
            title="Launch checklist",
            items=[
                "Official rules published",
                "No-purchase entry method live",
                "Skill-testing question for Canadian winners",
                "Quebec rules checked",
                "Reminder messages only to opted-in customers",
                "Prize fulfilment plan",
            ],
        ),
    ],
    caveats=[
        "Collect-to-win mechanics work.",
        "Prize games tied to purchases are regulated: usually a no-purchase-necessary entry and, in Canada, a skill-testing question.",
        "A small free gift (no chance element) is simpler.",
        "The video's 'leak a fake video' joke is not implemented.",
    ],
    warnings=[
        "Chance-based prizes tied to purchases need official rules, a no-purchase entry and (Canada) a skill-testing question."
    ],
    compliance=[
        C(
            "no-purchase-entry",
            "attestation",
            "Prize draws need a no-purchase-necessary entry.",
            field="no_purchase_entry",
            when={"prize_type": "cash_or_prize_draw"},
        ),
        C(
            "skill-testing-question",
            "attestation",
            "Canadian prize draws need a skill-testing question.",
            field="skill_testing_question",
            when={"prize_type": "cash_or_prize_draw", "jurisdiction": "CA"},
        ),
        C(
            "official-rules",
            "attestation",
            "Prize draws need published official rules.",
            field="official_rules_drafted",
            when={"prize_type": "cash_or_prize_draw"},
        ),
    ],
    excluded=[
        "Fake 'leaked' videos or other deceptive hype",
        "Messaging customers who did not opt in",
    ],
    example={
        "business": "Example Café",
        "pieces": 5,
        "prize_type": "free_gift",
        "jurisdiction": "CA",
    },
)

M[20] = dict(
    slug="ram-resale-arbitrage",
    cls="RamResaleArbitrageTool",
    risk="low",
    tags=["resale", "hardware"],
    inputs=[
        I(
            "lots",
            "list",
            "Bulk PC lots: [{lot, buy_price, machines, ram_gb_per_machine, ram_type, fixed_costs}].",
            False,
            [],
        ),
        I("ram_prices", "dict", "Resale price per module type, e.g. {'DDR4-16GB': 25}.", False, {}),
        I(
            "hours_per_machine",
            "float",
            "Labour to pull, test, wipe and list per machine.",
            False,
            0.5,
        ),
        I("hourly_value", "float", "What your time is worth per hour.", False, 25.0),
        I("selling_fee_pct", "float", "Marketplace fees.", False, 13.0),
    ],
    steps=[
        G(
            "bulk_lots",
            "Collect bulk office-PC sales.",
            "lots",
            "Government surplus (GCSurplus), liquidation auctions, IT asset disposal sellers",
        ),
        A("lot_values", "Estimate RAM value per lot.", None),
        L(
            "plan",
            "Decide which lots are worth it.",
            """
Lot economics: {{lot_values}}
For each lot: go/no-go, and remember leftover machines (no RAM), safe e-waste disposal, data-wiping duty for any drives, testing failures, and that RAM prices can fall fast.""",
        ),
    ],
    caveats=[
        "Real price signal.",
        "Labour (pulling, testing, listing, shipping), leftover machines, safe disposal and data wiping eat the margin.",
        "The window closes when prices fall.",
    ],
    warnings=[
        "Wipe or destroy any storage drives; dispose of e-waste through certified recyclers."
    ],
    compliance=[
        C(
            "data-wiping",
            "notice",
            "Drives in used PCs may hold personal data; wipe or destroy them.",
            False,
        )
    ],
    excluded=[],
    example={
        "lots": [
            {
                "lot": "L1",
                "buy_price": 400,
                "machines": 20,
                "ram_gb_per_machine": 16,
                "ram_type": "DDR4-16GB",
                "modules_per_machine": 1,
                "fixed_costs": 60,
            }
        ],
        "ram_prices": {"DDR4-16GB": 28},
        "hours_per_machine": 0.4,
        "hourly_value": 25.0,
        "selling_fee_pct": 13.0,
    },
    hook="""
    def analyze_lot_values(self, ctx):
        prices = ctx.get("ram_prices") or {}
        fee = (ctx.get("selling_fee_pct") or 0) / 100
        rows = []
        for lot in ctx.get("bulk_lots") or []:
            if not isinstance(lot, dict):
                continue
            n = lot.get("machines", 0) * lot.get("modules_per_machine", 1)
            unit = prices.get(lot.get("ram_type"), 0)
            revenue = n * unit * (1 - fee)
            labour = lot.get("machines", 0) * ctx.get("hours_per_machine", 0) * ctx.get("hourly_value", 0)
            cost = lot.get("buy_price", 0) + lot.get("fixed_costs", 0)
            rows.append({"lot": lot.get("lot"), "modules": n, "net_ram_revenue": round(revenue, 2),
                         "cash_cost": cost, "labour_cost": round(labour, 2),
                         "profit_after_labour": round(revenue - cost - labour, 2),
                         "unknown_price": unit == 0})
        return {"rows": rows, "note": "Excludes resale value of leftover machines and disposal costs."}
""",
)
