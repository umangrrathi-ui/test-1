"""
YouTube channel collector

Uses the official YouTube Data API v3 when YOUTUBE_API_KEY is set (subscriber,
view and video counts plus recent uploads). Without a key it parses the
channel page's embedded ytInitialData, which still exposes rounded subscriber
counts.
"""
import logging
import re
from typing import Dict, List, Optional

import config
from research.base import ERROR, OK, PARTIAL, envelope, parse_count
from research.social.base import SocialCollector, blank_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

YOUTUBE_API = 'https://www.googleapis.com/youtube/v3'


class YouTubeCollector(SocialCollector):
    """Collect YouTube channel stats and recent uploads"""

    platform = 'youtube'
    name = 'youtube'
    url_template = 'https://www.youtube.com/{handle}'

    def profile_url(self, handle: str) -> str:
        """
        Build a channel URL from a handle, channel id or path fragment

        Args:
            handle: '@name', 'channel/UC...', 'c/name' or a bare name

        Returns:
            Channel URL
        """
        handle = handle.strip('/')
        if handle.startswith(('@', 'channel/', 'c/', 'user/')):
            return f'https://www.youtube.com/{handle}'

        if handle.startswith('UC') and len(handle) == 24:
            return f'https://www.youtube.com/channel/{handle}'

        return f'https://www.youtube.com/@{handle}'

    def collect(self, handle: str) -> Dict:
        """
        Collect a YouTube channel

        Args:
            handle: Channel handle, id or path fragment

        Returns:
            Result envelope with the profile payload
        """
        handle = handle.strip('/')
        profile = blank_profile(self.platform, handle, self.profile_url(handle))

        if config.YOUTUBE_API_KEY:
            official = self._via_data_api(handle, profile)
            if official is not None:
                return envelope(OK, 'YouTube Data API v3', data=official)

        html = self.fetch_profile_html(handle)
        if not html:
            return envelope(
                ERROR,
                'youtube.com',
                data=profile,
                note='Channel page could not be fetched. Set YOUTUBE_API_KEY for reliable data.',
            )

        return self._from_html(html, profile)

    def _via_data_api(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Read the channel through the YouTube Data API

        Args:
            handle: Channel handle or id
            profile: Blank profile to fill

        Returns:
            Filled profile, or None on failure
        """
        params = {
            'key': config.YOUTUBE_API_KEY,
            'part': 'snippet,statistics,contentDetails',
        }

        bare = handle.lstrip('@').split('/')[-1]
        if handle.startswith('channel/') or (bare.startswith('UC') and len(bare) == 24):
            params['id'] = bare
        else:
            params['forHandle'] = f'@{bare}'

        payload = self.get_json(f'{YOUTUBE_API}/channels', params=params, retries=1)
        items = (payload or {}).get('items') or []

        if not items:
            logger.info(f"[youtube] Data API returned no channel for {handle}")
            return None

        channel = items[0]
        snippet = channel.get('snippet') or {}
        stats = channel.get('statistics') or {}

        profile.update({
            'name': snippet.get('title', ''),
            'bio': (snippet.get('description') or '')[:500],
            'followers': parse_count(stats.get('subscriberCount')),
            'posts_count': parse_count(stats.get('videoCount')),
        })
        profile['extra'] = {
            'total_views': parse_count(stats.get('viewCount')),
            'channel_id': channel.get('id', ''),
            'country': snippet.get('country', ''),
            'created': snippet.get('publishedAt', ''),
        }

        uploads = (channel.get('contentDetails') or {}).get('relatedPlaylists', {}).get('uploads')
        if uploads:
            profile['recent_posts'] = self._recent_uploads(uploads)
            profile['extra']['engagement_rate_pct'] = self.engagement_rate(
                profile['followers'], profile['recent_posts']
            )

        return profile

    def _recent_uploads(self, playlist_id: str) -> List[Dict]:
        """
        Fetch recent uploads and their view counts

        Args:
            playlist_id: Uploads playlist id

        Returns:
            List of post dictionaries
        """
        payload = self.get_json(
            f'{YOUTUBE_API}/playlistItems',
            params={
                'key': config.YOUTUBE_API_KEY,
                'part': 'snippet,contentDetails',
                'playlistId': playlist_id,
                'maxResults': min(config.MAX_POSTS_PER_PLATFORM, 50),
            },
            retries=1,
        )

        items = (payload or {}).get('items') or []
        video_ids = [i.get('contentDetails', {}).get('videoId') for i in items]
        video_ids = [v for v in video_ids if v]
        if not video_ids:
            return []

        stats_payload = self.get_json(
            f'{YOUTUBE_API}/videos',
            params={
                'key': config.YOUTUBE_API_KEY,
                'part': 'statistics,snippet',
                'id': ','.join(video_ids),
            },
            retries=1,
        )

        posts = []
        for video in (stats_payload or {}).get('items', []):
            snippet = video.get('snippet') or {}
            stats = video.get('statistics') or {}
            posts.append({
                'url': f"https://www.youtube.com/watch?v={video.get('id', '')}",
                'type': 'video',
                'caption': (snippet.get('title') or '')[:280],
                'likes': parse_count(stats.get('likeCount')),
                'comments': parse_count(stats.get('commentCount')),
                'views': parse_count(stats.get('viewCount')),
                'posted_at': snippet.get('publishedAt', ''),
            })

        return posts

    def _from_html(self, html: str, profile: Dict) -> Dict:
        """
        Parse channel stats from the public channel page

        Args:
            html: Channel page HTML
            profile: Blank profile to fill

        Returns:
            Result envelope
        """
        meta = self.og_meta(html)
        profile['name'] = meta.get('og:title', '')
        profile['bio'] = (meta.get('og:description') or '')[:500]

        subscribers = re.search(r'"subscriberCountText":\s*{[^}]*?"simpleText":\s*"([^"]+)"', html)
        if not subscribers:
            subscribers = re.search(r'([\d.,]+[KMB]?)\s+subscribers', html, re.IGNORECASE)
        if subscribers:
            profile['followers'] = parse_count(subscribers.group(1).split()[0])

        videos = re.search(r'"videosCountText".*?"text":\s*"([\d.,KMB]+)"', html)
        if videos:
            profile['posts_count'] = parse_count(videos.group(1))

        channel_id = re.search(r'"channelId":\s*"(UC[\w-]{22})"', html)
        if channel_id:
            profile['extra']['channel_id'] = channel_id.group(1)

        if profile['followers'] is None:
            return envelope(
                PARTIAL,
                'youtube.com (public page)',
                data=profile,
                note='Subscriber count not exposed on the page. Set YOUTUBE_API_KEY for exact figures.',
            )

        return envelope(
            PARTIAL,
            'youtube.com (public page)',
            data=profile,
            note='Rounded public counts - set YOUTUBE_API_KEY for exact figures and recent uploads.',
        )
