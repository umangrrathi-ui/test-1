#!/usr/bin/env python3
"""
Offline tests for the Competitor Research tool

Runs entirely against fixtures - no network calls, no API keys - so it verifies
the parsing, scoring and export logic on any machine:

    python test_competitor_research.py
"""
import json
import os
import sys
import tempfile

from bs4 import BeautifulSoup

from competitor_research import CompetitorResearcher, parse_handles
from research.ads import AdsCollector
from research.base import extract_handle, normalize_domain, parse_count
from research.seo import SEOCollector
from research.social.base import SocialCollector, blank_profile
from research.social.instagram import InstagramCollector
from research.social.tiktok import TikTokCollector
from research.website import WebsiteFootprintCollector
from utils.competitor_exporter import CompetitorExporter

# A homepage carrying every signal the collectors look for
HOMEPAGE = """<!doctype html><html lang="en"><head>
<title>Acme Widgets | Industrial widgets for makers</title>
<meta name="description" content="Acme Widgets builds precision industrial widgets for makers,
factories and hobbyists across the country since 1994.">
<meta property="og:title" content="Acme Widgets">
<meta property="og:site_name" content="Acme Widgets">
<link rel="canonical" href="https://acme.com/"><link rel="icon" href="/fav.png">
<meta name="viewport" content="width=device-width">
<script src="https://cdn.shopify.com/s/files/theme.js"></script>
<script src="https://www.googletagmanager.com/gtm.js?id=GTM-ABC123"></script>
<script>fbq('init', '1234567890123'); gtag('config', 'G-AB12CD34'); ttq.load('CQWERTY123');</script>
<script src="https://static.ads-twitter.com/uwt.js"></script>
<script src="https://snap.licdn.com/li.lms-analytics/insight.min.js"></script>
<script>_linkedin_partner_id = "998877";</script>
<script type="application/ld+json">{"@type":"Organization","name":"Acme"}</script>
</head><body>
<h1>Precision widgets, built to last</h1>
<p>%s</p>
<img src="a.png" alt="widget"><img src="b.png">
<a href="/pricing">Pricing</a><a href="/blog">Blog</a><a href="/careers">Careers</a>
<a href="https://www.instagram.com/acmewidgets/">Instagram</a>
<a href="https://www.facebook.com/sharer.php?u=x">Share this</a>
<a href="https://www.facebook.com/acmewidgetsofficial">Facebook</a>
<a href="https://www.tiktok.com/@acme.widgets">TikTok</a>
<a href="https://twitter.com/acmewidgets">X</a>
<a href="https://www.youtube.com/@acmewidgets">YouTube</a>
<a href="https://www.linkedin.com/company/acme-widgets/">LinkedIn</a>
<a href="mailto:hello@acme.com">Email us</a><a href="tel:+1-555-010-2030">Call us</a>
</body></html>""" % ('widget ' * 300)

failures = []


def check(label: str, passed: bool, detail=''):
    """
    Record and print one assertion

    Args:
        label: What is being checked
        passed: Whether the check passed
        detail: Optional value to print alongside the result
    """
    print(f"{'PASS' if passed else 'FAIL'}  {label}{'  -> ' + str(detail) if detail != '' else ''}")
    if not passed:
        failures.append(label)


def test_helpers():
    """URL, handle and count parsing helpers"""
    print('\n-- helpers')
    check('normalize_domain strips scheme and www',
          normalize_domain('https://WWW.Example.com/x?a=1') == 'example.com')
    check('extract_handle reads a YouTube channel id',
          extract_handle('https://youtube.com/channel/UC123', 'youtube') == 'UC123')
    check('extract_handle reads a LinkedIn company slug',
          extract_handle('https://linkedin.com/company/acme/', 'linkedin') == 'acme')
    check('parse_count expands 1.2M', parse_count('1.2M') == 1_200_000)
    check('parse_count strips separators', parse_count('12,345') == 12345)
    check('parse_count rejects junk', parse_count('n/a') is None)


def test_website_collector():
    """Tech, pixel, social, contact and identity extraction"""
    print('\n-- website collector')
    collector = WebsiteFootprintCollector()
    soup = BeautifulSoup(HOMEPAGE, 'lxml')

    tech = collector._detect_tech(HOMEPAGE, {'Server': 'nginx'})
    check('detects the CMS', 'Shopify' in tech, tech)

    trackers = collector._detect_trackers(HOMEPAGE)
    check('reads the GTM container id', trackers.get('Google Tag Manager') == 'GTM-ABC123')
    check('reads the Meta pixel id', trackers.get('Meta Pixel') == '1234567890123')
    check('reads the GA4 measurement id', trackers.get('Google Analytics 4') == 'G-AB12CD34')
    check('reads the LinkedIn partner id', trackers.get('LinkedIn Insight Tag') == '998877')
    check('detects the TikTok pixel', 'TikTok Pixel' in trackers)

    socials = collector._extract_socials(HOMEPAGE, soup, 'https://acme.com/')
    check('finds the Instagram handle', socials.get('instagram', {}).get('handle') == 'acmewidgets')
    check('ignores Facebook share links',
          socials.get('facebook', {}).get('handle') == 'acmewidgetsofficial', socials.get('facebook'))
    check('finds the TikTok handle', socials.get('tiktok', {}).get('handle') == 'acme.widgets')
    check('finds the X handle', socials.get('twitter', {}).get('handle') == 'acmewidgets')
    check('finds the YouTube handle', socials.get('youtube', {}).get('handle') == 'acmewidgets')
    check('finds the LinkedIn company', socials.get('linkedin', {}).get('handle') == 'acme-widgets')

    contact = collector._extract_contact(HOMEPAGE, soup)
    check('extracts the contact email', 'hello@acme.com' in contact['emails'])
    check('extracts the phone number', bool(contact['phones']), contact['phones'])

    identity = collector._extract_identity(soup, 'https://acme.com/')
    check('reads the canonical URL', identity['canonical'] == 'https://acme.com/')
    check('resolves the favicon', identity['favicon'] == 'https://acme.com/fav.png')
    check('uses the H1 as the tagline', identity['tagline'] == 'Precision widgets, built to last')

    key_pages = collector._find_key_pages(soup, 'https://acme.com/')
    check('finds the commercial pages', {'pricing', 'blog', 'careers'} <= set(key_pages), key_pages)


def test_seo_collector():
    """On-page audit scoring and SERP position lookup"""
    print('\n-- seo collector')
    collector = SEOCollector()

    audit = collector.audit_page(HOMEPAGE, 'https://acme.com/')['data']
    check('scores the page out of 100', 0 <= audit['score'] <= 100, audit['score'])
    check('counts images missing alt text', audit['images_missing_alt'] == 1)
    check('detects structured data', audit['has_structured_data'])
    check('lists concrete issues', isinstance(audit['issues'], list), audit['issues'])
    check('skips cleanly with no HTML', collector.audit_page('', 'x')['status'] == 'skipped')

    serp = [
        {'position': 1, 'url': 'https://rival.com/a', 'title': 'Rival'},
        {'position': 2, 'url': 'https://acme.com/b', 'title': 'Acme'},
    ]
    check('finds the ranking position',
          collector._find_position(serp, 'acme.com') == (2, 'https://acme.com/b'))
    check('reports no position when absent',
          collector._find_position(serp, 'nowhere.com') == (None, ''))


def test_ads_collector():
    """Paid channel inference and ad library links"""
    print('\n-- ads collector')
    collector = AdsCollector()
    trackers = WebsiteFootprintCollector()._detect_trackers(HOMEPAGE)

    channels = {c['channel'] for c in collector.infer_channels(trackers)}
    expected = {'Meta (Facebook/Instagram)', 'TikTok Ads', 'LinkedIn Ads', 'X (Twitter) Ads'}
    check('infers paid channels from pixels', expected <= channels, channels)
    check('infers nothing from an empty stack', collector.infer_channels({}) == [])

    check('builds a Meta Ad Library URL',
          'facebook.com/ads/library' in collector.meta_library_url('Acme Widgets', 'US'))
    check('builds a Google Transparency URL',
          'adstransparency.google.com' in collector.google_transparency_url('Acme Widgets'))

    window = collector.estimate_activity_window([
        {'still_running': True, 'started': '2020-01-01'},
        {'still_running': False, 'started': 'not-a-date'},
    ])
    check('counts running ads', window['ads_currently_running'] == 1, window)


def test_social_collectors():
    """Keyless profile parsing for Instagram and TikTok"""
    print('\n-- social collectors')

    instagram_html = (
        '<meta property="og:description" content="12.3K Followers, 456 Following, 789 Posts - '
        'See Instagram photos and videos from Acme (@acmewidgets)">'
        '<meta property="og:title" content="Acme Widgets (@acmewidgets) &bull; Instagram">'
    )
    result = InstagramCollector()._from_html(
        instagram_html, blank_profile('instagram', 'acmewidgets', '')
    )
    check('parses Instagram followers', result['data']['followers'] == 12300)
    check('parses Instagram post count', result['data']['posts_count'] == 789)
    check('flags Instagram data as partial', result['status'] == 'partial')

    tiktok_html = (
        '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
        '{"__DEFAULT_SCOPE__":{"webapp.user-detail":{"userInfo":{"user":{"nickname":"Acme",'
        '"signature":"widgets","verified":true},"stats":{"followerCount":45200,'
        '"followingCount":12,"videoCount":88,"heartCount":900000}}}}}</script>'
    )
    result = TikTokCollector()._from_html(tiktok_html, blank_profile('tiktok', 'acme', ''))
    check('parses TikTok followers', result['data']['followers'] == 45200)
    check('parses TikTok total likes', result['data']['extra']['total_likes'] == 900000)

    collector = SocialCollector()
    check('computes engagement rate',
          collector.engagement_rate(1000, [{'likes': 50, 'comments': 50}]) == 10.0)
    check('returns no engagement rate without data',
          collector.engagement_rate(None, []) is None)


def test_orchestrator():
    """Handle overrides, brand naming and summary scoring"""
    print('\n-- orchestrator')
    check('parses handle overrides',
          parse_handles(['Acme.com:tiktok=@acmeofficial']) == {'acme.com': {'tiktok': 'acmeofficial'}})
    check('ignores malformed handle overrides', parse_handles(['nonsense']) == {})

    researcher = CompetitorResearcher(keywords=['industrial widgets'])
    check('prefers og:site_name for the brand',
          researcher._brand_name('acme.com', {'identity': {'og_site_name': 'Acme Widgets'}}) == 'Acme Widgets')
    check('falls back to the domain for the brand',
          researcher._brand_name('acme-tools.com', {}) == 'Acme Tools')

    profile = build_fixture_profile()
    summary = researcher._summarize(profile)
    check('totals followers across platforms', summary['total_followers'] == 57500, summary['total_followers'])
    check('counts top 10 keywords', summary['keywords_top10'] == 1)
    check('scores the footprint 0-100', 0 < summary['footprint_score'] <= 100, summary['footprint_score'])

    empty = {'input': {'domain': 'gone.com', 'brand': 'gone.com', 'handles': {}},
             'website': {'status': 'error', 'source': 'website', 'note': 'unreachable', 'data': {}},
             'social': {}}
    check('summarizes a fully failed profile', researcher._summarize(empty)['footprint_score'] == 0)


def test_exporters():
    """Excel, JSON and HTML output"""
    print('\n-- exporters')
    profile = build_fixture_profile()
    profile['summary'] = CompetitorResearcher()._summarize(profile)

    params = {'competitors': ['acme.com'], 'keywords': ['industrial widgets'],
              'location': 'not set', 'platforms': ['instagram'], 'skipped_collectors': ['none']}

    with tempfile.TemporaryDirectory() as tmpdir:
        exporter = CompetitorExporter(output_dir=tmpdir)

        xlsx = exporter.export_excel([profile], params, 'report.xlsx')
        check('writes a workbook', os.path.getsize(xlsx) > 5000)

        with open(exporter.export_json([profile], params, 'report.json')) as handle:
            payload = json.load(handle)
        check('writes JSON with the brand', payload['competitors'][0]['input']['brand'] == 'Acme Widgets')

        with open(exporter.export_html([profile], params, 'report.html')) as handle:
            markup = handle.read()
        check('writes an HTML dashboard', 'Acme Widgets' in markup and '<table>' in markup)

        import openpyxl
        workbook = openpyxl.load_workbook(xlsx)
        check('writes every sheet', len(workbook.sheetnames) == 13, workbook.sheetnames)
        check('populates the summary sheet', workbook['Summary'].max_row == 2)

        # A run where every collector failed must still export
        empty = {'input': {'domain': 'gone.com', 'brand': 'gone.com', 'handles': {}},
                 'website': {'status': 'error', 'source': 'website', 'note': 'unreachable', 'data': {}},
                 'social': {}, 'summary': {}}
        exporter.export_excel([empty], params, 'empty.xlsx')
        exporter.export_html([empty], params, 'empty.html')
        check('exports a profile with no data', True)


def build_fixture_profile() -> dict:
    """
    Build a competitor profile covering every collector

    Returns:
        Profile dictionary shaped like the orchestrator's output
    """
    website = WebsiteFootprintCollector()
    soup = BeautifulSoup(HOMEPAGE, 'lxml')
    trackers = website._detect_trackers(HOMEPAGE)

    return {
        'input': {'domain': 'acme.com', 'brand': 'Acme Widgets', 'handles': {}},
        'website': {'status': 'ok', 'source': 'acme.com', 'note': '', 'data': {
            'domain': 'acme.com', 'reachable': True, 'final_url': 'https://acme.com/',
            'https': True, 'response_time_ms': 210, 'page_size_kb': 88.2, 'server': 'nginx',
            'identity': website._extract_identity(soup, 'https://acme.com/'),
            'tech_stack': website._detect_tech(HOMEPAGE, {'Server': 'nginx'}),
            'marketing_stack': trackers,
            'social_profiles': website._extract_socials(HOMEPAGE, soup, 'https://acme.com/'),
            'contact': website._extract_contact(HOMEPAGE, soup),
            'key_pages': website._find_key_pages(soup, 'https://acme.com/'),
            'content': {'sitemap_found': True, 'total_urls': 412, 'blog_urls': 63,
                        'product_urls': 210, 'last_modified': '2026-08-01',
                        'published_last_90_days': 9},
            'robots': {'exists': True, 'sitemaps': ['https://acme.com/sitemap.xml'],
                       'disallow_count': 4, 'blocks_ai_crawlers': False},
            'dns': {'a': ['1.2.3.4'], 'mx': ['aspmx.l.google.com'], 'ns': ['ns1.cloudflare.com'],
                    'email_provider': 'Google Workspace', 'txt_hints': []},
            'ssl': {'issuer': "Let's Encrypt", 'valid_until': '2026-11-01', 'days_remaining': 76},
        }},
        'seo_audit': SEOCollector().audit_page(HOMEPAGE, 'https://acme.com/'),
        'pagespeed': {'status': 'ok', 'source': 'PageSpeed Insights', 'note': '', 'data': {
            'performance_score': 74, 'seo_score': 92, 'accessibility_score': 88,
            'best_practices_score': 96, 'largest_contentful_paint': '2.4 s',
            'cumulative_layout_shift': '0.03', 'total_blocking_time': '210 ms'}},
        'rankings': {'status': 'ok', 'source': 'SerpApi', 'note': '', 'data': [{
            'keyword': 'industrial widgets', 'domain': 'acme.com', 'position': 3,
            'ranking_url': 'https://acme.com/widgets', 'status': 'ranked', 'results_checked': 100,
            'top_results': [{'position': 1, 'domain': 'rival.com', 'title': 'Rival Widgets'}]}]},
        'ads': {'status': 'partial', 'source': 'ad libraries', 'note': 'META_ACCESS_TOKEN not set',
                'data': {
                    'brand': 'Acme Widgets', 'domain': 'acme.com', 'country': 'US',
                    'active_channels': AdsCollector().infer_channels(trackers),
                    'meta_ads_count': 1, 'google_ads_count': 0, 'total_ads_found': 1,
                    'ads': [{'platform': 'Meta (Facebook/Instagram)', 'advertiser': 'Acme',
                             'headline': 'Buy widgets', 'body': 'Best widgets around',
                             'started': '2026-07-01', 'ended': '', 'still_running': True,
                             'placements': 'facebook, instagram', 'impressions': '10000-50000',
                             'spend': '500-1000 USD', 'url': 'https://facebook.com/ads/1'}],
                    'manual_links': {'meta_ad_library': 'https://facebook.com/ads/library/?q=acme',
                                     'google_ads_transparency': 'https://adstransparency.google.com/?query=acme',
                                     'tiktok_ads_library': 'https://library.tiktok.com/ads?query=acme',
                                     'linkedin_ads': 'https://linkedin.com/company/acme/posts/'},
                    'sources': {}}},
        'reviews': {'status': 'ok', 'source': 'Google', 'note': '', 'data': {
            'google_business': {'name': 'Acme Widgets', 'rating': 4.6, 'reviews_count': 312,
                                'address': '1 Widget Way', 'phone': '+1 555 010 2030',
                                'business_status': 'OPERATIONAL', 'maps_url': 'https://maps.google.com/?cid=1',
                                'recent_reviews': [{'author': 'Sam', 'rating': 5, 'text': 'Great',
                                                    'posted': 'a week ago'}]},
            'trustpilot': {'url': 'https://trustpilot.com/review/acme.com', 'score': 4.2,
                           'reviews_count': 88},
            'sources': {}}},
        'social': {
            'instagram': {'status': 'partial', 'source': 'instagram.com', 'note': 'counts only',
                          'data': {**blank_profile('instagram', 'acmewidgets',
                                                   'https://instagram.com/acmewidgets/'),
                                   'name': 'Acme', 'followers': 12300, 'following': 456,
                                   'posts_count': 789, 'extra': {'engagement_rate_pct': 2.4},
                                   'recent_posts': [{'url': 'https://instagram.com/p/1',
                                                     'type': 'image', 'caption': 'New widget',
                                                     'likes': 300, 'comments': 12,
                                                     'posted_at': '2026-08-01',
                                                     'hashtags': '#widgets'}]}},
            'tiktok': {'status': 'partial', 'source': 'tiktok.com', 'note': 'stats only',
                       'data': {**blank_profile('tiktok', 'acme.widgets',
                                                'https://tiktok.com/@acme.widgets'),
                                'name': 'Acme', 'followers': 45200, 'posts_count': 88,
                                'extra': {'total_likes': 900000}}},
        },
    }


def main():
    """Run every test group and report the result"""
    print('=' * 60)
    print('Competitor Research - offline tests')
    print('=' * 60)

    test_helpers()
    test_website_collector()
    test_seo_collector()
    test_ads_collector()
    test_social_collectors()
    test_orchestrator()
    test_exporters()

    print()
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)

    print('All checks passed.')


if __name__ == '__main__':
    main()
