"""Method #4: The 'foreclosure method': replace dying apps

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 7, 2026: https://www.instagram.com/reel/Dgp1oI7NOXd/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class DyingAppReplacementTool(Tool):
    spec = ToolSpec(
        slug='dying-app-replacement',
        title="The 'foreclosure method': replace dying apps",
        method='Find dying products, mine their communities, build the replacement with an easy switch-over',
        summary=('Spot apps that are dying, have AI read their subreddits to learn why users leave and which '
 'features nobody else has, build a replacement with a smooth import, and promote it where those '
 'users gather. Example: Monarch after Mint shut down.'),
        inputs=(
            InputField('product_name', type='str', description='The declining or shutting-down product you want to replace.'),
            InputField('shutdown_evidence', type='list', description='Public evidence it is dying: announcements, news links, status pages.', required=False, default=[], role='corpus'),
            InputField('community_posts', type='list', description='User complaints/requests you collected: [{text, source_url}].', required=False, default=[], role='corpus'),
            InputField('your_strengths', type='str', description='What you can realistically build or offer.', required=False, default=''),
        ),
        steps=(
            Step(
                'evidence',
                kind='gather',
                description='Collect evidence the product is in decline.',
                from_input='shutdown_evidence',
                source_hint='Official announcements, news, app-store rank history'),
            Step(
                'posts',
                kind='gather',
                description='Collect what its users say they need.',
                from_input='community_posts',
                source_hint='Public forum/subreddit threads read by hand or via official APIs',
                connector='hn_search',
                connector_params={'query': '{{product_name}} alternative'}),
            Step(
                'pain_terms',
                kind='analyze',
                description='Find the most repeated needs and complaints.',
                analyzer='keyword_frequency',
                params={'source': 'posts'}),
            Step(
                'feature_map',
                kind='llm',
                description='List the must-have features and the switching blockers.',
                prompt=('Product being replaced: {{product_name}}\n'
             'Evidence of decline: {{evidence}}\n'
             'User posts: {{posts}}\n'
             'Repeated terms: {{pain_terms}}\n'
             '\n'
             'Output:\n'
             '1. Must-have features users will not switch without (quote the posts that show it).\n'
             "2. Switching blockers (data export, habits, integrations) and an 'easy switch-over' plan "
             '(importer, migration guide).\n'
             "3. Who else is chasing these users and what they already offer (say 'unknown' if not in the "
             'input).\n'
             '4. Timing risk: how sure is the shutdown, and what happens if it does not happen.'),
                output_schema={'type': 'object',
             'properties': {'features': {'type': 'array',
                                         'items': {'type': 'object',
                                                   'properties': {'feature': {'type': 'string'},
                                                                  'user_pain': {'type': 'string'},
                                                                  'evidence_url': {'type': 'string'},
                                                                  'priority': {'type': 'string',
                                                                               'enum': ['must',
                                                                                        'should',
                                                                                        'could']}},
                                                   'required': ['feature',
                                                                'user_pain',
                                                                'evidence_url',
                                                                'priority']}},
                            'migration_needs': {'type': 'array', 'items': {'type': 'string'}},
                            'unknowns': {'type': 'array', 'items': {'type': 'string'}}},
             'required': ['features', 'migration_needs', 'unknowns']}),
            Step(
                'launch_plan',
                kind='llm',
                description='Draft an honest launch plan.',
                prompt=('Using the feature map:\n'
             '{{feature_map}}\n'
             'Our strengths: {{your_strengths}}\n'
             '\n'
             'Write a 30-day plan to reach former {{product_name}} users honestly: a migration page, an '
             "importer, posting only where community rules allow self-promotion (check each community's rules "
             'first), and disclosing that you are the maker whenever you mention your product.')),
        ),
        verdict='Solid',
        verdict_why='Backed by a well-documented case.',
        readability=4,
        research=('The Monarch example holds up: Mint shut down in early 2024, Monarch put out a Mint data exporter '
 'and became the go-to alternative on Reddit, later passing about US$100M in yearly revenue (per '
 "Sacra). Building switching tools for a rival's users is a well-known growth play."),
        critique=('This is one of his strongest videos. What it leaves out: the timing is hard to predict, big '
 'rivals also chase those users (Monarch had years of product work before Mint died), and '
 "promoting in another app's subreddit can break that community's rules. The Vanilla Ice "
 'real-estate link is colour, not evidence.'),
        caveats=(
            'Shutdown timing is hard to predict.',
            'Big rivals chase the same users (Monarch had years of product work before Mint closed).',
            "Promoting in another product's community can break its rules; disclose you are the maker.",
        ),
        risk_level='low',
        warnings=(),
        compliance=(
            ComplianceRule(
                'community-rules',
                check='notice',
                description="Read and follow each community's self-promotion rules; always disclose you are the maker.",
                blocking=False),
        ),
        excluded_features=(
            "Posting as a fake 'happy switcher' or undisclosed founder",
        ),
        sources=(
            Source('Monarch at $100M ARR', 'https://sacra.com/research/monarch-money-at-100m-arr/', 'sacra.com'),
            Source('Monarch on importing Mint data', 'https://x.com/monarch_money/status/1720151743131238758', 'x.com'),
        ),
        video_url='https://www.instagram.com/reel/Dgp1oI7NOXd/',
        video_date='Dec 7, 2026',
        tags=('product', 'startup', 'research'),
        sota=("LLM clustering of complaints into pain themes, agent 'skills' that output an MVP spec, polite "
 'RSS-based collection after Reddit API pricing changes. Best existing implementation: '
 '[AdvancingTitans/pain-miner](https://github.com/AdvancingTitans/pain-miner) (★20, last push '
 "2026-07-11). Go beyond: A 'product distress radar' combining sunset announcements, App "
 'Store/Play rating trends, layoffs news, pricing-page diffs and subreddit sentiment. '
 "Auto-generate the migration kit: parse the dying product's export format and build an importer + "
 'comparison page.'),
    )
