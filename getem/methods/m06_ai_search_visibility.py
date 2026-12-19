"""Method #6: Get ChatGPT to recommend your product

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 2, 2026: https://www.instagram.com/reel/Dgc5GE1RmSs/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class AiSearchVisibilityTool(Tool):
    spec = ToolSpec(
        slug='ai-search-visibility',
        title='Get ChatGPT to recommend your product',
        method=('AI-search visibility: fake Reddit threads (then dropped) in favour of honest comparison pages '
 'and a real community'),
        summary=('First he describes AI-generated fake Reddit accounts arguing about your product. Then he says it '
 "is 'getting patched' and recommends honest 'free/cheap alternatives to X' pages and a real "
 'subreddit answering real questions, citing Tally.'),
        inputs=(
            InputField('product', type='str', description='Your product and category.'),
            InputField('competitors', type='list', description='Competitors buyers compare you with.', required=False, default=[], role='corpus'),
            InputField('buyer_questions', type='list', description="Questions buyers ask AI assistants, e.g. 'best free form builder'.", role='corpus'),
            InputField('ai_answers', type='list', description='Answers you captured from AI assistants: [{assistant, question, answer, cited_urls}].', required=False, default=[], role='corpus'),
            InputField('honest_differentiators', type='list', description='Verifiable facts about how you differ.', required=False, default=[], role='corpus'),
        ),
        steps=(
            Step(
                'answers',
                kind='gather',
                description='Collect what AI assistants currently say.',
                from_input='ai_answers',
                source_hint='Ask each assistant by hand and save the answer and cited URLs',
                connector='llm_probe',
                connector_params={'questions': '$buyer_questions', 'samples': 1}),
            Step(
                'visibility',
                kind='analyze',
                description='Share of AI answers that mention you vs competitors.',
                analyzer='mention_rate',
                params={'source': 'answers', 'brand': '$product', 'competitors': '$competitors'}),
            Step(
                'gap_analysis',
                kind='llm',
                description='Find where you are missing and which sources the assistants cite.',
                prompt=('Product: {{product}}; competitors: {{competitors}}\n'
             'Buyer questions: {{buyer_questions}}\n'
             'Captured AI answers: {{answers}}\n'
             '\n'
             'For each question: is {{product}} mentioned? Which URLs/sources are cited? What kind of page '
             '(comparison, review, docs, forum thread) gets cited? List the gaps.\n'
             'Mention share (computed): {{visibility}}'),
                output_schema={'type': 'object',
             'properties': {'questions_missing_you': {'type': 'array',
                                                      'items': {'type': 'object',
                                                                'properties': {'question': {'type': 'string'},
                                                                               'who_is_named': {'type': 'array',
                                                                                                'items': {'type': 'string'}},
                                                                               'why_likely': {'type': 'string'}},
                                                                'required': ['question',
                                                                             'who_is_named',
                                                                             'why_likely']}},
                            'cited_sources_to_earn': {'type': 'array',
                                                      'items': {'type': 'object',
                                                                'properties': {'url_or_site': {'type': 'string'},
                                                                               'how_to_earn_honestly': {'type': 'string'}},
                                                                'required': ['url_or_site',
                                                                             'how_to_earn_honestly']}},
                            'technical_checks': {'type': 'array', 'items': {'type': 'string'}}},
             'required': ['questions_missing_you', 'cited_sources_to_earn', 'technical_checks']}),
            Step(
                'content_plan',
                kind='llm',
                description='Plan honest pages and community participation.',
                prompt=('Gaps: {{gap_analysis}}\n'
             'Verifiable differentiators: {{honest_differentiators}}\n'
             '\n'
             'Propose: (1) honest comparison pages ({{product}} vs each competitor) with fair, checkable '
             'claims; (2) docs/FAQ pages that answer the buyer questions directly; (3) how to take part in '
             'real communities as a disclosed representative. Every claim must be checkable; flag any claim '
             'that needs a source.')),
        ),
        verdict='Useful with caveats',
        verdict_why='Ends on solid advice after describing a banned tactic.',
        readability=3,
        research=('Research reported by 404 Media shows a short Reddit snippet can sway AI search answers, so the '
 "threat is real. Fake accounts break Reddit's rules on manipulated content, and the US FTC's 2024 "
 "rule bans fake reviews and sock-puppet testimonials, with fines per violation. Tally's "
 'co-founder says about 43% of new users who answered a survey came via AI assistants, credited to '
 'honest comparison pages, Reddit answers and reviews. That figure is self-reported.'),
        critique=('The honest half is good advice. Spending half the video on a fraud tactic, even as a joke, is a '
 'problem: viewers can copy it. The Tally number is real but comes from a signup survey.'),
        caveats=(
            'The honest half (comparison pages, a real community) is good advice.',
            ('Fake Reddit threads or sock-puppet accounts break platform rules and consumer-protection law; '
 'not implemented.'),
            'The Tally figure in the video comes from a signup survey, so it is self-reported.',
        ),
        risk_level='medium',
        warnings=(
            'Honest pages and disclosed participation only. No fake accounts, threads or reviews.',
        ),
        compliance=(
            ComplianceRule(
                'disclosed-participation',
                check='notice',
                description='Always disclose your affiliation when you mention your product in communities.',
                blocking=False),
        ),
        excluded_features=(
            'Creating fake Reddit threads, accounts, upvotes or reviews',
        ),
        sources=(
            Source('It is trivially easy to use Reddit to manipulate AI search', 'https://www.404media.co/it-is-trivially-easy-to-use-reddit-to-manipulate-ai-search-research-suggests/', '404media.co'),
            Source('Reddit: manipulated content and misleading behaviour', 'https://support.reddithelp.com/hc/en-us/articles/41180423371156-Manipulated-Content-and-Misleading-Behavior', 'reddithelp.com'),
            Source('FTC rules on sock puppets and paid posts', 'https://yclcpa.com/en/insights/ftc-fake-review-rule-reddit-astroturfing-undisclosed-paid-posts', 'yclcpa.com'),
            Source('Tally founder: 43% of new users find us through AI search', 'https://reddit.com/r/SaaS/comments/1y54kft/43_of_our_new_users_find_us_through_ai_search/', 'reddit.com'),
        ),
        video_url='https://www.instagram.com/reel/Dgc5GE1RmSs/',
        video_date='Dec 2, 2026',
        tags=('marketing', 'seo', 'geo'),
        sota=('Prompt-panel tracking across ChatGPT/Perplexity/Gemini/AI Overviews, share-of-voice and '
 "citation-source analysis, AI-crawler log analytics, and agent 'skills' that rewrite pages for "
 'citability. 2026 adds MCP servers so agents can query visibility data. Best existing '
 'implementation: [GEO: Generative Engine Optimization (Aggarwal et al., KDD '
 '2024)](https://arxiv.org/abs/2311.09735). Go beyond: Citation-graph mapper: for a category, '
 'collect which URLs each engine cites, then produce an outreach list of legitimate places to be '
 "included (reviews, comparisons, docs). Generate honest 'alternatives to X' and comparison pages "
 'with structured data and verifiable claims, then measure citation lift with a before/after '
 'prompt panel.'),
    )
