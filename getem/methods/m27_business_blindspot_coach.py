"""Method #27: Replace a $15K coaching programme with AI

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Oct 5, 2026: https://www.tiktok.com/@angusthenontechnical/video/7693278061743115533). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class BusinessBlindspotCoachTool(Tool):
    spec = ToolSpec(
        slug='business-blindspot-coach',
        title='Replace a $15K coaching programme with AI',
        method='Have AI audit your business data for blind spots, then find how experts solved the same problems',
        summary=("Citing Steven Bartlett's guests on investing in education and coaching, he suggests having AI "
 "read your connected business software, list the 'brutal truth' problems, then search where "
 'experts in your niche talk and report how others solved them.'),
        inputs=(
            InputField('business_summary', type='str', description='What the business does and its goals.'),
            InputField('metrics', type='dict', description='Key numbers you choose to share (revenue, churn, CAC, margins...). Remove personal data first.', required=False, default={}),
            InputField('known_problems', type='list', description='Problems you already know about.', required=False, default=[], role='corpus'),
            InputField('data_redacted', type='bool', description='Confirm you removed customer personal data before sharing.'),
        ),
        steps=(
            Step(
                'blind_spots',
                kind='llm',
                description='Audit for blind spots.',
                prompt=('Business: {{business_summary}}\n'
             'Metrics: {{metrics}}\n'
             'Known problems: {{known_problems}}\n'
             'List the 5 biggest likely blind spots, each with the metric that reveals it, and the question to '
             'ask next. Say where data is missing.')),
            Step(
                'expert_playbooks',
                kind='llm',
                description='Find how others solved similar problems.',
                prompt=('Blind spots: {{blind_spots}}\n'
             'For each, describe well-known approaches experts use (by type, e.g. cohort analysis, pricing '
             'tests), and what to read next by topic. Do not invent book titles, people or case studies.')),
            Step(
                'accountability',
                kind='analyze',
                description='Weekly accountability checklist.',
                analyzer='checklist',
                params={'title': 'Weekly review',
             'items': ['Review the 3 key metrics',
                       'One experiment shipped',
                       'Blind-spot question answered',
                       'Note what changed and why']}),
        ),
        verdict='Useful with caveats',
        verdict_why='Sensible, but vague.',
        readability=3,
        research=("I didn't find a source for the 'number one reason' claim about Bartlett's guests. His own view "
 'that AI gives average advice but is good at reading your data matches common reports on what AI '
 'is good and bad at.'),
        critique=("A reasonable way to use AI as an analyst. It isn't a substitute for a coach who holds you "
 'accountable. Giving an AI access to all your business data raises privacy and security '
 'questions.'),
        caveats=(
            'Reasonable use of AI as an analyst.',
            'Not a substitute for a coach who holds you accountable.',
            'Sharing all business data with an AI raises privacy and security questions.',
        ),
        risk_level='medium',
        warnings=(
            'Remove customer personal data before sending anything to an LLM provider.',
        ),
        compliance=(
            ComplianceRule(
                'redaction',
                check='attestation',
                description='Customer personal data must be removed before analysis.',
                params={'field': 'data_redacted'}),
        ),
        excluded_features=(),
        sources=(),
        video_url='https://www.tiktok.com/@angusthenontechnical/video/7693278061743115533',
        video_date='Oct 5, 2026',
        tags=('business', 'analytics', 'coaching'),
        sota=('Agents connected to business systems that report issues; research suggests AI coaching can help '
 'with goal attainment but human coaching still leads on some outcomes. Best existing '
 'implementation: '
 '[Zafer-Liu/Data-Analysis-Agent](https://github.com/Zafer-Liu/Data-Analysis-Agent) (★2,646, last '
 'push 2026-12-07). Go beyond: Weekly check-in agent with commitments, follow-up and metrics, '
 "using least-privilege read-only connectors. Pair 'brutal truths' with sourced expert solutions "
 '(forums, talks) and track which were tried.'),
    )
