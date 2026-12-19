"""Method #20: An AI 'RAM dealer'

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 10, 2026: https://www.instagram.com/reel/Dfkz3wutjKw/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class RamResaleArbitrageTool(Tool):
    spec = ToolSpec(
        slug='ram-resale-arbitrage',
        title="An AI 'RAM dealer'",
        method='Scrape bulk sales of old office PCs, compare RAM resale prices, buy, strip and resell',
        summary=('Have AI watch sites selling old office computers in bulk, check what the RAM sells for on eBay, '
 'do the maths, alert you to deals, then pull the RAM and let AI list it.'),
        inputs=(
            InputField('lots', type='list', description='Bulk PC lots: [{lot, buy_price, machines, ram_gb_per_machine, ram_type, fixed_costs}].', required=False, default=[], role='corpus'),
            InputField('ram_prices', type='dict', description="Resale price per module type, e.g. {'DDR4-16GB': 25}.", required=False, default={}),
            InputField('hours_per_machine', type='float', description='Labour to pull, test, wipe and list per machine.', required=False, default=0.5),
            InputField('hourly_value', type='float', description='What your time is worth per hour.', required=False, default=25.0),
            InputField('selling_fee_pct', type='float', description='Marketplace fees.', required=False, default=13.0),
        ),
        steps=(
            Step(
                'bulk_lots',
                kind='gather',
                description='Collect bulk office-PC sales.',
                from_input='lots',
                source_hint='Government surplus (GCSurplus), liquidation auctions, IT asset disposal sellers'),
            Step(
                'lot_values',
                kind='analyze',
                description='Estimate RAM value per lot.'),
            Step(
                'plan',
                kind='llm',
                description='Decide which lots are worth it.',
                prompt=('Lot economics: {{lot_values}}\n'
             'For each lot: go/no-go, and remember leftover machines (no RAM), safe e-waste disposal, '
             'data-wiping duty for any drives, testing failures, and that RAM prices can fall fast.')),
        ),
        verdict='Useful with caveats',
        verdict_why='Real price signal, thin margins after work.',
        readability=4,
        research=('Memory prices really did surge in 2026: trackers show a used 32GB DDR4 kit around US$183 (+40% '
 'year over year) and DDR5 up even more. So the arbitrage window is real, for now.'),
        critique=('Plausible, but the labour (pulling, testing, listing, shipping), leftover machines with no RAM, '
 'safe disposal and data wiping eat the margin. The window closes when prices fall.'),
        caveats=(
            'Real price signal.',
            ('Labour (pulling, testing, listing, shipping), leftover machines, safe disposal and data wiping '
 'eat the margin.'),
            'The window closes when prices fall.',
        ),
        risk_level='low',
        warnings=(
            'Wipe or destroy any storage drives; dispose of e-waste through certified recyclers.',
        ),
        compliance=(
            ComplianceRule(
                'data-wiping',
                check='notice',
                description='Drives in used PCs may hold personal data; wipe or destroy them.',
                blocking=False),
        ),
        excluded_features=(),
        sources=(
            Source('RAM price tracker: used DDR4 and DDR5', 'https://www.pcprice.watch/ram-prices', 'pcprice.watch'),
            Source('RAM prices right now', 'https://sheley.org/ram-prices/', 'sheley.org'),
        ),
        video_url='https://www.instagram.com/reel/Dfkz3wutjKw/',
        video_date='Nov 10, 2026',
        tags=('resale', 'hardware'),
        sota=('Real-time eBay new-listing alerts and used-RAM price indices. Best existing implementation: '
 '[uBuyFirst — PC RAM arbitrage](https://ubuyfirst.com/pc-ram-arbitrage/). Go beyond: Vision+spec '
 'parser that estimates per-lot RAM (model → typical configuration) and full teardown value, net '
 'of labour and recycling. Factor certified data destruction into the cost model.'),
    )

    def analyze_lot_values(self, ctx):
        prices = ctx.get("ram_prices") or {}
        fee = (ctx.get("selling_fee_pct") or 0) / 100
        rows = []
        for lot in ctx.get("bulk_lots") or []:
            if not isinstance(lot, dict):
                continue
            n = lot.get("machines", 0) * lot.get("modules_per_machine", 1)
            unit = prices.get(lot.get("ram_type"), 0)
            revenue = n * unit * (1 - fee)
            labour = lot.get("machines", 0) * ctx.get("hours_per_machine", 0) * ctx.get("hourly_value", 0)
            cost = lot.get("buy_price", 0) + lot.get("fixed_costs", 0)
            rows.append({"lot": lot.get("lot"), "modules": n, "net_ram_revenue": round(revenue, 2),
                         "cash_cost": cost, "labour_cost": round(labour, 2),
                         "profit_after_labour": round(revenue - cost - labour, 2),
                         "unknown_price": unit == 0})
        return {"rows": rows, "note": "Excludes resale value of leftover machines and disposal costs."}
