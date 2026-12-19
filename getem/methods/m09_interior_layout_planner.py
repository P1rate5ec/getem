"""Method #9: Copy an interior designer's taste with ElevenCreative (paid ad)

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 26, 2026: https://www.instagram.com/reel/DgOWwm7tQFn/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class InteriorLayoutPlannerTool(Tool):
    spec = ToolSpec(
        slug='interior-layout-planner',
        title="Copy an interior designer's taste with ElevenCreative (paid ad)",
        method=('Save 10 rooms you like, give AI your dimensions, get layouts, a video walkthrough and a shopping '
 'list'),
        summary=("A sponsored post for ElevenLabs' ElevenCreative. Save rooms you like, give the tool a photo and "
 'your dimensions, get layout mock-ups and a walkthrough video, then have an agent find real '
 "furniture that fits. Promotes the US$200K 'Year of More' contest and a plan discount."),
        inputs=(
            InputField('room', type='dict', description='Room dimensions in cm: {name, length_cm, width_cm, height_cm, doors, windows}.'),
            InputField('inspiration', type='list', description='Descriptions or links of ~10 rooms you like.', required=False, default=[], role='corpus'),
            InputField('budget', type='float', description='Total budget.', required=False),
            InputField('must_keep', type='list', description='Furniture you already own and will keep, with sizes.', required=False, default=[], role='corpus'),
        ),
        steps=(
            Step(
                'refs',
                kind='gather',
                description='Collect your inspiration rooms.',
                from_input='inspiration',
                source_hint='Your saved images or Pinterest boards, described in text'),
            Step(
                'taste_profile',
                kind='llm',
                description='Summarise the common style across your inspiration.',
                prompt=('Inspiration: {{refs}}\n'
             'Describe the shared style: palette, materials, furniture shapes, lighting, density. List 5 rules '
             'that define this taste.')),
            Step(
                'layouts',
                kind='llm',
                description='Propose 2-3 layouts that fit the measured room.',
                prompt=('Room: {{room}}\n'
             'Keep: {{must_keep}}\n'
             'Taste rules: {{taste_profile}}\n'
             'Propose 2-3 layouts with furniture sizes in cm and clearances (walkways about 90 cm). Check that '
             'everything fits the room dimensions and door swings; flag anything that does not fit.')),
            Step(
                'shopping_list',
                kind='llm',
                description='Build a shopping list within budget.',
                prompt=('Layouts: {{layouts}}\n'
             'Budget: {{budget}}\n'
             'List items with target dimensions and a price range per item; do not invent specific product '
             'prices or stock. Note to measure before buying.')),
        ),
        verdict='Useful with caveats',
        verdict_why="A handy workflow, but it's a sponsored post and the offer has ended.",
        readability=3,
        research=('The contest was real (US$200K in prizes, entries closed Nov 30, winners announced Dec 10), so '
 'that part is now out of date. The caption notes that video generation needs a paid plan.'),
        critique=('Using a mood board plus real measurements is a sensible way to use AI for room planning. AI '
 'mock-ups can get scale and fit wrong, so measure before you buy. It is an ad, so treat the '
 'praise as marketing.'),
        caveats=(
            'The original video is a paid ad for ElevenCreative and the contest has ended.',
            'AI mock-ups can get scale and fit wrong; measure before you buy.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(),
        excluded_features=(),
        sources=(
            Source('The Year of More: $200,000 for what you create next', 'https://elevenlabs.io/blog/the-year-of-more', 'elevenlabs.io'),
            Source('Year of More winners', 'https://join.elevenlabs.io/year-of-more/winners', 'join.elevenlabs.io'),
        ),
        video_url='https://www.instagram.com/reel/DgOWwm7tQFn/',
        video_date='Nov 26, 2026',
        tags=('home', 'design'),
        sota=("Image-edit models that keep room geometry fixed while restyling; 'shop the look' linking to "
 'purchasable furniture; photo → scaled floor plan. Best existing implementation: [Room AI '
 'interior-design model benchmark (Dec 2026)](https://roomai.com/models). Go beyond: Combine a '
 'scaled floor plan (from photo + tape measurements) with a furniture catalogue filtered by real '
 'dimensions, then render. Extract an explicit style spec from 10 saved rooms and use it as a '
 'constraint, not just an image prompt.'),
    )
