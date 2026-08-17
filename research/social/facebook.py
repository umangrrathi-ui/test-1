"""
Facebook page collector

Order of preference: Graph API (META_ACCESS_TOKEN), Apify actor, then the
public page HTML which usually still exposes the page name, category and a
"N people like this" line.
"""
import logging
import re
from typing import Dict, Optional

import config
from research.base import ERROR, OK, PARTIAL, envelope, parse_count
from research.social.base import SocialCollector, blank_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GRAPH_API = 'https://graph.facebook.com/v20.0'


class FacebookCollector(SocialCollector):
    """Collect Facebook page stats and recent posts"""

    platform = 'facebook'
    name = 'facebook'
    url_template = 'https://www.facebook.com/{handle}'

    def collect(self, handle: str) -> Dict:
        """
        Collect a Facebook page

        Args:
            handle: Page slug or numeric id

        Returns:
            Result envelope with the profile payload
        """
        handle = handle.strip('/')
        profile = blank_profile(self.platform, handle, self.profile_url(handle))

        if config.META_ACCESS_TOKEN:
            official = self._via_graph_api(handle, profile)
            if official is not None:
                return envelope(OK, 'Facebook Graph API', data=official)

        apify = self._via_apify(handle, profile)
        if apify is not None:
            return envelope(OK, 'Facebook (Apify)', data=apify)

        html = self.fetch_profile_html(handle)
        if not html:
            return envelope(
                ERROR,
                'facebook.com',
                data=profile,
                note='Facebook blocked the request. Set META_ACCESS_TOKEN or APIFY_TOKEN.',
            )

        return self._from_html(html, profile)

    def _via_graph_api(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Read the page through the Graph API

        Args:
            handle: Page slug or id
            profile: Blank profile to fill

        Returns:
            Filled profile, or None on failure
        """
        payload = self.get_json(
            f'{GRAPH_API}/{handle}',
            params={
                'access_token': config.META_ACCESS_TOKEN,
                'fields': 'name,about,category,fan_count,followers_count,link,website,verification_status',
            },
            retries=1,
        )

        if not payload or 'error' in payload or not payload.get('name'):
            if payload and isinstance(payload.get('error'), dict):
                logger.info(f"[facebook] Graph API: {payload['error'].get('message', '')}")
            return None

        profile.update({
            'name': payload.get('name', ''),
            'bio': payload.get('about', ''),
            'verified': payload.get('verification_status') in ('blue_verified', 'grey_verified'),
            'followers': parse_count(payload.get('followers_count')),
        })
        profile['extra'] = {
            'likes': parse_count(payload.get('fan_count')),
            'category': payload.get('category', ''),
            'website': payload.get('website', ''),
        }

        return profile

    def _via_apify(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Collect the page through an Apify actor

        Args:
            handle: Page slug
            profile: Blank profile to fill

        Returns:
            Filled profile, or None when the actor is unavailable
        """
        items = self.run_apify_actor(
            config.APIFY_ACTORS['facebook'],
            {'startUrls': [{'url': self.profile_url(handle)}]},
            limit=5,
        )

        if not items:
            return None

        record = items[0]
        profile.update({
            'name': record.get('title') or record.get('name', ''),
            'bio': record.get('intro') or record.get('about', ''),
            'verified': record.get('isBusinessPageActive') or record.get('verified'),
            'followers': parse_count(record.get('followers')),
        })
        profile['extra'] = {
            'likes': parse_count(record.get('likes')),
            'category': ', '.join(record.get('categories', []) or []) or record.get('category', ''),
            'website': record.get('website', ''),
            'phone': record.get('phone', ''),
            'address': record.get('address', ''),
            'rating': record.get('rating'),
        }

        return profile

    def _from_html(self, html: str, profile: Dict) -> Dict:
        """
        Parse whatever the public page exposes

        Args:
            html: Page HTML
            profile: Blank profile to fill

        Returns:
            Result envelope
        """
        meta = self.og_meta(html)
        description = meta.get('og:description') or meta.get('description', '')

        profile['name'] = (meta.get('og:title', '') or '').split('|')[0].strip()
        profile['bio'] = description[:280]

        likes = re.search(r'([\d.,]+[KMB]?)\s+(?:people\s+)?likes?\b', description, re.IGNORECASE)
        followers = re.search(r'([\d.,]+[KMB]?)\s+followers?\b', description, re.IGNORECASE)

        if likes:
            profile['extra']['likes'] = parse_count(likes.group(1))
        if followers:
            profile['followers'] = parse_count(followers.group(1))

        if profile['followers'] is None and not profile['extra'].get('likes'):
            return envelope(
                PARTIAL,
                'facebook.com (public page)',
                data=profile,
                note='Facebook served a login wall - only the page URL was confirmed. Set META_ACCESS_TOKEN or APIFY_TOKEN.',
            )

        return envelope(
            PARTIAL,
            'facebook.com (public page)',
            data=profile,
            note='Page counts only - set META_ACCESS_TOKEN or APIFY_TOKEN to also pull posts.',
        )
