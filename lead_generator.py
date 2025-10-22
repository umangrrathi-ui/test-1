#!/usr/bin/env python3
"""
Lead Generation Tool
Finds business leads based on keywords and location, extracts contact information,
and exports to Excel.
"""
import os
import sys
import logging
import argparse
from datetime import datetime
from typing import List, Dict
from tqdm import tqdm
import config
from scrapers.google_places import GooglePlacesFinder
from scrapers.website_scraper import WebsiteScraper
from scrapers.linkedin_finder import LinkedInFinder, AlternativeLinkedInFinder
from utils.excel_exporter import ExcelExporter

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('lead_generation.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class LeadGenerator:
    """Main lead generation orchestrator"""

    def __init__(self):
        """Initialize lead generator with all components"""
        self.places_finder = GooglePlacesFinder()
        self.website_scraper = WebsiteScraper()
        self.linkedin_finder = LinkedInFinder()
        self.excel_exporter = ExcelExporter()

    def generate_leads(
        self,
        keywords: List[str],
        location: str,
        radius: int = None,
        scrape_websites: bool = True,
        find_linkedin: bool = True,
        output_filename: str = None
    ) -> str:
        """
        Generate leads based on search criteria

        Args:
            keywords: List of search keywords
            location: City or location to search in
            radius: Search radius in meters
            scrape_websites: Whether to scrape websites for additional info
            find_linkedin: Whether to search for LinkedIn profiles
            output_filename: Custom output filename

        Returns:
            Path to generated Excel file
        """
        logger.info("=" * 80)
        logger.info("LEAD GENERATION STARTED")
        logger.info(f"Keywords: {', '.join(keywords)}")
        logger.info(f"Location: {location}")
        logger.info(f"Radius: {radius or config.DEFAULT_SEARCH_RADIUS}m")
        logger.info("=" * 80)

        all_leads = []

        # Search for each keyword
        for keyword in keywords:
            logger.info(f"\n{'='*60}")
            logger.info(f"Searching for: {keyword}")
            logger.info(f"{'='*60}")

            # Get businesses from Google Places
            businesses = self.places_finder.search_businesses(
                keyword=keyword,
                location=location,
                radius=radius
            )

            logger.info(f"Found {len(businesses)} businesses for '{keyword}'")

            # Process each business
            for business in tqdm(businesses, desc=f"Processing {keyword}", unit="business"):
                lead = self._process_business(
                    business,
                    keyword,
                    location,
                    scrape_websites,
                    find_linkedin
                )
                if lead:
                    all_leads.append(lead)

        # Remove duplicates
        unique_leads = self._remove_duplicates(all_leads)

        logger.info(f"\n{'='*60}")
        logger.info(f"TOTAL UNIQUE LEADS FOUND: {len(unique_leads)}")
        logger.info(f"{'='*60}")

        # Export to Excel
        if unique_leads:
            search_params = {
                'keywords': ', '.join(keywords),
                'location': location,
                'radius': radius or config.DEFAULT_SEARCH_RADIUS,
                'scrape_websites': scrape_websites,
                'find_linkedin': find_linkedin
            }

            output_file = self.excel_exporter.export_leads(
                unique_leads,
                filename=output_filename,
                search_params=search_params
            )

            logger.info(f"\n✓ Leads exported to: {output_file}")
            return output_file
        else:
            logger.warning("No leads found to export")
            return None

    def _process_business(
        self,
        business: Dict,
        keyword: str,
        location: str,
        scrape_websites: bool,
        find_linkedin: bool
    ) -> Dict:
        """
        Process a single business to extract all information

        Args:
            business: Business data from Google Places
            keyword: Search keyword used
            location: Location searched
            scrape_websites: Whether to scrape website
            find_linkedin: Whether to find LinkedIn

        Returns:
            Complete lead dictionary
        """
        lead = {
            'name': business.get('name', ''),
            'address': business.get('address', ''),
            'city': location,
            'phone': business.get('phone', ''),
            'website': business.get('website', ''),
            'business_type': business.get('business_type', ''),
            'rating': business.get('rating', ''),
            'reviews_count': business.get('reviews_count', ''),
            'search_keyword': keyword,
            'source': 'Google Places',
            'date_found': datetime.now().strftime('%Y-%m-%d'),
            'emails': [],
            'linkedin': '',
            'founder_name': '',
            'founder_linkedin': '',
            'additional_info': ''
        }

        # Scrape website for additional information
        if scrape_websites and business.get('website'):
            try:
                website_data = self.website_scraper.scrape_website(business['website'])

                if website_data:
                    # Add emails
                    lead['emails'] = website_data.get('emails', [])

                    # Add additional phone numbers
                    if website_data.get('phones'):
                        existing_phones = set([lead['phone']]) if lead['phone'] else set()
                        new_phones = set(website_data['phones']) - existing_phones
                        if new_phones:
                            lead['phone'] = lead['phone'] + ', ' + ', '.join(list(new_phones)[:2]) if lead['phone'] else ', '.join(list(new_phones)[:2])

                    # Try to extract founder info from about page
                    if website_data.get('about_text'):
                        founders = self.linkedin_finder.extract_founder_from_text(
                            website_data['about_text']
                        )
                        if founders:
                            lead['founder_name'] = founders[0]

                    # Add social media info
                    if website_data.get('social_media', {}).get('linkedin'):
                        if not lead['linkedin']:
                            lead['linkedin'] = website_data['social_media']['linkedin']

            except Exception as e:
                logger.error(f"Error scraping website for {lead['name']}: {str(e)}")

        # Find LinkedIn profiles
        if find_linkedin:
            try:
                # Find company LinkedIn if not already found
                if not lead['linkedin']:
                    company_linkedin = self.linkedin_finder.find_company_linkedin(
                        lead['name'],
                        location
                    )
                    if company_linkedin:
                        lead['linkedin'] = company_linkedin

                # Find founder LinkedIn
                if lead['founder_name']:
                    founder_linkedin = self.linkedin_finder.find_founder_linkedin(
                        lead['name'],
                        lead['founder_name']
                    )
                    if founder_linkedin:
                        lead['founder_linkedin'] = founder_linkedin

            except Exception as e:
                logger.error(f"Error finding LinkedIn for {lead['name']}: {str(e)}")

        return lead

    def _remove_duplicates(self, leads: List[Dict]) -> List[Dict]:
        """
        Remove duplicate leads based on name and address

        Args:
            leads: List of lead dictionaries

        Returns:
            List of unique leads
        """
        seen = set()
        unique_leads = []

        for lead in leads:
            # Create identifier from name and address
            identifier = f"{lead.get('name', '').lower()}_{lead.get('address', '').lower()}"

            if identifier not in seen and lead.get('name'):
                seen.add(identifier)
                unique_leads.append(lead)

        return unique_leads


def main():
    """Main entry point for CLI"""
    parser = argparse.ArgumentParser(
        description='Lead Generation Tool - Find business leads with contact information',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Search for restaurants in New York
  python lead_generator.py -k "restaurant" -l "New York, NY"

  # Search for multiple business types in Los Angeles
  python lead_generator.py -k "dentist" "lawyer" "accountant" -l "Los Angeles, CA"

  # Search with custom radius and filename
  python lead_generator.py -k "coffee shop" -l "Seattle, WA" -r 3000 -o seattle_coffee_shops.xlsx

  # Quick search without website scraping
  python lead_generator.py -k "gym" -l "Miami, FL" --no-scrape --no-linkedin
        """
    )

    parser.add_argument(
        '-k', '--keywords',
        nargs='+',
        required=True,
        help='Search keywords (e.g., "restaurant", "dentist", "lawyer")'
    )

    parser.add_argument(
        '-l', '--location',
        required=True,
        help='City or location to search (e.g., "New York, NY", "Los Angeles, CA")'
    )

    parser.add_argument(
        '-r', '--radius',
        type=int,
        help=f'Search radius in meters (default: {config.DEFAULT_SEARCH_RADIUS})'
    )

    parser.add_argument(
        '-o', '--output',
        help='Output filename (default: auto-generated based on keyword and timestamp)'
    )

    parser.add_argument(
        '--no-scrape',
        action='store_true',
        help='Skip website scraping (faster but less information)'
    )

    parser.add_argument(
        '--no-linkedin',
        action='store_true',
        help='Skip LinkedIn search (faster but no LinkedIn profiles)'
    )

    args = parser.parse_args()

    # Validate API key
    if not config.GOOGLE_PLACES_API_KEY:
        logger.error("ERROR: Google Places API key not found!")
        logger.error("Please set GOOGLE_PLACES_API_KEY in your .env file")
        logger.error("Copy .env.example to .env and add your API key")
        sys.exit(1)

    # Create lead generator
    generator = LeadGenerator()

    try:
        # Generate leads
        output_file = generator.generate_leads(
            keywords=args.keywords,
            location=args.location,
            radius=args.radius,
            scrape_websites=not args.no_scrape,
            find_linkedin=not args.no_linkedin,
            output_filename=args.output
        )

        if output_file:
            print(f"\n{'='*60}")
            print(f"✓ SUCCESS!")
            print(f"Leads have been saved to: {output_file}")
            print(f"{'='*60}")
        else:
            print("\n⚠ No leads were found. Try different keywords or location.")

    except KeyboardInterrupt:
        logger.info("\n\nInterrupted by user. Exiting...")
        sys.exit(0)
    except Exception as e:
        logger.error(f"\n\nERROR: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
