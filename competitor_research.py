#!/usr/bin/env python3
"""
Competitor Research Tool

Builds a complete digital footprint for one or more competitors: website and
tech stack, SEO rankings and site health, paid advertising activity, every
social platform, and public reputation - then exports an Excel workbook, a
JSON payload and a standalone HTML dashboard.

Every collector degrades gracefully: a missing API key or a blocked request
becomes a documented gap in the Data Sources sheet rather than a crash.
"""
import argparse
import json
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List

from tqdm import tqdm

import config
from research.ads import AdsCollector
from research.base import OK, SKIPPED, normalize_domain, normalize_url
from research.reviews import ReviewsCollector
from research.seo import SEOCollector
from research.social import COLLECTORS as SOCIAL_COLLECTORS
from research.website import WebsiteFootprintCollector
from utils.competitor_exporter import CompetitorExporter

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('competitor_research.log'),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


class CompetitorResearcher:
    """Run every collector against a set of competitors and assemble the report"""

    def __init__(self, keywords: List[str] = None, location: str = '', platforms: List[str] = None):
        """
        Initialize the researcher

        Args:
            keywords: Keywords to track Google rankings for
            location: Optional city/region for rankings and business listings
            platforms: Social platforms to collect (defaults to all supported)
        """
        self.keywords = keywords or []
        self.location = location
        self.platforms = platforms or list(config.SOCIAL_PLATFORMS)

        self.website_collector = WebsiteFootprintCollector()
        self.seo_collector = SEOCollector()
        self.ads_collector = AdsCollector()
        self.reviews_collector = ReviewsCollector()
        self.exporter = CompetitorExporter()

    def research(
        self,
        competitors: List[str],
        handles: Dict[str, Dict[str, str]] = None,
        skip: List[str] = None,
    ) -> List[Dict]:
        """
        Research every competitor

        Args:
            competitors: Domains (or URLs) to analyse
            handles: Optional {domain: {platform: handle}} overrides
            skip: Collector names to skip ('ads', 'social', 'rankings', 'pagespeed', 'reviews')

        Returns:
            List of competitor profiles
        """
        handles = handles or {}
        skip = set(skip or [])
        profiles = []

        logger.info('=' * 80)
        logger.info('COMPETITOR RESEARCH STARTED')
        logger.info(f"Competitors: {', '.join(competitors)}")
        logger.info(f"Keywords: {', '.join(self.keywords) or 'none'}")
        logger.info(f"Platforms: {', '.join(self.platforms)}")
        logger.info('=' * 80)

        for competitor in tqdm(competitors, desc='Competitors', unit='brand'):
            domain = normalize_domain(competitor)
            profile = self._research_one(domain, handles.get(domain, {}), skip)
            profiles.append(profile)

        return profiles

    def _research_one(self, domain: str, handle_overrides: Dict[str, str], skip: set) -> Dict:
        """
        Run the full collector suite against one competitor

        Args:
            domain: Competitor domain
            handle_overrides: Manually supplied social handles
            skip: Collectors to skip

        Returns:
            Competitor profile dictionary
        """
        logger.info(f"\n{'=' * 60}\nResearching {domain}\n{'=' * 60}")

        profile = {
            'input': {'domain': domain, 'brand': domain, 'handles': dict(handle_overrides)},
            'collected_at': datetime.now().isoformat(timespec='seconds'),
        }

        # 1. Website footprint - everything else keys off this
        profile['website'] = self.website_collector.collect(domain)
        website_data = profile['website'].get('data', {}) or {}
        homepage_html = website_data.pop('_html', '')

        brand = self._brand_name(domain, website_data)
        profile['input']['brand'] = brand

        # 2. On-page SEO audit (reuses the homepage we already fetched)
        profile['seo_audit'] = self.seo_collector.audit_page(
            homepage_html,
            website_data.get('final_url') or normalize_url(domain),
        )

        # 3. Everything that needs its own network calls, in parallel
        tasks = {}
        with ThreadPoolExecutor(max_workers=config.RESEARCH_MAX_WORKERS) as pool:
            if 'pagespeed' not in skip:
                tasks[pool.submit(
                    self.seo_collector.collect_pagespeed,
                    website_data.get('final_url') or normalize_url(domain),
                )] = 'pagespeed'

            if 'rankings' not in skip and self.keywords:
                tasks[pool.submit(
                    self.seo_collector.collect_rankings, domain, self.keywords, self.location
                )] = 'rankings'

            if 'ads' not in skip:
                tasks[pool.submit(
                    self.ads_collector.collect,
                    brand,
                    domain,
                    website_data.get('marketing_stack', {}),
                )] = 'ads'

            if 'reviews' not in skip:
                tasks[pool.submit(
                    self.reviews_collector.collect, brand, domain, self.location
                )] = 'reviews'

            for future in as_completed(tasks):
                key = tasks[future]
                try:
                    profile[key] = future.result()
                except Exception as e:
                    logger.error(f"[{key}] collector failed for {domain}: {e}", exc_info=True)
                    profile[key] = {'status': 'error', 'source': key, 'note': str(e), 'data': {}}

        if 'rankings' not in skip and not self.keywords:
            profile['rankings'] = {
                'status': SKIPPED,
                'source': 'rankings',
                'note': 'No keywords supplied - pass --keywords to track Google positions',
                'data': [],
            }

        # 4. Social platforms
        profile['social'] = {} if 'social' in skip else self._collect_social(
            website_data.get('social_profiles', {}) or {},
            handle_overrides,
        )

        profile['summary'] = self._summarize(profile)
        return profile

    def _collect_social(self, discovered: Dict, overrides: Dict[str, str]) -> Dict:
        """
        Collect each social platform, in parallel

        Args:
            discovered: Handles found on the competitor's website
            overrides: Manually supplied handles (win over discovery)

        Returns:
            Dictionary of platform to result envelope
        """
        targets = {}
        for platform in self.platforms:
            handle = overrides.get(platform) or (discovered.get(platform) or {}).get('handle')
            if handle:
                targets[platform] = handle

        missing = [p for p in self.platforms if p not in targets]
        if missing:
            logger.info(f"No handle found for: {', '.join(missing)}")

        results = {}
        if not targets:
            return results

        with ThreadPoolExecutor(max_workers=min(len(targets), config.RESEARCH_MAX_WORKERS)) as pool:
            futures = {}
            for platform, handle in targets.items():
                collector = SOCIAL_COLLECTORS[platform]()
                futures[pool.submit(collector.collect, handle)] = platform

            for future in as_completed(futures):
                platform = futures[future]
                try:
                    results[platform] = future.result()
                except Exception as e:
                    logger.error(f"[{platform}] collector failed: {e}", exc_info=True)
                    results[platform] = {
                        'status': 'error', 'source': platform, 'note': str(e), 'data': {},
                    }

        # Keep a stable platform order in the report
        return {p: results[p] for p in self.platforms if p in results}

    def _brand_name(self, domain: str, website_data: Dict) -> str:
        """
        Work out the brand name to search ad libraries and review sites with

        Args:
            domain: Competitor domain
            website_data: Website collector payload

        Returns:
            Brand name
        """
        identity = website_data.get('identity', {}) or {}

        site_name = identity.get('og_site_name')
        if site_name:
            return site_name.strip()

        title = identity.get('title', '')
        if title:
            # Titles are usually "Brand | Tagline" or "Tagline - Brand"
            parts = [p.strip() for p in title.replace('|', '-').split('-') if p.strip()]
            if parts:
                shortest = min(parts, key=len)
                if len(shortest) <= 40:
                    return shortest

        return domain.split('.')[0].replace('-', ' ').title()

    def _summarize(self, profile: Dict) -> Dict:
        """
        Reduce a profile to the headline metrics used for comparison

        Args:
            profile: Competitor profile

        Returns:
            Summary dictionary
        """
        website = profile.get('website', {}).get('data', {}) or {}
        content = website.get('content', {}) or {}
        audit = profile.get('seo_audit', {}).get('data', {}) or {}
        speed = profile.get('pagespeed', {}).get('data', {}) or {}
        ads = profile.get('ads', {}).get('data', {}) or {}
        reviews = (profile.get('reviews', {}).get('data', {}) or {}).get('google_business', {}) or {}
        rankings = profile.get('rankings', {}).get('data') or []

        followers_by_platform = {}
        total_followers = 0
        for platform, result in (profile.get('social') or {}).items():
            followers = (result.get('data', {}) or {}).get('followers')
            followers_by_platform[platform] = followers
            if followers:
                total_followers += followers

        positions = [r['position'] for r in rankings if r.get('position')]
        ad_list = ads.get('ads', []) or []

        summary = {
            'total_followers': total_followers or None,
            'followers_by_platform': followers_by_platform,
            'platforms_active': sum(1 for v in followers_by_platform.values() if v),
            'keywords_tracked': len(rankings),
            'keywords_top3': sum(1 for p in positions if p <= 3),
            'keywords_top10': sum(1 for p in positions if p <= 10),
            'average_position': round(sum(positions) / len(positions), 1) if positions else None,
            'paid_channels': [c['channel'] for c in ads.get('active_channels', []) or []],
            'ads_found': ads.get('total_ads_found', 0),
            'ads_running': self.ads_collector.estimate_activity_window(ad_list)['ads_currently_running'],
            'performance_score': speed.get('performance_score'),
            'onpage_score': audit.get('score'),
            'indexed_urls': content.get('total_urls'),
            'published_last_90_days': content.get('published_last_90_days'),
            'google_rating': reviews.get('rating'),
            'google_reviews': reviews.get('reviews_count'),
            'tech_stack': website.get('tech_stack', []),
        }

        summary['footprint_score'] = self._footprint_score(summary, website)
        return summary

    def _footprint_score(self, summary: Dict, website: Dict) -> int:
        """
        Score overall digital presence out of 100 for a quick comparison

        The score is deliberately simple and transparent: five weighted areas,
        each capped, so a competitor cannot win on follower count alone.

        Args:
            summary: Computed summary metrics
            website: Website collector payload

        Returns:
            Integer score out of 100
        """
        score = 0

        # Social reach (25) - log-ish banding so 10x followers is not 10x score
        followers = summary.get('total_followers') or 0
        for threshold, points in ((1_000_000, 25), (100_000, 20), (10_000, 14), (1_000, 8), (1, 4)):
            if followers >= threshold:
                score += points
                break

        # Platform coverage (15)
        score += min(summary.get('platforms_active', 0) * 3, 15)

        # Search visibility (25)
        if summary.get('keywords_tracked'):
            ratio_top10 = summary['keywords_top10'] / summary['keywords_tracked']
            score += round(ratio_top10 * 25)
        elif summary.get('indexed_urls'):
            score += 8  # No keyword data - credit indexed content instead

        # Site quality (20)
        onpage = summary.get('onpage_score')
        performance = summary.get('performance_score')
        quality_parts = [v for v in (onpage, performance) if v is not None]
        if quality_parts:
            score += round(sum(quality_parts) / len(quality_parts) / 100 * 20)

        # Paid + content activity (15)
        score += min(len(summary.get('paid_channels', [])) * 3, 9)
        if (summary.get('published_last_90_days') or 0) > 0:
            score += 3
        if (website.get('content', {}) or {}).get('blog_urls'):
            score += 3

        return min(score, 100)

    def export(self, profiles: List[Dict], run_params: Dict, formats: List[str], output: str = None) -> Dict[str, str]:
        """
        Write the requested report formats

        Args:
            profiles: Competitor profiles
            run_params: Parameters used for this run
            formats: Any of 'xlsx', 'json', 'html'
            output: Optional output basename (without extension)

        Returns:
            Dictionary of format to file path
        """
        written = {}

        for fmt in formats:
            filename = f'{output}.{fmt}' if output else None
            if fmt == 'xlsx':
                written['xlsx'] = self.exporter.export_excel(profiles, run_params, filename)
            elif fmt == 'json':
                written['json'] = self.exporter.export_json(profiles, run_params, filename)
            elif fmt == 'html':
                written['html'] = self.exporter.export_html(profiles, run_params, filename)

        return written


def parse_handles(values: List[str]) -> Dict[str, Dict[str, str]]:
    """
    Parse --handle overrides of the form domain:platform=handle

    Args:
        values: Raw --handle arguments

    Returns:
        Nested dictionary of {domain: {platform: handle}}
    """
    handles: Dict[str, Dict[str, str]] = {}

    for value in values or []:
        if ':' not in value or '=' not in value:
            logger.warning(f"Ignoring malformed --handle '{value}' (expected domain:platform=handle)")
            continue

        domain_part, assignment = value.split(':', 1)
        platform, handle = assignment.split('=', 1)
        domain = normalize_domain(domain_part)
        handles.setdefault(domain, {})[platform.strip().lower()] = handle.strip().lstrip('@')

    return handles


def load_config_file(path: str) -> Dict:
    """
    Load a JSON run configuration

    Expected shape:
        {
          "competitors": ["example.com"],
          "keywords": ["best crm"],
          "location": "London, UK",
          "handles": {"example.com": {"instagram": "example"}}
        }

    Args:
        path: Path to the JSON file

    Returns:
        Parsed configuration dictionary
    """
    with open(path, 'r', encoding='utf-8') as handle:
        return json.load(handle)


def print_console_summary(profiles: List[Dict]):
    """
    Print a compact comparison table to the terminal

    Args:
        profiles: Competitor profiles
    """
    print('\n' + '=' * 78)
    print(f"{'BRAND':<24}{'SCORE':>6}{'FOLLOWERS':>12}{'TOP10':>7}{'ADS':>6}{'PERF':>6}{'CHANNELS':>15}")
    print('-' * 78)

    for profile in sorted(profiles, key=lambda p: p['summary'].get('footprint_score', 0), reverse=True):
        summary = profile['summary']
        brand = profile['input']['brand'][:23]
        followers = summary.get('total_followers')
        print(
            f"{brand:<24}"
            f"{summary.get('footprint_score', 0):>6}"
            f"{(f'{followers:,}' if followers else '-'):>12}"
            f"{summary.get('keywords_top10', 0):>7}"
            f"{summary.get('ads_found', 0):>6}"
            f"{(summary.get('performance_score') or '-'):>6}"
            f"{(', '.join(c.split(' ')[0] for c in summary.get('paid_channels', [])) or '-')[:15]:>15}"
        )

    print('=' * 78)


def report_gaps(profiles: List[Dict]):
    """
    Tell the user which data sources came back empty and what would fix it

    Args:
        profiles: Competitor profiles
    """
    missing = {}

    for profile in profiles:
        collectors = {k: profile.get(k) for k in ('website', 'pagespeed', 'rankings', 'ads', 'reviews')}
        collectors.update({f'social:{k}': v for k, v in (profile.get('social') or {}).items()})

        for name, result in collectors.items():
            if not result or result.get('status') in (OK,):
                continue
            note = result.get('note')
            if note:
                missing.setdefault(note, set()).add(profile['input']['brand'])

    if not missing:
        return

    print('\nData gaps (everything else was collected):')
    for note, brands in sorted(missing.items(), key=lambda item: -len(item[1])):
        print(f"  - {note}")
        print(f"    affects: {', '.join(sorted(brands))}")


def main():
    """Main entry point for the CLI"""
    parser = argparse.ArgumentParser(
        description='Competitor Research Tool - full digital footprint, ads, rankings and social',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full research on two competitors
  python competitor_research.py -c nike.com adidas.com

  # Track Google rankings for specific keywords
  python competitor_research.py -c stripe.com -k "online payments" "payment gateway"

  # Local business research with a city context
  python competitor_research.py -c joescoffee.com -k "coffee shop" -l "Austin, TX"

  # Override a social handle the website does not link to
  python competitor_research.py -c acme.com --handle acme.com:tiktok=acmeofficial

  # Only social + ads, HTML report only
  python competitor_research.py -c acme.com --skip rankings pagespeed --format html

  # Run from a saved config file
  python competitor_research.py --config research.json
        """,
    )

    parser.add_argument('-c', '--competitors', nargs='+', help='Competitor domains or URLs')
    parser.add_argument('-k', '--keywords', nargs='+', default=[],
                        help='Keywords to check Google rankings for')
    parser.add_argument('-l', '--location', default='',
                        help='City/region for rankings and business listings (e.g. "Austin, TX")')
    parser.add_argument('-p', '--platforms', nargs='+', choices=config.SOCIAL_PLATFORMS,
                        help='Social platforms to collect (default: all)')
    parser.add_argument('--handle', nargs='+', default=[], metavar='DOMAIN:PLATFORM=HANDLE',
                        help='Override a discovered social handle')
    parser.add_argument('--skip', nargs='+', default=[],
                        choices=['rankings', 'pagespeed', 'ads', 'social', 'reviews'],
                        help='Collectors to skip')
    parser.add_argument('--format', nargs='+', default=['xlsx', 'html', 'json'],
                        choices=['xlsx', 'html', 'json'], help='Report formats to write')
    parser.add_argument('-o', '--output', help='Output basename (extension added per format)')
    parser.add_argument('--config', help='JSON file with competitors, keywords, location and handles')
    parser.add_argument('-q', '--quiet', action='store_true', help='Only log warnings and errors')

    args = parser.parse_args()

    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)

    competitors = list(args.competitors or [])
    keywords = list(args.keywords)
    location = args.location
    handles = parse_handles(args.handle)

    if args.config:
        if not os.path.exists(args.config):
            print(f"Config file not found: {args.config}")
            sys.exit(1)

        file_config = load_config_file(args.config)
        competitors += file_config.get('competitors', [])
        keywords += file_config.get('keywords', [])
        location = location or file_config.get('location', '')
        for domain, platform_handles in (file_config.get('handles') or {}).items():
            handles.setdefault(normalize_domain(domain), {}).update(platform_handles)

    if not competitors:
        parser.error('No competitors supplied - use -c/--competitors or --config')

    researcher = CompetitorResearcher(
        keywords=keywords,
        location=location,
        platforms=args.platforms,
    )

    run_params = {
        'competitors': [normalize_domain(c) for c in competitors],
        'keywords': keywords,
        'location': location or 'not set',
        'platforms': researcher.platforms,
        'skipped_collectors': args.skip or ['none'],
    }

    try:
        profiles = researcher.research(competitors, handles=handles, skip=args.skip)
        written = researcher.export(profiles, run_params, args.format, args.output)

        print_console_summary(profiles)
        report_gaps(profiles)

        print('\nReports written:')
        for fmt, path in written.items():
            print(f"  {fmt:<5} {path}")

    except KeyboardInterrupt:
        logger.info('\nInterrupted by user. Exiting...')
        sys.exit(0)
    except Exception as e:
        logger.error(f'\nERROR: {e}', exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
