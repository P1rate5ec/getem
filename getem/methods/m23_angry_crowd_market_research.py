"""Method #23: The 'Black Rifle method': launch a brand off an angry crowd

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Oct 28, 2026: https://www.instagram.com/reel/DfDHumJNlXl/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class AngryCrowdMarketResearchTool(Tool):
    spec = ToolSpec(
        slug='angry-crowd-market-research',
        title="The 'Black Rifle method': launch a brand off an angry crowd",
        method=("Scrape forums for anger plus 'what do I buy instead', white-label a rival, recruit angry "
 'influencers with equity'),
        summary=('Black Rifle Coffee rode the Starbucks boycott. Scrape forums for angry posts asking what to buy '
 'instead, white-label a competing product, and give equity to influencers who are already '
 'hate-posting. (Full detail from the TikTok version.)'),
        inputs=(
            InputField('market', type='str', description='The product category.'),
            InputField('posts', type='list', description="Public posts showing frustration and 'what do I buy instead': [{text, source_url}].", required=False, default=[], role='corpus'),
            InputField('influencer_equity_planned', type='bool', description='Do you plan to give influencers equity or paid deals?', required=False, default=False),
            InputField('disclosure_plan', type='bool', description='If yes: will every endorsement be clearly disclosed?', required=False, default=False),
        ),
        steps=(
            Step(
                'complaints',
                kind='gather',
                description='Collect public complaints and substitution questions.',
                from_input='posts',
                source_hint='Public forums and reviews read by hand or via official APIs',
                connector='hn_search',
                connector_params={'query': '$market'}),
            Step(
                'themes',
                kind='analyze',
                description='Find repeated unmet needs.',
                analyzer='keyword_frequency',
                params={'source': 'complaints'}),
            Step(
                'unmet_needs',
                kind='llm',
                description='Translate anger into unmet product needs.',
                prompt=('Posts: {{complaints}}\n'
             'Repeated terms: {{themes}}\n'
             'Market: {{market}}\n'
             'List the unmet needs behind the frustration (quality, values, price, service), with quotes. '
             'Separate durable needs from short-lived outrage. Assess how fragile a brand built mainly on '
             'outrage would be, and how easy a white-label product is to copy.'),
                output_schema={'type': 'object',
             'properties': {'needs': {'type': 'array',
                                      'items': {'type': 'object',
                                                'properties': {'need': {'type': 'string'},
                                                               'evidence_quotes': {'type': 'array',
                                                                                   'items': {'type': 'string'}},
                                                               'how_common': {'type': 'string'}},
                                                'required': ['need', 'evidence_quotes', 'how_common']}},
                            'segments': {'type': 'array', 'items': {'type': 'string'}}},
             'required': ['needs', 'segments']}),
            Step(
                'positioning',
                kind='llm',
                description='Position on the need, not the outrage.',
                prompt=('Unmet needs: {{unmet_needs}}\n'
             'Write a positioning statement and differentiators based on product quality and values customers '
             'hold, not attacks on a group. Influencer equity planned: {{influencer_equity_planned}}; '
             'disclosure plan: {{disclosure_plan}}. If influencers are paid or hold equity, list disclosure '
             'duties (Ad Standards in Canada, FTC in the US) and securities considerations for issuing equity.')),
        ),
        verdict='Risky',
        verdict_why='Real history, but an ethically and commercially fragile playbook.',
        readability=3,
        research=('Black Rifle got national attention in 2017 by pledging to hire 10,000 veterans in response to '
 "Starbucks' pledge to hire refugees. Angus notes that this playbook is common among political "
 'grifters.'),
        critique=('Spotting unmet demand from anger is valid market research. Building a brand mainly on outrage is '
 'fragile and polarising, and white-label products are easy to copy. Giving equity to influencers '
 'has legal and disclosure duties.'),
        caveats=(
            'Spotting unmet demand from anger is valid market research.',
            'A brand built mainly on outrage is fragile and polarising.',
            'White-label products are easy to copy.',
            'Giving influencers equity has legal and disclosure duties.',
        ),
        risk_level='high',
        warnings=(
            ('RISKY in the original form. This tool is limited to market research and honest positioning: no '
 'outrage campaigns, no undisclosed endorsements.'),
        ),
        compliance=(
            ComplianceRule(
                'endorsement-disclosure',
                check='attestation',
                description='Paid or equity-holding influencers must clearly disclose the relationship.',
                params={'field': 'disclosure_plan', 'when': {'influencer_equity_planned': True}}),
        ),
        excluded_features=(
            'Rage-bait or harassment campaigns',
            'Undisclosed influencer endorsements',
            'Astroturfed outrage',
        ),
        sources=(
            Source('Black Rifle Coffee Company', 'https://en.wikipedia.org/wiki/Black_Rifle_Coffee_Company', 'wikipedia.org'),
            Source('Starbucks pledges to hire 10,000 refugees', 'https://www.snopes.com/news/2017/01/30/starbucks-to-hire-10000-refugees/', 'snopes.com'),
        ),
        video_url='https://www.instagram.com/reel/DfDHumJNlXl/',
        video_date='Oct 28, 2026',
        tags=('market-research', 'brand'),
        sota=('LLM-classified social listening with topic and intent tags. Best existing implementation: '
 '[obris-dev/openmagpie](https://github.com/obris-dev/openmagpie) (★127, last push 2026-12-12). Go '
 'beyond: Switching-intent classifier on forum posts, tracked over months to see whether demand '
 'persists after the news cycle. Use it for unmet-need research, not to fuel polarisation.'),
    )
