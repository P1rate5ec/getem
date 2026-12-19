"""Method #1: Use AI to win government seed funding (SBIR)

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 10, 2026: https://www.instagram.com/reel/Dgx1wTLyu5n/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class SbirAwardResearchTool(Tool):
    spec = ToolSpec(
        slug='sbir-award-research',
        title='Use AI to win government seed funding (SBIR)',
        method='Mine past SBIR awards to shape your application',
        summary=("Tell your AI your startup idea, have it read every project funded by America's Seed Fund "
 '(SBIR/STTR), pick the 30 most similar, drop the ones that later failed, find patterns, then '
 "draft the application and pitch. Calls approval 'kinda jailbreakable'."),
        inputs=(
            InputField('project_summary', type='str', description='Plain description of your R&D project and the problem it solves.'),
            InputField('topic_keywords', type='list', description="Keywords to search past awards with, e.g. ['battery recycling'].", role='corpus'),
            InputField('past_awards', type='list', description='Past award records you exported (title, abstract, agency, year, amount).', required=False, default=[], role='corpus'),
            InputField('applicant_country', type='str', description='Where your company is owned and based.', required=False, default='CA'),
            InputField('jurisdiction', type='str', description='Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.', required=False, default='CA', choices=('CA', 'US', 'EU', 'OTHER')),
        ),
        steps=(
            Step(
                'awards',
                kind='gather',
                description='Collect past funded awards on your topic.',
                from_input='past_awards',
                source_hint='SBIR.gov award search export (CSV/JSON) or api.www.sbir.gov public API',
                connector='sbir_awards',
                connector_params={'keywords': '$topic_keywords'}),
            Step(
                'award_terms',
                kind='analyze',
                description='Find the recurring language in funded abstracts.',
                analyzer='keyword_frequency',
                params={'source': 'awards', 'text_key': 'abstract'}),
            Step(
                'eligibility',
                kind='llm',
                description='Check who can apply and suggest programmes that fit your country.',
                prompt=('Applicant country: {{applicant_country}}\n'
             'Project: {{project_summary}}\n'
             '\n'
             '1. State plainly whether this applicant can apply to US SBIR/STTR (it requires a US-owned, '
             "US-based small business; answer 'unknown' if ownership is unclear).\n"
             '2. If the applicant is Canadian, list Canadian alternatives to check, such as NRC IRAP and the '
             'SR&ED tax credit, and say what to confirm on each official site.\n'
             '3. List eligibility questions the applicant must answer before writing anything.\n'
             'Do not quote dollar amounts or deadlines unless they appear in the input.')),
            Step(
                'pattern_brief',
                kind='llm',
                description='Turn funded-award patterns into an honest proposal outline.',
                prompt=('Funded award records:\n'
             '{{awards}}\n'
             '\n'
             'Most common terms and phrases in funded abstracts:\n'
             '{{award_terms}}\n'
             '\n'
             'Our project: {{project_summary}}\n'
             '\n'
             'Write a proposal outline that:\n'
             '- names the 3-5 themes reviewers funded most often (cite award titles from the records, never '
             'invent any);\n'
             "- maps each theme to a real strength of our project, or marks it 'gap: needs real R&D work';\n"
             '- covers technical innovation, team and commercial potential, which reviewers score;\n'
             '- warns where copying phrasing would not substitute for an actual R&D plan.')),
        ),
        verdict='Useful with caveats',
        verdict_why='The research step is solid, but the pitch oversells the odds and skips who can apply.',
        readability=4,
        research=('SBIR is real non-dilutive federal R&D funding. Base guidance is about US$150K for Phase I and '
 'US$1M for Phase II, with higher ceilings (about US$336K / US$2.24M as of Oct 2026); NSF says a '
 "company can get up to US$2M in total. NSF's Phase I success rate is roughly 14–20%, and it "
 'starts with a Project Pitch. Past awards are public on SBIR.gov, so studying them is a normal, '
 'recommended step.'),
        critique=("Studying funded awards is good advice. Calling it 'jailbreakable' is hype: reviewers score "
 'technical innovation, the team and commercial potential, and copying patterns does not replace a '
 'real R&D plan. He leaves out that SBIR is US-only (you need a US-owned, US-based small '
 'business). Bobby, as a Canadian, would want to look at IRAP or SR&ED instead.'),
        caveats=(
            ('SBIR/STTR is US-only: the business must be US-owned and US-based. Canadians should look at NRC '
 'IRAP or SR&ED instead.'),
            ("Pattern-matching funded abstracts helps framing; it does not 'jailbreak' review. Reviewers score "
 'innovation, team and commercial potential.'),
            'Funding odds are low; the video oversells them.',
        ),
        risk_level='low',
        warnings=(),
        compliance=(
            ComplianceRule(
                'eligibility-notice',
                check='notice',
                description='Confirm eligibility on the official programme site before applying.',
                blocking=False),
            ComplianceRule(
                'sbir-us-only',
                check='allowed_choice',
                description=('US SBIR/STTR needs a US-owned, US-based small business. Canadian applicants: see NRC IRAP and '
             'SR&ED instead (the report covers both).'),
                blocking=False,
                params={'field': 'applicant_country', 'values': ['US', 'USA', 'United States']}),
        ),
        excluded_features=(
            'Fabricating results, team members or letters of support in an application',
        ),
        sources=(
            Source('SBIR Phase I, II and III, explained', 'https://www.azcunadynamics.com/blog/sbir-phases-explained', 'azcunadynamics.com'),
            Source('NSF SBIR/STTR solicitation 26-510', 'https://www.nsf.gov/funding/opportunities/small-business-innovation-research-small-business-technology/nsf26-510/solicitation', 'nsf.gov'),
            Source('NSF SBIR success rates', 'https://getcada.com/insights/nsf-sbir-success-rates', 'getcada.com'),
        ),
        video_url='https://www.instagram.com/reel/Dgx1wTLyu5n/',
        video_date='Dec 10, 2026',
        tags=('funding', 'grants', 'research'),
        sota=('2026 tools combine award-database retrieval with section-by-section drafting and '
 'commercialisation plans; MCP servers (Dec 2026) now expose SBIR/SAM data directly to agents. A '
 "notable side-trend: 'humanizer' tools such as AIScientists-Dev/academic-humanizer (★7.5K) aimed "
 'at stripping AI tells from proposals — a sign that agencies and reviewers are watching for '
 'AI-written text. Best existing implementation: [SBIR.gov Data Resources & Awards '
 'API](https://www.sbir.gov/data-resources). Go beyond: Join SBIR award records → Phase II '
 'conversion → later SAM.gov contracts to estimate which topic/agency patterns actually lead to '
 "Phase II (a real 'survivor' signal, not just similarity). Reviewer-simulation agent that scores "
 'a draft against the published solicitation criteria and the NSF Project Pitch rubric.'),
    )
