"""
Social platform collectors for competitor research
"""
from research.social.facebook import FacebookCollector
from research.social.instagram import InstagramCollector
from research.social.linkedin import LinkedInCollector
from research.social.tiktok import TikTokCollector
from research.social.twitter import TwitterCollector
from research.social.youtube import YouTubeCollector

# Platform key to collector class - the orchestrator iterates this map
COLLECTORS = {
    'instagram': InstagramCollector,
    'facebook': FacebookCollector,
    'tiktok': TikTokCollector,
    'twitter': TwitterCollector,
    'youtube': YouTubeCollector,
    'linkedin': LinkedInCollector,
}

__all__ = [
    'COLLECTORS',
    'FacebookCollector',
    'InstagramCollector',
    'LinkedInCollector',
    'TikTokCollector',
    'TwitterCollector',
    'YouTubeCollector',
]
