"""Method #21: A closed Starbucks is a lead list

Originally generated for angus-methods v2 (generator kept in docs/reference/tools_gen)
(video Nov 9, 2026: https://www.instagram.com/reel/DfiJn_TtBlq/). This module is now the source of truth.
"""
from __future__ import annotations

from ..core.base import Tool
from ..core.spec import ComplianceRule, InputField, Source, Step, ToolSpec


class ClosedBusinessLeadListTool(Tool):
    spec = ToolSpec(
        slug='closed-business-lead-list',
        title='A closed Starbucks is a lead list',
        method='Spot closed businesses on Google Maps, pitch nearby competitors geofenced ads',
        summary=('Scrape Google Maps for businesses that suddenly show as closed, find nearby competitors (indie '
 'cafés near a dead Starbucks), and sell them geofenced ads aimed at phones that visited the '
 'closed shop.'),
        inputs=(
            InputField('closed_business', type='dict', description='The business that closed: {name, category, address, closed_date, source_url}.'),
            InputField('nearby_competitors', type='list', description='Nearby businesses in the same category: [{name, address, distance_m, website}].', required=False, default=[], role='corpus'),
            InputField('your_service', type='str', description='What you sell them (e.g. local ad campaigns).'),
        ),
        steps=(
            Step(
                'competitors',
                kind='gather',
                description='Collect nearby same-category businesses.',
                from_input='nearby_competitors',
                source_hint='Google Places API Nearby Search (official, within its terms); not Maps scraping',
                connector='osm_nearby',
                connector_params={'location': '$closed_business'}),
            Step(
                'closest',
                kind='analyze',
                description='Rank competitors by distance.',
                analyzer='rank_by',
                params={'source': 'competitors', 'key': 'distance_m', 'descending': False}),
            Step(
                'pitch',
                kind='llm',
                description='Write a timely, honest pitch.',
                prompt=('Closed business: {{closed_business}}\n'
             'Closest competitors: {{closest}}\n'
             'Our service: {{your_service}}\n'
             'For the top 5, write a short pitch: the closure creates displaced customers nearby; offer a '
             'local campaign (e.g. radius targeting on mainstream ad platforms using their aggregated '
             "audiences). Do not promise to target 'every phone that was inside' the closed store. Include who "
             'we are and how to opt out.')),
        ),
        verdict='Useful with caveats',
        verdict_why='Good timing idea, but the data source is fragile.',
        readability=4,
        research=('Starbucks closed about 250 stores in the US and Canada in fall 2026 (Business Insider has a '
 'map), so the trigger exists. Geofencing is a real ad product, but location-data targeting faces '
 'growing privacy rules and platform limits.'),
        critique=("A clever trigger-based sales idea. 'Every phone that was inside last month' depends on data "
 'brokers and may be limited or restricted. Scraping Google Maps breaks its terms; the official '
 'Places API is safer.'),
        caveats=(
            'Clever trigger-based sales idea.',
            ("'Every phone that was inside last month' relies on data brokers; location data is increasingly "
 'restricted and privacy-sensitive.'),
            'Scraping Google Maps breaks its terms; use the official Places API.',
        ),
        risk_level='medium',
        warnings=(
            'Use only platform-native, aggregated ad targeting. No device-level location data purchases.',
        ),
        compliance=(
            ComplianceRule(
                'location-privacy',
                check='notice',
                description='Offer only aggregated, platform-native geotargeting; never buy device-level location histories.',
                blocking=False),
        ),
        excluded_features=(
            'Scraping Google Maps',
            'Buying or using device-level location data on individuals',
        ),
        sources=(
            Source('Map of Starbucks closures in the US and Canada', 'https://www.businessinsider.com/starbucks-store-closures-map-locations-us-canada-2026-9', 'businessinsider.com'),
            Source('Starbucks store closures 2026', 'https://storeclosurewatch.com/closures/retailer/starbucks/', 'storeclosurewatch.com'),
        ),
        video_url='https://www.instagram.com/reel/DfiJn_TtBlq/',
        video_date='Nov 9, 2026',
        tags=('sales', 'local', 'advertising'),
        sota=("Mostly manual; geofencing vendors sell 'past visitors' audiences, increasingly under regulatory "
 'pressure. Best existing implementation: [Google Places '
 'BusinessStatus](https://developers.google.com/maps/documentation/places/android-sdk/reference/com/google/android/libraries/places/api/model/Place.BusinessStatus). '
 'Go beyond: Closure-trigger monitor: periodic Places API checks on a watchlist + local '
 'news/permit data, then pitch nearby competitors on standard (non-sensitive) radius ads or local '
 "SEO. Skip device-level 'every phone that was inside' audiences."),
    )
