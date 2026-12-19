"""Method #14: Borrow another platform's users (the Airbnb–Craigslist play)

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 16, 2026: https://www.tiktok.com/@angusthenontechnical/video/7708877567457119502). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class PlatformPiggybackGrowthTool(Tool):
    spec = ToolSpec(
        slug='platform-piggyback-growth',
        title="Borrow another platform's users (the Airbnb–Craigslist play)",
        method='Find where your customers already gather, build a tool that gets them what they want there',
        summary=('Find the sites your customers already use (Craigslist for Airbnb; maybe Angi or LinkedIn for '
 "you), work out why they're there, build something that delivers that outcome (Airbnb's one-click "
 'Craigslist cross-post), then DM them.'),
        inputs=(
            InputField('product', type='str', description='What you offer.'),
            InputField('platforms', type='list', description='Places your customers already gather: [{platform, audience_size, rules_url, notes}].', role='corpus'),
            InputField('customer_goal', type='str', description='What those customers are trying to get done.'),
        ),
        steps=(
            Step(
                'venues',
                kind='gather',
                description='Collect platforms and their rules.',
                from_input='platforms',
                source_hint="Each platform's terms, API docs and community rules"),
            Step(
                'value_ideas',
                kind='llm',
                description='Find ways to give value on each platform within its rules.',
                prompt=('Product: {{product}}; customer goal: {{customer_goal}}\n'
             'Platforms: {{venues}}\n'
             'For each platform: what users want there, an idea that helps them get it while pointing to '
             '{{product}} (e.g. a cross-posting tool, a useful free resource), and what its terms/API allow. '
             'Flag anything that would need mass DMs, scraping or automation the rules forbid.')),
            Step(
                'plan',
                kind='llm',
                description='Rank ideas and plan a test.',
                prompt=('Ideas: {{value_ideas}}\n'
             'Rank by expected reach x rule-safety x effort. Plan a two-week test for the top one with a '
             'success metric.')),
        ),
        verdict='Solid',
        verdict_why='Based on a real, studied case.',
        readability=4,
        research=("Airbnb's Craigslist integration is well documented: hosts could cross-post listings to "
 'Craigslist, which linked back to Airbnb. Craigslist never officially supported it, which is why '
 "it's often called a 'hack'."),
        critique=("A sound growth principle. Today's platforms police this harder (APIs, terms of service), and "
 'mass DMs can be flagged as spam. The best version gives real value on the platform.'),
        caveats=(
            "Based on a real, studied case (Airbnb's Craigslist cross-posting).",
            'Platforms police this harder today (APIs, terms of service).',
            'Mass DMs get flagged as spam; the best version gives real value on the platform.',
        ),
        risk_level='medium',
        warnings=(
            "Use official APIs and stay within each platform's terms; no mass unsolicited DMs.",
        ),
        compliance=(
            ComplianceRule(
                'platform-terms',
                check='notice',
                description='Stay within platform terms; no unsolicited mass messaging.',
                blocking=False),
        ),
        excluded_features=(
            'Mass unsolicited DMs',
            'Scraping contact details from platforms',
        ),
        sources=(
            Source("Airbnb's one engineer and how he hacked growth", 'https://www.techinasia.com/airbnb-engineer-year-existence-hacked-growth', 'techinasia.com'),
            Source('How Airbnb hacked Craigslist', 'https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth', 'secondorderlabs.com'),
        ),
        video_url='https://www.tiktok.com/@angusthenontechnical/video/7708877567457119502',
        video_date='Nov 16, 2026',
        tags=('growth', 'marketing'),
        sota=("Official integrations and APIs replace unofficial cross-posting; 'ecosystem-led growth' (see "
 '#15) formalises it. Best existing implementation: [How Airbnb hacked Craigslist (Second Order '
 'Labs)](https://secondorderlabs.com/articles/product-thinking/how-airbnb-hacked-craigslist-to-fuel-its-growth). '
 'Go beyond: Map platforms where your buyers already transact (marketplaces, directories, LinkedIn '
 'groups) and build integrations through official APIs/partner programmes. Agent that drafts the '
 'integration spec and checks platform ToS before you build.'),
    )
