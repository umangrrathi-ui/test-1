"""
Shared base for social platform collectors

Each platform collector returns the same profile shape so the exporter and the
comparison matrix never need platform specific branches.
"""
import json
import logging
import re
from typing import Dict, List, Optional

from research.base import BaseCollector, parse_count

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def blank_profile(platform: str, handle: str, profile_url: str) -> Dict:
    """
    Build an empty profile record

    Args:
        platform: Platform key
        handle: Account handle
        profile_url: Public profile URL

    Returns:
        Profile dictionary with every field present
    """
    return {
        'platform': platform,
        'handle': handle,
        'profile_url': profile_url,
        'name': '',
        'bio': '',
        'verified': None,
        'followers': None,
        'following': None,
        'posts_count': None,
        'extra': {},
        'recent_posts': [],
    }


class SocialCollector(BaseCollector):
    """Base class for platform profile collectors"""

    platform = 'social'
    url_template = 'https://{handle}'

    def profile_url(self, handle: str) -> str:
        """
        Build the public profile URL for a handle

        Args:
            handle: Account handle without '@'

        Returns:
            Profile URL
        """
        return self.url_template.format(handle=handle.lstrip('@'))

    def fetch_profile_html(self, handle: str) -> Optional[str]:
        """
        Fetch a profile page as HTML

        Args:
            handle: Account handle

        Returns:
            HTML body, or None when the request failed or was blocked
        """
        response = self.get(
            self.profile_url(handle),
            headers={'Accept': 'text/html,application/xhtml+xml'},
            retries=1,
        )

        if response is None or not response.ok:
            status = response.status_code if response is not None else 'no response'
            logger.debug(f"[{self.platform}] profile fetch failed for {handle}: {status}")
            return None

        return response.text

    def og_meta(self, html: str) -> Dict:
        """
        Pull Open Graph tags out of a profile page

        Args:
            html: Page HTML

        Returns:
            Dictionary of og property to content
        """
        tags = {}
        pattern = r'<meta[^>]+(?:property|name)=["\'](og:[^"\']+|description)["\'][^>]+content=["\']([^"\']*)["\']'
        for prop, content in re.findall(pattern, html, re.IGNORECASE):
            tags.setdefault(prop.lower(), content)

        # Some pages put content before property
        pattern_reversed = r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\'](og:[^"\']+|description)["\']'
        for content, prop in re.findall(pattern_reversed, html, re.IGNORECASE):
            tags.setdefault(prop.lower(), content)

        return tags

    def parse_json_blob(self, html: str, marker: str) -> Optional[Dict]:
        """
        Extract an embedded JSON object that follows a marker string

        Args:
            html: Page HTML
            marker: Text immediately preceding the JSON object

        Returns:
            Parsed JSON object, or None
        """
        index = html.find(marker)
        if index == -1:
            return None

        start = html.find('{', index)
        if start == -1:
            return None

        depth = 0
        in_string = False
        escaped = False

        for position in range(start, len(html)):
            char = html[position]

            if in_string:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    in_string = False
                continue

            if char == '"':
                in_string = True
            elif char == '{':
                depth += 1
            elif char == '}':
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(html[start:position + 1])
                    except json.JSONDecodeError:
                        return None

        return None

    def engagement_rate(self, followers: Optional[int], posts: List[Dict]) -> Optional[float]:
        """
        Average engagement per post as a percentage of followers

        Args:
            followers: Follower count
            posts: Recent posts with 'likes' / 'comments'

        Returns:
            Engagement rate percentage rounded to 2 decimals, or None
        """
        if not followers or not posts:
            return None

        interactions = 0
        counted = 0
        for post in posts:
            likes = parse_count(post.get('likes')) or 0
            comments = parse_count(post.get('comments')) or 0
            views = parse_count(post.get('views')) or 0
            if likes or comments or views:
                interactions += likes + comments
                counted += 1

        if not counted:
            return None

        return round((interactions / counted) / followers * 100, 2)
