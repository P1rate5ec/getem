"""Method #19: Gamified loyalty: the Prime 'treasure map'

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 10, 2026: https://www.tiktok.com/@angusthenontechnical/video/7706741023724113165). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class GamifiedLoyaltyMapTool(Tool):
    spec = ToolSpec(
        slug='gamified-loyalty-map',
        title="Gamified loyalty: the Prime 'treasure map'",
        method="Codes on receipts unlock pieces of a map; nudge buyers when they're one piece away",
        summary=("Copy Prime's treasure map: give every buyer a code that unlocks a piece of a 12-piece map on a "
 'page you build, email people at 11/12 to push one more purchase, and reward a full map. Ends '
 'with a joke about faking a viral video.'),
        inputs=(
            InputField('business', type='str', description='Your business.'),
            InputField('pieces', type='int', description='How many map pieces/codes complete the map.', required=False, default=5),
            InputField('prize_type', type='str', description='Prize kind.', required=False, default='free_gift', choices=('free_gift', 'discount', 'cash_or_prize_draw')),
            InputField('no_purchase_entry', type='bool', description='Is there a free, no-purchase-necessary way to enter/collect?', required=False, default=False),
            InputField('skill_testing_question', type='bool', description='Will winners answer a skill-testing question (required in Canada for prize draws)?', required=False, default=False),
            InputField('official_rules_drafted', type='bool', description='Have official contest rules been drafted?', required=False, default=False),
            InputField('jurisdiction', type='str', description='Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.', required=False, default='CA', choices=('CA', 'US', 'EU', 'OTHER')),
        ),
        steps=(
            Step(
                'mechanic',
                kind='llm',
                description='Design the collect-to-win mechanic.',
                prompt=('Business: {{business}}; pieces: {{pieces}}; prize type: {{prize_type}}.\n'
             "Design the game: how codes are issued, how pieces unlock, the 'one piece away' reminder (only to "
             'customers who opted in to messages), rarity, and fraud controls.')),
            Step(
                'legal_checklist',
                kind='llm',
                description='List the legal requirements for this prize type.',
                prompt=('Jurisdiction: {{jurisdiction}}; prize type: {{prize_type}}.\n'
             'No-purchase entry: {{no_purchase_entry}}; skill-testing question: {{skill_testing_question}}; '
             'rules drafted: {{official_rules_drafted}}.\n'
             'List what the official rules must cover (eligibility, odds, prize value, dates, how to enter '
             'without buying). For Canada note the Competition Act disclosure duties, the Criminal Code '
             "lottery rules (no-purchase entry + skill-testing question) and Quebec's extra rules. Recommend a "
             'lawyer review. Do not state law as certain.')),
            Step(
                'launch_checklist',
                kind='analyze',
                description='Pre-launch checklist.',
                analyzer='checklist',
                params={'title': 'Launch checklist',
             'items': ['Official rules published',
                       'No-purchase entry method live',
                       'Skill-testing question for Canadian winners',
                       'Quebec rules checked',
                       'Reminder messages only to opted-in customers',
                       'Prize fulfilment plan'],
             'done_map': {'Official rules published': 'official_rules_drafted',
                          'No-purchase entry method live': 'no_purchase_entry',
                          'Skill-testing question for Canadian winners': 'skill_testing_question'}}),
        ),
        verdict='Useful with caveats',
        verdict_why='Real mechanic, legal fine print missing.',
        readability=3,
        research=("Prime's 'Hunt for Hydration' (2024) did use 12 map pieces from 12 bottles with a US$1M prize, "
 'run as a sweepstakes. Prime has also faced lawsuits over other issues.'),
        critique=('Collect-to-win mechanics work, but a cash-prize game tied to purchases is regulated: sweepstakes '
 'and contest rules usually need a no-purchase-necessary entry (and in Canada a skill-testing '
 "question). A small free gift is simpler. Ignore the 'leak a fake video' joke."),
        caveats=(
            'Collect-to-win mechanics work.',
            ('Prize games tied to purchases are regulated: usually a no-purchase-necessary entry and, in '
 'Canada, a skill-testing question.'),
            'A small free gift (no chance element) is simpler.',
            "The video's 'leak a fake video' joke is not implemented.",
        ),
        risk_level='medium',
        warnings=(
            ('Chance-based prizes tied to purchases need official rules, a no-purchase entry and (Canada) a '
 'skill-testing question.'),
        ),
        compliance=(
            ComplianceRule(
                'no-purchase-entry',
                check='attestation',
                description='Prize draws need a no-purchase-necessary entry.',
                params={'field': 'no_purchase_entry', 'when': {'prize_type': 'cash_or_prize_draw'}}),
            ComplianceRule(
                'skill-testing-question',
                check='attestation',
                description='Canadian prize draws need a skill-testing question.',
                params={'field': 'skill_testing_question',
             'when': {'prize_type': 'cash_or_prize_draw', 'jurisdiction': 'CA'}}),
            ComplianceRule(
                'official-rules',
                check='attestation',
                description='Prize draws need published official rules.',
                params={'field': 'official_rules_drafted', 'when': {'prize_type': 'cash_or_prize_draw'}}),
        ),
        excluded_features=(
            "Fake 'leaked' videos or other deceptive hype",
            'Messaging customers who did not opt in',
        ),
        sources=(
            Source("How to enter Prime's $1M treasure hunt", 'https://www.dexerto.com/entertainment/how-to-enter-prime-hydrations-1-million-treasure-hunt-2771368/', 'dexerto.com'),
            Source('Prime Hunt for Hydration sweepstakes', 'https://www.probabilityworks.com/campaigns/prime-hunt-for-hydration', 'probabilityworks.com'),
        ),
        video_url='https://www.tiktok.com/@angusthenontechnical/video/7706741023724113165',
        video_date='Nov 10, 2026',
        tags=('loyalty', 'marketing', 'promotions'),
        sota=('Branded mini-games and collect-to-win mechanics embedded in apps; pay-on-results re-engagement '
 'tokens (Xsolla, Dec 2026). Best existing implementation: '
 '[amicalhq/refref](https://github.com/amicalhq/refref) (★255, last push 2026-12-10). Go beyond: '
 "Open-source 'collect-the-set' widget for Shopify/Stripe with built-in compliance (free entry "
 'route, skill-testing question for Canada, odds/rules page). Use guaranteed rewards (not chance) '
 'to avoid lottery rules entirely.'),
    )
