"""
Shared plumbing for competitor research collectors

Every collector returns the same envelope so that a missing API key or a
blocked request never breaks a research run - it just shows up as a
'skipped' or 'error' row in the report's Data Sources sheet.
"""
import logging
import random
import re
import time
from typing import Dict, List, Optional
from urllib.parse import urlparse

import requests

import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Collector status values
OK = 'ok'
PARTIAL = 'partial'
SKIPPED = 'skipped'
ERROR = 'error'


def envelope(status: str, source: str, data=None, note: str = '') -> Dict:
    """
    Build a standard collector result

    Args:
        status: One of OK / PARTIAL / SKIPPED / ERROR
        source: Human readable data source (e.g. 'SerpApi', 'instagram.com HTML')
        data: Collected payload (dict or list)
        note: Why a collector was skipped, or what is missing

    Returns:
        Result envelope dictionary
    """
    return {
        'status': status,
        'source': source,
        'note': note,
        'data': data if data is not None else {},
    }


class BaseCollector:
    """Rate limited HTTP client shared by all collectors"""

    name = 'base'

    def __init__(self, session: requests.Session = None, requests_per_second: float = None):
        """
        Initialize collector

        Args:
            session: Optional shared requests session
            requests_per_second: Throttle for outbound requests
        """
        self.session = session or requests.Session()
        rps = requests_per_second or config.MAX_REQUESTS_PER_SECOND
        self.min_interval = 1.0 / max(float(rps), 0.1)
        self._last_request = 0.0
        self.last_error = ''  # Reason the most recent request failed, for report notes

    def get_headers(self, extra: Dict = None) -> Dict:
        """
        Build request headers with a rotating user agent

        Args:
            extra: Additional headers to merge in

        Returns:
            Header dictionary
        """
        headers = {
            'User-Agent': random.choice(config.USER_AGENTS),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': f'{config.SEARCH_LANGUAGE}-US,{config.SEARCH_LANGUAGE};q=0.9',
            'Connection': 'keep-alive',
        }
        if extra:
            headers.update(extra)
        return headers

    def _throttle(self):
        """Sleep just long enough to respect the configured request rate"""
        elapsed = time.time() - self._last_request
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request = time.time()

    def get(
        self,
        url: str,
        headers: Dict = None,
        params: Dict = None,
        retries: int = 2,
        timeout: int = None,
    ) -> Optional[requests.Response]:
        """
        Perform a throttled GET request with retries

        Args:
            url: URL to fetch
            headers: Extra headers
            params: Query string parameters
            retries: Number of retries after the first attempt
            timeout: Request timeout in seconds

        Returns:
            Response object, or None if every attempt failed
        """
        self.last_error = ''

        for attempt in range(retries + 1):
            self._throttle()
            try:
                response = self.session.get(
                    url,
                    headers=self.get_headers(headers),
                    params=params,
                    timeout=timeout or config.REQUEST_TIMEOUT,
                    allow_redirects=True,
                )
                if response.status_code == 429 and attempt < retries:
                    time.sleep(2 ** attempt)
                    continue
                if not response.ok:
                    self.last_error = f'HTTP {response.status_code}'
                return response
            except requests.exceptions.RequestException as e:
                self.last_error = type(e).__name__
                logger.debug(f"[{self.name}] GET {url} failed ({attempt + 1}/{retries + 1}): {e}")
                if attempt < retries:
                    time.sleep(2 ** attempt)

        return None

    def get_json(self, url: str, headers: Dict = None, params: Dict = None, retries: int = 2) -> Optional[Dict]:
        """
        Perform a throttled GET request and parse the JSON body

        Args:
            url: URL to fetch
            headers: Extra headers
            params: Query string parameters
            retries: Number of retries after the first attempt

        Returns:
            Parsed JSON, or None on failure
        """
        response = self.get(url, headers={'Accept': 'application/json', **(headers or {})},
                            params=params, retries=retries)
        if response is None or not response.ok:
            return None

        try:
            return response.json()
        except ValueError:
            logger.debug(f"[{self.name}] Non-JSON response from {url}")
            return None

    def run_apify_actor(self, actor: str, run_input: Dict, limit: int = None) -> Optional[List[Dict]]:
        """
        Run an Apify actor synchronously and return its dataset items

        Args:
            actor: Actor id in 'user~actor-name' form
            run_input: Actor input payload
            limit: Maximum dataset items to return

        Returns:
            List of dataset items, or None when unavailable
        """
        if not config.APIFY_TOKEN or not actor:
            return None

        url = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
        params = {'token': config.APIFY_TOKEN, 'timeout': config.APIFY_RUN_TIMEOUT}
        if limit:
            params['limit'] = limit

        try:
            self._throttle()
            response = self.session.post(
                url,
                params=params,
                json=run_input,
                timeout=config.APIFY_RUN_TIMEOUT + 30,
            )
            if not response.ok:
                logger.warning(f"[{self.name}] Apify actor {actor} returned HTTP {response.status_code}")
                return None
            items = response.json()
            return items if isinstance(items, list) else None
        except (requests.exceptions.RequestException, ValueError) as e:
            logger.warning(f"[{self.name}] Apify actor {actor} failed: {e}")
            return None


def normalize_domain(value: str) -> str:
    """
    Reduce any URL or domain-ish string to a bare registrable host

    Args:
        value: Domain or URL (e.g. 'https://www.Example.com/pricing')

    Returns:
        Bare lowercase host (e.g. 'example.com')
    """
    if not value:
        return ''

    value = value.strip().lower()
    if '://' not in value:
        value = f'https://{value}'

    host = urlparse(value).netloc or ''
    host = host.split('@')[-1].split(':')[0]

    if host.startswith('www.'):
        host = host[4:]

    return host


def normalize_url(value: str) -> str:
    """
    Turn a domain or URL into an absolute https URL

    Args:
        value: Domain or URL

    Returns:
        Absolute URL, or empty string when input is empty
    """
    if not value:
        return ''

    value = value.strip()
    if '://' in value:
        return value

    return f'https://{value}'


def extract_handle(url_or_handle: str, platform: str) -> str:
    """
    Pull a username out of a social profile URL

    Args:
        url_or_handle: Profile URL or raw handle (with or without '@')
        platform: Platform key ('instagram', 'tiktok', ...)

    Returns:
        Bare handle, or empty string when it cannot be determined
    """
    if not url_or_handle:
        return ''

    value = url_or_handle.strip()

    if '://' not in value and '/' not in value:
        return value.lstrip('@')

    path = urlparse(normalize_url(value)).path.strip('/')
    if not path:
        return ''

    parts = [p for p in path.split('/') if p]

    # Platform specific prefixes that are not the handle itself
    prefixes = {
        'instagram': [],
        'facebook': ['pg', 'pages'],
        'tiktok': [],
        'twitter': [],
        'youtube': ['c', 'channel', 'user'],
        'linkedin': ['company', 'school', 'in', 'showcase'],
    }

    for prefix in prefixes.get(platform, []):
        if parts and parts[0] == prefix:
            parts = parts[1:]
            break

    if not parts:
        return ''

    handle = parts[0].split('?')[0]
    return handle.lstrip('@')


def parse_count(value) -> Optional[int]:
    """
    Convert social follower strings such as '1.2M' or '12,345' to an int

    Args:
        value: Raw count value (str, int or float)

    Returns:
        Integer count, or None when unparseable
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)

    text = str(value).strip().lower().replace(',', '').replace(' ', '')
    match = re.match(r'^([\d.]+)([kmb])?', text)
    if not match:
        return None

    try:
        number = float(match.group(1))
    except ValueError:
        return None

    multipliers = {'k': 1_000, 'm': 1_000_000, 'b': 1_000_000_000}
    return int(number * multipliers.get(match.group(2), 1))
