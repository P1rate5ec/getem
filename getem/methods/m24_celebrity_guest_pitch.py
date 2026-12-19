"""Method #24: Bounty pages to book celebrities

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Oct 20, 2026: https://www.instagram.com/reel/DeuIcpGxThs/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class CelebrityGuestPitchTool(Tool):
    spec = ToolSpec(
        slug='celebrity-guest-pitch',
        title='Bounty pages to book celebrities',
        method=('Research what a celebrity wants to do, pitch an episode around it, offer a referral bounty to '
 'whoever connects you'),
        summary=('Pick a celebrity who fits your audience, have AI find interview moments where they said they '
 'want to do something, pitch an episode built around that, and post a bounty page paying whoever '
 'makes the introduction. Cites Bobbi Althoff.'),
        inputs=(
            InputField('guest', type='str', description='Person you want to book.'),
            InputField('public_interviews', type='list', description='Public interviews/posts: [{text, source_url}] showing what they care about.', required=False, default=[], role='corpus'),
            InputField('show', type='str', description='Your show/channel and audience.'),
            InputField('referral_reward', type='str', description='Optional thank-you for a warm intro (keep it modest).', required=False, default=''),
            InputField('reward_will_be_disclosed', type='bool', description='If you offer a referral reward, confirm it will be disclosed (Competition Act / FTC).', required=False, default=False),
        ),
        steps=(
            Step(
                'research',
                kind='gather',
                description='Collect what the guest has said publicly.',
                from_input='public_interviews',
                source_hint='Podcasts, interviews, posts',
                connector='wikipedia_summary',
                connector_params={'name': '$guest'}),
            Step(
                'interests',
                kind='llm',
                description='Find what they want to do or talk about.',
                prompt=('Public material: {{research}}\n'
             'List 5 things {{guest}} has said they want to do, try or talk about, each with a source URL. Say '
             "'not found' rather than guess.")),
            Step(
                'pitch',
                kind='llm',
                description='Write an episode pitch built around their interests.',
                prompt=('Interests: {{interests}}\n'
             'Show: {{show}}\n'
             "Write a short pitch to {{guest}}'s team proposing an episode built around one of those "
             'interests, with logistics and why the audience fits. Then a short note for mutual contacts '
             'asking for an intro. Referral thank-you: {{referral_reward}} (keep it private and modest; public '
             "'bounties' can look desperate and annoy the guest's team).")),
        ),
        verdict='Useful with caveats',
        verdict_why='Good pitching tactics, unverified origin story.',
        readability=3,
        research=("I could not find solid reporting on Althoff's bounty pages. A 2023 video discusses claims that "
 "she paid guests. Personalised pitches built on a guest's stated interests are standard "
 'podcast-booking advice.'),
        critique=('The research-and-tailor part is excellent. Public bounties can look desperate and annoy the '
 "celebrity's team. Treat the Althoff origin story as unverified."),
        caveats=(
            'The research-and-tailor part is excellent.',
            "Public bounties can look desperate and annoy the celebrity's team.",
            'The Steven Bartlett/Althoff origin story is unverified.',
        ),
        risk_level='medium',
        warnings=(),
        compliance=(
            ComplianceRule(
                'reward-disclosure',
                check='attestation',
                description='Paid or rewarded referrals must be disclosed and must not imply an endorsement.',
                params={'field': 'reward_will_be_disclosed', 'when': {'referral_reward': {'present': True}}}),
        ),
        excluded_features=(),
        sources=(
            Source('Bobbi Althoff paid guests to come on her show (video)', 'https://www.youtube.com/watch?v=U-B5zl93ENg', 'youtube.com'),
        ),
        video_url='https://www.instagram.com/reel/DeuIcpGxThs/',
        video_date='Oct 20, 2026',
        tags=('podcast', 'outreach', 'pr'),
        sota=("Transcript search across a person's interviews + AI-drafted pitches. Best existing "
 'implementation: [Podzay (guest matching & booking)](https://www.podzay.com/). Go beyond: '
 "'Stated-desire miner': search all public interviews for wishes/goals with timestamps, then build "
 'the episode pitch around one. Warm-intro path finder through your own network instead of a '
 'public bounty.'),
    )
