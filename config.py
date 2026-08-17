"""
Configuration settings for Lead Generation Tool
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
GOOGLE_PLACES_API_KEY = os.getenv('GOOGLE_PLACES_API_KEY', '')

# Rate Limiting
MAX_REQUESTS_PER_SECOND = int(os.getenv('MAX_REQUESTS_PER_SECOND', '2'))

# Search Configuration
DEFAULT_SEARCH_RADIUS = int(os.getenv('DEFAULT_SEARCH_RADIUS', '5000'))  # meters
MAX_RESULTS_PER_SEARCH = int(os.getenv('MAX_RESULTS_PER_SEARCH', '60'))

# Output Configuration
OUTPUT_DIR = 'output'
DEFAULT_OUTPUT_FILENAME = 'leads.xlsx'

# Timeouts
REQUEST_TIMEOUT = 10  # seconds
SELENIUM_TIMEOUT = 15  # seconds

# User Agent
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
]

# ---------------------------------------------------------------------------
# Competitor Research Tool
# ---------------------------------------------------------------------------

# Optional API keys - every collector degrades gracefully when a key is missing
SERPAPI_KEY = os.getenv('SERPAPI_KEY', '')                    # Google rankings
PAGESPEED_API_KEY = os.getenv('PAGESPEED_API_KEY', '')        # PageSpeed Insights (works keyless, lower quota)
META_ACCESS_TOKEN = os.getenv('META_ACCESS_TOKEN', '')        # Meta Ad Library + Facebook Pages
TWITTER_BEARER_TOKEN = os.getenv('TWITTER_BEARER_TOKEN', '')  # X/Twitter API v2
YOUTUBE_API_KEY = os.getenv('YOUTUBE_API_KEY', '')            # YouTube Data API v3
APIFY_TOKEN = os.getenv('APIFY_TOKEN', '')                    # Fallback provider for social/ads scraping

# Apify actors used when APIFY_TOKEN is set (override to swap in a different actor)
APIFY_ACTORS = {
    'instagram': os.getenv('APIFY_ACTOR_INSTAGRAM', 'apify~instagram-scraper'),
    'facebook': os.getenv('APIFY_ACTOR_FACEBOOK', 'apify~facebook-pages-scraper'),
    'tiktok': os.getenv('APIFY_ACTOR_TIKTOK', 'clockworks~tiktok-scraper'),
    'twitter': os.getenv('APIFY_ACTOR_TWITTER', 'apidojo~tweet-scraper'),
    'linkedin': os.getenv('APIFY_ACTOR_LINKEDIN', 'apimaestro~linkedin-company-detail'),
    'youtube': os.getenv('APIFY_ACTOR_YOUTUBE', 'streamers~youtube-scraper'),
    'meta_ads': os.getenv('APIFY_ACTOR_META_ADS', 'curious_coder~facebook-ads-library-scraper'),
    'google_ads': os.getenv('APIFY_ACTOR_GOOGLE_ADS', ''),
}

# Research defaults
RESEARCH_OUTPUT_DIR = os.getenv('RESEARCH_OUTPUT_DIR', 'output')
SEARCH_COUNTRY = os.getenv('SEARCH_COUNTRY', 'us')            # ISO country code for SERP + ad libraries
SEARCH_LANGUAGE = os.getenv('SEARCH_LANGUAGE', 'en')
SERP_DEPTH = int(os.getenv('SERP_DEPTH', '100'))              # How deep to look for a ranking URL
MAX_POSTS_PER_PLATFORM = int(os.getenv('MAX_POSTS_PER_PLATFORM', '12'))
MAX_ADS_PER_COMPETITOR = int(os.getenv('MAX_ADS_PER_COMPETITOR', '25'))
MAX_SITEMAP_URLS = int(os.getenv('MAX_SITEMAP_URLS', '2000'))
RESEARCH_MAX_WORKERS = int(os.getenv('RESEARCH_MAX_WORKERS', '4'))
APIFY_RUN_TIMEOUT = int(os.getenv('APIFY_RUN_TIMEOUT', '180'))  # seconds

# Social platforms covered by the research tool
SOCIAL_PLATFORMS = [
    'instagram',
    'facebook',
    'tiktok',
    'twitter',
    'youtube',
    'linkedin',
]

# Excel Column Headers
EXCEL_COLUMNS = [
    'Company Name',
    'Address',
    'City',
    'Phone Number',
    'Website',
    'Email',
    'LinkedIn Profile',
    'Founder Name',
    'Founder LinkedIn',
    'Business Type',
    'Rating',
    'Reviews Count',
    'Additional Info',
    'Source',
    'Search Keyword',
    'Date Found'
]
