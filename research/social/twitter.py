"""
X (Twitter) profile collector

X removed unauthenticated access to profiles, so the order of preference is:
  1. Official API v2 (TWITTER_BEARER_TOKEN) - profile metrics plus recent posts
  2. Apify actor (APIFY_TOKEN)
  3. The public syndication widget endpoint, which still answers for some
     accounts and gives at least the profile identity
"""
import logging
from typing import Dict, List, Optional

import config
from research.base import ERROR, OK, PARTIAL, envelope, parse_count
from research.social.base import SocialCollector, blank_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TWITTER_API = 'https://api.twitter.com/2'
SYNDICATION_API = 'https://cdn.syndication.twimg.com/timeline/profile'


class TwitterCollector(SocialCollector):
    """Collect X (Twitter) profile stats and recent posts"""

    platform = 'twitter'
    name = 'twitter'
    url_template = 'https://x.com/{handle}'

    def collect(self, handle: str) -> Dict:
        """
        Collect an X (Twitter) profile

        Args:
            handle: Handle without '@'

        Returns:
            Result envelope with the profile payload
        """
        handle = handle.lstrip('@')
        profile = blank_profile(self.platform, handle, self.profile_url(handle))

        if config.TWITTER_BEARER_TOKEN:
            official = self._via_official_api(handle, profile)
            if official is not None:
                return envelope(OK, 'X API v2', data=official)

        apify = self._via_apify(handle, profile)
        if apify is not None:
            return envelope(OK, 'X (Apify)', data=apify)

        syndicated = self._via_syndication(handle, profile)
        if syndicated is not None:
            return envelope(
                PARTIAL,
                'X syndication widget',
                data=syndicated,
                note='Limited data - set TWITTER_BEARER_TOKEN for follower counts and full post metrics.',
            )

        return envelope(
            ERROR,
            'x.com',
            data=profile,
            note='X requires authentication. Set TWITTER_BEARER_TOKEN or APIFY_TOKEN in .env.',
        )

    def _via_official_api(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Collect the profile through the official X API v2

        Args:
            handle: Handle without '@'
            profile: Blank profile to fill

        Returns:
            Filled profile, or None on failure
        """
        headers = {'Authorization': f'Bearer {config.TWITTER_BEARER_TOKEN}'}

        payload = self.get_json(
            f'{TWITTER_API}/users/by/username/{handle}',
            headers=headers,
            params={'user.fields': 'public_metrics,description,verified,created_at,location,url'},
            retries=1,
        )

        user = (payload or {}).get('data')
        if not user:
            logger.warning(f"[twitter] API lookup failed for @{handle}")
            return None

        metrics = user.get('public_metrics') or {}
        profile.update({
            'name': user.get('name', ''),
            'bio': user.get('description', ''),
            'verified': user.get('verified'),
            'followers': metrics.get('followers_count'),
            'following': metrics.get('following_count'),
            'posts_count': metrics.get('tweet_count'),
        })
        profile['extra'] = {
            'listed_count': metrics.get('listed_count'),
            'account_created': user.get('created_at', ''),
            'location': user.get('location', ''),
        }
        profile['recent_posts'] = self._recent_tweets(user['id'], headers)
        profile['extra']['engagement_rate_pct'] = self.engagement_rate(
            profile['followers'], profile['recent_posts']
        )

        return profile

    def _recent_tweets(self, user_id: str, headers: Dict) -> List[Dict]:
        """
        Fetch recent tweets with their public metrics

        Args:
            user_id: Numeric user id
            headers: Authorization headers

        Returns:
            List of post dictionaries
        """
        payload = self.get_json(
            f'{TWITTER_API}/users/{user_id}/tweets',
            headers=headers,
            params={
                'max_results': max(5, min(config.MAX_POSTS_PER_PLATFORM, 100)),
                'tweet.fields': 'public_metrics,created_at',
                'exclude': 'retweets',
            },
            retries=1,
        )

        tweets = (payload or {}).get('data') or []
        posts = []
        for tweet in tweets[: config.MAX_POSTS_PER_PLATFORM]:
            metrics = tweet.get('public_metrics') or {}
            posts.append({
                'url': f"https://x.com/i/status/{tweet.get('id', '')}",
                'type': 'tweet',
                'caption': (tweet.get('text') or '')[:280],
                'likes': metrics.get('like_count'),
                'comments': metrics.get('reply_count'),
                'shares': metrics.get('retweet_count'),
                'views': metrics.get('impression_count'),
                'posted_at': tweet.get('created_at', ''),
            })

        return posts

    def _via_apify(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Collect the profile through an Apify actor

        Args:
            handle: Handle without '@'
            profile: Blank profile to fill

        Returns:
            Filled profile, or None when the actor is unavailable
        """
        items = self.run_apify_actor(
            config.APIFY_ACTORS['twitter'],
            {
                'twitterHandles': [handle],
                'maxItems': config.MAX_POSTS_PER_PLATFORM,
                'sort': 'Latest',
            },
            limit=config.MAX_POSTS_PER_PLATFORM,
        )

        if not items:
            return None

        author = items[0].get('author') or {}
        profile.update({
            'name': author.get('name', ''),
            'bio': author.get('description', ''),
            'verified': author.get('isVerified') or author.get('isBlueVerified'),
            'followers': parse_count(author.get('followers')),
            'following': parse_count(author.get('following')),
            'posts_count': parse_count(author.get('statusesCount')),
        })

        profile['recent_posts'] = [{
            'url': item.get('url', ''),
            'type': 'tweet',
            'caption': (item.get('text') or '')[:280],
            'likes': item.get('likeCount'),
            'comments': item.get('replyCount'),
            'shares': item.get('retweetCount'),
            'views': item.get('viewCount'),
            'posted_at': item.get('createdAt', ''),
        } for item in items[: config.MAX_POSTS_PER_PLATFORM] if item.get('text')]

        profile['extra']['engagement_rate_pct'] = self.engagement_rate(
            profile['followers'], profile['recent_posts']
        )

        return profile

    def _via_syndication(self, handle: str, profile: Dict) -> Optional[Dict]:
        """
        Last resort - read the public timeline syndication widget

        Args:
            handle: Handle without '@'
            profile: Blank profile to fill

        Returns:
            Filled profile, or None when the endpoint refuses
        """
        payload = self.get_json(
            SYNDICATION_API,
            params={'screen_name': handle, 'dnt': 'true'},
            headers={'Referer': 'https://platform.twitter.com/'},
            retries=1,
        )

        timeline = (payload or {}).get('timeline') or {}
        entries = timeline.get('entries') or []
        if not entries:
            return None

        posts = []
        for entry in entries[: config.MAX_POSTS_PER_PLATFORM]:
            content = (entry.get('content') or {}).get('tweet') or {}
            if not content:
                continue

            user = content.get('user') or {}
            if not profile['name']:
                profile['name'] = user.get('name', '')
                profile['verified'] = user.get('verified')

            posts.append({
                'url': f"https://x.com/{handle}/status/{content.get('id_str', '')}",
                'type': 'tweet',
                'caption': (content.get('text') or '')[:280],
                'likes': content.get('favorite_count'),
                'shares': content.get('retweet_count'),
                'posted_at': content.get('created_at', ''),
            })

        profile['recent_posts'] = posts
        return profile
