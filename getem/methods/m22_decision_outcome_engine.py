"""Method #22: Build a 'Palantir-lite' decision engine

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 4, 2026: https://www.instagram.com/reel/DfUtveRxClI/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class DecisionOutcomeEngineTool(Tool):
    spec = ToolSpec(
        slug='decision-outcome-engine',
        title="Build a 'Palantir-lite' decision engine",
        method='Log past decisions (e.g. quotes) with context and outcomes, then use them to guide the next one',
        summary=('Pull one type of decision, such as pricing quotes, with what you knew at the time and what '
 'happened (signed, paid, ghosted). Ask which prices won, which discounts never mattered, and feed '
 'new quotes through it so it improves.'),
        inputs=(
            InputField('decisions', type='list', description='Past decisions: [{id, category, context, price, outcome, notes}] where outcome is win/loss.', required=False, default=[], role='corpus'),
            InputField('new_situation', type='str', description='The decision you face now.'),
            InputField('min_sample', type='int', description='Minimum decisions per category before trusting a pattern.', required=False, default=10),
        ),
        steps=(
            Step(
                'log',
                kind='gather',
                description='Load the decision log.',
                from_input='decisions',
                source_hint='Your CRM, quoting tool or a spreadsheet'),
            Step(
                'rates',
                kind='analyze',
                description='Win rate by category.',
                analyzer='win_rate',
                params={'source': 'log', 'group_key': 'category', 'outcome_key': 'outcome', 'min_sample': '$min_sample'}),
            Step(
                'advice',
                kind='llm',
                description='Use similar past decisions to guide the new one.',
                prompt=('Decision log: {{log}}\n'
             'Win rates: {{rates}}\n'
             'New situation: {{new_situation}}\n'
             'Find the most similar past decisions, say what they suggest, and how confident to be. Warn about '
             'small samples (<{{min_sample}}) and survivorship bias (lost deals are often under-recorded).')),
        ),
        verdict='Solid',
        verdict_why='A practical, low-risk habit.',
        readability=4,
        research=("Palantir describes its Ontology as representing an organisation's decisions, not just its data, "
 "with objects, links and actions. Angus calls his version 'extremely simplified', which is fair."),
        critique=('Good advice for any service business, and close to basic win/loss analysis. You need enough past '
 'quotes to see patterns, and survivorship bias is a risk.'),
        caveats=(
            'Practical, low-risk habit close to basic win/loss analysis.',
            'Needs enough past decisions to see patterns.',
            'Survivorship bias is a risk.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(),
        excluded_features=(),
        sources=(
            Source('Why create an Ontology?', 'https://palantir.com/docs/foundry/ontology/why-ontology/', 'palantir.com'),
            Source('The Palantir Ontology, explained', 'https://www.bdemerson.com/article/palantir-ontology-explained', 'bdemerson.com'),
        ),
        video_url='https://www.instagram.com/reel/DfUtveRxClI/',
        video_date='Nov 4, 2026',
        tags=('operations', 'analytics', 'sales'),
        sota=('Call-transcript-based win/loss synthesis; enterprise CPQ with win-probability scoring. Best '
 'existing implementation: [Superdots: AI win/loss tools for SMB '
 'teams](https://superdots.sh/blog/ai-win-loss-analysis-tools/). Go beyond: Decision log '
 '(spreadsheet/CRM) + Bayesian win-probability by price band and job type that works with small '
 'samples. Recommend a price range with confidence, and track whether following it improved '
 'margins.'),
    )
