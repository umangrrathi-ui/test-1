"""
Collectors for the competitor research tool
"""
from research.ads import AdsCollector
from research.base import ERROR, OK, PARTIAL, SKIPPED, envelope, normalize_domain, normalize_url
from research.reviews import ReviewsCollector
from research.seo import SEOCollector
from research.website import WebsiteFootprintCollector

__all__ = [
    'AdsCollector',
    'ReviewsCollector',
    'SEOCollector',
    'WebsiteFootprintCollector',
    'envelope',
    'normalize_domain',
    'normalize_url',
    'OK',
    'PARTIAL',
    'SKIPPED',
    'ERROR',
]
