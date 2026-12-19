"""Method #5: Learn a company's internal lingo before you reach out

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 4, 2026: https://www.instagram.com/reel/DgiG9xXtVQy/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class CompanyLingoResearchTool(Tool):
    spec = ToolSpec(
        slug='company-lingo-research',
        title="Learn a company's internal lingo before you reach out",
        method="Map a target team's vocabulary from public material, then write a tailored pitch",
        summary=('Inspired by Kevin Mitnick: download public repos, guides and training videos, have AI map the '
 'words teams use for products and teams, talk to junior staff (honestly, he stresses) and make a '
 'slightly wrong guess so they correct you, then email the decision maker using their language.'),
        inputs=(
            InputField('company', type='str', description='Target company.'),
            InputField('team', type='str', description='Team or function you want to sell to.', required=False, default=''),
            InputField('public_urls', type='list', description='Public pages to read: careers posts, blog, investor pages.', required=False, default=[], role='corpus'),
            InputField('public_documents', type='list', description=('Public text you collected: job posts, docs, engineering blogs, talks, filings: [{text, '
             'source_url}].'), required=False, default=[], role='corpus'),
            InputField('your_offer', type='str', description='What you sell, in one or two sentences.'),
        ),
        steps=(
            Step(
                'docs',
                kind='gather',
                description="Collect the company's public writing.",
                from_input='public_documents',
                source_hint='Job postings, public docs, engineering blog, conference talks, annual reports',
                connector='fetch_pages',
                connector_params={'urls': '$public_urls'}),
            Step(
                'lingo',
                kind='analyze',
                description='Extract the terms and phrases the team uses.',
                analyzer='keyword_frequency',
                params={'source': 'docs', 'top': 30}),
            Step(
                'glossary',
                kind='llm',
                description='Build a glossary of their internal vocabulary.',
                prompt=('Company: {{company}}, team: {{team}}\n'
             'Public documents: {{docs}}\n'
             'Frequent terms/phrases: {{lingo}}\n'
             '\n'
             'Build a glossary: term -> what it seems to mean -> source URL. Mark anything inferred as '
             "'inferred'. List the team's stated priorities and problems in their own words.")),
            Step(
                'pitch',
                kind='llm',
                description='Write an honest, tailored outreach message.',
                prompt=('Glossary and priorities: {{glossary}}\n'
             'Our offer: {{your_offer}}\n'
             '\n'
             'Write a short, honest outreach note to the {{team}} team at {{company}} that uses their '
             'vocabulary correctly, names one specific problem they publicly describe, and says who we are and '
             'why we are writing. Do not use deliberate mistakes, false pretexts or pretend familiarity.')),
        ),
        verdict='Useful with caveats',
        verdict_why='Good research habit, framed in an ethically shaky way.',
        readability=3,
        research=("Mitnick's social engineering relied on pretexting: using insider vocabulary to seem legitimate. "
 'IBM defines pretexting as a made-up story used to manipulate people. Angus changes it to honest '
 'research, which is just good account research for sales or job hunting.'),
        critique=("The research part (read public docs, mirror the customer's language) is standard, effective "
 "sales practice. The 'wrong on purpose' trick to get people to correct you is mildly "
 'manipulative, and leaning on Mitnick invites misuse. Bothering junior staff for intel can hurt '
 'your reputation.'),
        caveats=(
            "Mirroring a customer's language is standard, effective sales practice.",
            ("The video's 'say it wrong on purpose so they correct you' trick is manipulative and is not "
 'implemented.'),
            'Pumping junior staff for internal information can damage your reputation.',
        ),
        risk_level='medium',
        warnings=(
            'Use public material and honest outreach only. No pretexting or social-engineering tactics.',
        ),
        compliance=(
            ComplianceRule(
                'honest-outreach',
                check='notice',
                description=('Outreach must identify you and your purpose; no pretexts or deliberate errors to elicit '
             'information.'),
                blocking=False),
        ),
        excluded_features=(
            "'Wrong on purpose' elicitation tactics",
            'Pretexting or social engineering employees for internal information',
        ),
        sources=(
            Source('Social engineering from Kevin Mitnick', 'https://henrikwarne.com/2015/12/27/social-engineering-from-kevin-mitnick/', 'henrikwarne.com'),
            Source('What is pretexting?', 'https://www.ibm.com/think/topics/pretexting', 'ibm.com'),
        ),
        video_url='https://www.instagram.com/reel/DgiG9xXtVQy/',
        video_date='Dec 4, 2026',
        tags=('sales', 'b2b', 'research'),
        sota=('Agents that run continuously across every account, write structured fields back to the CRM, and '
 'cite sources. Best existing implementation: [Clay Account Research '
 "Agents](https://university.clay.com/docs/account-research-agents). Go beyond: A 'company "
 "glossary' extractor: crawl public docs, GitHub READMEs, engineering blogs, job descriptions and "
 'conference transcripts → term, meaning, team, source link. Use it honestly: to ask better '
 'questions and mirror language, not to pose as an insider (pretexting).'),
    )
