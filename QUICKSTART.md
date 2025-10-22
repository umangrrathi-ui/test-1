# Quick Start Guide

Get up and running with the Lead Generation Tool in 5 minutes!

## Step 1: Install Dependencies (2 minutes)

```bash
pip install -r requirements.txt
```

## Step 2: Get Your Google API Key (2 minutes)

1. Visit [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable "Places API" and "Geocoding API"
4. Create credentials → API Key
5. Copy your API key

## Step 3: Configure the Tool (1 minute)

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env and paste your API key
# Change: GOOGLE_PLACES_API_KEY=your_google_places_api_key_here
# To: GOOGLE_PLACES_API_KEY=AIzaSyC...your_actual_key
```

## Step 4: Run Your First Search! (30 seconds)

```bash
python lead_generator.py -k "restaurant" -l "New York, NY"
```

That's it! 🎉

Your leads will be saved in the `output/` folder as an Excel file.

## Next Steps

### Try Different Searches

Find dentists in Los Angeles:
```bash
python lead_generator.py -k "dentist" -l "Los Angeles, CA"
```

Find multiple business types:
```bash
python lead_generator.py -k "lawyer" "accountant" "consultant" -l "Chicago, IL"
```

### Customize Your Search

Search within 2km radius:
```bash
python lead_generator.py -k "coffee shop" -l "Seattle, WA" -r 2000
```

Save to specific filename:
```bash
python lead_generator.py -k "gym" -l "Miami, FL" -o miami_fitness.xlsx
```

Quick search (skip website scraping):
```bash
python lead_generator.py -k "salon" -l "Boston, MA" --no-scrape --no-linkedin
```

## What You'll Get

The tool creates an Excel spreadsheet with:

✓ Company names
✓ Addresses
✓ Phone numbers
✓ Websites
✓ Email addresses
✓ LinkedIn profiles
✓ Founder information
✓ Ratings & reviews
✓ And more!

## Common Issues

**"API key not found"**
→ Make sure you created the `.env` file and added your API key

**"No results found"**
→ Try a different keyword or location, or increase the search radius

**Website scraping errors**
→ This is normal, some sites block scraping. The tool will continue anyway.

## Need More Help?

Check out the [full README.md](README.md) for:
- Detailed documentation
- Advanced usage examples
- Troubleshooting guide
- Configuration options

---

Happy lead hunting! 🎯
