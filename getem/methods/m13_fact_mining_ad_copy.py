"""Method #13: The 'Mad Men method' for ads

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 18, 2026: https://www.tiktok.com/@angusthenontechnical/video/7709615951456587039). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class FactMiningAdCopyTool(Tool):
    spec = ToolSpec(
        slug='fact-mining-ad-copy',
        title="The 'Mad Men method' for ads",
        method='Mine true-but-unbelievable facts from transcripts and reviews, then write ads around them',
        summary=("Gather sales-call transcripts, your reviews, competitors' reviews and ad libraries, Reddit "
 'threads and product info. Have AI pull out every fact, score the ones that are true but sound '
 "unbelievable, and write 50 ads and hooks. Cites the Rolls-Royce 'electric clock' ad. Test "
 'winners as trial reels.'),
        inputs=(
            InputField('product', type='str', description='Product or service.'),
            InputField('source_texts', type='list', description='Transcripts, reviews, founder interviews, specs: [{text, source_url}].', required=False, default=[], role='corpus'),
            InputField('audience', type='str', description='Who the ad is for.', required=False, default=''),
        ),
        steps=(
            Step(
                'texts',
                kind='gather',
                description='Collect raw material about the product.',
                from_input='source_texts',
                source_hint='Customer reviews, sales-call transcripts, founder interviews, spec sheets'),
            Step(
                'facts',
                kind='llm',
                description='Extract true-but-surprising facts with their source.',
                prompt=('Material: {{texts}}\n'
             'Extract up to 15 facts about {{product}} that are specific, surprising and verifiable. For each: '
             'fact, exact source quote, source URL, how to prove it. Exclude opinions and anything you cannot '
             'trace to the material.\n'
             'For every fact include the exact quote (verbatim, copied from the texts) that proves it.'),
                output_schema={'type': 'object',
             'properties': {'facts': {'type': 'array',
                                      'items': {'type': 'object',
                                                'properties': {'fact': {'type': 'string'},
                                                               'quote': {'type': 'string'},
                                                               'source_url': {'type': 'string'},
                                                               'surprise_1_to_5': {'type': 'integer'},
                                                               'provable': {'type': 'boolean'}},
                                                'required': ['fact',
                                                             'quote',
                                                             'source_url',
                                                             'surprise_1_to_5',
                                                             'provable']}}},
             'required': ['facts']}),
            Step(
                'verified_facts',
                kind='analyze',
                description='Drop facts whose quote is not in the sources.',
                analyzer='verify_quotes',
                params={'source': 'facts.facts', 'corpus': 'texts'}),
            Step(
                'ads',
                kind='llm',
                description='Write ads around the strongest facts.',
                prompt=('Facts: {{verified_facts}}\n'
             'Audience: {{audience}}\n'
             'Write 5 short ads, each built on one fact (Ogilvy-style: specific claims beat adjectives). Note '
             'the proof needed for each claim before it runs.')),
        ),
        verdict='Solid',
        verdict_why='Matches long-standing copywriting practice.',
        readability=4,
        research=('The Rolls-Royce headline came from a line in a technical review. The ad itself credits The '
 "Motor's technical editor, which supports his 'find the craziest true sentence' point. Writing "
 'ads from customer language and specific facts is classic direct-response advice.'),
        critique=('A strong, low-risk method. Claims must be true and provable (advertising law). He rightly says '
 'creativity still matters.'),
        caveats=(
            'Strong, low-risk method that matches long-standing copywriting practice.',
            'Claims must be true and provable (Competition Act in Canada, FTC in the US).',
            'Creativity still matters; facts alone do not make the ad.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(
            ComplianceRule(
                'substantiation',
                check='notice',
                description='Every ad claim needs proof on file before it runs.',
                blocking=False),
        ),
        excluded_features=(),
        sources=(
            Source("David Ogilvy's Rolls-Royce ad: why it worked", 'https://gameofconversions.com/the-untold-secrets-of-david-ogilvys-rolls-royce-sales-letter/', 'gameofconversions.com'),
            Source("The line came from The Motor's review", 'https://x.com/beastoftraal/status/1831909853343662265', 'x.com'),
        ),
        video_url='https://www.tiktok.com/@angusthenontechnical/video/7709615951456587039',
        video_date='Nov 18, 2026',
        tags=('copywriting', 'marketing'),
        sota=('Pipelines that pull reviews, Reddit and competitor ads, extract pains/objections/phrases, '
 'generate variants and pre-score them before spend. Best existing implementation: '
 '[coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (★65,904, last '
 "push 2026-12-11). Go beyond: 'Surprising-fact miner': extract factual claims from specs, reviews "
 'and transcripts, score novelty × credibility, and keep the source quote for substantiation. '
 'Close the loop with ad-platform results so the scorer learns which kinds of facts win.'),
    )
