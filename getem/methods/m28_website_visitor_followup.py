"""Method #28: Identify website visitors and email them automatically

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Oct 2, 2026: https://www.instagram.com/reel/Dd_7b41RsOx/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class WebsiteVisitorFollowupTool(Tool):
    spec = ToolSpec(
        slug='website-visitor-followup',
        title='Identify website visitors and email them automatically',
        method='Install PostHog, group visitors into types, send each type an automatic follow-up email',
        summary=('Install PostHog analytics, wait two weeks, group visitor behaviour into types, write a follow-up '
 'email for each type, and auto-send it when someone leaves, using visitor-ID tools for those who '
 "haven't opted in (which he says only find an email about 20% of the time)."),
        inputs=(
            InputField('segments', type='list', description='Behaviour segments from your product analytics: [{segment, pages, events}].', role='corpus'),
            InputField('contacts', type='list', description=('Known contacts who gave you their email: [{email, segment, consent, consent_date}] where consent '
             'is express or implied.'), required=False, default=[], item_schema={'email': 'str',
             'consent': 'str',
             'consent_basis?': 'str',
             'consent_date?': 'str',
             'consent_source?': 'str',
             'unsubscribed?': 'bool'}, role='sensitive'),
            InputField('sender', type='dict', description='Your identity for the footer: {name, business, mailing_address, unsubscribe_url}.'),
            InputField('jurisdiction', type='str', description='Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.', required=False, default='CA', choices=('CA', 'US', 'EU', 'OTHER')),
        ),
        steps=(
            Step(
                'visitor_segments',
                kind='gather',
                description='Load behaviour segments (aggregated).',
                from_input='segments',
                source_hint='Product analytics (e.g. PostHog) cohorts of identified, opted-in users'),
            Step(
                'send_list',
                kind='analyze',
                description='Prepare the send list (consented contacts only).'),
            Step(
                'segment_messages',
                kind='llm',
                description='Draft one helpful follow-up per segment.',
                prompt=('Segments: {{visitor_segments}}\n'
             'Consented recipients per segment: {{send_list}}\n'
             'Write one short, useful follow-up email per segment for contacts who opted in. Do not mention '
             "tracking details ('we saw you visit page X'). Include sender identification: {{sender}} and a "
             'working unsubscribe link.\n'
             'Only draft for segments that have consented recipients. Do not write a footer or unsubscribe '
             'link: the app appends it.')),
            Step(
                'final_drafts',
                kind='analyze',
                description='Attach the CASL footer in code and pair drafts with recipients.'),
        ),
        verdict='Risky',
        verdict_why='Fine for opted-in leads; risky for everyone else, especially in Canada.',
        readability=3,
        research=('Visitor identification mostly works at the company level (reverse IP); person-level matching is '
 'partial and vendors disagree on GDPR compliance. In Canada, CASL needs express or implied '
 'consent before sending commercial emails, so emailing an identified-but-not-opted-in visitor is '
 'a problem.'),
        critique=('Segmenting follow-ups for people who did opt in is good practice. Emailing de-anonymised '
 'visitors is creepy and, under CASL or GDPR, likely non-compliant. Paid partner disclosure: he '
 'says elsewhere that he works with PostHog as a channel partner.'),
        caveats=(
            'Segmenting follow-ups for people who opted in is good practice.',
            ('Emailing de-anonymised visitors is creepy and likely non-compliant under CASL or GDPR; not '
 'implemented.'),
            'He says elsewhere he works with PostHog as a channel partner (paid relationship).',
        ),
        risk_level='high',
        warnings=(
            ('RISKY in the original form. Only contacts with express or implied consent are processed; '
 'anonymous visitors are never identified or emailed.'),
        ),
        compliance=(
            ComplianceRule(
                'casl-consent',
                check='consent_required',
                description=('Commercial electronic messages to Canadians need express or implied consent (CASL). Implied '
             'consent lasts 24 months after a purchase or contract and 6 months after an inquiry; record '
             'consent_basis and consent_date. Every message must identify you and include a working '
             'unsubscribe.'),
                params={'field': 'contacts', 'consent_key': 'consent', 'allowed': ('express', 'implied')}),
            ComplianceRule(
                'gdpr-express-only',
                check='consent_required',
                description=("In the EU, 'implied' consent is not a lawful basis for marketing email: use express (opt-in) "
             'consent.'),
                params={'field': 'contacts',
             'consent_key': 'consent',
             'allowed': ('express',),
             'when': {'jurisdiction': 'EU'}}),
            ComplianceRule(
                'sender-id',
                check='required_keys',
                description='CASL requires sender identification, a mailing address and a working unsubscribe.',
                params={'field': 'sender', 'keys': ['name', 'mailing_address', 'unsubscribe_url']}),
        ),
        excluded_features=(
            'De-anonymising website visitors',
            'Emailing people who did not give consent',
            'Buying or enriching emails for anonymous visitors',
        ),
        sources=(
            Source('How to identify website visitors: 6 methods', 'https://triggerbee.com/blog/identify-website-visitors', 'triggerbee.com'),
            Source('GDPR-compliant visitor identification tools', 'https://www.snitcher.com/blog/gdpr-compliant-visitor-identification-tools', 'snitcher.com'),
            Source('CRTC guidance on implied consent (CASL)', 'https://crtc.gc.ca/eng/com500/guide.htm', 'crtc.gc.ca'),
        ),
        video_url='https://www.instagram.com/reel/Dd_7b41RsOx/',
        video_date='Oct 2, 2026',
        tags=('marketing', 'email', 'analytics'),
        sota=('Behaviour-segmented lifecycle email for opted-in users; company-level (not person-level) reveal '
 'for B2B. Best existing implementation: [PostHog Workflows (behaviour-triggered '
 'email)](https://posthog.com/docs/workflows/email). Go beyond: Auto-cluster opted-in user '
 'behaviour into segments and draft one email per segment (his idea, done compliantly). '
 'Company-level intent alerts to sales, with no automated email to unidentified people.'),
    )

    def analyze_send_list(self, ctx):
        from ..core.compliance import consent_problem
        seen, rows, excluded = set(), [], []
        allowed = ("express",) if ctx.get("jurisdiction") == "EU" else ("express", "implied")
        for c in ctx.get("contacts") or []:
            email = str(c.get("email", "")).strip().lower() if isinstance(c, dict) else ""
            why = consent_problem(c, allowed=allowed) or (None if email else "no email")
            if why or email in seen:
                excluded.append({"email": email, "reason": why or "duplicate"})
                continue
            seen.add(email)
            rows.append({"email": email, "segment": c.get("segment"), "consent": c.get("consent")})
        by_segment = {}
        for r in rows:
            by_segment[r["segment"]] = by_segment.get(r["segment"], 0) + 1
        return {"count": len(rows), "contacts": rows, "per_segment": by_segment, "excluded": excluded}

    def analyze_final_drafts(self, ctx):
        s = ctx.get("sender") or {}
        footer = (f"\n\n--\n{s.get('name', '')}{', ' + s['business'] if s.get('business') else ''}\n"
                  f"{s.get('mailing_address', '')}\nUnsubscribe: {s.get('unsubscribe_url', '')}")
        drafts = ctx.get("segment_messages")
        recipients = (ctx.get("send_list") or {}).get("contacts", [])
        return {"footer": footer.strip(), "drafts_with_footer": (drafts + footer) if isinstance(drafts, str) else drafts,
                "recipients": recipients,
                "note": "Review every draft before sending. This tool drafts; it never sends."}
