"""Method #11: Flip police-auction goods using Marketplace demand data

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 25, 2026: https://www.instagram.com/reel/DgK-cRWxtAx/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class PoliceAuctionArbitrageTool(Tool):
    spec = ToolSpec(
        slug='police-auction-arbitrage',
        title='Flip police-auction goods using Marketplace demand data',
        method='Start from what sells (Facebook Marketplace), then buy matching items at police auctions',
        summary=('Have AI track what sells on Facebook Marketplace and how fast, watch police auctions such as '
 'PropertyRoom.com, buy items that match demand and resell them. Bonus idea: mystery boxes for '
 'office gift exchanges. The caption suggests rotating residential IPs and even burner Facebook '
 'accounts for scraping.'),
        inputs=(
            InputField('demand_items', type='list', description='What sells locally: [{item, sold_price, days_to_sell, source_url}].', required=False, default=[], item_schema={'item': 'str', 'sold_price': 'number', 'days_to_sell?': 'number'}, role='corpus'),
            InputField('auction_lots', type='list', description=('Auction lots: [{lot, item, buy_price, condition, fixed_costs, shipping}]. buy_price = expected '
             'hammer price; sell_price is filled from demand_items.'), required=False, default=[], item_schema={'lot': 'any',
             'item': 'str',
             'buy_price': 'number',
             'shipping?': 'number',
             'fixed_costs?': 'number',
             'sell_price?': 'number'}, role='corpus'),
            InputField('buyer_premium_pct', type='float', description="Auction buyer's premium (the video's site charges 16.5%).", required=False, default=16.5),
            InputField('selling_fee_pct', type='float', description='Marketplace/payment fees when you resell.', required=False, default=5.0),
            InputField('sales_tax_pct', type='float', description='Sales tax on the hammer price plus premium (e.g. 13 for Ontario HST).', required=False, default=13.0),
            InputField('min_roi_pct', type='float', description='Skip lots below this return.', required=False, default=30.0),
        ),
        steps=(
            Step(
                'demand',
                kind='gather',
                description='Collect what actually sells nearby, with sold prices.',
                from_input='demand_items',
                source_hint=('Sold listings you record by hand from Marketplace/Kijiji/eBay sold search; no bots or burner '
             'accounts')),
            Step(
                'lots',
                kind='gather',
                description='Collect matching auction lots.',
                from_input='auction_lots',
                source_hint='Police/municipal surplus auction sites (e.g. PropertyRoom, GCSurplus in Canada)'),
            Step(
                'priced',
                kind='analyze',
                description='Match each lot to resale evidence (median sold price, days to sell).',
                analyzer='join_demand',
                params={'source': 'lots', 'demand': 'demand'}),
            Step(
                'margins',
                kind='analyze',
                description='Compute all-in cost and profit per lot.',
                analyzer='margin',
                params={'source': 'priced',
             'buy_key': 'buy_price',
             'sell_key': 'sell_price',
             'fee_pct': '$selling_fee_pct',
             'premium_pct': '$buyer_premium_pct',
             'tax_pct': '$sales_tax_pct',
             'min_roi_pct': '$min_roi_pct'}),
            Step(
                'bid_plan',
                kind='llm',
                description='Set maximum bids and risks.',
                prompt=('Demand evidence: {{demand}}\n'
             'Margin table with computed max_bid per lot: {{margins}}\n'
             '\n'
             'For each passing lot, keep the computed max_bid (do not recompute it), then list condition risks '
             '(untested, missing parts, stolen-goods checks), pickup or shipping risks and how fast it is '
             'likely to sell. Mark lots with thin_evidence. Drop lots with no demand evidence.'),
                output_schema={'type': 'object',
             'properties': {'lots': {'type': 'array',
                                     'items': {'type': 'object',
                                               'properties': {'lot': {'type': 'string'},
                                                              'max_bid': {'type': 'number'},
                                                              'risks': {'type': 'array',
                                                                        'items': {'type': 'string'}},
                                                              'sell_speed': {'type': 'string'},
                                                              'decision': {'type': 'string',
                                                                           'enum': ['bid', 'watch', 'skip']}},
                                               'required': ['lot',
                                                            'max_bid',
                                                            'risks',
                                                            'sell_speed',
                                                            'decision']}},
                            'notes': {'type': 'array', 'items': {'type': 'string'}}},
             'required': ['lots', 'notes']},
                requires=('demand', 'lots')),
        ),
        verdict='Useful with caveats',
        verdict_why='A sound idea, but watch the fees and the scraping tactics.',
        readability=4,
        research=('PropertyRoom does sell police-seized and unclaimed goods, with US$1 starts, shipping-based sales '
 "and a 16.5% buyer's premium. Scraping while logged out has fared better in court (Meta lost a "
 "2024 case against Bright Data), but burner accounts break Meta's terms."),
        critique=("'Demand first, then supply' is good resale practice. Margins shrink fast after the buyer's "
 'premium, shipping and platform fees, and condition is uncertain. Skip the burner-account advice.'),
        caveats=(
            "'Demand first, then supply' is sound resale practice.",
            ("Margins shrink fast after the buyer's premium (16.5% on the site cited), tax, shipping and "
 'platform fees.'),
            'Condition is uncertain; items are often sold as-is.',
            "The video's burner-account advice is not implemented.",
        ),
        risk_level='medium',
        warnings=(
            'Use your real accounts; burner accounts break marketplace terms.',
        ),
        compliance=(
            ComplianceRule(
                'platform-terms',
                check='notice',
                description='Collect marketplace data by hand or via official tools; no burner accounts or bots.',
                blocking=False),
        ),
        excluded_features=(
            'Burner or multiple marketplace accounts',
            'Automated scraping of Facebook Marketplace',
        ),
        sources=(
            Source('PropertyRoom FAQ: fees and how it works', 'https://bidprowl.com/guides/propertyroom-faq', 'bidprowl.com'),
            Source('PropertyRoom vs GovDeals', 'https://govauctions.app/compare/propertyroom-vs-govdeals', 'govauctions.app'),
            Source('Is scraping Facebook legal?', 'https://facebookscraperapi.com/blog/is-scraping-facebook-legal', 'facebookscraperapi.com'),
        ),
        video_url='https://www.instagram.com/reel/DgK-cRWxtAx/',
        video_date='Nov 25, 2026',
        tags=('resale', 'auctions'),
        sota=('Deal scores and resale-profit estimates on Marketplace listings; sold-price datasets for '
 'government auctions. Best existing implementation: [GavelGap GovDeals statistics (217,502 sold '
 'auctions)](https://gavelgap.com/govdeals-statistics/). Go beyond: Use eBay sold listings '
 '(official APIs where possible) as the demand signal and auction APIs/feeds as supply; alert only '
 'when net margin clears a threshold. Canadian sources: GCSurplus and provincial auction sites.'),
    )
