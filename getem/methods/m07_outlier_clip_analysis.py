"""Method #7: AI clipping that 'steals taste'

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 1, 2026: https://www.instagram.com/reel/DgaSRQdxhQQ/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class OutlierClipAnalysisTool(Tool):
    spec = ToolSpec(
        slug='outlier-clip-analysis',
        title="AI clipping that 'steals taste'",
        method=('Find outlier clips, trace them to the source stream, turn the editing patterns into reusable AI '
 'skills'),
        summary=("Save viral gaming clips, rank them by views compared with the account's usual numbers, have AI "
 "find the original stream moment and work out how the clipper edited it, save that as 'skills', "
 'then clip GTA 6 streams automatically, test on TikTok and repost the winners to Instagram.'),
        inputs=(
            InputField('clips', type='list', description='Clip metrics you exported: [{channel, title, url, views, posted, duration_s}].', required=False, default=[], role='corpus'),
            InputField('channels', type='list', description='YouTube channel IDs or @handles (needs YOUTUBE_API_KEY).', required=False, default=[], role='corpus'),
            InputField('outlier_threshold', type='float', description="Flag clips with views at least this many times their channel's median.", required=False, default=3.0),
            InputField('rights_confirmed', type='bool', description=('Confirm you have rights/permission (e.g. an official clipping campaign) for any footage you will '
             'edit.'), required=False, default=False),
        ),
        steps=(
            Step(
                'clip_data',
                kind='gather',
                description='Collect clip performance data.',
                from_input='clips',
                source_hint='Platform analytics exports or official APIs (YouTube Data API)',
                connector='youtube_channel_videos',
                connector_params={'channels': '$channels'}),
            Step(
                'outliers',
                kind='analyze',
                description='Find clips that beat their channel median.',
                analyzer='outlier_ratio',
                params={'source': 'clip_data',
             'value_key': 'views',
             'group_key': 'channel',
             'threshold': '$outlier_threshold',
             'min_group': 3}),
            Step(
                'pattern_notes',
                kind='llm',
                description='Describe the editing patterns of the outliers.',
                prompt=('Outlier clips: {{outliers}}\n'
             '\n'
             'For each outlier, list what can be checked from the title/duration/metadata: hook type, length, '
             "topic, caption style. Then write a reusable 'editing pattern' guide of 5-8 rules. Mark guesses "
             'as guesses; you cannot see the footage.')),
            Step(
                'economics',
                kind='llm',
                description='Check whether the clipping maths works.',
                prompt=('Assume a payout rate the user must confirm (the video cites about US$1.50 per 1,000 views). '
             'Using the outliers {{outliers}}, estimate what volume of views is needed to earn a meaningful '
             'monthly income, and list costs (editing time, tools). Rights confirmed: {{rights_confirmed}}. If '
             'false, state that the footage cannot be monetised without permission.')),
        ),
        verdict='Overhyped',
        verdict_why='A good analysis idea inside an ambitious pipeline.',
        readability=3,
        research=('Paid clipping is a real market. Trackers put the median payout around US$1.50 per 1,000 views in '
 'December 2026, with caps and payout floors. AI clipping tools exist, and the outlier method '
 "(views compared with the account's normal) is a common analysis."),
        critique=('The outlier analysis is smart. But matching clips back to hours of stream footage is hard to '
 'automate, rights to the footage belong to the streamer or publisher (paid campaigns grant them, '
 'random clipping does not), and at about US$1.50 per 1,000 views the money only adds up at large '
 'volume.'),
        caveats=(
            'Outlier analysis is a smart way to learn what works.',
            'Matching clips back to hours of source footage is hard to automate.',
            ('Footage belongs to the streamer or publisher; paid campaigns grant rights, random clipping does '
 'not.'),
            'At about US$1.50 per 1,000 views the money only works at large volume.',
        ),
        risk_level='medium',
        warnings=(
            'Only edit and post footage you have rights to.',
        ),
        compliance=(
            ComplianceRule(
                'clip-rights',
                check='attestation',
                description="Only clip and post creators' content with permission (e.g. an official clipping programme).",
                params={'field': 'rights_confirmed'}),
        ),
        excluded_features=(
            'Downloading or reposting footage without permission',
        ),
        sources=(
            Source('Paid clipping rate index (Dec 2026)', 'https://streamclipping.ai/clipping-rates', 'streamclipping.ai'),
            Source('Whop clipping rates: 708 campaigns', 'https://clipdocker.com/blog/whop-clipping-rates-2026', 'clipdocker.com'),
        ),
        video_url='https://www.instagram.com/reel/DgaSRQdxhQQ/',
        video_date='Dec 1, 2026',
        tags=('content', 'video', 'analytics'),
        sota=('Multimodal moment scoring (transcript + audio peaks + chat activity), auto-reframing, captions, '
 'scheduling, and direct posting; 2026 tools accept live Twitch/Kick links and score each moment. '
 'Best existing implementation: [mutonby/openshorts](https://github.com/mutonby/openshorts) '
 '(★10,484, last push 2026-12-10). Go beyond: Clip-to-source matcher: audio fingerprinting (e.g. '
 'chromaprint-style) of a clip against the VOD audio to find the exact timestamp, then learn the '
 "editor's cut/zoom/caption choices as structured 'style rules'. Only clip from licensed campaigns "
 '(Whop/streamer programmes) and feed payout-per-1K data into which streams to clip.'),
    )
