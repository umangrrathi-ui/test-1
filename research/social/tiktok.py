"""
TikTok profile collector

The public profile page embeds a large JSON state blob
(__UNIVERSAL_DATA_FOR_REHYDRATION__) that carries follower, like and video
counts, so the keyless path here is usually reliable. An Apify actor is used
first when a token is available because it also returns recent videos.
"""
import logging
from typing import Dict

import config
from research.base import ERROR, OK, PARTIAL, envelope, parse_count
from research.social.base import SocialCollector, blank_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TikTokCollector(SocialCollector):
    """Collect TikTok profile stats and recent videos"""

    platform = 'tiktok'
    name = 'tiktok'
    url_template = 'https://www.tiktok.com/@{handle}'

    def collect(self, handle: str) -> Dict:
        """
        Collect a TikTok profile

        Args:
            handle: TikTok handle without '@'

        Returns:
            Result envelope with the profile payload
        """
        handle = handle.lstrip('@')
        profile = blank_profile(self.platform, handle, self.profile_url(handle))

        apify = self._via_apify(handle, profile)
        if apify is not None:
            return envelope(OK, 'TikTok (Apify)', data=apify)

        html = self.fetch_profile_html(handle)
        if not html:
            return envelope(
                ERROR,
                'tiktok.com',
                data=profile,
                note='TikTok blocked the request. Set APIFY_TOKEN for reliable TikTok data.',
            )

        return self._from_html(html, profile)

    def _via_apify(self, handle: str, profile: Dict) -> Dict:
        """
        Collect the profile through an Apify actor

        Args:
            handle: TikTok handle
            profile: Blank profile to fill

        Returns:
            Filled profile, or None when the actor is unavailable
        """
        items = self.run_apify_actor(
            config.APIFY_ACTORS['tiktok'],
            {
                'profiles': [handle],
                'resultsPerPage': config.MAX_POSTS_PER_PLATFORM,
                'shouldDownloadVideos': False,
                'shouldDownloadCovers': False,
            },
            limit=config.MAX_POSTS_PER_PLATFORM,
        )

        if not items:
            return None

        author = items[0].get('authorMeta') or {}
        profile.update({
            'name': author.get('nickName') or author.get('name', ''),
            'bio': author.get('signature', ''),
            'verified': author.get('verified'),
            'followers': parse_count(author.get('fans')),
            'following': parse_count(author.get('following')),
            'posts_count': parse_count(author.get('video')),
        })
        profile['extra'] = {
            'total_likes': parse_count(author.get('heart')),
            'region': author.get('region', ''),
        }

        profile['recent_posts'] = [{
            'url': item.get('webVideoUrl', ''),
            'type': 'video',
            'caption': (item.get('text') or '')[:280],
            'likes': item.get('diggCount'),
            'comments': item.get('commentCount'),
            'views': item.get('playCount'),
            'shares': item.get('shareCount'),
            'posted_at': item.get('createTimeISO', ''),
            'hashtags': ', '.join(h.get('name', '') for h in (item.get('hashtags') or []))[:200],
        } for item in items[: config.MAX_POSTS_PER_PLATFORM] if item.get('webVideoUrl')]

        profile['extra']['engagement_rate_pct'] = self.engagement_rate(
            profile['followers'], profile['recent_posts']
        )

        return profile

    def _from_html(self, html: str, profile: Dict) -> Dict:
        """
        Parse the embedded rehydration state from the public profile page

        Args:
            html: Profile page HTML
            profile: Blank profile to fill

        Returns:
            Result envelope
        """
        blob = self.parse_json_blob(html, '__UNIVERSAL_DATA_FOR_REHYDRATION__')
        user_detail = (
            (blob or {})
            .get('__DEFAULT_SCOPE__', {})
            .get('webapp.user-detail', {})
        )

        user_info = user_detail.get('userInfo') or {}
        user = user_info.get('user') or {}
        stats = user_info.get('stats') or {}

        if user or stats:
            profile.update({
                'name': user.get('nickname', ''),
                'bio': user.get('signature', ''),
                'verified': user.get('verified'),
                'followers': parse_count(stats.get('followerCount')),
                'following': parse_count(stats.get('followingCount')),
                'posts_count': parse_count(stats.get('videoCount')),
            })
            profile['extra'] = {
                'total_likes': parse_count(stats.get('heartCount') or stats.get('heart')),
                'region': user.get('region', ''),
            }
            return envelope(
                PARTIAL,
                'tiktok.com (public page)',
                data=profile,
                note='Profile stats only - set APIFY_TOKEN to also pull recent videos and engagement.',
            )

        # Fall back to Open Graph tags when the state blob shape changes
        meta = self.og_meta(html)
        profile['name'] = meta.get('og:title', '').split('(')[0].strip()
        profile['bio'] = meta.get('og:description', '')[:280]

        return envelope(
            PARTIAL,
            'tiktok.com (public page)',
            data=profile,
            note='TikTok did not expose profile stats to an unauthenticated request. Set APIFY_TOKEN for full data.',
        )
