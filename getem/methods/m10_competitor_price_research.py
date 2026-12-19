"""Method #10: Have a robot call competitors to learn their prices

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 26, 2026: https://www.instagram.com/reel/DgOAzhSy8pO/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class CompetitorPriceResearchTool(Tool):
    spec = ToolSpec(
        slug='competitor-price-research',
        title='Have a robot call competitors to learn their prices',
        method='AI voice calls posing as a customer to map competitor prices, then price in tiers',
        summary=('List everyone who sells what you sell, have an AI call them pretending to be a customer and ask '
 'their prices, chart the results, avoid the middle and set premium, mid and automated/cheap '
 'tiers.'),
        inputs=(
            InputField('service', type='str', description="The service you price, e.g. 'residential gutter cleaning'."),
            InputField('area', type='str', description='Market area.'),
            InputField('public_prices', type='list', description='Prices from public sources: [{competitor, price, tier, source_url, date}].', required=False, default=[], role='corpus'),
            InputField('own_price', type='float', description='Your current price.', required=False),
            InputField('method', type='str', description='How prices were collected.', required=False, default='public_listings', choices=('public_listings', 'quote_form_identified', 'human_mystery_shopper_disclosed_later')),
            InputField('caller_identifies_self', type='bool', description='Confirm anyone contacting competitors states who they are (or uses public channels only).'),
        ),
        steps=(
            Step(
                'prices',
                kind='gather',
                description='Collect competitor prices from public sources.',
                from_input='public_prices',
                source_hint='Competitor websites, published price lists, directories, quote forms you submit as yourself'),
            Step(
                'tiers',
                kind='analyze',
                description="Compute the market's price range and your position.",
                analyzer='price_tiers',
                params={'source': 'prices', 'price_key': 'price'}),
            Step(
                'positioning',
                kind='llm',
                description='Recommend tiered pricing.',
                prompt=('Price data: {{prices}}\n'
             'Summary: {{tiers}}\n'
             'Our price: {{own_price}}\n'
             '\n'
             "Recommend good/better/best tiers for {{service}} in {{area}}. Explain why, noting that 'avoid "
             "the middle' is a heuristic, not a rule. Mark gaps where data is thin.")),
        ),
        verdict='Risky',
        verdict_why='A sensible goal reached by a legally grey method.',
        readability=3,
        research=('Competitor price research and tiered pricing are normal. But in Feb 2024 the US FCC ruled that '
 "AI-generated voices count as 'artificial' voices under the TCPA, and disclosure rules for AI "
 'callers keep spreading. Posing as a customer adds deception. Mystery shopping by a real person '
 'is a known, legitimate practice.'),
        critique=('The goal is fine. The method of automated, deceptive AI calls at scale carries legal and '
 "reputation risk and wastes competitors' staff time. A human mystery shopper, public price lists, "
 "or quote forms are safer. The 'avoid the middle' rule is a heuristic, not a law."),
        caveats=(
            'The goal (know the market price) is fine.',
            ("The video's method, automated AI calls posing as a customer, is deceptive, legally grey "
 "(AI-voice and robocall rules) and wastes competitors' staff time. Not implemented."),
            'Use public price lists, quote forms submitted as yourself, or a human mystery shopper.',
            "'Avoid the middle' is a heuristic, not a law.",
        ),
        risk_level='high',
        warnings=(
            ('RISKY in the original form. This tool only supports public data and identified contact. No '
 'automated or AI-voice calls posing as customers.'),
        ),
        compliance=(
            ComplianceRule(
                'identify-self',
                check='attestation',
                description='When you contact a competitor you must say who you are; no AI voice calls or pretend customers.',
                params={'field': 'caller_identifies_self', 'when': {'method': {'not_in': ['public_listings']}}}),
            ComplianceRule(
                'no-undisclosed-shopping',
                check='forbidden_choice',
                description=('Undisclosed mystery shopping of competitors is not supported; use public listings or identified '
             'quote requests.'),
                params={'field': 'method', 'values': ['human_mystery_shopper_disclosed_later']}),
        ),
        excluded_features=(
            'Automated AI voice calls to competitors',
            'Posing as a customer or impersonating anyone',
            'Call scripts that hide that the caller is an AI',
        ),
        sources=(
            Source('Are AI robocalls legal? FCC rules explained', 'https://stablediffusionfrivolous.com/work/ai-robocalls-law/', 'stablediffusionfrivolous.com'),
            Source('AI voice agent disclosure laws of 2026', 'https://justcall.io/blog/ai-voice-agent-disclosure-laws.html', 'justcall.io'),
        ),
        video_url='https://www.instagram.com/reel/DgOAzhSy8pO/',
        video_date='Nov 26, 2026',
        tags=('pricing', 'competitive-intel'),
        sota=('Real-time voice agents with sub-second latency; price intelligence pipelines feeding AI '
 "assistants via API. Disclosure ('I'm an AI calling for X') is becoming a legal requirement in "
 'several jurisdictions. Best existing implementation: [Prisync (competitor price data, now '
 'exposed to AI assistants)](https://prisync.com/pricing-data-for-ai/). Go beyond: '
 "Price-extraction from public reviews, Reddit and quote pages ('they charged me $X for Y') to "
 'build a local price map without calling anyone. If calling, disclose AI identity and purpose up '
 'front, or use a human mystery shopper.'),
    )
