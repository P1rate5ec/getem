"""Method #18: Format arbitrage: predict the next content trend

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 11, 2026: https://www.instagram.com/reel/DfnFn2tNspz/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class ContentFormatArbitrageTool(Tool):
    spec = ToolSpec(
        slug='content-format-arbitrage',
        title='Format arbitrage: predict the next content trend',
        method=('Track outlier videos on small accounts, label formats, chart demand (median views) against '
 'supply (posts per week)'),
        summary=('Khaby Lame blew up by reacting to an oversupply of silly life-hack videos. Have AI watch small '
 'accounts, find videos that beat follower counts, label the format, count who else makes it, and '
 'pick formats with high views and low supply.'),
        inputs=(
            InputField('niche', type='str', description='Your niche.'),
            InputField('videos', type='list', description='Videos from small accounts: [{account, format, views, posted_week}].', required=False, default=[], role='corpus'),
            InputField('format_stats', type='list', description='Or pre-computed stats: [{format, demand (median views), supply (posts per week)}].', required=False, default=[], role='corpus'),
        ),
        steps=(
            Step(
                'sample',
                kind='gather',
                description='Collect recent videos and label their formats.',
                from_input='videos',
                source_hint='Platform search/official APIs; label formats by hand with a fixed list'),
            Step(
                'stats',
                kind='gather',
                description='Collect demand vs supply per format.',
                from_input='format_stats',
                source_hint='Compute median views and posts/week per format from the sample'),
            Step(
                'gaps',
                kind='analyze',
                description='Rank formats by demand/supply gap.',
                analyzer='ratio_gap',
                params={'source': 'stats', 'demand_key': 'demand', 'supply_key': 'supply'}),
            Step(
                'recommendation',
                kind='llm',
                description='Pick formats to test.',
                prompt=('Niche: {{niche}}\n'
             'Gap table: {{gaps}}\n'
             'Recommend 2-3 under-supplied formats to test, with a 4-week test plan and a stop rule. Note that '
             'views are noisy, labels must be consistent, and gaps close quickly once others notice.')),
        ),
        verdict='Solid',
        verdict_why='Clear logic that matches common creator practice.',
        readability=4,
        research=("Khaby Lame did rise by silently mocking overly complicated life-hack videos. 'Outlier' analysis "
 "(views compared with followers or the account's average) is standard creator research."),
        critique=('A smart, practical framework. Views are noisy, formats are hard to label consistently, and the '
 'gap closes fast once others notice. Still one of his most actionable ideas.'),
        caveats=(
            'Clear, actionable framework.',
            'Views are noisy and formats are hard to label consistently.',
            'The gap closes fast once others notice.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(),
        excluded_features=(),
        sources=(
            Source('Khaby Lame', 'https://en.wikipedia.org/wiki/Khaby_Lame', 'wikipedia.org'),
        ),
        video_url='https://www.instagram.com/reel/DfnFn2tNspz/',
        video_date='Nov 11, 2026',
        tags=('content', 'analytics', 'trends'),
        sota=('Outlier multipliers (views ÷ channel median) shown inline; daily outlier feeds by niche. Best '
 'existing implementation: [1of10 (outlier scores on every YouTube '
 'video)](https://1of10.com/blog/1of10-chrome-extension/). Go beyond: Format taxonomy via a '
 'vision-language model (hook type, layout, length, edit style), then weekly supply (posts per '
 "format) vs demand (median outlier score) — exactly Angus's chart, automated. Alert when a "
 "format's demand is rising while supply is flat."),
    )
