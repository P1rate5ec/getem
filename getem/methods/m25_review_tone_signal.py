"""Method #25: Predict a brand's slump from review tone

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Oct 9, 2026: https://www.instagram.com/reel/DeSJlofNaIl/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class ReviewToneSignalTool(Tool):
    spec = ToolSpec(
        slug='review-tone-signal',
        title="Predict a brand's slump from review tone",
        method='Score the tone of Amazon reviews over time and compare it with filings and stock moves',
        summary=('Pick 10–20 brands that sell heavily on Amazon, scrape two years of reviews, have a small model '
 'score the tone, chart it over time, and compare it with quarterly SEC filings and the stock '
 'price. Citing a University of Michigan study, he says sudden negative tone tends to come before '
 'weaker sales and returns.'),
        inputs=(
            InputField('brand', type='str', description='Brand or company.'),
            InputField('review_scores', type='list', description='Periodic tone scores: [{period, score, n_reviews}] (score -1..1 or average stars).', required=False, default=[], role='corpus'),
            InputField('reviews', type='list', description='Raw review text for tone scoring: [{period, text}].', required=False, default=[], role='corpus'),
            InputField('acknowledge_not_advice', type='bool', description='Confirm this is research, not investment advice.'),
        ),
        steps=(
            Step(
                'series',
                kind='gather',
                description='Load the review-tone time series.',
                from_input='review_scores',
                source_hint="Licensed review datasets or your own customers' reviews; scraping Amazon breaks its terms"),
            Step(
                'tone_trend',
                kind='analyze',
                description='Compute the trend.',
                analyzer='trend',
                params={'source': 'series', 'y_key': 'score', 'x_key': 'period'}),
            Step(
                'interpretation',
                kind='llm',
                description='Interpret the trend carefully.',
                prompt=('Brand: {{brand}}\n'
             'Tone series: {{series}}\n'
             'Trend: {{tone_trend}}\n'
             'Explain what the trend may say about product quality or customer satisfaction, what to compare '
             'it with (company filings, returns data), and why it is not a trading signal: funds already use '
             "such data, backtests overfit, and academic findings are weaker than 'almost always'.")),
        ),
        verdict='Useful with caveats',
        verdict_why='Evidence-backed, but hard to turn into an edge.',
        readability=4,
        research=('The study is real: Jin (University of Michigan–Dearborn), Journal of Business Finance & '
 'Accounting, 2023, found review tone helps predict firm fundamentals. A 2018 Journal of Financial '
 'Economics paper using 14.5M Amazon reviews found similar stock-return signals.'),
        critique=('Accurately sourced, which is rare for him. Caveats: hedge funds already use such data, backtests '
 "overfit easily, scraping Amazon breaks its terms, and 'almost always' overstates academic "
 "findings. He clearly says it's not financial advice."),
        caveats=(
            'Accurately sourced in the video, which is rare for him.',
            'Hedge funds already use review data; backtests overfit easily.',
            'Scraping Amazon breaks its terms; use licensed data or your own reviews.',
            "'Almost always' overstates the academic findings.",
        ),
        risk_level='medium',
        warnings=(
            'Not financial advice.',
        ),
        compliance=(
            ComplianceRule(
                'not-financial-advice',
                check='notice',
                description='Research aid only, not financial or investment advice.',
                blocking=False),
            ComplianceRule(
                'ack-not-advice',
                check='attestation',
                description='Acknowledge this is research, not investment advice.',
                params={'field': 'acknowledge_not_advice'}),
        ),
        excluded_features=(
            'Automated trading',
            'Scraping Amazon',
        ),
        sources=(
            Source('Can tone of consumer product reviews predict fundamentals? (Jin 2023)', 'https://onlinelibrary.wiley.com/doi/10.1111/jbfa.12680', 'onlinelibrary.wiley.com'),
            Source('The customer knows best (JFE 2018)', 'https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266', 'sciencedirect.com'),
        ),
        video_url='https://www.instagram.com/reel/DeSJlofNaIl/',
        video_date='Oct 9, 2026',
        tags=('investing', 'sentiment', 'research', 'finance', 'signals'),
        sota=('Hedge funds buy review-derived signals; LLM aspect-level sentiment beats lexicon tone. Best '
 "existing implementation: ['The customer knows best: The investment value of consumer opinions' "
 '(J. Financial Economics, '
 '2018)](https://www.sciencedirect.com/science/article/abs/pii/S0304405X18300266). Go beyond: '
 'Aspect-level tone (quality, shipping, price) per brand, mapped to tickers, with an honest '
 'walk-forward back-test. Use it for brand-health monitoring (useful to marketers) rather than '
 'retail trading.'),
    )
