"""
Instagram profile collector

Primary source is an Apify actor (full profile plus recent posts). Without an
Apify token the collector falls back to the public profile page, whose Open
Graph description carries follower / following / post counts.
"""
import logging
import re
from typing import Dict

import config
from research.base import ERROR, OK, PARTIAL, envelope, parse_count
from research.social.base import SocialCollector, blank_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class InstagramCollector(SocialCollector):
    """Collect Instagram profile stats and recent posts"""

    platform = 'instagram'
    name = 'instagram'
    url_template = 'https://www.instagram.com/{handle}/'

    def collect(self, handle: str) -> Dict:
        """
        Collect an Instagram profile

        Args:
            handle: Instagram handle without '@'

        Returns:
            Result envelope with the profile payload
        """
        handle = handle.lstrip('@')
        profile = blank_profile(self.platform, handle, self.profile_url(handle))

        apify = self._via_apify(handle, profile)
        if apify is not None:
            return envelope(OK, 'Instagram (Apify)', data=apify)

        html = self.fetch_profile_html(handle)
        if not html:
            return envelope(
                ERROR,
                'instagram.com',
                data=profile,
                note='Instagram blocked the request. Set APIFY_TOKEN for reliable Instagram data.',
            )

        return self._from_html(html, profile)

    def _via_apify(self, handle: str, profile: Dict) -> Dict:
        """
        Collect the profile through an Apify actor

        Args:
            handle: Instagram handle
            profile: Blank profile to fill

        Returns:
            Filled profile, or None when the actor is unavailable
        """
        items = self.run_apify_actor(
            config.APIFY_ACTORS['instagram'],
            {
                'directUrls': [self.profile_url(handle)],
                'resultsType': 'details',
                'resultsLimit': config.MAX_POSTS_PER_PLATFORM,
                'addParentData': False,
            },
            limit=config.MAX_POSTS_PER_PLATFORM + 1,
        )

        if not items:
            return None

        record = items[0]
        profile.update({
            'name': record.get('fullName') or record.get('username', ''),
            'bio': record.get('biography', ''),
            'verified': record.get('verified'),
            'followers': parse_count(record.get('followersCount')),
            'following': parse_count(record.get('followsCount')),
            'posts_count': parse_count(record.get('postsCount')),
        })
        profile['extra'] = {
            'business_category': record.get('businessCategoryName', ''),
            'external_url': record.get('externalUrl', ''),
            'is_business': record.get('isBusinessAccount'),
        }

        posts = record.get('latestPosts') or [i for i in items[1:] if i.get('type')]
        profile['recent_posts'] = [{
            'url': post.get('url', ''),
            'type': post.get('type', ''),
            'caption': (post.get('caption') or '')[:280],
            'likes': post.get('likesCount'),
            'comments': post.get('commentsCount'),
            'views': post.get('videoViewCount'),
            'posted_at': post.get('timestamp', ''),
            'hashtags': ', '.join(post.get('hashtags', []) or [])[:200],
        } for post in posts[: config.MAX_POSTS_PER_PLATFORM]]

        profile['extra']['engagement_rate_pct'] = self.engagement_rate(
            profile['followers'], profile['recent_posts']
        )

        return profile

    def _from_html(self, html: str, profile: Dict) -> Dict:
        """
        Parse counts out of the public profile page

        Args:
            html: Profile page HTML
            profile: Blank profile to fill

        Returns:
            Result envelope
        """
        meta = self.og_meta(html)
        description = meta.get('og:description') or meta.get('description', '')

        # "12.3K Followers, 456 Following, 789 Posts - See Instagram photos..."
        counts = re.search(
            r'([\d.,]+[KMB]?)\s+Followers?,\s*([\d.,]+[KMB]?)\s+Following,\s*([\d.,]+[KMB]?)\s+Posts',
            description,
            re.IGNORECASE,
        )

        if counts:
            profile['followers'] = parse_count(counts.group(1))
            profile['following'] = parse_count(counts.group(2))
            profile['posts_count'] = parse_count(counts.group(3))

        title = meta.get('og:title', '')
        profile['name'] = re.sub(r'\s*\(@[^)]*\)\s*(?:•.*)?$', '', title).strip()

        bio_match = re.search(r'on Instagram:\s*[\'"](.+?)[\'"]', description, re.DOTALL)
        if bio_match:
            profile['bio'] = bio_match.group(1)[:280]

        if profile['followers'] is None:
            return envelope(
                PARTIAL,
                'instagram.com (public page)',
                data=profile,
                note='Instagram served a login wall - only the profile URL was confirmed. Set APIFY_TOKEN for full data.',
            )

        return envelope(
            PARTIAL,
            'instagram.com (public page)',
            data=profile,
            note='Follower counts only - set APIFY_TOKEN to also pull recent posts and engagement.',
        )
