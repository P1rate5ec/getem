"""Method #29: Ryan Serhant's 'keep sending value' follow-up

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Sep 30, 2026: https://www.tiktok.com/@angusthenontechnical/video/7691464226547846414). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class ValueBasedFollowupTool(Tool):
    spec = ToolSpec(
        slug='value-based-followup',
        title="Ryan Serhant's 'keep sending value' follow-up",
        method='Use new content to re-engage quiet CRM contacts, ranked by relevance',
        summary=("Serhant's team keeps sending useful things until you reply. Save each new article in a database, "
 "find contacts in your CRM who've gone quiet, have a small model rate how relevant the article is "
 'to each, and email the most relevant ones.'),
        inputs=(
            InputField('contacts', type='list', description=('Quiet CRM contacts: [{name, email, interests, last_contact, consent}] (consent: express or '
             'implied).'), role='sensitive'),
            InputField('new_content', type='list', description='New things worth sharing: [{title, url, topic}].', role='corpus'),
            InputField('max_per_contact_per_month', type='int', description='Frequency cap.', required=False, default=2),
            InputField('jurisdiction', type='str', description='Where you operate: CA (Canada), US, EU or OTHER. Drives legal checks.', required=False, default='CA', choices=('CA', 'US', 'EU', 'OTHER')),
        ),
        steps=(
            Step(
                'crm',
                kind='gather',
                description='Load quiet contacts.',
                from_input='contacts',
                source_hint='Your CRM export'),
            Step(
                'content',
                kind='gather',
                description='Load new content.',
                from_input='new_content',
                source_hint='Your blog, videos, case studies, listings'),
            Step(
                'matches',
                kind='analyze',
                description='Rank contact-content matches.'),
            Step(
                'messages',
                kind='llm',
                description='Draft value-first messages.',
                prompt=('Matches: {{matches}}\n'
             "For each match write a 2-3 sentence note that leads with the useful thing (not 'just checking "
             "in'), says why it fits them, and includes an easy opt-out line. Cap: "
             '{{max_per_contact_per_month}} per contact per month.')),
        ),
        verdict='Solid',
        verdict_why='Matches proven sales practice.',
        readability=3,
        research=("Serhant's 'follow up with value, without expecting a response' and 'follow up until they buy, "
 "die or say no' are well documented in interviews and real-estate training write-ups."),
        critique=("Value-based nurture beats 'just checking in'. Mind consent rules (CASL for Canadian contacts) "
 "and don't over-send. The transcript is partly cut off, so details are thin."),
        caveats=(
            "Value-based nurture beats 'just checking in' (matches proven sales practice).",
            "Mind consent rules (CASL for Canadian contacts) and don't over-send.",
            'The source transcript was partly cut off, so method details are thin.',
        ),
        risk_level='medium',
        warnings=(
            'Only message contacts with express or implied consent; include identification and unsubscribe.',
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
        ),
        excluded_features=(
            'Messaging contacts without consent',
        ),
        sources=(
            Source('Follow up like Serhant', 'https://nowbam.com/follow-up-like-serhant-8-things-ryan-serhant-is-doing-that-most-agents-dont-do/', 'nowbam.com'),
            Source('How a billion-dollar broker sells without selling', 'https://pjfp.com/ryan-serhant-billion-dollar-broker-sell-without-selling/', 'pjfp.com'),
        ),
        video_url='https://www.tiktok.com/@angusthenontechnical/video/7691464226547846414',
        video_date='Sep 30, 2026',
        tags=('sales', 'crm', 'email'),
        sota=('AI-drafted follow-ups triggered by inactivity; CRMs exposing MCP servers for agents. Best '
 'existing implementation: [twentyhq/twenty](https://github.com/twentyhq/twenty) (★62,175, last '
 "push 2026-12-12). Go beyond: Embed each contact's notes/history and each new article; send only "
 'when similarity is high, with a per-contact cap. Built-in CASL consent status check before any '
 'send.'),
    )

    def analyze_matches(self, ctx):
        out = []
        for c in ctx.get("crm") or []:
            if not isinstance(c, dict):
                continue
            interests = {str(i).lower() for i in c.get("interests") or []}
            scored = []
            for item in ctx.get("content") or []:
                topic = str(item.get("topic", "")).lower() if isinstance(item, dict) else ""
                score = sum(1 for i in interests if i and (i in topic or topic in i))
                if score:
                    scored.append({"content": item, "relevance": score})
            scored.sort(key=lambda s: s["relevance"], reverse=True)
            if scored:
                out.append({"contact": c.get("name"), "email": c.get("email"), "best": scored[:2]})
        return {"matches": out, "unmatched_contacts": len(ctx.get("crm") or []) - len(out)}
