"""Method #12: Find dirty driveways from space

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 24, 2026: https://www.instagram.com/reel/DgIfQu2NhQL/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class AerialDrivewayDirectMailTool(Tool):
    spec = ToolSpec(
        slug='aerial-driveway-direct-mail',
        title='Find dirty driveways from space',
        method='Compare old and new aerial photos, then mail before/after postcards',
        summary=('Pull aerial photos of a few neighbourhoods (recent and about two years old), have AI score '
 "driveways that got darker, look up owners' mailing addresses, and mail a photo of their driveway "
 'next to an AI-cleaned version.'),
        inputs=(
            InputField('service_area', type='str', description='Neighbourhoods or postal codes you serve.'),
            InputField('candidates', type='list', description='Properties you reviewed: [{address, imagery_date_old, imagery_date_new, stain_score, notes}].', required=False, default=[], role='corpus'),
            InputField('min_stain_score', type='float', description='Minimum 0-10 score to include.', required=False, default=6.0),
            InputField('own_job_photos', type='bool', description='Do you have before/after photos of your own past jobs?', required=False, default=True),
            InputField('imagery_licence_permits_analysis', type='bool', description=('Confirm your imagery licence allows analysis (e.g. Nearmap, your own drone; not Google Maps '
             'screenshots).')),
        ),
        steps=(
            Step(
                'properties',
                kind='gather',
                description='Collect properties with visible driveway staining.',
                from_input='candidates',
                source_hint=('Licensed aerial imagery (e.g. Google Static Maps under its terms, Nearmap) reviewed by a person '
             'or model')),
            Step(
                'targets',
                kind='analyze',
                description='Keep properties above the stain threshold.',
                analyzer='filter_records',
                params={'source': 'properties', 'key': 'stain_score', 'min': '$min_stain_score'}),
            Step(
                'imagery_check',
                kind='llm',
                description='Flag unreliable detections.',
                prompt=('Targets: {{targets}}\n'
             'For each, flag issues: imagery older than 12 months, shadows, parked cars, tree cover. Recommend '
             'which to drop.')),
            Step(
                'postcard',
                kind='llm',
                description='Draft a respectful postcard.',
                prompt=('Service area: {{service_area}}. Own job photos available: {{own_job_photos}}.\n'
             'Write postcard copy offering driveway cleaning. Use before/after photos of OUR OWN past jobs, '
             "not aerial photos of the recipient's home. Include business name, phone and a line to opt out of "
             'future mail.')),
        ),
        verdict='Useful with caveats',
        verdict_why='Works in principle, but the image data is the weak link.',
        readability=4,
        research=('Direct mail works for pressure washers. PostcardMania case studies report jobs from mail '
 'campaigns, such as 8,000 cards leading to 10 responses and about US$80K. But Google Earth '
 "imagery is on average 1–3 years old with no fixed update schedule, so 'recent' may not be "
 'recent. Up-to-date imagery (for example Nearmap) costs money.'),
        critique=("It's creative. The weak points are stale imagery, shadows and cars hiding driveways, and a "
 "creepiness factor (a photo of someone's home from above). A plain neighbourhood mail-drop with "
 'before/after photos of your own jobs may convert just as well.'),
        caveats=(
            'Imagery is often stale; shadows and cars hide driveways.',
            'Mailing someone an aerial photo of their home is creepy; use your own job photos.',
            'A plain neighbourhood mail-drop may convert just as well.',
        ),
        risk_level='medium',
        warnings=(
            "Respect imagery licence terms; do not put aerial photos of a recipient's home on the mailer.",
        ),
        compliance=(
            ComplianceRule(
                'imagery-licence',
                check='attestation',
                description=('Imagery terms often forbid deriving data; use licensed imagery. Postcards must not mention '
             'observed property condition.'),
                params={'field': 'imagery_licence_permits_analysis'}),
        ),
        excluded_features=(
            "Printing aerial images of the recipient's home on mailers",
        ),
        sources=(
            Source('Google Earth imagery updates and historical imagery', 'https://support.google.com/earth/community-guide/259934888/google-earth-imagery-updates-and-historical-imagery?hl=en', 'support.google.com'),
            Source('Pressure washing direct mail case study', 'https://www.postcardmania.com/case-studies/pressure-washing/greer-south-carolina/', 'postcardmania.com'),
        ),
        video_url='https://www.instagram.com/reel/DgIfQu2NhQL/',
        video_date='Nov 24, 2026',
        tags=('local-services', 'direct-mail'),
        sota=('Per-parcel AI detections (roof condition, pools, solar, debris, surfaces) over frequent high-res '
 'captures; DINOv3-based change detection in research (2026). Best existing implementation: '
 '[Nearmap Property AI](https://www.nearmap.com/artificial-intelligence). Go beyond: Segment '
 'driveways with segment-geospatial on a licensed recent imagery source, then compare brightness '
 'within the driveway mask across two dates with shadow/vehicle masking. Pitch by neighbourhood '
 "('homes on your street with stained driveways') rather than a photo of one person's property, to "
 'reduce creepiness.'),
    )
