"""
Search visibility collector - Google rankings, SERP competitors, on-page SEO
and Core Web Vitals.

Ranking data comes from SerpApi when SERPAPI_KEY is set. Without a key the
collector falls back to parsing Google's HTML results directly, which works
intermittently - Google blocks datacentre IPs aggressively, so the fallback
reports 'blocked' rather than silently returning zero rankings.
"""
import logging
import re
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup

import config
from research.base import (
    ERROR,
    OK,
    PARTIAL,
    SKIPPED,
    BaseCollector,
    envelope,
    normalize_domain,
    normalize_url,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SERPAPI_ENDPOINT = 'https://serpapi.com/search.json'
PAGESPEED_ENDPOINT = 'https://www.googleapis.com/pagespeedonline/v5/runPagespeed'


class SEOCollector(BaseCollector):
    """Collect organic search visibility and technical SEO signals"""

    name = 'seo'

    def collect_rankings(self, domain: str, keywords: List[str], location: str = '') -> Dict:
        """
        Check where a domain ranks on Google for a set of keywords

        Args:
            domain: Competitor domain
            keywords: Keywords to check
            location: Optional geographic modifier (e.g. 'Mumbai, India')

        Returns:
            Result envelope with one entry per keyword
        """
        host = normalize_domain(domain)
        if not keywords:
            return envelope(SKIPPED, 'rankings', data=[], note='No keywords supplied (use --keywords)')

        use_serpapi = bool(config.SERPAPI_KEY)
        source = 'SerpApi' if use_serpapi else 'Google HTML (unauthenticated)'
        results = []
        blocked = 0

        for keyword in keywords:
            if use_serpapi:
                serp = self._serpapi_results(keyword, location)
            else:
                serp = self._scrape_google_results(keyword, location)

            if serp is None:
                blocked += 1
                results.append({
                    'keyword': keyword,
                    'domain': host,
                    'position': None,
                    'ranking_url': '',
                    'status': 'unavailable',
                    'top_results': [],
                })
                continue

            position, ranking_url = self._find_position(serp, host)
            results.append({
                'keyword': keyword,
                'domain': host,
                'position': position,
                'ranking_url': ranking_url,
                'status': 'ranked' if position else 'not_in_top_' + str(len(serp) or config.SERP_DEPTH),
                'results_checked': len(serp),
                'top_results': [
                    {'position': r['position'], 'domain': normalize_domain(r['url']), 'title': r['title']}
                    for r in serp[:10]
                ],
            })

        if blocked == len(keywords):
            note = (
                'Google returned no parseable results for any keyword. '
                'Set SERPAPI_KEY in .env for reliable ranking data.'
            )
            return envelope(ERROR, source, data=results, note=note)

        status = OK if blocked == 0 else PARTIAL
        note = '' if blocked == 0 else f'{blocked}/{len(keywords)} keyword lookups were blocked or empty'
        return envelope(status, source, data=results, note=note)

    def _serpapi_results(self, keyword: str, location: str) -> Optional[List[Dict]]:
        """
        Fetch organic results from SerpApi

        Args:
            keyword: Search query
            location: Optional location string

        Returns:
            List of {'position', 'url', 'title'}, or None on failure
        """
        params = {
            'api_key': config.SERPAPI_KEY,
            'engine': 'google',
            'q': keyword,
            'num': min(config.SERP_DEPTH, 100),
            'gl': config.SEARCH_COUNTRY,
            'hl': config.SEARCH_LANGUAGE,
        }
        if location:
            params['location'] = location

        payload = self.get_json(SERPAPI_ENDPOINT, params=params)
        if not payload or 'organic_results' not in payload:
            if payload and payload.get('error'):
                logger.warning(f"[seo] SerpApi error: {payload['error']}")
            return None

        return [
            {
                'position': item.get('position', index + 1),
                'url': item.get('link', ''),
                'title': item.get('title', ''),
            }
            for index, item in enumerate(payload['organic_results'])
        ]

    def _scrape_google_results(self, keyword: str, location: str) -> Optional[List[Dict]]:
        """
        Parse Google's HTML search results as a keyless fallback

        Args:
            keyword: Search query
            location: Optional location appended to the query

        Returns:
            List of {'position', 'url', 'title'}, or None when blocked
        """
        query = f'{keyword} {location}'.strip()
        response = self.get(
            'https://www.google.com/search',
            params={
                'q': query,
                'num': min(config.SERP_DEPTH, 50),
                'gl': config.SEARCH_COUNTRY,
                'hl': config.SEARCH_LANGUAGE,
            },
            headers={'Referer': 'https://www.google.com/'},
            retries=1,
        )

        if response is None or not response.ok:
            return None

        soup = BeautifulSoup(response.text, 'lxml')
        results = []
        seen = set()

        for anchor in soup.select('a[href]'):
            href = anchor['href']

            # Google wraps results in /url?q=<target>
            if href.startswith('/url?'):
                target = parse_qs(urlparse(href).query).get('q', [''])[0]
            elif href.startswith('http'):
                target = href
            else:
                continue

            if not target or not target.startswith('http'):
                continue

            host = normalize_domain(target)
            if not host or host in seen:
                continue
            if re.search(r'(?:^|\.)(google|gstatic|googleusercontent|youtube)\.com$', host):
                continue

            heading = anchor.find(['h3', 'h2'])
            seen.add(host)
            results.append({
                'position': len(results) + 1,
                'url': target,
                'title': heading.get_text().strip() if heading else '',
            })

        return results or None

    def _find_position(self, serp: List[Dict], host: str) -> tuple:
        """
        Locate a domain within a result list

        Args:
            serp: Organic results
            host: Domain to look for

        Returns:
            Tuple of (position or None, ranking URL)
        """
        for item in serp:
            if normalize_domain(item.get('url', '')) == host:
                return item.get('position'), item.get('url', '')

        return None, ''

    def audit_page(self, html: str, url: str) -> Dict:
        """
        Run an on-page SEO audit against already fetched homepage HTML

        Args:
            html: Homepage HTML
            url: Page URL

        Returns:
            Result envelope with the audit payload
        """
        if not html:
            return envelope(SKIPPED, 'on-page audit', note='Homepage HTML unavailable')

        soup = BeautifulSoup(html, 'lxml')

        title = soup.title.get_text().strip() if soup.title else ''
        description_tag = soup.find('meta', attrs={'name': 'description'})
        description = (description_tag.get('content') or '').strip() if description_tag else ''

        images = soup.find_all('img')
        headings = {f'h{level}': len(soup.find_all(f'h{level}')) for level in range(1, 4)}

        for tag in soup(['script', 'style', 'noscript']):
            tag.decompose()
        word_count = len(soup.get_text().split())

        schema_types = sorted(set(re.findall(r'"@type"\s*:\s*"([A-Za-z]+)"', html)))

        internal_links = 0
        external_links = 0
        host = normalize_domain(url)
        for anchor in soup.find_all('a', href=True):
            target = anchor['href']
            if target.startswith('#') or target.startswith('mailto:') or target.startswith('tel:'):
                continue
            if target.startswith('http') and normalize_domain(target) != host:
                external_links += 1
            else:
                internal_links += 1

        audit = {
            'url': url,
            'title': title,
            'title_length': len(title),
            'title_ok': 15 <= len(title) <= 65,
            'meta_description': description,
            'meta_description_length': len(description),
            'meta_description_ok': 70 <= len(description) <= 165,
            'h1_count': headings.get('h1', 0),
            'h2_count': headings.get('h2', 0),
            'h3_count': headings.get('h3', 0),
            'images': len(images),
            'images_missing_alt': sum(1 for img in images if not img.get('alt')),
            'word_count': word_count,
            'internal_links': internal_links,
            'external_links': external_links,
            'has_canonical': bool(soup.find('link', rel=lambda v: v and 'canonical' in (v if isinstance(v, list) else [v]))),
            'has_viewport': bool(soup.find('meta', attrs={'name': 'viewport'})),
            'has_open_graph': bool(soup.find('meta', attrs={'property': 'og:title'})),
            'has_structured_data': bool(schema_types),
            'schema_types': schema_types[:10],
            'hreflang_count': len(soup.find_all('link', rel=lambda v: v and 'alternate' in (v if isinstance(v, list) else [v]), hreflang=True)),
        }

        audit['issues'] = self._audit_issues(audit)
        audit['score'] = self._audit_score(audit)

        return envelope(OK, 'on-page audit', data=audit)

    def _audit_issues(self, audit: Dict) -> List[str]:
        """
        Turn audit measurements into a plain list of problems

        Args:
            audit: Audit measurements

        Returns:
            List of issue descriptions
        """
        issues = []

        if not audit['title']:
            issues.append('Missing page title')
        elif not audit['title_ok']:
            issues.append(f"Title length {audit['title_length']} chars (aim for 15-65)")

        if not audit['meta_description']:
            issues.append('Missing meta description')
        elif not audit['meta_description_ok']:
            issues.append(f"Meta description {audit['meta_description_length']} chars (aim for 70-165)")

        if audit['h1_count'] == 0:
            issues.append('No H1 heading')
        elif audit['h1_count'] > 1:
            issues.append(f"{audit['h1_count']} H1 headings (should be 1)")

        if audit['images_missing_alt']:
            issues.append(f"{audit['images_missing_alt']} images missing alt text")

        if not audit['has_canonical']:
            issues.append('No canonical tag')
        if not audit['has_viewport']:
            issues.append('No mobile viewport tag')
        if not audit['has_open_graph']:
            issues.append('No Open Graph tags')
        if not audit['has_structured_data']:
            issues.append('No schema.org structured data')
        if audit['word_count'] < 250:
            issues.append(f"Thin homepage copy ({audit['word_count']} words)")

        return issues

    def _audit_score(self, audit: Dict) -> int:
        """
        Score the on-page audit out of 100

        Args:
            audit: Audit measurements

        Returns:
            Integer score
        """
        checks = [
            (audit['title_ok'], 15),
            (audit['meta_description_ok'], 15),
            (audit['h1_count'] == 1, 10),
            (audit['images_missing_alt'] == 0, 10),
            (audit['has_canonical'], 10),
            (audit['has_viewport'], 10),
            (audit['has_open_graph'], 10),
            (audit['has_structured_data'], 10),
            (audit['word_count'] >= 250, 10),
        ]
        return sum(points for passed, points in checks if passed)

    def collect_pagespeed(self, url: str, strategy: str = 'mobile') -> Dict:
        """
        Fetch Core Web Vitals and Lighthouse category scores

        Args:
            url: Page to test
            strategy: 'mobile' or 'desktop'

        Returns:
            Result envelope with performance data
        """
        target = normalize_url(url)
        if not target:
            return envelope(SKIPPED, 'PageSpeed Insights', note='No URL to test')

        params = {
            'url': target,
            'strategy': strategy,
            'category': ['performance', 'seo', 'accessibility', 'best-practices'],
        }
        if config.PAGESPEED_API_KEY:
            params['key'] = config.PAGESPEED_API_KEY

        payload = self.get_json(PAGESPEED_ENDPOINT, params=params, retries=1)
        if not payload or 'lighthouseResult' not in payload:
            note = 'PageSpeed Insights unavailable (quota exceeded or request failed).'
            if not config.PAGESPEED_API_KEY:
                note += ' Set PAGESPEED_API_KEY in .env to raise the keyless quota.'
            return envelope(ERROR, 'PageSpeed Insights', note=note)

        lighthouse = payload['lighthouseResult']
        categories = lighthouse.get('categories', {})
        audits = lighthouse.get('audits', {})

        def score(key: str) -> Optional[int]:
            raw = categories.get(key, {}).get('score')
            return round(raw * 100) if isinstance(raw, (int, float)) else None

        def metric(key: str) -> str:
            return audits.get(key, {}).get('displayValue', '')

        data = {
            'url': target,
            'strategy': strategy,
            'performance_score': score('performance'),
            'seo_score': score('seo'),
            'accessibility_score': score('accessibility'),
            'best_practices_score': score('best-practices'),
            'first_contentful_paint': metric('first-contentful-paint'),
            'largest_contentful_paint': metric('largest-contentful-paint'),
            'total_blocking_time': metric('total-blocking-time'),
            'cumulative_layout_shift': metric('cumulative-layout-shift'),
            'speed_index': metric('speed-index'),
            'field_data': self._field_data(payload),
        }

        return envelope(OK, 'PageSpeed Insights', data=data)

    def _field_data(self, payload: Dict) -> Dict:
        """
        Extract real-user (CrUX) metrics when Google has enough traffic data

        Args:
            payload: PageSpeed API response

        Returns:
            Field data summary
        """
        experience = payload.get('loadingExperience', {}).get('metrics', {})
        if not experience:
            return {}

        return {
            key.lower(): {
                'percentile': value.get('percentile'),
                'category': value.get('category'),
            }
            for key, value in experience.items()
        }
