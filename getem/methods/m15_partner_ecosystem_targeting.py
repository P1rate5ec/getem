"""Method #15: Partner your way into another company's customer list

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 16, 2026: https://www.instagram.com/reel/Df0MDQqNppd/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class PartnerEcosystemTargetingTool(Tool):
    spec = ToolSpec(
        slug='partner-ecosystem-targeting',
        title="Partner your way into another company's customer list",
        method='Partner ecosystem targeting (integrations, certified partners, technographic data)',
        summary=('Look at the software or services your CRM contacts already pay for, become a partner or '
 "integration, find those companies' other customers (technographic data, case studies, reviews) "
 "and reach out with 'we partner with the tool you already use'. Example: NVIDIA embedding "
 'engineers in game studios.'),
        inputs=(
            InputField('your_product', type='str', description='Your product.'),
            InputField('platforms', type='list', description='Platforms your buyers use (e.g. Shopify, HubSpot, Salesforce).', role='corpus'),
            InputField('partner_directories', type='list', description='Partner/marketplace listings you collected: [{platform, partner, category, url}].', required=False, default=[], role='corpus'),
            InputField('technographics', type='list', description='Companies known to use those platforms: [{company, platform, size}].', required=False, default=[], role='corpus'),
        ),
        steps=(
            Step(
                'partners',
                kind='gather',
                description='Collect certified partners and app-marketplace listings.',
                from_input='partner_directories',
                source_hint='Official partner directories and app marketplaces'),
            Step(
                'accounts',
                kind='gather',
                description='Collect companies using the platforms.',
                from_input='technographics',
                source_hint='Technographic data providers (BuiltWith, etc.) used under their terms'),
            Step(
                'ecosystem_map',
                kind='llm',
                description='Map who could co-sell or integrate with you.',
                prompt=('Product: {{your_product}}\n'
             'Platforms: {{platforms}}\n'
             'Partners: {{partners}}\n'
             'Accounts using the platforms: {{accounts}}\n'
             'Output: best integration to build first, 5 partner types to approach and the value for them, and '
             'target account segments. Be explicit about the effort to become a credible partner '
             '(certification, integration quality, support).')),
        ),
        verdict='Solid',
        verdict_why='Proven B2B playbook.',
        readability=4,
        research=("NVIDIA's 'The Way It's Meant to Be Played' developer relations programme did send engineers to "
 'help studios optimise games, and it was more than marketing. Integration and partner marketing '
 'plus technographic targeting are standard B2B tactics.'),
        critique=('Solid and practical. It takes real effort to become a credible partner. The aside about Jensen '
 "Huang's personal life is unsupported and adds nothing."),
        caveats=(
            'Proven B2B playbook.',
            'Becoming a credible partner takes real effort.',
            "The video's aside about Jensen Huang's personal life is unsupported and is ignored.",
        ),
        risk_level='low',
        warnings=(),
        compliance=(),
        excluded_features=(),
        sources=(
            Source('Interview: TWIMTBP and developer relations', 'https://www.bit-tech.net/reviews/roy_taylor_interview_twimtbp_dx10/2/', 'bit-tech.net'),
            Source("NVIDIA's developer relations gurus", 'https://bit-tech.net/reviews/gaming/interview_nvidia_dev/1/', 'bit-tech.net'),
        ),
        video_url='https://www.instagram.com/reel/Df0MDQqNppd/',
        video_date='Nov 16, 2026',
        tags=('b2b', 'partnerships', 'sales'),
        sota=('Privacy-safe account mapping between partners (overlap without sharing full lists), partner '
 'signals in CRM, MCP access for agents. Best existing implementation: [Crossbeam (ecosystem '
 'intelligence, MCP)](https://www.crossbeam.com/what-is-crossbeam/crossbeam-mcp). Go beyond: Infer '
 'back-office stack from job posts, docs and integrations pages with an LLM. Lightweight '
 'partner-overlap tool for small agencies using hashed domain matching.'),
    )
