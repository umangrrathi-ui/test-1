"""
LinkedIn company page collector

LinkedIn blocks unauthenticated scraping harder than any other platform, so
this collector is honest about it: it tries an Apify actor when a token is
available, then falls back to the public Open Graph tags (which usually still
carry the company name, tagline and employee count) and always returns the
verified company URL for manual review.
"""
import logging
import re
from typing import Dict, Optional

import config
from research.base import OK, PARTIAL, SKIPPED, envelope, parse_count
from research.social.base import SocialCollector, blank_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LinkedInCollector(SocialCollector):
    """Collect LinkedIn company page details"""

    platform = 'linkedin'
    name = 'linkedin'
    url_template = 'https://www.linkedin.com/company/{handle}'

    def collect(self, handle: str) -> Dict:
        """
        Collect a LinkedIn company page

        Args:
            handle: Company slug

        Returns:
            Result envelope with the profile payload
        """
        handle = handle.strip('/')
        profile = blank_profile(self.platform, handle, self.profile_url(handle))

        apify = self._via_apify(handle, profile)
        if apify is not None:
            return envelope(OK, 'LinkedIn (Apify)', data=apify)

        html = self.fetch_profile_html(handle)
        if not html:
            return envelope(
                SKIPPED,
                'linkedin.com',
                data=profile,
                note='LinkedIn requires authentication. Set APIFY_TOKEN, or review the company URL manually.',
            )

        return self._from_html(html, profile)

    def _via_apify(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Collect the company page through an Apify actor

        Args:
            handle: Company slug
            profile: Blank profile to fill

        Returns:
            Filled profile, or None when the actor is unavailable
        """
        items = self.run_apify_actor(
            config.APIFY_ACTORS['linkedin'],
            {'identifier': handle, 'companyUrl': self.profile_url(handle)},
            limit=3,
        )

        if not items:
            return None

        record = items[0]
        basic = record.get('basic_info') or record
        stats = record.get('stats') or {}

        profile.update({
            'name': basic.get('name') or basic.get('companyName', ''),
            'bio': (basic.get('tagline') or basic.get('description') or '')[:500],
            'followers': parse_count(stats.get('follower_count') or basic.get('followerCount')),
        })
        profile['extra'] = {
            'employees': parse_count(stats.get('employee_count') or basic.get('employeeCount')),
            'industry': basic.get('industry', ''),
            'headquarters': str(basic.get('headquarters') or basic.get('location', ''))[:120],
            'founded': str(basic.get('founded_year') or basic.get('founded', '')),
            'website': basic.get('website', ''),
            'specialties': ', '.join(basic.get('specialties', []) or [])[:250],
        }

        return profile

    def _from_html(self, html: str, profile: Dict) -> Dict:
        """
        Parse the limited public company page

        Args:
            html: Page HTML
            profile: Blank profile to fill

        Returns:
            Result envelope
        """
        meta = self.og_meta(html)
        profile['name'] = (meta.get('og:title', '') or '').split('|')[0].strip()
        profile['bio'] = (meta.get('og:description') or '')[:500]

        followers = re.search(r'([\d,.]+[KMB]?)\s+followers', html, re.IGNORECASE)
        if followers:
            profile['followers'] = parse_count(followers.group(1))

        employees = re.search(r'([\d,.]+)\s+employees', html, re.IGNORECASE)
        if employees:
            profile['extra']['employees'] = parse_count(employees.group(1))

        if profile['followers'] is None and not profile['name']:
            return envelope(
                SKIPPED,
                'linkedin.com (public page)',
                data=profile,
                note='LinkedIn served an auth wall. Set APIFY_TOKEN for company data.',
            )

        return envelope(
            PARTIAL,
            'linkedin.com (public page)',
            data=profile,
            note='Public page snippet only - set APIFY_TOKEN for employee counts and posts.',
        )
