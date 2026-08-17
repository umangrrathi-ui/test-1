"""
Reputation collector - Google Business Profile and Trustpilot

Reuses the Google Places API key the lead generation tool already needs, so
local presence and review volume come for free when that key is configured.
"""
import logging
import re
from typing import Dict, List

import config
from research.base import (
    OK,
    PARTIAL,
    SKIPPED,
    BaseCollector,
    envelope,
    normalize_domain,
    parse_count,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PLACES_TEXT_SEARCH = 'https://maps.googleapis.com/maps/api/place/textsearch/json'
PLACES_DETAILS = 'https://maps.googleapis.com/maps/api/place/details/json'


class ReviewsCollector(BaseCollector):
    """Collect public review and reputation signals"""

    name = 'reviews'

    def collect(self, brand: str, domain: str, location: str = '') -> Dict:
        """
        Collect reputation data for a competitor

        Args:
            brand: Brand name
            domain: Competitor domain
            location: Optional city to disambiguate the business listing

        Returns:
            Result envelope with review data
        """
        google = self.collect_google_business(brand, location)
        trustpilot = self.collect_trustpilot(domain)

        data = {
            'google_business': google['data'],
            'trustpilot': trustpilot['data'],
            'sources': {
                'google_business': {'status': google['status'], 'note': google['note']},
                'trustpilot': {'status': trustpilot['status'], 'note': trustpilot['note']},
            },
        }

        statuses = {google['status'], trustpilot['status']}
        if OK in statuses:
            status = OK if statuses == {OK} else PARTIAL
        else:
            status = SKIPPED

        note = '; '.join(n for n in (google['note'], trustpilot['note']) if n)
        return envelope(status, 'Google Business Profile + Trustpilot', data=data, note=note)

    def collect_google_business(self, brand: str, location: str = '') -> Dict:
        """
        Look up a brand's Google Business Profile

        Args:
            brand: Brand name
            location: Optional city

        Returns:
            Result envelope with listing data
        """
        if not config.GOOGLE_PLACES_API_KEY:
            return envelope(
                SKIPPED,
                'Google Places API',
                note='GOOGLE_PLACES_API_KEY not set - skipping Google Business Profile lookup',
            )

        query = f'{brand} {location}'.strip()
        search = self.get_json(
            PLACES_TEXT_SEARCH,
            params={'query': query, 'key': config.GOOGLE_PLACES_API_KEY},
            retries=1,
        )

        results = (search or {}).get('results') or []
        if not results:
            status_text = (search or {}).get('status', 'no response')
            return envelope(
                PARTIAL,
                'Google Places API',
                note=f'No Google Business listing found for "{query}" ({status_text})',
            )

        place_id = results[0].get('place_id')
        details = self.get_json(
            PLACES_DETAILS,
            params={
                'place_id': place_id,
                'key': config.GOOGLE_PLACES_API_KEY,
                'fields': ','.join([
                    'name', 'formatted_address', 'formatted_phone_number', 'website',
                    'rating', 'user_ratings_total', 'types', 'business_status',
                    'opening_hours', 'price_level', 'reviews', 'url',
                ]),
            },
            retries=1,
        )

        result = (details or {}).get('result') or results[0]

        data = {
            'name': result.get('name', ''),
            'address': result.get('formatted_address', ''),
            'phone': result.get('formatted_phone_number', ''),
            'website': result.get('website', ''),
            'rating': result.get('rating'),
            'reviews_count': result.get('user_ratings_total'),
            'categories': ', '.join(result.get('types', [])[:5]),
            'business_status': result.get('business_status', ''),
            'price_level': result.get('price_level'),
            'maps_url': result.get('url', ''),
            'open_now': (result.get('opening_hours') or {}).get('open_now'),
            'recent_reviews': self._format_reviews(result.get('reviews') or []),
        }

        return envelope(OK, 'Google Places API', data=data)

    def _format_reviews(self, reviews: List[Dict]) -> List[Dict]:
        """
        Trim Google review records to the fields the report shows

        Args:
            reviews: Raw review records

        Returns:
            List of review dictionaries
        """
        return [{
            'author': review.get('author_name', ''),
            'rating': review.get('rating'),
            'text': (review.get('text') or '')[:400],
            'posted': review.get('relative_time_description', ''),
        } for review in reviews[:5]]

    def collect_trustpilot(self, domain: str) -> Dict:
        """
        Read a brand's public Trustpilot score

        Args:
            domain: Competitor domain

        Returns:
            Result envelope with Trustpilot data
        """
        host = normalize_domain(domain)
        if not host:
            return envelope(SKIPPED, 'Trustpilot', note='No domain to look up')

        url = f'https://www.trustpilot.com/review/{host}'
        response = self.get(url, retries=1)

        if response is None or not response.ok:
            return envelope(
                SKIPPED,
                'Trustpilot',
                data={'url': url},
                note=f'No Trustpilot profile found for {host}',
            )

        html = response.text
        data = {'url': url, 'score': None, 'reviews_count': None}

        score = re.search(r'"trustScore"\s*:\s*([\d.]+)', html) or \
            re.search(r'"ratingValue"\s*:\s*"?([\d.]+)"?', html)
        if score:
            try:
                data['score'] = float(score.group(1))
            except ValueError:
                pass

        count = re.search(r'"numberOfReviews"\s*:\s*(?:{[^}]*?"total"\s*:\s*)?(\d+)', html) or \
            re.search(r'"reviewCount"\s*:\s*"?(\d+)"?', html)
        if count:
            data['reviews_count'] = parse_count(count.group(1))

        if data['score'] is None:
            return envelope(PARTIAL, 'Trustpilot', data=data, note='Trustpilot page found but score not parseable')

        return envelope(OK, 'Trustpilot', data=data)
