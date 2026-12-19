"""Method #8: An agent that builds websites for local businesses

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 30, 2026: https://www.instagram.com/reel/DgXplbuRZBs/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class LocalBusinessSiteOutreachTool(Tool):
    spec = ToolSpec(
        slug='local-business-site-outreach',
        title='An agent that builds websites for local businesses',
        method='Autonomous agent finds local HVAC firms, builds them a website, mails a postcard',
        summary=('He cites someone whose agent finds local HVAC companies, builds them websites and mails '
 'postcards, reportedly making US$8,000 a month. Other agents scrape planning applications to find '
 "businesses about to open and sell them services. His caption admits most 'autonomous money' "
 'claims are really people making money using AI.'),
        inputs=(
            InputField('niche', type='str', description="Business type, e.g. 'HVAC'."),
            InputField('area', type='str', description='City or region.'),
            InputField('businesses', type='list', description='Businesses you found: [{name, address, website, rating, reviews}].', required=False, default=[], role='corpus'),
            InputField('channel', type='str', description='Outreach channel.', required=False, default='postcard', choices=('postcard', 'email', 'phone')),
            InputField('jurisdiction', type='str', description='Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.', required=False, default='CA', choices=('CA', 'US', 'EU', 'OTHER')),
        ),
        steps=(
            Step(
                'prospects',
                kind='gather',
                description='Collect local businesses with weak or no websites.',
                from_input='businesses',
                source_hint='Google Places API (official) or local directories; do not scrape Maps',
                connector='osm_businesses',
                connector_params={'area': '$area', 'niche': '$niche'}),
            Step(
                'no_site',
                kind='analyze',
                description='Keep businesses with no website listed.',
                analyzer='filter_records',
                params={'source': 'prospects', 'key': 'website', 'missing_or_empty': True}),
            Step(
                'site_brief',
                kind='llm',
                description='Draft a one-page site brief per prospect from public facts only.',
                prompt=('Prospects without a website: {{no_site}}\n'
             'Niche: {{niche}}, area: {{area}}\n'
             '\n'
             'For each, write a short site outline (services, service area, call-to-action) using only facts '
             'in the input. Mark anything to confirm with the owner.')),
            Step(
                'outreach',
                kind='llm',
                description='Draft a compliant first contact.',
                prompt=('Channel: {{channel}}. Jurisdiction: {{jurisdiction}}.\n'
             'Write one short first-contact message offering the draft site, with your real business name, '
             'address and a clear opt-out line. If channel is email and jurisdiction is CA, note that CASL '
             'applies to unsolicited commercial email and suggest a postcard or a phone call instead unless '
             'the address is conspicuously published for business inquiries and the message relates to their '
             'business role.')),
        ),
        verdict='Overhyped',
        verdict_why='Unverified income claim and a thin method.',
        readability=2,
        research=("I could not find a verifiable source for the US$8,000/month claim. 'Build the site first, then "
 "pitch it' is a long-running web-design sales tactic, and planning applications are public "
 'records in many places.'),
        critique=('Low on detail. The money claim is unverified, and cold-pitching pre-built sites has low '
 'conversion. A postcard sidesteps email anti-spam rules (in Canada, CASL covers electronic '
 'messages), which is a quiet plus.'),
        caveats=(
            'The income claim is unverified.',
            'Cold-pitching pre-built sites has low conversion.',
            'Postcards sidestep email anti-spam rules; in Canada CASL covers electronic messages.',
        ),
        risk_level='medium',
        warnings=(
            'Unsolicited commercial email to Canadians is restricted by CASL; prefer mail or a phone call.',
        ),
        compliance=(
            ComplianceRule(
                'no-casl-email',
                check='allowed_choice',
                description=('Cold commercial email or SMS to Canadian businesses needs consent under CASL; use postcards or '
             'an identified phone call.'),
                params={'field': 'channel', 'values': ['postcard', 'phone'], 'when': {'jurisdiction': 'CA'}}),
        ),
        excluded_features=(
            'Scraping Google Maps',
            'Bulk cold email without consent',
        ),
        sources=(
            Source('CASL: getting consent to send email', 'https://ised-isde.canada.ca/site/canada-anti-spam-legislation/en/getting-consent-send-email', 'ised-isde.canada.ca'),
        ),
        video_url='https://www.instagram.com/reel/DgXplbuRZBs/',
        video_date='Nov 30, 2026',
        tags=('agency', 'local-business', 'sales', 'outreach'),
        sota=('End-to-end: scrape → qualify (no site / bad site / low reviews) → generate a live demo on a '
 'subdomain → personalised outreach → hosting retainer. Best existing implementation: [SitePitch '
 '(find businesses without websites, deploy demo '
 'sites)](https://sitepitch.live/lead-generation-for-web-agencies). Go beyond: Use the official '
 'Places API for discovery and physical mail (postcard with a QR to the demo) for first contact — '
 'compliant in Canada. Permit-feed trigger: watch municipal open-data business-licence and '
 'building-permit feeds for businesses about to open (Toronto, Ottawa etc. publish these).'),
    )
