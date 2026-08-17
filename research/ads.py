"""
Advertising intelligence collector

Three independent signals, strongest first:
  1. Meta Ad Library - live Facebook/Instagram creatives (official API, or Apify)
  2. Google Ads Transparency Center - live Google/YouTube creatives (Apify, else deep link)
  3. Pixel inference - which ad platforms the site is wired up to, read from the
     tracking scripts found on the homepage. This needs no API key and is the
     one ad signal that always works.
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, List
from urllib.parse import quote_plus

import config
from research.base import (
    OK,
    PARTIAL,
    SKIPPED,
    BaseCollector,
    envelope,
    normalize_domain,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

META_AD_LIBRARY_API = 'https://graph.facebook.com/v20.0/ads_archive'

# Trackers that prove a paid channel is (or recently was) in use
CHANNEL_TRACKERS = {
    'Google Ads': ['Google Ads', 'Google Ads Remarketing'],
    'Meta (Facebook/Instagram)': ['Meta Pixel'],
    'TikTok Ads': ['TikTok Pixel'],
    'LinkedIn Ads': ['LinkedIn Insight Tag'],
    'X (Twitter) Ads': ['X (Twitter) Pixel'],
    'Pinterest Ads': ['Pinterest Tag'],
    'Snapchat Ads': ['Snap Pixel'],
    'Reddit Ads': ['Reddit Pixel'],
    'Microsoft Advertising': ['Microsoft Advertising (UET)'],
}


class AdsCollector(BaseCollector):
    """Collect paid advertising activity across platforms"""

    name = 'ads'

    def collect(self, brand: str, domain: str, marketing_stack: Dict = None, country: str = None) -> Dict:
        """
        Gather every available advertising signal for a competitor

        Args:
            brand: Brand / page name to search ad libraries for
            domain: Competitor domain
            marketing_stack: Trackers detected by the website collector
            country: ISO country code for ad library filters

        Returns:
            Result envelope with ads, channels and library links
        """
        country = (country or config.SEARCH_COUNTRY).upper()
        host = normalize_domain(domain)

        meta_result = self.collect_meta_ads(brand, country)
        google_result = self.collect_google_ads(brand, host)
        channels = self.infer_channels(marketing_stack or {})

        ads = list(meta_result['data']) + list(google_result['data'])

        data = {
            'brand': brand,
            'domain': host,
            'country': country,
            'active_channels': channels,
            'meta_ads_count': len(meta_result['data']),
            'google_ads_count': len(google_result['data']),
            'total_ads_found': len(ads),
            'ads': ads[: config.MAX_ADS_PER_COMPETITOR],
            'sources': {
                'meta': {'status': meta_result['status'], 'source': meta_result['source'], 'note': meta_result['note']},
                'google': {'status': google_result['status'], 'source': google_result['source'], 'note': google_result['note']},
            },
            'manual_links': {
                'meta_ad_library': self.meta_library_url(brand, country),
                'google_ads_transparency': self.google_transparency_url(brand),
                'tiktok_ads_library': f'https://library.tiktok.com/ads?region={country}&query={quote_plus(brand)}',
                'linkedin_ads': f'https://www.linkedin.com/company/{quote_plus(brand.lower().replace(" ", "-"))}/posts/?feedView=ads',
            },
        }

        statuses = {meta_result['status'], google_result['status']}
        if OK in statuses:
            status = OK if statuses == {OK} else PARTIAL
        elif channels:
            status = PARTIAL
        else:
            status = SKIPPED

        note = '; '.join(
            n for n in (meta_result['note'], google_result['note']) if n
        )

        return envelope(status, 'ad libraries + pixel inference', data=data, note=note)

    def collect_meta_ads(self, brand: str, country: str) -> Dict:
        """
        Fetch live Facebook/Instagram ads from the Meta Ad Library

        Args:
            brand: Brand / page name to search
            country: ISO country code

        Returns:
            Result envelope whose data is a list of ad dictionaries
        """
        if config.META_ACCESS_TOKEN:
            result = self._meta_official_api(brand, country)
            if result['status'] == OK:
                return result
            fallback_note = result['note']
        else:
            fallback_note = 'META_ACCESS_TOKEN not set'

        apify_ads = self._meta_via_apify(brand, country)
        if apify_ads is not None:
            return envelope(OK, 'Meta Ad Library (Apify)', data=apify_ads)

        return envelope(
            SKIPPED,
            'Meta Ad Library',
            data=[],
            note=(
                f'Meta ad creatives not retrieved ({fallback_note}). '
                'Set META_ACCESS_TOKEN or APIFY_TOKEN, or open the Ad Library link in the report.'
            ),
        )

    def _meta_official_api(self, brand: str, country: str) -> Dict:
        """
        Query the official Meta ads_archive endpoint

        Args:
            brand: Search term
            country: ISO country code

        Returns:
            Result envelope with ad list
        """
        params = {
            'access_token': config.META_ACCESS_TOKEN,
            'search_terms': brand,
            'ad_reached_countries': f'["{country}"]',
            'ad_active_status': 'ALL',
            'limit': config.MAX_ADS_PER_COMPETITOR,
            'fields': ','.join([
                'id', 'page_name', 'ad_creative_bodies', 'ad_creative_link_titles',
                'ad_creative_link_captions', 'ad_delivery_start_time',
                'ad_delivery_stop_time', 'publisher_platforms', 'ad_snapshot_url',
                'impressions', 'spend', 'currency',
            ]),
        }

        payload = self.get_json(META_AD_LIBRARY_API, params=params, retries=1)
        if not payload or 'data' not in payload:
            error = ''
            if payload and isinstance(payload.get('error'), dict):
                error = payload['error'].get('message', '')
            return envelope(
                SKIPPED,
                'Meta Ad Library API',
                data=[],
                note=error or 'Meta Ad Library API returned no data (token scope or region restriction)',
            )

        ads = [self._normalize_meta_ad(item) for item in payload['data']]
        return envelope(OK, 'Meta Ad Library API', data=ads)

    def _normalize_meta_ad(self, item: Dict) -> Dict:
        """
        Flatten a Meta Ad Library record into the report's ad shape

        Args:
            item: Raw API record

        Returns:
            Normalized ad dictionary
        """
        bodies = item.get('ad_creative_bodies') or []
        titles = item.get('ad_creative_link_titles') or []
        impressions = item.get('impressions') or {}
        spend = item.get('spend') or {}

        return {
            'platform': 'Meta (Facebook/Instagram)',
            'advertiser': item.get('page_name', ''),
            'headline': titles[0] if titles else '',
            'body': (bodies[0] if bodies else '')[:500],
            'started': item.get('ad_delivery_start_time', ''),
            'ended': item.get('ad_delivery_stop_time', ''),
            'still_running': not item.get('ad_delivery_stop_time'),
            'placements': ', '.join(item.get('publisher_platforms', []) or []),
            'impressions': f"{impressions.get('lower_bound', '')}-{impressions.get('upper_bound', '')}".strip('-'),
            'spend': f"{spend.get('lower_bound', '')}-{spend.get('upper_bound', '')} {item.get('currency', '')}".strip(' -'),
            'url': item.get('ad_snapshot_url', ''),
        }

    def _meta_via_apify(self, brand: str, country: str) -> List[Dict]:
        """
        Scrape the Meta Ad Library through an Apify actor

        Args:
            brand: Search term
            country: ISO country code

        Returns:
            List of normalized ads, or None when unavailable
        """
        actor = config.APIFY_ACTORS.get('meta_ads') or 'curious_coder~facebook-ads-library-scraper'
        items = self.run_apify_actor(
            actor,
            {
                'urls': [{
                    'url': self.meta_library_url(brand, country)
                }],
                'count': config.MAX_ADS_PER_COMPETITOR,
            },
            limit=config.MAX_ADS_PER_COMPETITOR,
        )

        if not items:
            return None

        ads = []
        for item in items:
            snapshot = item.get('snapshot') or {}
            bodies = snapshot.get('body') or {}
            ads.append({
                'platform': 'Meta (Facebook/Instagram)',
                'advertiser': item.get('pageName') or snapshot.get('page_name', ''),
                'headline': snapshot.get('title') or snapshot.get('link_description', ''),
                'body': (bodies.get('text') if isinstance(bodies, dict) else str(bodies or ''))[:500],
                'started': item.get('startDate') or item.get('start_date', ''),
                'ended': item.get('endDate') or item.get('end_date', ''),
                'still_running': bool(item.get('isActive', True)),
                'placements': ', '.join(item.get('publisherPlatform', []) or []),
                'impressions': str(item.get('impressions', '')),
                'spend': str(item.get('spend', '')),
                'url': item.get('url') or item.get('adArchiveUrl', ''),
            })

        return ads

    def collect_google_ads(self, brand: str, domain: str) -> Dict:
        """
        Fetch Google Ads Transparency Center creatives

        Args:
            brand: Advertiser name
            domain: Advertiser domain

        Returns:
            Result envelope whose data is a list of ad dictionaries
        """
        actor = config.APIFY_ACTORS.get('google_ads')
        if actor:
            items = self.run_apify_actor(
                actor,
                {'advertiserName': brand, 'domain': domain, 'maxItems': config.MAX_ADS_PER_COMPETITOR},
                limit=config.MAX_ADS_PER_COMPETITOR,
            )
            if items:
                ads = [{
                    'platform': 'Google Ads',
                    'advertiser': item.get('advertiserName', brand),
                    'headline': item.get('headline') or item.get('title', ''),
                    'body': str(item.get('description') or item.get('body', ''))[:500],
                    'started': item.get('firstShown') or item.get('startDate', ''),
                    'ended': item.get('lastShown') or item.get('endDate', ''),
                    'still_running': True,
                    'placements': item.get('format') or item.get('adFormat', ''),
                    'impressions': '',
                    'spend': '',
                    'url': item.get('adUrl') or item.get('url', ''),
                } for item in items]
                return envelope(OK, 'Google Ads Transparency (Apify)', data=ads)

        return envelope(
            SKIPPED,
            'Google Ads Transparency Center',
            data=[],
            note=(
                'Google Ads Transparency Center has no public API. '
                'Set APIFY_ACTOR_GOOGLE_ADS (+ APIFY_TOKEN) to pull creatives, '
                'or use the transparency link in the report.'
            ),
        )

    def infer_channels(self, marketing_stack: Dict) -> List[Dict]:
        """
        Infer which paid channels a competitor runs from their tracking pixels

        Args:
            marketing_stack: Tracker name to account id, from the website collector

        Returns:
            List of {'channel', 'evidence', 'account_id'}
        """
        channels = []

        for channel, trackers in CHANNEL_TRACKERS.items():
            matched = [t for t in trackers if t in marketing_stack]
            if not matched:
                continue

            account_id = next((marketing_stack[t] for t in matched if marketing_stack.get(t)), '')
            channels.append({
                'channel': channel,
                'evidence': ', '.join(matched),
                'account_id': account_id,
            })

        return channels

    def meta_library_url(self, brand: str, country: str) -> str:
        """
        Build a Meta Ad Library search URL

        Args:
            brand: Brand name
            country: ISO country code

        Returns:
            Ad Library URL
        """
        return (
            'https://www.facebook.com/ads/library/?active_status=all&ad_type=all'
            f'&country={country}&q={quote_plus(brand)}&search_type=keyword_unordered'
        )

    def google_transparency_url(self, brand: str) -> str:
        """
        Build a Google Ads Transparency Center search URL

        Args:
            brand: Brand name

        Returns:
            Transparency Center URL
        """
        return f'https://adstransparency.google.com/?region=anywhere&query={quote_plus(brand)}'

    def estimate_activity_window(self, ads: List[Dict]) -> Dict:
        """
        Summarise how recently and how heavily a competitor has been advertising

        Args:
            ads: Normalized ad list

        Returns:
            Summary with counts of running and recent ads
        """
        running = sum(1 for ad in ads if ad.get('still_running'))
        cutoff = datetime.now() - timedelta(days=30)
        recent = 0

        for ad in ads:
            started = str(ad.get('started', ''))[:10]
            try:
                if started and datetime.strptime(started, '%Y-%m-%d') >= cutoff:
                    recent += 1
            except ValueError:
                continue

        return {
            'ads_currently_running': running,
            'ads_launched_last_30_days': recent,
        }
