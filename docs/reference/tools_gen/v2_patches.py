"""v2 changes to the authored specs, applied by build.py after loading methods_*.py.

Each block cites the council finding it fixes (see COUNCIL_REVIEW.md). Keeping them
here, rather than editing the long method files, makes the v1 -> v2 diff reviewable.
"""

from helpers import A, C, G, I, L, NFA

CASL_DESC = (
    "Commercial electronic messages to Canadians need express or implied consent (CASL). Implied "
    "consent lasts 24 months after a purchase or contract and 6 months after an inquiry; record "
    "consent_basis and consent_date. Every message must identify you and include a working unsubscribe."
)


def step(s, name):
    return next(st for st in s["steps"] if st["name"] == name)


def replace_step(s, name, new):
    s["steps"] = [new if st["name"] == name else st for st in s["steps"]]


def inp(s, name):
    return next(i for i in s["inputs"] if i["name"] == name)


def casl_rules(field):
    return [
        C("casl-consent", "consent_required", CASL_DESC, field=field, consent_key="consent",
          allowed=("express", "implied")),
        C("gdpr-express-only", "consent_required",
          "In the EU, 'implied' consent is not a lawful basis for marketing email: use express (opt-in) consent.",
          field=field, consent_key="consent", allowed=("express",), when={"jurisdiction": "EU"}),
    ]


CONSENT_ITEM = {"email": "str", "consent": "str", "consent_basis?": "str", "consent_date?": "str",
                "consent_source?": "str", "unsubscribed?": "bool"}

OBJ = "object"


def obj(**props):
    return {"type": "object", "properties": props, "required": list(props)}


def arr(item):
    return {"type": "array", "items": item}


S_ = {"type": "string"}
N_ = {"type": "number"}


def apply(S):
    # 1 SBIR: fetch past awards (SBIR.gov API, USAspending fallback); deterministic US-only warning
    s = S[1]
    st = step(s, "awards")
    st.update(connector="sbir_awards", connector_params={"keywords": "$topic_keywords"})
    s["compliance"].append(C("sbir-us-only", "allowed_choice",
                             "US SBIR/STTR needs a US-owned, US-based small business. Canadian applicants: "
                             "see NRC IRAP and SR&ED instead (the report covers both).",
                             blocking=False, field="applicant_country", values=["US", "USA", "United States"]))

    # 2 Jet tracking: novelty vs baseline (frequency isn't 'unusual'); MNPI attestation; high risk
    s = S[2]
    s["risk"] = "high"
    s["tags"] = list(s["tags"]) + ["finance", "signals"]
    inp(s, "flights")["item_schema"] = {"tail": "str", "to": "str", "date": "str", "from?": "str"}
    s["inputs"].insert(2, I("baseline_days", "int", "Days of history that count as 'normal' travel.", False, 90))
    s["inputs"].insert(3, I("window_days", "int", "Recent days to check for new destinations.", False, 14))
    s["inputs"].append(I("not_an_insider", "bool",
                         "Confirm you are not an insider of any watched company and hold no material non-public information.",
                         True))
    replace_step(s, "unusual_routes", A("unusual_routes", "Find destinations that are new for each watched aircraft.",
                                        "novel_destinations", source="flight_log", watchlist="$watchlist",
                                        baseline_days="$baseline_days", window_days="$window_days"))
    s["compliance"].append(C("no-mnpi", "attestation",
                             "Trading on material non-public information is illegal. Public ADS-B data is not MNPI, "
                             "but an insider using this tool is the real exposure.", field="not_an_insider"))
    s["excluded"] = list(s["excluded"]) + ["Tracking aircraft on the FAA LADD/PIA privacy lists", "Buy or sell recommendations"]
    step(s, "flight_log")["source_hint"] = ("OpenSky Network (free account), adsb.lol / airplanes.live, or your own ADS-B receiver; "
                                            "drop LADD/PIA-blocked aircraft")

    # 3 Government bids: open tenders by jurisdiction; quotes joined and priced in code
    s = S[3]
    s["inputs"].insert(0, I("product_keywords", "list", "What you could supply, e.g. ['janitorial supplies'].", False, []))
    st = step(s, "bids")
    st.update(connector="gov_opportunities",
              connector_params={"keywords": "$product_keywords", "jurisdiction": "$jurisdiction"})
    s["steps"].insert(2, A("pricing", "Join supplier quotes to each opportunity and price the bid.", "bid_pricing",
                           source="bids", quotes="quotes", markup_pct="$target_markup_pct"))
    fz = step(s, "feasibility")
    fz["prompt"] = fz["prompt"].replace("{{quotes}}", "{{quotes}}\nPriced bids (computed): {{pricing}}")

    # 4 Dying app: community posts from Hacker News; structured feature map
    s = S[4]
    st = step(s, "posts")
    st.update(connector="hn_search", connector_params={"query": "{{product_name}} alternative"})
    fm = step(s, "feature_map")
    fm["schema"] = obj(features=arr(obj(feature=S_, user_pain=S_, evidence_url=S_, priority={"type": "string", "enum": ["must", "should", "could"]})),
                       migration_needs=arr(S_), unknowns=arr(S_))

    # 5 Company lingo: fetch public pages you list (robots.txt respected)
    s = S[5]
    s["inputs"].insert(2, I("public_urls", "list", "Public pages to read: careers posts, blog, investor pages.", False, []))
    st = step(s, "docs")
    st.update(connector="fetch_pages", connector_params={"urls": "$public_urls"})

    # 6 AI search visibility (GEO): probe the configured model, score mention share in code
    s = S[6]
    st = step(s, "answers")
    st.update(connector="llm_probe", connector_params={"questions": "$buyer_questions", "samples": 1})
    s["steps"].insert(1, A("visibility", "Share of AI answers that mention you vs competitors.", "mention_rate",
                           source="answers", brand="$product", competitors="$competitors"))
    ga = step(s, "gap_analysis")
    ga["prompt"] = ga["prompt"] + "\nMention share (computed): {{visibility}}"
    ga["schema"] = obj(questions_missing_you=arr(obj(question=S_, who_is_named=arr(S_), why_likely=S_)),
                       cited_sources_to_earn=arr(obj(url_or_site=S_, how_to_earn_honestly=S_)),
                       technical_checks=arr(S_))

    # 7 Outlier clips: leave-one-out medians; YouTube connector; rights become a real gate
    s = S[7]
    s["inputs"].insert(1, I("channels", "list", "YouTube channel IDs or @handles (needs YOUTUBE_API_KEY).", False, []))
    st = step(s, "clip_data")
    st.update(connector="youtube_channel_videos", connector_params={"channels": "$channels"})
    step(s, "outliers")["params"]["min_group"] = 3
    s["compliance"] = [C("clip-rights", "attestation",
                         "Only clip and post creators' content with permission (e.g. an official clipping programme).",
                         field="rights_confirmed")]

    # 8 Local business sites: OSM businesses without a website; missing website counts as none
    s = S[8]
    st = step(s, "prospects")
    st.update(connector="osm_businesses", connector_params={"area": "$area", "niche": "$niche"})
    replace_step(s, "no_site", A("no_site", "Keep businesses with no website listed.", "filter_records",
                                 source="prospects", key="website", missing_or_empty=True))
    s["compliance"] = [C("no-casl-email", "allowed_choice",
                         "Cold commercial email or SMS to Canadian businesses needs consent under CASL; use postcards "
                         "or an identified phone call.", field="channel", values=["postcard", "phone"],
                         when={"jurisdiction": "CA"})]

    # 10 Competitor prices: identity attestation only for quote requests; method allowlist
    s = S[10]
    s["compliance"] = [
        C("identify-self", "attestation",
          "When you contact a competitor you must say who you are; no AI voice calls or pretend customers.",
          field="caller_identifies_self", when={"method": {"not_in": ["public_listings"]}}),
        C("no-undisclosed-shopping", "forbidden_choice",
          "Undisclosed mystery shopping of competitors is not supported; use public listings or identified quote requests.",
          field="method", values=["human_mystery_shopper_disclosed_later"]),
    ]

    # 11 Police auctions: join lots to demand, compute max bid; structured bid plan
    s = S[11]
    inp(s, "auction_lots")["description"] = ("Auction lots: [{lot, item, buy_price, condition, fixed_costs, shipping}]. "
                                             "buy_price = expected hammer price; sell_price is filled from demand_items.")
    inp(s, "auction_lots")["item_schema"] = {"lot": "any", "item": "str", "buy_price": "number", "shipping?": "number",
                                             "fixed_costs?": "number", "sell_price?": "number"}
    inp(s, "demand_items")["item_schema"] = {"item": "str", "sold_price": "number", "days_to_sell?": "number"}
    s["steps"].insert(2, A("priced", "Match each lot to resale evidence (median sold price, days to sell).",
                           "join_demand", source="lots", demand="demand"))
    mg = step(s, "margins")
    mg["params"]["source"] = "priced"
    bp = step(s, "bid_plan")
    bp["prompt"] = ("Demand evidence: {{demand}}\nMargin table with computed max_bid per lot: {{margins}}\n\n"
                    "For each passing lot, keep the computed max_bid (do not recompute it), then list condition risks "
                    "(untested, missing parts, stolen-goods checks), pickup or shipping risks and how fast it is likely "
                    "to sell. Mark lots with thin_evidence. Drop lots with no demand evidence.")
    bp["schema"] = obj(lots=arr(obj(lot=S_, max_bid=N_, risks=arr(S_), sell_speed=S_, decision={"type": "string", "enum": ["bid", "watch", "skip"]})),
                       notes=arr(S_))
    bp["requires"] = ["demand", "lots"]
    for e in s["example"]["auction_lots"]:
        e.pop("sell_price", None)
        e.setdefault("shipping", 0)

    # 12 Aerial imagery: licence must permit analysis (Google Maps terms forbid deriving data)
    s = S[12]
    s["inputs"].append(I("imagery_licence_permits_analysis", "bool",
                         "Confirm your imagery licence allows analysis (e.g. Nearmap, your own drone; not Google Maps screenshots).", True))
    s["compliance"] = [C("imagery-licence", "attestation",
                         "Imagery terms often forbid deriving data; use licensed imagery. Postcards must not mention "
                         "observed property condition.", field="imagery_licence_permits_analysis")]

    # 13 Fact mining: structured facts, then keep only facts whose quote exists in the sources
    s = S[13]
    fc = step(s, "facts")
    fc["schema"] = obj(facts=arr(obj(fact=S_, quote=S_, source_url=S_, surprise_1_to_5={"type": "integer"},
                                     provable={"type": "boolean"})))
    fc["prompt"] = fc["prompt"] + "\nFor every fact include the exact quote (verbatim, copied from the texts) that proves it."
    s["steps"].insert(2, A("verified_facts", "Drop facts whose quote is not in the sources.", "verify_quotes",
                           source="facts.facts", corpus="texts"))
    ad = step(s, "ads")
    ad["prompt"] = ad["prompt"].replace("{{facts}}", "{{verified_facts}}")

    # 19 Loyalty: checklist ticks from the user's booleans
    s = S[19]
    step(s, "launch_checklist")["params"]["done_map"] = {
        "Official rules published": "official_rules_drafted",
        "No-purchase entry method live": "no_purchase_entry",
        "Skill-testing question for Canadian winners": "skill_testing_question"}

    # 21 Closed business: nearby competitors from OSM with distances
    s = S[21]
    st = step(s, "competitors")
    st.update(connector="osm_nearby", connector_params={"location": "$closed_business"})

    # 22 Decision engine: min_sample actually used; Wilson intervals
    step(S[22], "rates")["params"]["min_sample"] = "$min_sample"

    # 23 Angry crowd: Hacker News + Stack Exchange posts; structured needs
    s = S[23]
    st = step(s, "complaints")
    st.update(connector="hn_search", connector_params={"query": "$market"})
    un = step(s, "unmet_needs")
    un["schema"] = obj(needs=arr(obj(need=S_, evidence_quotes=arr(S_), how_common=S_)), segments=arr(S_))

    # 24 Celebrity guest: Wikipedia summary; reward disclosure rule; medium risk
    s = S[24]
    s["risk"] = "medium"
    st = step(s, "research")
    st.update(connector="wikipedia_summary", connector_params={"name": "$guest"})
    s["inputs"].append(I("reward_will_be_disclosed", "bool",
                         "If you offer a referral reward, confirm it will be disclosed (Competition Act / FTC).", False, False))
    s["compliance"] = [C("reward-disclosure", "attestation",
                         "Paid or rewarded referrals must be disclosed and must not imply an endorsement.",
                         field="reward_will_be_disclosed", when={"referral_reward": {"present": True}})]

    # 25 Review tone: sort by period; financial output scan
    s = S[25]
    step(s, "tone_trend")["params"]["x_key"] = "period"
    s["tags"] = list(s["tags"]) + ["finance", "signals"]

    # 28 Website visitors: evidence-based consent, sender ID enforced, list first, footer in code
    s = S[28]
    inp(s, "contacts")["item_schema"] = CONSENT_ITEM
    inp(s, "contacts")["role"] = "sensitive"
    s["compliance"] = casl_rules("contacts") + [
        C("sender-id", "required_keys", "CASL requires sender identification, a mailing address and a working unsubscribe.",
          field="sender", keys=["name", "mailing_address", "unsubscribe_url"])]
    sl = step(s, "send_list")
    s["steps"] = [step(s, "visitor_segments"), sl, step(s, "segment_messages"),
                  A("final_drafts", "Attach the CASL footer in code and pair drafts with recipients.", None)]
    sm = step(s, "segment_messages")
    sm["prompt"] = sm["prompt"].replace("{{visitor_segments}}", "{{visitor_segments}}\nConsented recipients per segment: {{send_list}}")
    sm["prompt"] += "\nOnly draft for segments that have consented recipients. Do not write a footer or unsubscribe link: the app appends it."
    s["hook"] = '''
    def analyze_send_list(self, ctx):
        from ..core.compliance import consent_problem
        seen, rows, excluded = set(), [], []
        allowed = ("express",) if ctx.get("jurisdiction") == "EU" else ("express", "implied")
        for c in ctx.get("contacts") or []:
            email = str(c.get("email", "")).strip().lower() if isinstance(c, dict) else ""
            why = consent_problem(c, allowed=allowed) or (None if email else "no email")
            if why or email in seen:
                excluded.append({"email": email, "reason": why or "duplicate"})
                continue
            seen.add(email)
            rows.append({"email": email, "segment": c.get("segment"), "consent": c.get("consent")})
        by_segment = {}
        for r in rows:
            by_segment[r["segment"]] = by_segment.get(r["segment"], 0) + 1
        return {"count": len(rows), "contacts": rows, "per_segment": by_segment, "excluded": excluded}

    def analyze_final_drafts(self, ctx):
        s = ctx.get("sender") or {}
        footer = (f"\\n\\n--\\n{s.get('name', '')}{', ' + s['business'] if s.get('business') else ''}\\n"
                  f"{s.get('mailing_address', '')}\\nUnsubscribe: {s.get('unsubscribe_url', '')}")
        drafts = ctx.get("segment_messages")
        recipients = (ctx.get("send_list") or {}).get("contacts", [])
        return {"footer": footer.strip(), "drafts_with_footer": (drafts + footer) if isinstance(drafts, str) else drafts,
                "recipients": recipients,
                "note": "Review every draft before sending. This tool drafts; it never sends."}
'''

    # 29 Value follow-up: same consent evidence rules
    s = S[29]
    inp(s, "contacts")["role"] = "sensitive"
    s["compliance"] = casl_rules("contacts")
    for c in s["example"]["contacts"]:
        c.setdefault("consent_basis", "purchase")
        c.setdefault("consent_date", "2026-06-01")

    # worked examples updated for the new inputs and gates
    S[2]["example"].update(not_an_insider=True, baseline_days=60, window_days=14, flights=[
        {"tail": "N123EX", "from": "KSJC", "to": "KLAS", "date": d} for d in
        ("2026-09-05", "2026-09-19", "2026-10-03", "2026-10-17", "2026-10-31")] + [
        {"tail": "N123EX", "from": "KSJC", "to": "KBED", "date": "2026-11-24"},
        {"tail": "N123EX", "from": "KBED", "to": "KSJC", "date": "2026-11-26"},
        {"tail": "N123EX", "from": "KSJC", "to": "KBED", "date": "2026-12-01"}])
    S[12]["example"]["imagery_licence_permits_analysis"] = True
    S[3]["example"]["product_keywords"] = ["janitorial supplies"]
    S[11]["example"]["demand_items"] = S[11]["example"].get("demand_items") or []

    # corpus roles: third-party text is never scanned as 'intent' and is fenced in prompts
    for s in S.values():
        for i in s["inputs"]:
            if i["type"] == "list" and not i.get("role"):
                i["role"] = "corpus"
    return S
