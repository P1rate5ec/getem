"""Method #26: Vibe-code your job referrals

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Oct 7, 2026: https://www.instagram.com/reel/DeNjir4xlrG/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class ReferralOutreachTool(Tool):
    spec = ToolSpec(
        slug='referral-outreach',
        title='Vibe-code your job referrals',
        method=('Analyse LinkedIn connections and new hires, sort them into four personality types, tailor '
 'outreach for referrals'),
        summary=('Export your LinkedIn connections, find newly hired or promoted people with a sales-data tool, '
 'sort everyone into four types (confident, influencer, steady, introverted techie) and write '
 "messages that match each one's style."),
        inputs=(
            InputField('target_role', type='str', description='Role you want.'),
            InputField('target_companies', type='list', description='Companies you are aiming for.', role='corpus'),
            InputField('connections', type='list', description='Your connections export: [{name, company, title, connected_on, notes}].', required=False, default=[], role='corpus'),
            InputField('your_background', type='str', description='Two or three lines about you.'),
        ),
        steps=(
            Step(
                'network',
                kind='gather',
                description='Load your own connections export.',
                from_input='connections',
                source_hint="LinkedIn 'Download your data' Connections.csv (your own data; no scraping)"),
            Step(
                'at_targets',
                kind='analyze',
                description='Keep connections at target companies.'),
            Step(
                'archetypes',
                kind='llm',
                description='Suggest a message style per contact.',
                prompt=('Contacts at target companies: {{at_targets}}\n'
             'For each, suggest which of four broad communication styles may fit (direct/results, '
             'friendly/relationship, analytical/detail, big-picture/ideas) based only on their title and '
             'notes, marked as a guess.')),
            Step(
                'messages',
                kind='llm',
                description='Draft personal referral requests to send yourself.',
                prompt=('Styles: {{archetypes}}\n'
             'Role: {{target_role}}; background: {{your_background}}\n'
             'Draft one short, personal message per contact asking for advice or a referral, adapted to the '
             'suggested style. These are drafts to edit and send by hand, one at a time.')),
        ),
        verdict='Solid',
        verdict_why='Well-supported core idea.',
        readability=4,
        research=("Referrals really do outperform: Ashby's study of 38M+ applications found referred candidates "
 'were about 1% of volume but around 40% reached interview. The four types look like the DISC '
 'model, which is popular but has weak scientific backing.'),
        critique=('Networking for referrals is one of the best-supported job-search tactics. Mass automation and '
 'scraping LinkedIn can get your account restricted. Keep messages personal and send them '
 'yourself.'),
        caveats=(
            'Referrals are one of the best-supported job-search tactics.',
            'Mass automation or scraping LinkedIn can get your account restricted.',
            "Personality 'archetypes' are rough guesses; keep messages personal and send them yourself.",
        ),
        risk_level='medium',
        warnings=(
            'Send messages manually; no bulk automation on LinkedIn.',
        ),
        compliance=(
            ComplianceRule(
                'manual-send',
                check='notice',
                description='Drafts only; send each message yourself. No automated LinkedIn messaging or scraping.',
                blocking=False),
        ),
        excluded_features=(
            'Automated LinkedIn messaging or scraping',
        ),
        sources=(
            Source('Are referred candidates more likely to get hired?', 'https://www.ashbyhq.com/talent-trends-report/reports/referrals', 'ashbyhq.com'),
            Source('Job referrals: why 6% of applicants got 29% of hires', 'https://linkedinrank.com/blogs/job-referrals-why-they-work', 'linkedinrank.com'),
        ),
        video_url='https://www.instagram.com/reel/DeNjir4xlrG/',
        video_date='Oct 7, 2026',
        tags=('career', 'networking', 'outreach'),
        sota=('RAG-personalised connection notes, alumni/HR finding, auto-send (risky). Best existing '
 'implementation: '
 '[FarzamHejaziK/claude-linkedin-assistant](https://github.com/FarzamHejaziK/claude-linkedin-assistant) '
 '(★244, last push 2026-06-09). Go beyond: Work from your own LinkedIn data export (allowed) — '
 'rank contacts by closeness to target companies, draft messages, and send manually. Score each '
 'draft for specificity (mentions shared context) instead of personality type.'),
    )

    def analyze_at_targets(self, ctx):
        targets = {c.lower() for c in ctx.get("target_companies") or []}
        keep = [c for c in ctx.get("network") or [] if isinstance(c, dict)
                and str(c.get("company", "")).lower() in targets]
        return {"count": len(keep), "contacts": keep}
