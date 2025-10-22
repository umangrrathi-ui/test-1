"""
Google Places API integration for finding businesses
"""
import time
import logging
from typing import List, Dict, Optional
import googlemaps
from tenacity import retry, stop_after_attempt, wait_exponential
import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GooglePlacesFinder:
    """Find businesses using Google Places API"""

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Google Places client

        Args:
            api_key: Google Places API key (optional, uses config if not provided)
        """
        self.api_key = api_key or config.GOOGLE_PLACES_API_KEY
        if not self.api_key:
            raise ValueError("Google Places API key is required. Set GOOGLE_PLACES_API_KEY in .env file")

        self.client = googlemaps.Client(key=self.api_key)
        self.results_cache = {}

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def search_businesses(self, keyword: str, location: str, radius: int = None) -> List[Dict]:
        """
        Search for businesses using keyword and location

        Args:
            keyword: Search keyword (e.g., "restaurant", "dentist")
            location: City or location name
            radius: Search radius in meters (default from config)

        Returns:
            List of business dictionaries with details
        """
        radius = radius or config.DEFAULT_SEARCH_RADIUS
        cache_key = f"{keyword}_{location}_{radius}"

        # Check cache
        if cache_key in self.results_cache:
            logger.info(f"Using cached results for {keyword} in {location}")
            return self.results_cache[cache_key]

        logger.info(f"Searching for '{keyword}' in {location} (radius: {radius}m)")

        try:
            # First, geocode the location to get coordinates
            geocode_result = self.client.geocode(location)
            if not geocode_result:
                logger.error(f"Could not find location: {location}")
                return []

            lat = geocode_result[0]['geometry']['location']['lat']
            lng = geocode_result[0]['geometry']['location']['lng']

            logger.info(f"Location coordinates: {lat}, {lng}")

            # Search for places
            all_results = []
            next_page_token = None

            # Google Places returns max 60 results (3 pages of 20)
            for page in range(3):
                if page == 0:
                    places_result = self.client.places_nearby(
                        location=(lat, lng),
                        radius=radius,
                        keyword=keyword
                    )
                else:
                    if not next_page_token:
                        break
                    # Wait a bit before requesting next page (required by Google)
                    time.sleep(2)
                    places_result = self.client.places_nearby(
                        page_token=next_page_token
                    )

                if 'results' in places_result:
                    all_results.extend(places_result['results'])
                    logger.info(f"Page {page + 1}: Found {len(places_result['results'])} results")

                next_page_token = places_result.get('next_page_token')

                if len(all_results) >= config.MAX_RESULTS_PER_SEARCH:
                    break

            # Process and extract relevant information
            processed_results = []
            for place in all_results[:config.MAX_RESULTS_PER_SEARCH]:
                processed_place = self._extract_place_details(place)
                if processed_place:
                    processed_results.append(processed_place)

            logger.info(f"Total results found: {len(processed_results)}")

            # Cache results
            self.results_cache[cache_key] = processed_results

            return processed_results

        except Exception as e:
            logger.error(f"Error searching Google Places: {str(e)}")
            return []

    def _extract_place_details(self, place: Dict) -> Dict:
        """
        Extract relevant details from a Google Place result

        Args:
            place: Raw place data from Google Places API

        Returns:
            Processed place dictionary
        """
        try:
            place_id = place.get('place_id')

            # Get detailed information
            details = self.client.place(place_id, fields=[
                'name', 'formatted_address', 'formatted_phone_number',
                'website', 'rating', 'user_ratings_total', 'types',
                'opening_hours', 'business_status'
            ])

            result = details.get('result', {})

            return {
                'name': result.get('name', ''),
                'address': result.get('formatted_address', ''),
                'phone': result.get('formatted_phone_number', ''),
                'website': result.get('website', ''),
                'rating': result.get('rating', 0),
                'reviews_count': result.get('user_ratings_total', 0),
                'business_type': ', '.join(result.get('types', [])[:3]),
                'business_status': result.get('business_status', 'OPERATIONAL'),
                'place_id': place_id
            }

        except Exception as e:
            logger.error(f"Error extracting place details: {str(e)}")
            return {}

    def get_place_details(self, place_id: str) -> Dict:
        """
        Get detailed information about a specific place

        Args:
            place_id: Google Place ID

        Returns:
            Detailed place information
        """
        try:
            details = self.client.place(place_id, fields=[
                'name', 'formatted_address', 'formatted_phone_number',
                'international_phone_number', 'website', 'url',
                'rating', 'user_ratings_total', 'types', 'reviews'
            ])

            return details.get('result', {})

        except Exception as e:
            logger.error(f"Error getting place details: {str(e)}")
            return {}
