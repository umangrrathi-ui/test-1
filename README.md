# Lead Generation Tool

A powerful Python-based tool that helps you find business leads based on keywords and location. The tool automatically searches Google Places, extracts contact information from websites, finds LinkedIn profiles, and exports everything to a well-formatted Excel spreadsheet.

> **Also in this repo:** the [Competitor Research Tool](COMPETITOR_RESEARCH.md) —
> give it a competitor's domain and it profiles their complete digital
> footprint: tech and ad pixels, Google rankings, site health, Meta/Google ad
> creatives, Instagram, Facebook, TikTok, X, YouTube, LinkedIn, and reviews.
> `python competitor_research.py -c nike.com -k "running shoes"`

## Features

- **Google Places Integration**: Search for businesses using keywords and location
- **Website Scraping**: Automatically extract emails, phone numbers, and contact information from business websites
- **LinkedIn Discovery**: Find company LinkedIn pages and founder profiles
- **Excel Export**: Generate comprehensive, formatted Excel spreadsheets with all lead information
- **Duplicate Removal**: Automatically removes duplicate entries
- **Progress Tracking**: Real-time progress bars and detailed logging
- **Batch Processing**: Search multiple keywords in a single run

## Information Collected

For each lead, the tool collects:

- Company Name
- Full Address
- City
- Phone Number(s)
- Website URL
- Email Address(es)
- LinkedIn Company Profile
- Founder/CEO Name
- Founder LinkedIn Profile
- Business Type/Category
- Google Rating
- Number of Reviews
- Additional Information
- Search Keyword Used
- Date Found

## Prerequisites

- Python 3.8 or higher
- Google Places API Key ([Get one here](https://console.cloud.google.com/apis/credentials))

## Installation

1. **Clone or download this repository**

```bash
cd test-1
```

2. **Install required dependencies**

```bash
pip install -r requirements.txt
```

3. **Set up your API key**

Copy the example environment file:
```bash
cp .env.example .env
```

Edit `.env` and add your Google Places API key:
```
GOOGLE_PLACES_API_KEY=your_actual_api_key_here
```

### Getting a Google Places API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the "Places API" and "Geocoding API"
4. Go to "Credentials" and create an API key
5. Copy the API key to your `.env` file

**Note**: Google provides $200 free credit per month, which is typically enough for several thousand searches.

## Usage

### Basic Usage

Search for restaurants in New York:
```bash
python lead_generator.py -k "restaurant" -l "New York, NY"
```

### Multiple Keywords

Search for multiple business types in one run:
```bash
python lead_generator.py -k "dentist" "lawyer" "accountant" -l "Los Angeles, CA"
```

### Custom Search Radius

Search within a specific radius (in meters):
```bash
python lead_generator.py -k "coffee shop" -l "Seattle, WA" -r 3000
```

### Custom Output Filename

Specify a custom output filename:
```bash
python lead_generator.py -k "gym" -l "Miami, FL" -o miami_gyms.xlsx
```

### Quick Search (No Website Scraping)

For faster results without website scraping:
```bash
python lead_generator.py -k "pharmacy" -l "Boston, MA" --no-scrape --no-linkedin
```

## Command Line Options

```
-k, --keywords       Search keywords (required, can specify multiple)
-l, --location       City or location to search (required)
-r, --radius         Search radius in meters (default: 5000)
-o, --output         Custom output filename
--no-scrape         Skip website scraping (faster but less info)
--no-linkedin       Skip LinkedIn search (faster)
```

## Examples

### Example 1: Local Service Businesses

Find plumbers in Chicago:
```bash
python lead_generator.py -k "plumber" -l "Chicago, IL"
```

### Example 2: Multiple Related Searches

Find various medical professionals in Houston:
```bash
python lead_generator.py -k "dentist" "chiropractor" "physical therapist" -l "Houston, TX"
```

### Example 3: Specific Area Search

Find bakeries within 2km of downtown San Francisco:
```bash
python lead_generator.py -k "bakery" -l "Downtown San Francisco, CA" -r 2000
```

### Example 4: Quick Data Collection

Quickly collect basic info without deep scraping:
```bash
python lead_generator.py -k "hair salon" -l "Austin, TX" --no-scrape
```

## Output

The tool creates an Excel file in the `output/` directory with:

- **Leads Sheet**: All collected lead information in a formatted table
- **Search Info Sheet**: Metadata about the search parameters and results

The Excel file includes:
- Formatted headers with colors
- Auto-adjusted column widths
- Filters on all columns
- Professional styling

## Configuration

You can customize the tool's behavior by editing `config.py`:

- `MAX_REQUESTS_PER_SECOND`: Rate limiting for API calls
- `DEFAULT_SEARCH_RADIUS`: Default search radius in meters
- `MAX_RESULTS_PER_SEARCH`: Maximum results per keyword
- `REQUEST_TIMEOUT`: Timeout for web requests
- `EXCEL_COLUMNS`: Customize Excel column headers

## Project Structure

```
lead-generation-tool/
├── lead_generator.py          # Main script
├── config.py                  # Configuration settings
├── requirements.txt           # Python dependencies
├── .env.example              # Environment variables template
├── .gitignore                # Git ignore rules
├── README.md                 # This file
├── scrapers/
│   ├── __init__.py
│   ├── google_places.py      # Google Places API integration
│   ├── website_scraper.py    # Website scraping logic
│   └── linkedin_finder.py    # LinkedIn profile discovery
├── utils/
│   ├── __init__.py
│   └── excel_exporter.py     # Excel export functionality
└── output/                   # Generated Excel files (created automatically)
```

## Logging

The tool generates detailed logs in `lead_generation.log` for troubleshooting and tracking.

## Troubleshooting

### "Google Places API key not found"
- Make sure you've copied `.env.example` to `.env`
- Verify your API key is set correctly in `.env`
- Ensure the API key has Places API enabled

### "No results found"
- Try different keywords or broader search terms
- Increase the search radius with `-r`
- Verify the location name is correct
- Check if the API quota is exceeded

### Website scraping errors
- Some websites may block scraping (this is normal)
- Use `--no-scrape` if you encounter too many errors
- The tool will continue even if some websites fail

### Rate limiting
- Adjust `MAX_REQUESTS_PER_SECOND` in `config.py`
- Add delays between searches if needed

## Best Practices

1. **Start Small**: Test with a single keyword first
2. **Be Specific**: Use specific keywords for better results
3. **Check Quotas**: Monitor your Google API usage
4. **Review Results**: Always review and verify the collected data
5. **Respect Privacy**: Use collected information ethically and legally
6. **API Limits**: Google Places has daily request limits - plan accordingly

## Limitations

- Google Places API returns maximum 60 results per search
- Website scraping success depends on website structure
- LinkedIn search uses public search (no API integration)
- Some websites may block automated scraping
- Email addresses may not always be available on websites

## Legal and Ethical Considerations

This tool is designed for legitimate business purposes such as:
- B2B lead generation
- Market research
- Business development
- Sales prospecting

**Important**:
- Respect robots.txt and website terms of service
- Comply with data protection regulations (GDPR, CCPA, etc.)
- Use collected information ethically
- Obtain consent before marketing communications
- Don't use for spam or unsolicited bulk messaging

## Cost Considerations

- **Google Places API**: $200 free credit/month, then pay-per-use
- Typical usage: 1000 searches ≈ $5-10
- Monitor usage in Google Cloud Console

## Future Enhancements

Potential improvements:
- [ ] Add more data sources (Yelp, Yellow Pages, etc.)
- [ ] Implement proxy rotation for large-scale scraping
- [ ] Add CRM integration (Salesforce, HubSpot)
- [ ] Email verification service integration
- [ ] Multi-threaded processing for faster results
- [ ] Web-based UI
- [ ] Scheduled automated searches

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review the logs in `lead_generation.log`
3. Ensure all dependencies are installed correctly

## License

This tool is provided as-is for legitimate business use. Users are responsible for complying with all applicable laws and regulations.

## Version

Version 1.0.0 - Initial Release

---

**Happy Lead Hunting! 🎯**
