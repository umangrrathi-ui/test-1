"""
Digital footprint collector - everything discoverable from a competitor's own site

Covers: identity/meta data, tech + marketing stack fingerprints, social handle
discovery, contact details, content volume (sitemap) and infrastructure (DNS,
TLS certificate).
"""
import logging
import re
import socket
import ssl
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import config
from research.base import (
    ERROR,
    OK,
    PARTIAL,
    BaseCollector,
    envelope,
    extract_handle,
    normalize_domain,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Signatures matched against page HTML / headers / script sources
TECH_SIGNATURES = {
    # CMS & site builders
    'WordPress': [r'wp-content/', r'wp-includes/', r'name="generator" content="WordPress'],
    'Shopify': [r'cdn\.shopify\.com', r'Shopify\.theme'],
    'Wix': [r'static\.parastorage\.com', r'wix\.com'],
    'Squarespace': [r'squarespace\.com', r'static1\.squarespace'],
    'Webflow': [r'assets\.website-files\.com', r'webflow\.js'],
    'Drupal': [r'/sites/default/files', r'Drupal\.settings'],
    'Joomla': [r'/media/jui/', r'content="Joomla'],
    'HubSpot CMS': [r'hs-scripts\.com', r'hubspot\.net'],
    'Magento': [r'/static/version\d+/frontend', r'Magento_'],
    'BigCommerce': [r'cdn\d*\.bigcommerce\.com'],
    'WooCommerce': [r'woocommerce'],
    'Framer': [r'framerusercontent\.com'],
    # Frontend frameworks
    'Next.js': [r'/_next/static', r'__NEXT_DATA__'],
    'Nuxt': [r'/_nuxt/', r'__NUXT__'],
    'React': [r'react(?:-dom)?(?:\.min)?\.js', r'data-reactroot'],
    'Vue.js': [r'vue(?:\.min)?\.js', r'data-v-app'],
    'Angular': [r'ng-version=', r'angular(?:\.min)?\.js'],
    'Svelte': [r'svelte-'],
    'jQuery': [r'jquery(?:[.-]\d[\d.]*)?(?:\.min)?\.js'],
    'Bootstrap': [r'bootstrap(?:\.min)?\.(?:css|js)'],
    'Tailwind CSS': [r'tailwind(?:css)?(?:\.min)?\.css', r'cdn\.tailwindcss\.com'],
    # Hosting / CDN / infra
    'Cloudflare': [r'cdnjs\.cloudflare\.com', r'cf-ray'],
    'Vercel': [r'vercel\.app', r'x-vercel-id'],
    'Netlify': [r'netlify\.app', r'x-nf-request-id'],
    'AWS CloudFront': [r'cloudfront\.net'],
    'Google Cloud': [r'storage\.googleapis\.com'],
}

# Marketing / advertising trackers - these reveal which ad channels are live
TRACKER_SIGNATURES = {
    'Google Analytics 4': ([r'gtag\(\s*[\'"]config[\'"]\s*,\s*[\'"]G-'], r'G-[A-Z0-9]{6,}'),
    'Google Tag Manager': ([r'googletagmanager\.com/gtm\.js', r'GTM-[A-Z0-9]+'], r'GTM-[A-Z0-9]+'),
    'Google Ads': ([r'googleadservices\.com', r'AW-\d{9,}', r'google_conversion_id'], r'AW-\d{9,}'),
    'Google Ads Remarketing': ([r'googleads\.g\.doubleclick\.net', r'/pagead/viewthroughconversion/'], None),
    'Meta Pixel': ([r'connect\.facebook\.net/.*/fbevents\.js', r'fbq\(\s*[\'"]init[\'"]'], r'fbq\(\s*[\'"]init[\'"]\s*,\s*[\'"](\d{10,})'),
    'TikTok Pixel': ([r'analytics\.tiktok\.com', r'ttq\.load'], r'ttq\.load\(\s*[\'"]([A-Z0-9]+)'),
    'LinkedIn Insight Tag': ([r'snap\.licdn\.com', r'_linkedin_partner_id'], r'_linkedin_partner_id\s*=\s*[\'"](\d+)'),
    'X (Twitter) Pixel': ([r'static\.ads-twitter\.com', r'twq\('], None),
    'Pinterest Tag': ([r'pintrk\('], None),
    'Snap Pixel': ([r'sc-static\.net/scevent'], None),
    'Reddit Pixel': ([r'redditstatic\.com/ads'], None),
    'Microsoft Advertising (UET)': ([r'bat\.bing\.com'], None),
    'Hotjar': ([r'static\.hotjar\.com'], None),
    'Microsoft Clarity': ([r'clarity\.ms'], None),
    'Segment': ([r'cdn\.segment\.com'], None),
    'Mixpanel': ([r'cdn\.mxpnl\.com'], None),
    'Amplitude': ([r'amplitude\.com/libs'], None),
    'HubSpot': ([r'js\.hs-scripts\.com', r'js\.hsforms\.net'], None),
    'Intercom': ([r'widget\.intercom\.io'], None),
    'Drift': ([r'js\.driftt\.com'], None),
    'Klaviyo': ([r'static\.klaviyo\.com'], None),
    'Mailchimp': ([r'chimpstatic\.com', r'list-manage\.com'], None),
}

SOCIAL_PATTERNS = {
    'instagram': r'(?:https?://)?(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)',
    'facebook': r'(?:https?://)?(?:www\.|web\.|m\.)?facebook\.com/([A-Za-z0-9_.\-/]+)',
    'tiktok': r'(?:https?://)?(?:www\.)?tiktok\.com/@([A-Za-z0-9_.]+)',
    'twitter': r'(?:https?://)?(?:www\.)?(?:twitter|x)\.com/([A-Za-z0-9_]+)',
    'youtube': r'(?:https?://)?(?:www\.)?youtube\.com/((?:c/|channel/|user/|@)[A-Za-z0-9_\-.]+)',
    # LinkedIn company URLs appear as www., a country prefix (uk., de.) or bare
    'linkedin': r'(?:https?://)?(?:www\.|[a-z]{2}\.)?linkedin\.com/(?:company|school|showcase)/([A-Za-z0-9_\-.]+)',
    'pinterest': r'(?:https?://)?(?:www\.)?pinterest\.[a-z.]+/([A-Za-z0-9_\-/]+)',
}

# Social paths that are never a brand profile
SOCIAL_STOPWORDS = {
    'sharer.php', 'share', 'sharer', 'intent', 'home', 'login', 'signup',
    'plugins', 'tr', 'dialog', 'profile.php', 'p', 'explore', 'hashtag',
    'watch', 'results', 'embed', 'privacy', 'legal', 'policies',
}

CONTENT_PAGE_KEYWORDS = {
    'blog': ['blog', 'news', 'insights', 'articles', 'resources'],
    'pricing': ['pricing', 'plans', 'packages'],
    'careers': ['careers', 'jobs', 'join-us', 'work-with-us'],
    'case_studies': ['case-stud', 'customers', 'success-stor', 'portfolio', 'our-work'],
    'contact': ['contact', 'get-in-touch', 'reach-us'],
    'about': ['about', 'our-story', 'who-we-are', 'team'],
}

EMAIL_PATTERN = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
EMAIL_BLOCKLIST = [
    'example.com', 'test.com', 'domain.com', 'yoursite.com', 'sentry.io',
    'wix.com', 'wordpress.com', 'gravatar.com', 'schema.org', '.png', '.jpg',
    '.jpeg', '.gif', '.svg', '.webp',
]


class WebsiteFootprintCollector(BaseCollector):
    """Collect the complete public footprint of a competitor's website"""

    name = 'website'

    def collect(self, domain: str) -> Dict:
        """
        Analyse a competitor website end to end

        Args:
            domain: Competitor domain or URL

        Returns:
            Result envelope with the full footprint payload
        """
        host = normalize_domain(domain)
        if not host:
            return envelope(ERROR, 'website', note=f'Could not parse domain from "{domain}"')

        logger.info(f"[website] Profiling {host}")

        response = self._fetch_homepage(host)
        if response is None:
            # The site is unreachable, but infrastructure data is still useful
            reason = self.last_error or 'no response'
            return envelope(
                ERROR,
                'website',
                data={
                    'domain': host,
                    'reachable': False,
                    'dns': self._dns_records(host),
                    'ssl': self._ssl_certificate(host),
                },
                note=f'Homepage could not be fetched ({reason})',
            )

        html = response.text
        final_url = response.url
        soup = BeautifulSoup(html, 'lxml')

        data = {
            'domain': host,
            'reachable': True,
            'final_url': final_url,
            'status_code': response.status_code,
            'https': final_url.startswith('https://'),
            'response_time_ms': int(response.elapsed.total_seconds() * 1000),
            'page_size_kb': round(len(response.content) / 1024, 1),
            'server': response.headers.get('Server', ''),
            'identity': self._extract_identity(soup, final_url),
            'tech_stack': self._detect_tech(html, response.headers),
            'marketing_stack': self._detect_trackers(html),
            'social_profiles': self._extract_socials(html, soup, final_url),
            'contact': self._extract_contact(html, soup),
            'key_pages': self._find_key_pages(soup, final_url),
            'content': self._analyse_sitemap(host, final_url),
            'robots': self._analyse_robots(host),
            'dns': self._dns_records(host),
            'ssl': self._ssl_certificate(host),
            'html_length': len(html),
        }

        # Keep the raw homepage HTML around for the on-page SEO audit
        data['_html'] = html

        if not response.ok:
            # Bot walls often still serve a usable page body
            return envelope(
                PARTIAL,
                f'{host} (direct fetch)',
                data=data,
                note=f'Homepage returned HTTP {response.status_code} - parsed the body it served anyway',
            )

        status = OK if data['identity'].get('title') else PARTIAL
        return envelope(status, f'{host} (direct fetch)', data=data)

    def _fetch_homepage(self, host: str):
        """
        Fetch the homepage, trying https then http

        A non-2xx response is still returned when it carries a real page body,
        because bot protection frequently answers 403 with the full HTML.

        Args:
            host: Bare domain

        Returns:
            Response object or None
        """
        fallback = None

        for scheme in ('https', 'http'):
            response = self.get(f'{scheme}://{host}', retries=1)
            if response is None:
                continue
            if response.ok:
                return response
            if fallback is None and len(response.content) > 500:
                fallback = response

        return fallback

    def _extract_identity(self, soup: BeautifulSoup, base_url: str) -> Dict:
        """
        Extract brand identity and meta information

        Args:
            soup: Parsed homepage
            base_url: Final homepage URL

        Returns:
            Identity dictionary
        """
        def meta(name: str, attr: str = 'name') -> str:
            tag = soup.find('meta', attrs={attr: name})
            return (tag.get('content') or '').strip() if tag else ''

        def has_rel(keyword):
            """Match a rel attribute whether BeautifulSoup returns a list or a string"""
            def matcher(value):
                if not value:
                    return False
                rels = value if isinstance(value, list) else [value]
                return any(keyword in rel.lower() for rel in rels)
            return matcher

        canonical = soup.find('link', rel=has_rel('canonical'))
        favicon = soup.find('link', rel=has_rel('icon'))
        html_tag = soup.find('html')

        return {
            'title': (soup.title.get_text().strip() if soup.title else ''),
            'meta_description': meta('description'),
            'meta_keywords': meta('keywords'),
            'og_title': meta('og:title', 'property'),
            'og_description': meta('og:description', 'property'),
            'og_image': meta('og:image', 'property'),
            'og_site_name': meta('og:site_name', 'property'),
            'twitter_site': meta('twitter:site'),
            'generator': meta('generator'),
            'theme_color': meta('theme-color'),
            'language': (html_tag.get('lang', '') if html_tag else ''),
            'canonical': (canonical.get('href', '') if canonical else ''),
            'favicon': urljoin(base_url, favicon.get('href')) if favicon and favicon.get('href') else '',
            'tagline': self._extract_tagline(soup),
        }

    def _extract_tagline(self, soup: BeautifulSoup) -> str:
        """
        Use the first H1 as the brand's positioning statement

        Args:
            soup: Parsed homepage

        Returns:
            Tagline text
        """
        h1 = soup.find('h1')
        return re.sub(r'\s+', ' ', h1.get_text()).strip()[:200] if h1 else ''

    def _detect_tech(self, html: str, headers) -> List[str]:
        """
        Fingerprint the CMS, framework and hosting stack

        Args:
            html: Homepage HTML
            headers: Response headers

        Returns:
            Sorted list of detected technologies
        """
        haystack = html + '\n' + '\n'.join(f'{k}: {v}' for k, v in headers.items())
        detected = set()

        for tech, patterns in TECH_SIGNATURES.items():
            if any(re.search(pattern, haystack, re.IGNORECASE) for pattern in patterns):
                detected.add(tech)

        powered_by = headers.get('X-Powered-By')
        if powered_by:
            detected.add(powered_by.strip())

        return sorted(detected)

    def _detect_trackers(self, html: str) -> Dict:
        """
        Detect analytics and advertising pixels, with their account ids

        Args:
            html: Homepage HTML

        Returns:
            Dictionary of tracker name to detected id (or empty string)
        """
        found = {}

        for tracker, (patterns, id_pattern) in TRACKER_SIGNATURES.items():
            if not any(re.search(pattern, html, re.IGNORECASE) for pattern in patterns):
                continue

            tracker_id = ''
            if id_pattern:
                match = re.search(id_pattern, html)
                if match:
                    tracker_id = match.group(1) if match.groups() else match.group(0)

            found[tracker] = tracker_id

        return found

    def _extract_socials(self, html: str, soup: BeautifulSoup, base_url: str) -> Dict:
        """
        Discover the brand's social profiles from links in the page

        Args:
            html: Homepage HTML
            soup: Parsed homepage
            base_url: Homepage URL

        Returns:
            Dictionary of platform to {'url', 'handle'}
        """
        candidates: Dict[str, Set[str]] = {platform: set() for platform in SOCIAL_PATTERNS}

        hrefs = [urljoin(base_url, a['href']) for a in soup.find_all('a', href=True)]
        # Some sites only reference socials in JSON-LD / inline scripts
        hrefs.extend(re.findall(r'https?://[^\s"\'<>]+', html))

        for href in hrefs:
            for platform, pattern in SOCIAL_PATTERNS.items():
                match = re.match(pattern, href, re.IGNORECASE)
                if not match:
                    continue

                handle = match.group(1).strip('/')
                first_segment = handle.split('/')[0].lower()
                if not handle or first_segment in SOCIAL_STOPWORDS:
                    continue

                candidates[platform].add(handle)

        profiles = {}
        for platform, handles in candidates.items():
            if not handles:
                continue

            # Shortest handle is almost always the brand profile rather than a
            # deep link to a post, album or job listing
            handle = sorted(handles, key=lambda h: (h.count('/'), len(h)))[0]
            profiles[platform] = {
                'handle': extract_handle(handle, platform) or handle,
                'url': self._profile_url(platform, handle),
            }

        return profiles

    def _profile_url(self, platform: str, handle: str) -> str:
        """
        Rebuild a canonical profile URL from a handle

        Args:
            platform: Platform key
            handle: Handle or path fragment

        Returns:
            Profile URL
        """
        templates = {
            'instagram': 'https://www.instagram.com/{h}/',
            'facebook': 'https://www.facebook.com/{h}',
            'tiktok': 'https://www.tiktok.com/@{h}',
            'twitter': 'https://x.com/{h}',
            'youtube': 'https://www.youtube.com/{h}',
            'linkedin': 'https://www.linkedin.com/company/{h}',
            'pinterest': 'https://www.pinterest.com/{h}',
        }
        return templates.get(platform, 'https://{h}').format(h=handle.strip('/'))

    def _extract_contact(self, html: str, soup: BeautifulSoup) -> Dict:
        """
        Extract public contact details

        Args:
            html: Homepage HTML
            soup: Parsed homepage

        Returns:
            Contact dictionary
        """
        emails = {
            email.lower() for email in re.findall(EMAIL_PATTERN, html)
            if not any(blocked in email.lower() for blocked in EMAIL_BLOCKLIST)
        }

        # mailto: and tel: links are the highest confidence source
        phones = set()
        for link in soup.find_all('a', href=True):
            href = link['href'].strip()
            if href.lower().startswith('mailto:'):
                address = href[7:].split('?')[0].strip().lower()
                if address and '@' in address:
                    emails.add(address)
            elif href.lower().startswith('tel:'):
                phone = href[4:].strip()
                if len(re.sub(r'\D', '', phone)) >= 8:
                    phones.add(phone)

        return {
            'emails': sorted(emails)[:10],
            'phones': sorted(phones)[:10],
        }

    def _find_key_pages(self, soup: BeautifulSoup, base_url: str) -> Dict:
        """
        Locate the commercially interesting pages a competitor publishes

        Args:
            soup: Parsed homepage
            base_url: Homepage URL

        Returns:
            Dictionary of page type to URL
        """
        found = {}

        for link in soup.find_all('a', href=True):
            href = link['href'].lower()
            text = link.get_text().strip().lower()

            for page_type, keywords in CONTENT_PAGE_KEYWORDS.items():
                if page_type in found:
                    continue
                if any(keyword in href or keyword == text for keyword in keywords):
                    found[page_type] = urljoin(base_url, link['href'])

        return found

    def _analyse_robots(self, host: str) -> Dict:
        """
        Read robots.txt for crawl rules and declared sitemaps

        Args:
            host: Bare domain

        Returns:
            Robots summary
        """
        response = self.get(f'https://{host}/robots.txt', retries=1)
        if response is None or not response.ok or 'html' in response.headers.get('Content-Type', ''):
            return {'exists': False, 'sitemaps': [], 'disallow_count': 0}

        text = response.text
        return {
            'exists': True,
            'sitemaps': re.findall(r'(?im)^\s*sitemap:\s*(\S+)', text),
            'disallow_count': len(re.findall(r'(?im)^\s*disallow:\s*\S+', text)),
            'blocks_ai_crawlers': bool(re.search(r'(?i)GPTBot|CCBot|ClaudeBot|Google-Extended', text)),
        }

    def _analyse_sitemap(self, host: str, base_url: str) -> Dict:
        """
        Measure content volume and publishing cadence from the XML sitemap

        Args:
            host: Bare domain
            base_url: Homepage URL

        Returns:
            Content summary (URL counts, blog volume, last publish date)
        """
        summary = {
            'sitemap_found': False,
            'total_urls': 0,
            'blog_urls': 0,
            'product_urls': 0,
            'last_modified': '',
            'published_last_90_days': 0,
        }

        sitemap_urls = self._discover_sitemaps(host)
        if not sitemap_urls:
            return summary

        seen_locs: Set[str] = set()
        lastmods: List[datetime] = []
        queue = list(sitemap_urls[:5])
        visited: Set[str] = set()

        while queue and len(seen_locs) < config.MAX_SITEMAP_URLS:
            sitemap_url = queue.pop(0)
            if sitemap_url in visited:
                continue
            visited.add(sitemap_url)

            response = self.get(sitemap_url, retries=1)
            if response is None or not response.ok:
                continue

            summary['sitemap_found'] = True
            body = response.text

            # Nested sitemap index - queue the children (bounded)
            if '<sitemapindex' in body.lower():
                children = re.findall(r'<loc>\s*([^<]+?)\s*</loc>', body)
                queue.extend(children[:20])
                continue

            for loc in re.findall(r'<loc>\s*([^<]+?)\s*</loc>', body):
                seen_locs.add(loc.strip())
                if len(seen_locs) >= config.MAX_SITEMAP_URLS:
                    break

            for raw_date in re.findall(r'<lastmod>\s*([^<]+?)\s*</lastmod>', body):
                parsed = self._parse_date(raw_date)
                if parsed:
                    lastmods.append(parsed)

        summary['total_urls'] = len(seen_locs)
        summary['blog_urls'] = sum(
            1 for loc in seen_locs
            if re.search(r'/(blog|news|article|post|insights|resources)/', loc, re.IGNORECASE)
        )
        summary['product_urls'] = sum(
            1 for loc in seen_locs
            if re.search(r'/(product|shop|collections?|service)s?/', loc, re.IGNORECASE)
        )

        if lastmods:
            newest = max(lastmods)
            summary['last_modified'] = newest.date().isoformat()
            cutoff = datetime.now(timezone.utc).timestamp() - 90 * 86400
            summary['published_last_90_days'] = sum(1 for d in lastmods if d.timestamp() >= cutoff)

        return summary

    def _discover_sitemaps(self, host: str) -> List[str]:
        """
        Find sitemap URLs from robots.txt or the conventional locations

        Args:
            host: Bare domain

        Returns:
            List of candidate sitemap URLs
        """
        robots = self._analyse_robots(host)
        if robots.get('sitemaps'):
            return robots['sitemaps']

        return [
            f'https://{host}/sitemap.xml',
            f'https://{host}/sitemap_index.xml',
        ]

    def _parse_date(self, value: str) -> Optional[datetime]:
        """
        Parse a sitemap lastmod timestamp

        Args:
            value: Date string in W3C / ISO 8601 form

        Returns:
            Timezone aware datetime, or None
        """
        value = value.strip().replace('Z', '+00:00')
        for parser in (datetime.fromisoformat,):
            try:
                parsed = parser(value)
                return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                continue

        try:
            return datetime.strptime(value[:10], '%Y-%m-%d').replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    def _dns_records(self, host: str) -> Dict:
        """
        Resolve DNS records to infer hosting and email providers

        Args:
            host: Bare domain

        Returns:
            DNS summary
        """
        records = {'a': [], 'mx': [], 'ns': [], 'email_provider': '', 'txt_hints': []}

        try:
            records['a'] = sorted({info[4][0] for info in socket.getaddrinfo(host, None)})
        except (socket.gaierror, OSError):
            pass

        try:
            import dns.resolver  # Optional dependency
        except ImportError:
            return records

        resolver = dns.resolver.Resolver()
        resolver.lifetime = 5

        for record_type, key in (('MX', 'mx'), ('NS', 'ns')):
            try:
                answers = resolver.resolve(host, record_type)
                records[key] = sorted({str(rdata).split()[-1].rstrip('.') for rdata in answers})
            except Exception:
                continue

        try:
            answers = resolver.resolve(host, 'TXT')
            records['txt_hints'] = [
                str(rdata).strip('"')[:120] for rdata in answers
                if re.search(r'(?i)verification|site-verification|spf', str(rdata))
            ][:8]
        except Exception:
            pass

        mx_blob = ' '.join(records['mx']).lower()
        if 'google' in mx_blob:
            records['email_provider'] = 'Google Workspace'
        elif 'outlook' in mx_blob or 'protection.outlook' in mx_blob:
            records['email_provider'] = 'Microsoft 365'
        elif 'zoho' in mx_blob:
            records['email_provider'] = 'Zoho Mail'
        elif mx_blob:
            records['email_provider'] = records['mx'][0]

        return records

    def _ssl_certificate(self, host: str) -> Dict:
        """
        Read the TLS certificate for issuer and expiry information

        Args:
            host: Bare domain

        Returns:
            Certificate summary
        """
        info = {'issuer': '', 'valid_until': '', 'days_remaining': None}

        try:
            context = ssl.create_default_context()
            with socket.create_connection((host, 443), timeout=6) as sock:
                with context.wrap_socket(sock, server_hostname=host) as tls:
                    cert = tls.getpeercert()
        except Exception as e:
            logger.debug(f"[website] TLS check failed for {host}: {e}")
            return info

        issuer = dict(x[0] for x in cert.get('issuer', ()))
        info['issuer'] = issuer.get('organizationName', '')

        not_after = cert.get('notAfter')
        if not_after:
            try:
                expiry = datetime.strptime(not_after, '%b %d %H:%M:%S %Y %Z').replace(tzinfo=timezone.utc)
                info['valid_until'] = expiry.date().isoformat()
                info['days_remaining'] = (expiry - datetime.now(timezone.utc)).days
            except ValueError:
                pass

        return info
