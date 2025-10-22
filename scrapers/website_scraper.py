"""
Website scraper for extracting contact information
"""
import re
import requests
import logging
from typing import Dict, Set, Optional
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import time
from fake_useragent import UserAgent
import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WebsiteScraper:
    """Scrape websites to extract contact information"""

    def __init__(self):
        """Initialize website scraper"""
        self.ua = UserAgent()
        self.session = requests.Session()

    def get_headers(self) -> Dict:
        """Get random user agent headers"""
        return {
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }

    def scrape_website(self, url: str) -> Dict:
        """
        Scrape a website for contact information

        Args:
            url: Website URL to scrape

        Returns:
            Dictionary with extracted information
        """
        if not url or not url.startswith('http'):
            logger.warning(f"Invalid URL: {url}")
            return {}

        logger.info(f"Scraping website: {url}")

        try:
            # Get main page
            response = self.session.get(
                url,
                headers=self.get_headers(),
                timeout=config.REQUEST_TIMEOUT,
                allow_redirects=True
            )
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')

            # Extract information
            result = {
                'emails': set(),
                'phones': set(),
                'social_media': {},
                'about_text': ''
            }

            # Find emails on main page
            result['emails'].update(self._extract_emails(response.text))

            # Find phone numbers
            result['phones'].update(self._extract_phones(response.text))

            # Find social media links
            result['social_media'] = self._extract_social_media(soup, url)

            # Try to find contact page
            contact_urls = self._find_contact_page(soup, url)
            for contact_url in contact_urls[:2]:  # Check up to 2 contact pages
                time.sleep(0.5)  # Be polite
                contact_info = self._scrape_contact_page(contact_url)
                result['emails'].update(contact_info.get('emails', set()))
                result['phones'].update(contact_info.get('phones', set()))

            # Try to find about page for founder info
            about_url = self._find_about_page(soup, url)
            if about_url:
                time.sleep(0.5)
                result['about_text'] = self._scrape_about_page(about_url)

            # Convert sets to lists for JSON serialization
            result['emails'] = list(result['emails'])
            result['phones'] = list(result['phones'])

            logger.info(f"Found {len(result['emails'])} emails, {len(result['phones'])} phones")

            return result

        except requests.exceptions.RequestException as e:
            logger.error(f"Error scraping {url}: {str(e)}")
            return {}
        except Exception as e:
            logger.error(f"Unexpected error scraping {url}: {str(e)}")
            return {}

    def _extract_emails(self, text: str) -> Set[str]:
        """
        Extract email addresses from text

        Args:
            text: Text to search for emails

        Returns:
            Set of email addresses
        """
        # Email regex pattern
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = set(re.findall(email_pattern, text))

        # Filter out common non-contact emails
        filtered_emails = {
            email for email in emails
            if not any(exclude in email.lower() for exclude in [
                'example.com', 'test.com', 'domain.com', 'yoursite.com',
                'wix.com', 'wordpress.com', 'sentry.io', 'gravatar.com'
            ])
        }

        return filtered_emails

    def _extract_phones(self, text: str) -> Set[str]:
        """
        Extract phone numbers from text

        Args:
            text: Text to search for phone numbers

        Returns:
            Set of phone numbers
        """
        # Phone number patterns
        patterns = [
            r'\+?\d{1,4}?[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',
            r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',
            r'\d{3}[-.\s]?\d{3}[-.\s]?\d{4}'
        ]

        phones = set()
        for pattern in patterns:
            matches = re.findall(pattern, text)
            phones.update(matches)

        # Filter phone numbers (at least 10 digits)
        filtered_phones = {
            phone for phone in phones
            if len(re.sub(r'\D', '', phone)) >= 10
        }

        return filtered_phones

    def _extract_social_media(self, soup: BeautifulSoup, base_url: str) -> Dict:
        """
        Extract social media links

        Args:
            soup: BeautifulSoup object
            base_url: Base URL for resolving relative links

        Returns:
            Dictionary of social media platform: URL
        """
        social_media = {}
        platforms = {
            'linkedin': r'linkedin\.com',
            'facebook': r'facebook\.com',
            'twitter': r'(twitter\.com|x\.com)',
            'instagram': r'instagram\.com',
            'youtube': r'youtube\.com'
        }

        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)

            for platform, pattern in platforms.items():
                if re.search(pattern, full_url, re.IGNORECASE):
                    if platform not in social_media:
                        social_media[platform] = full_url

        return social_media

    def _find_contact_page(self, soup: BeautifulSoup, base_url: str) -> list:
        """
        Find contact page URLs

        Args:
            soup: BeautifulSoup object
            base_url: Base URL

        Returns:
            List of potential contact page URLs
        """
        contact_urls = []
        contact_keywords = ['contact', 'contactus', 'contact-us', 'get-in-touch', 'reach-us']

        for link in soup.find_all('a', href=True):
            href = link['href'].lower()
            text = link.get_text().lower()

            if any(keyword in href or keyword in text for keyword in contact_keywords):
                full_url = urljoin(base_url, link['href'])
                if full_url not in contact_urls:
                    contact_urls.append(full_url)

        return contact_urls

    def _find_about_page(self, soup: BeautifulSoup, base_url: str) -> Optional[str]:
        """
        Find about page URL

        Args:
            soup: BeautifulSoup object
            base_url: Base URL

        Returns:
            About page URL or None
        """
        about_keywords = ['about', 'aboutus', 'about-us', 'our-story', 'who-we-are', 'team']

        for link in soup.find_all('a', href=True):
            href = link['href'].lower()
            text = link.get_text().lower()

            if any(keyword in href or keyword in text for keyword in about_keywords):
                return urljoin(base_url, link['href'])

        return None

    def _scrape_contact_page(self, url: str) -> Dict:
        """
        Scrape a contact page for additional information

        Args:
            url: Contact page URL

        Returns:
            Dictionary with contact information
        """
        try:
            response = self.session.get(
                url,
                headers=self.get_headers(),
                timeout=config.REQUEST_TIMEOUT
            )
            response.raise_for_status()

            return {
                'emails': self._extract_emails(response.text),
                'phones': self._extract_phones(response.text)
            }

        except Exception as e:
            logger.error(f"Error scraping contact page {url}: {str(e)}")
            return {'emails': set(), 'phones': set()}

    def _scrape_about_page(self, url: str) -> str:
        """
        Scrape about page for founder/team information

        Args:
            url: About page URL

        Returns:
            About page text
        """
        try:
            response = self.session.get(
                url,
                headers=self.get_headers(),
                timeout=config.REQUEST_TIMEOUT
            )
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')

            # Remove script and style elements
            for script in soup(['script', 'style', 'nav', 'footer']):
                script.decompose()

            # Get text
            text = soup.get_text()

            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)

            return text[:1000]  # Return first 1000 characters

        except Exception as e:
            logger.error(f"Error scraping about page {url}: {str(e)}")
            return ''
