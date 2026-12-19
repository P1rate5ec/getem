"""Method #2: Track CEOs' private jets to spot mergers

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Dec 9, 2026: https://www.instagram.com/reel/Dgu-zHBt9XJ/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class JetTrackingMaSignalsTool(Tool):
    spec = ToolSpec(
        slug='jet-tracking-ma-signals',
        title="Track CEOs' private jets to spot mergers",
        method='Corporate jet tracking plus prediction markets as a trading signal',
        summary=("Pull public flight data for companies' jets, flag odd trips to a possible target's home town, "
 'and act on it. He admits one person got 5 hits and 271 false alarms, then suggests using jets '
 'only to confirm deals that prediction markets already suspect.'),
        inputs=(
            InputField('watchlist', type='list', description='Companies to watch: [{company, ticker, hq_airport, known_tail_numbers}].', role='corpus'),
            InputField('flights', type='list', description='Public flight records you collected: [{tail, from, to, date}].', required=False, default=[], item_schema={'tail': 'str', 'to': 'str', 'date': 'str', 'from?': 'str'}, role='corpus'),
            InputField('baseline_days', type='int', description="Days of history that count as 'normal' travel.", required=False, default=90),
            InputField('window_days', type='int', description='Recent days to check for new destinations.', required=False, default=14),
            InputField('acknowledge_not_advice', type='bool', description='Confirm you understand this is research, not trading advice.'),
            InputField('not_an_insider', type='bool', description='Confirm you are not an insider of any watched company and hold no material non-public information.'),
        ),
        steps=(
            Step(
                'flight_log',
                kind='gather',
                description='Collect public flight records for the watchlist.',
                from_input='flights',
                source_hint=('OpenSky Network (free account), adsb.lol / airplanes.live, or your own ADS-B receiver; drop '
             'LADD/PIA-blocked aircraft')),
            Step(
                'unusual_routes',
                kind='analyze',
                description='Find destinations that are new for each watched aircraft.',
                analyzer='novel_destinations',
                params={'source': 'flight_log',
             'watchlist': '$watchlist',
             'baseline_days': '$baseline_days',
             'window_days': '$window_days'}),
            Step(
                'hypotheses',
                kind='llm',
                description='Turn unusual trips into testable hypotheses, with false-positive reasons.',
                prompt=('Watchlist: {{watchlist}}\n'
             'Flight records: {{flight_log}}\n'
             '\n'
             'For each unusual destination, write:\n'
             '- hypothesis (e.g. possible deal talks with a company headquartered nearby), clearly labelled as '
             'speculation;\n'
             '- at least three innocent explanations (maintenance, customer visit, vacation, charter, '
             'conference);\n'
             '- what public confirmation would look like (press release, filing) and where to check it.\n'
             'State that tail numbers can be blocked or hidden (e.g. LADD/PIA programmes) and that funds '
             'already buy this data, so any edge is small.')),
        ),
        verdict='Overhyped',
        verdict_why='A real idea with a weak edge for individuals.',
        readability=3,
        research=('Jet tracking for M&A signals is real and has been studied. A 2018 IEEE EuroS&P paper showed '
 'public aircraft data can reveal confidential corporate travel, and research firms sell '
 'jet-tracking data to investors. The false-alarm problem he mentions is the main weakness. I '
 'could not find the exact 5-hits/271-false-alarms source.'),
        critique=("He is honest about the false positives, which is good. But 'trade on it' skips the hard parts: "
 'such signals are already bought and priced in by funds, owners can block or hide their tail '
 'numbers, and trading on non-public information from insiders is a different (illegal) thing from '
 'public flight data. It suits hobby research, not retail trading.'),
        caveats=(
            'Signals like this are already bought and priced in by funds; retail edge is weak.',
            'Owners can block or mask tail numbers, so data has gaps.',
            ('Public flight data is legal to read; trading on material non-public information from insiders is '
 'not.'),
            'Expect many false positives.',
        ),
        risk_level='high',
        warnings=(
            'Not financial advice. Treat outputs as hobby research, not trade signals.',
        ),
        compliance=(
            ComplianceRule(
                'not-financial-advice',
                check='notice',
                description='Research aid only, not financial or investment advice.',
                blocking=False),
            ComplianceRule(
                'ack-not-advice',
                check='attestation',
                description='You must acknowledge this is not trading advice.',
                params={'field': 'acknowledge_not_advice'}),
            ComplianceRule(
                'no-mnpi',
                check='attestation',
                description=('Trading on material non-public information is illegal. Public ADS-B data is not MNPI, but an '
             'insider using this tool is the real exposure.'),
                params={'field': 'not_an_insider'}),
        ),
        excluded_features=(
            'Automated trading or prediction-market order placement',
            'Using non-public insider information',
            "Tracking private individuals' personal movements",
            'Tracking aircraft on the FAA LADD/PIA privacy lists',
            'Buy or sell recommendations',
        ),
        sources=(
            Source('Inferring confidential mergers from air traffic (EuroS&P 2018)', 'https://www.computer.org/csdl/proceedings-article/eurosp/2018/422801a107/12OmNwkR5y1', 'computer.org'),
            Source('Using corporate jet tracking to identify M&A activity', 'https://www.neudata.co/intelligence/using-corporate-jet-activity-to-identify-patterson-buyers', 'neudata.co'),
        ),
        video_url='https://www.instagram.com/reel/Dgu-zHBt9XJ/',
        video_date='Dec 9, 2026',
        tags=('investing', 'osint', 'research', 'finance', 'signals'),
        sota=('Open, nightly full-day ADS-B dumps (adsb.lol) and container stacks make collection trivial; the '
 'hard parts are ownership resolution (LLCs, trusts, PIA/LADD masking) and base-rate control. '
 "2025–26 'innovation' is mostly packaging (n8n alerts, Discord bots, VPS collectors), not better "
 'signal. Best existing implementation: [I Tracked Every Corporate Jet to Predict Mergers '
 '(LosingLoonies, Nov 2026)](https://www.youtube.com/watch?v=ojHJRMPvOSU). Go beyond: Automate the '
 "SEC-filing step: parse DEF 14A 'aircraft perquisite' and hangar-lease disclosures with an LLM to "
 'map tail numbers → issuers at scale (the manual step that limited the best attempt). Score each '
 "landing against that jet's own historical baseline (visits per week to that metro), not a raw "
 "'unusual destination' flag."),
    )
