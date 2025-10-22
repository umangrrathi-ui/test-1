"""
Configuration settings for Lead Generation Tool
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
GOOGLE_PLACES_API_KEY = os.getenv('GOOGLE_PLACES_API_KEY', '')

# Rate Limiting
MAX_REQUESTS_PER_SECOND = int(os.getenv('MAX_REQUESTS_PER_SECOND', '2'))

# Search Configuration
DEFAULT_SEARCH_RADIUS = int(os.getenv('DEFAULT_SEARCH_RADIUS', '5000'))  # meters
MAX_RESULTS_PER_SEARCH = int(os.getenv('MAX_RESULTS_PER_SEARCH', '60'))

# Output Configuration
OUTPUT_DIR = 'output'
DEFAULT_OUTPUT_FILENAME = 'leads.xlsx'

# Timeouts
REQUEST_TIMEOUT = 10  # seconds
SELENIUM_TIMEOUT = 15  # seconds

# User Agent
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
]

# Excel Column Headers
EXCEL_COLUMNS = [
    'Company Name',
    'Address',
    'City',
    'Phone Number',
    'Website',
    'Email',
    'LinkedIn Profile',
    'Founder Name',
    'Founder LinkedIn',
    'Business Type',
    'Rating',
    'Reviews Count',
    'Additional Info',
    'Source',
    'Search Keyword',
    'Date Found'
]
