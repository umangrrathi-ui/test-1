"""
LinkedIn profile finder using Google search
"""
import logging
import requests
import time
from typing import Dict, Optional, List
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LinkedInFinder:
    """Find LinkedIn profiles for companies and founders"""

    def __init__(self):
        """Initialize LinkedIn finder"""
        self.session = requests.Session()

    def find_company_linkedin(self, company_name: str, location: str = '') -> Optional[str]:
        """
        Find LinkedIn company page

        Args:
            company_name: Company name
            location: Optional location for better results

        Returns:
            LinkedIn company URL or None
        """
        logger.info(f"Searching LinkedIn for company: {company_name}")

        # Build search query
        query = f"{company_name} {location} site:linkedin.com/company"
        linkedin_url = self._google_search_linkedin(query)

        if linkedin_url and '/company/' in linkedin_url:
            logger.info(f"Found company LinkedIn: {linkedin_url}")
            return linkedin_url

        return None

    def find_founder_linkedin(self, company_name: str, founder_name: str = '') -> Optional[str]:
        """
        Find founder's LinkedIn profile

        Args:
            company_name: Company name
            founder_name: Founder's name (if known)

        Returns:
            LinkedIn profile URL or None
        """
        if founder_name:
            logger.info(f"Searching LinkedIn for founder: {founder_name} at {company_name}")
            query = f"{founder_name} {company_name} site:linkedin.com/in"
        else:
            logger.info(f"Searching LinkedIn for founder/CEO of: {company_name}")
            query = f"founder CEO {company_name} site:linkedin.com/in"

        linkedin_url = self._google_search_linkedin(query)

        if linkedin_url and '/in/' in linkedin_url:
            logger.info(f"Found founder LinkedIn: {linkedin_url}")
            return linkedin_url

        return None

    def _google_search_linkedin(self, query: str) -> Optional[str]:
        """
        Perform Google search for LinkedIn profiles

        Args:
            query: Search query

        Returns:
            First LinkedIn URL found or None
        """
        try:
            # Use DuckDuckGo as alternative (doesn't require API key)
            # Note: For production, consider using Google Custom Search API
            search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }

            response = self.session.get(search_url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')

            # Find LinkedIn links in search results
            for link in soup.find_all('a', href=True):
                href = link['href']
                if 'linkedin.com' in href:
                    # Extract actual LinkedIn URL
                    if href.startswith('//'):
                        href = 'https:' + href
                    elif not href.startswith('http'):
                        continue

                    # Clean up URL
                    if 'linkedin.com/company/' in href or 'linkedin.com/in/' in href:
                        # Extract clean LinkedIn URL
                        linkedin_url = href.split('?')[0]  # Remove query parameters
                        return linkedin_url

            time.sleep(1)  # Be polite

        except Exception as e:
            logger.error(f"Error searching for LinkedIn: {str(e)}")

        return None

    def extract_founder_from_text(self, text: str) -> List[str]:
        """
        Extract potential founder names from text (e.g., from about page)

        Args:
            text: Text to search for founder names

        Returns:
            List of potential founder names
        """
        import re

        founder_patterns = [
            r'(?:founded by|founder[s]?:?|co-founder[s]?:?|ceo[s]?:?)\s+([A-Z][a-z]+\s+[A-Z][a-z]+)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+),?\s+(?:founder|ceo|co-founder)',
        ]

        founders = []
        for pattern in founder_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            founders.extend(matches)

        # Remove duplicates while preserving order
        seen = set()
        unique_founders = []
        for founder in founders:
            if founder.lower() not in seen:
                seen.add(founder.lower())
                unique_founders.append(founder)

        return unique_founders[:3]  # Return top 3 potential matches


class AlternativeLinkedInFinder:
    """
    Alternative method to find LinkedIn using direct site search
    This can be used as a fallback or primary method
    """

    @staticmethod
    def build_linkedin_url(company_name: str) -> str:
        """
        Build a potential LinkedIn company URL

        Args:
            company_name: Company name

        Returns:
            Potential LinkedIn URL
        """
        # Clean company name
        clean_name = company_name.lower()
        clean_name = clean_name.replace(' ', '-')
        clean_name = clean_name.replace('&', 'and')
        clean_name = ''.join(c for c in clean_name if c.isalnum() or c == '-')

        return f"https://www.linkedin.com/company/{clean_name}"

    @staticmethod
    def verify_linkedin_url(url: str) -> bool:
        """
        Verify if a LinkedIn URL exists

        Args:
            url: LinkedIn URL to verify

        Returns:
            True if URL exists, False otherwise
        """
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }
            response = requests.head(url, headers=headers, timeout=5, allow_redirects=True)
            return response.status_code == 200
        except:
            return False
