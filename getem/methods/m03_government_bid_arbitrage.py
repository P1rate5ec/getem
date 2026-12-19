"""Method #3: Sell boring products to the government via SAM.gov

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 8, 2026: https://www.instagram.com/reel/DgsWG3etnul/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class GovernmentBidArbitrageTool(Tool):
    spec = ToolSpec(
        slug='government-bid-arbitrage',
        title='Sell boring products to the government via SAM.gov',
        method='Government bid arbitrage (find bids, get supplier quotes, mark up)',
        summary=('Have AI scrape SAM.gov daily for bids on plain products (toilet paper, ramen), ask manufacturers '
 'for prices and net-60 terms, add a margin, bid, and let AI handle invoicing.'),
        inputs=(
            InputField('product_keywords', type='list', description="What you could supply, e.g. ['janitorial supplies'].", required=False, default=[], role='corpus'),
            InputField('opportunities', type='list', description='Open bids you exported: [{id, title, agency, quantity, due_date, set_aside, description}].', required=False, default=[], role='corpus'),
            InputField('supplier_quotes', type='list', description='Quotes you received: [{opportunity_id, supplier, unit_cost, lead_time_days, payment_terms}].', required=False, default=[], role='corpus'),
            InputField('target_markup_pct', type='float', description='Markup you plan to add on top of supplier cost.', required=False, default=15.0),
            InputField('registered_on_portal', type='bool', description='Are you registered on the procurement portal (SAM.gov / CanadaBuys)?', required=False, default=False),
            InputField('jurisdiction', type='str', description='Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.', required=False, default='CA', choices=('CA', 'US', 'EU', 'OTHER')),
        ),
        steps=(
            Step(
                'bids',
                kind='gather',
                description='Collect open opportunities.',
                from_input='opportunities',
                source_hint='SAM.gov Contract Opportunities API (US) or CanadaBuys tender notices (Canada)',
                connector='gov_opportunities',
                connector_params={'keywords': '$product_keywords', 'jurisdiction': '$jurisdiction'}),
            Step(
                'quotes',
                kind='gather',
                description='Collect supplier quotes.',
                from_input='supplier_quotes',
                source_hint='Quotes from distributors you contact openly as a reseller'),
            Step(
                'pricing',
                kind='analyze',
                description='Join supplier quotes to each opportunity and price the bid.',
                analyzer='bid_pricing',
                params={'source': 'bids', 'quotes': 'quotes', 'markup_pct': '$target_markup_pct'}),
            Step(
                'feasibility',
                kind='llm',
                description="Check each bid's real requirements and delivery risk.",
                prompt=('Opportunities: {{bids}}\n'
             'Supplier quotes: {{quotes}}\n'
             'Priced bids (computed): {{pricing}}\n'
             'Registered on portal: {{registered_on_portal}}. Jurisdiction: {{jurisdiction}}.\n'
             'Target markup: {{target_markup_pct}}%.\n'
             '\n'
             'For each opportunity give: eligibility blockers (registration, set-asides, citizenship/ownership '
             'rules, Buy American/trade agreement limits), delivery and quality risk, cash-flow gap '
             '(government pays late; assume you pay the supplier first unless terms are confirmed in writing), '
             'and a go / no-go with reasons. Never assume net-60 terms from a new supplier.')),
            Step(
                'checklist',
                kind='llm',
                description="Produce the admin checklist the video calls 'the bullshit'.",
                prompt=('Write a practical checklist for winning and delivering one small government order in '
             '{{jurisdiction}}: registration steps, required certifications, how to read the solicitation, '
             'pricing sheet, delivery proof, invoicing system, and payment timing. Keep it short and mark '
             'items to verify on the official portal.')),
        ),
        verdict='Overhyped',
        verdict_why='A real channel, but much harder than it sounds.',
        readability=4,
        research=('SAM.gov is where federal opportunities are posted, and resellers do win contracts. But '
 "government-contracting educators warn that the pure 'middleman' model often fails: agencies "
 'expect real capability, past performance and responsibility, and some rules limit how much work '
 'you pass through. Only a tiny share of small businesses sell to the federal government at all, '
 'and the DoD has floated capping reseller fees.'),
        critique=("He admits he 'kind of plagiarized' the idea and that the real work is the 'bullshit like "
 "invoicing'. That 'bullshit' is the business: registration, compliance, delivery risk, slow "
 'payment and thin margins. Net-60 from a new supplier is unlikely. Not available to most non-US '
 'firms.'),
        caveats=(
            'Registration, compliance, delivery risk, slow payment and thin margins are the actual business.',
            'Net-60 terms from a new supplier are unlikely; plan for cash-flow gaps.',
            'SAM.gov is US federal; most non-US firms cannot bid. Canadians should look at CanadaBuys.',
            'The idea is borrowed (he says so); many resellers already compete on these bids.',
        ),
        risk_level='medium',
        warnings=(
            ('Check eligibility rules before quoting; misrepresenting size or ownership status on a bid is '
 'fraud.'),
        ),
        compliance=(
            ComplianceRule(
                'no-misrepresentation',
                check='notice',
                description='Never misrepresent business size, ownership or origin of goods on a bid.',
                blocking=False),
        ),
        excluded_features=(
            'Misrepresenting set-aside status or country of origin',
        ),
        sources=(
            Source("The 'middleman' myth in government contracting", 'https://blogs.usfcr.com/middleman-myth-government-contracting', 'blogs.usfcr.com'),
            Source('The first rule of SAM.gov', 'https://www.govclose.com/post/samgov-rules', 'govclose.com'),
            Source('DoD plans to cap most reseller fees', 'https://federalnewsnetwork.com/acquisition-policy/2025/12/draft-memo-details-dod-plans-to-cap-most-reseller-fees/', 'federalnewsnetwork.com'),
        ),
        video_url='https://www.instagram.com/reel/DgsWG3etnul/',
        video_date='Dec 8, 2026',
        tags=('procurement', 'b2g', 'sales'),
        sota=("Opportunity scoring against a company profile, early 'pre-RFP' signals, AI proposal generation "
 'validated for CUI/CMMC, DLA DIBBS coverage, and (Dec 2026) API/MCP access so agents can run '
 'capture workflows. Best existing implementation: [GovDash (capture-to-proposal platform, public '
 'API + MCP since Dec '
 '2026)](https://www.govdash.com/blog/introducing-the-govdash-api-and-mcp-server). Go beyond: '
 'Price-to-win model from public award data (FPDS/USAspending) for small commodity buys: what did '
 'the last 20 winners bid? Supplier-side agent: automatically request quotes from manufacturers '
 "with clear lead times and terms, and flag bids where delivery can't be guaranteed."),
    )
