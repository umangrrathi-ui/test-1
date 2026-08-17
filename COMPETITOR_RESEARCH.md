# Competitor Research Tool

Give it a competitor's domain. It comes back with their complete public digital
footprint: website and tech stack, tracking and ad pixels, Google rankings,
site health, paid advertising, every social platform, and public reviews —
exported as an Excel workbook, a JSON payload and a standalone HTML dashboard.

```bash
python competitor_research.py -c nike.com adidas.com -k "running shoes" "trail runners"
```

## What it collects

| Area | Data | Source | Needs a key? |
|---|---|---|---|
| **Digital footprint** | Title, meta, tagline, contact emails/phones, key pages (pricing, blog, careers, case studies) | Direct fetch | No |
| **Tech stack** | CMS, framework, CDN, hosting, server | Fingerprinting | No |
| **Marketing stack** | GA4, GTM, Meta Pixel, TikTok Pixel, LinkedIn Insight, X pixel, Hotjar, HubSpot, Klaviyo… with account IDs | Fingerprinting | No |
| **Infrastructure** | A/MX/NS records, email provider, TLS issuer and expiry | DNS + TLS | No |
| **Content volume** | Indexed URLs, blog vs product URLs, last publish date, posts in last 90 days | robots.txt + sitemap | No |
| **Google rankings** | Position per keyword, ranking URL, plus the top 10 for each keyword | SerpApi (fallback: Google HTML) | Recommended |
| **Site health** | On-page SEO audit + score, Core Web Vitals, Lighthouse scores | Own audit + PageSpeed Insights | Optional |
| **Paid channels** | Which ad platforms they run, inferred from their pixels | Fingerprinting | No |
| **Ad creatives** | Live Facebook/Instagram ads: copy, dates, placements, spend/impression bands | Meta Ad Library API / Apify | Yes |
| **Instagram** | Followers, following, posts, bio, recent posts, engagement rate | Apify (fallback: public page) | Recommended |
| **TikTok** | Followers, total likes, videos, recent videos with view counts | Public page / Apify | No |
| **Facebook** | Page likes, followers, category, contact | Graph API / Apify (fallback: public page) | Recommended |
| **X (Twitter)** | Followers, tweets, recent posts with metrics | X API v2 / Apify | Yes |
| **YouTube** | Subscribers, total views, videos, recent uploads | YouTube Data API (fallback: public page) | Optional |
| **LinkedIn** | Company followers, employees, industry, HQ | Apify (fallback: public page) | Yes |
| **Reputation** | Google Business rating, review count, sample reviews; Trustpilot score | Google Places API + Trustpilot | Optional |

Social handles are **discovered automatically** from the competitor's website —
you only supply the domain. Use `--handle` when a brand does not link a profile
from their homepage.

## Honest limits

Read this before trusting a blank cell.

- **Nothing is estimated or invented.** If a source is unavailable, the field is
  empty and the reason is recorded in the workbook's **Data Sources** sheet and
  printed as a "Data gaps" list at the end of the run.
- **Instagram, X and LinkedIn block unauthenticated access.** Without
  `APIFY_TOKEN` / `TWITTER_BEARER_TOKEN` you get follower counts at best, often
  nothing. TikTok, Facebook and YouTube usually answer without a key.
- **Google rankings without `SERPAPI_KEY` are unreliable.** The keyless fallback
  parses Google's HTML, which Google blocks aggressively from servers and
  datacentre IPs. Blocked lookups are reported as `unavailable`, never as
  "not ranking".
- **Google Ads Transparency Center has no public API.** Set
  `APIFY_ACTOR_GOOGLE_ADS` to pull creatives, or use the deep link the report
  generates. The Meta Ad Library API also restricts non-political ads in many
  jurisdictions — the Apify fallback covers that gap.
- **Ad spend and impressions are the ranges Meta publishes**, not measured
  figures.
- Only public data is collected, at a throttled request rate
  (`MAX_REQUESTS_PER_SECOND`). Nothing bypasses a login.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # then fill in whichever keys you have
```

Every key is optional. The tool runs with none of them — it just collects less.
Priority order if you are only getting one: `SERPAPI_KEY` (rankings) and
`APIFY_TOKEN` (social + ads) unlock the most.

## Usage

```bash
# Full research on two competitors
python competitor_research.py -c nike.com adidas.com

# Track rankings for specific keywords
python competitor_research.py -c stripe.com -k "online payments" "payment gateway"

# Local business, with a city for rankings and the Google Business listing
python competitor_research.py -c joescoffee.com -k "coffee shop" -l "Austin, TX"

# Override a handle the website does not link to
python competitor_research.py -c acme.com --handle acme.com:tiktok=acmeofficial

# Only what you need, faster
python competitor_research.py -c acme.com --skip rankings pagespeed --format html

# Specific platforms only
python competitor_research.py -c acme.com -p instagram tiktok youtube

# Reuse a saved brief
python competitor_research.py --config research_example.json
```

### Options

| Flag | Meaning |
|---|---|
| `-c, --competitors` | Domains or URLs to analyse |
| `-k, --keywords` | Keywords to check Google positions for |
| `-l, --location` | City/region for rankings and business listings |
| `-p, --platforms` | Subset of `instagram facebook tiktok twitter youtube linkedin` |
| `--handle` | `domain:platform=handle` override, repeatable |
| `--skip` | `rankings`, `pagespeed`, `ads`, `social`, `reviews` |
| `--format` | Any of `xlsx`, `html`, `json` (default: all three) |
| `-o, --output` | Output basename; the extension is added per format |
| `--config` | JSON brief (see `research_example.json`) |
| `-q, --quiet` | Warnings and errors only |

## Output

Written to `output/`:

- **`.xlsx`** — 13 sheets: Summary, Digital Footprint, SEO Rankings, SERP
  Landscape, Site Audit, Ad Creatives, Ad Channels, Social Profiles, Social
  Posts, Tech & Pixels, Reviews, Data Sources, Run Info.
- **`.html`** — a self-contained dashboard: head-to-head table plus a card per
  competitor. Open it in a browser, send it to a client.
- **`.json`** — the raw payload, for feeding another tool.

The terminal prints a ranked comparison and the data-gap list:

```
BRAND                    SCORE   FOLLOWERS  TOP10   ADS  PERF       CHANNELS
------------------------------------------------------------------------------
Adidas                      78   4,200,000      6     14    71    Meta, Google
Nike                        74   3,100,000      4      9    68           Meta
```

### Footprint score

A 0–100 comparison number, deliberately simple and printed from these five
weighted parts so you can argue with it:

| Part | Max | Basis |
|---|---|---|
| Social reach | 25 | Total followers, banded (1M+ / 100K+ / 10K+ / 1K+ / any) |
| Platform coverage | 15 | 3 points per platform with a real audience |
| Search visibility | 25 | Share of tracked keywords in the top 10 (or 8 points for indexed content when no keywords are tracked) |
| Site quality | 20 | Mean of on-page audit score and PageSpeed performance |
| Paid + content activity | 15 | Paid channels detected, recent publishing, blog presence |

It is a coverage score, not a revenue or traffic estimate.

## Tests

```bash
python test_competitor_research.py
```

Runs offline against HTML fixtures — no network, no API keys — covering tech and
pixel fingerprinting, social handle discovery, the on-page audit, channel
inference, keyless Instagram/TikTok parsing, footprint scoring and all three
export formats (including a run where every collector failed).

## Architecture

```
competitor_research.py           CLI + orchestrator (parallel collectors, scoring)
config.py                        Keys, limits and defaults (shared with the lead tool)
research/
  base.py                        Throttled HTTP client, result envelope, helpers
  website.py                     Digital footprint, tech + pixels, DNS, TLS, sitemap
  seo.py                         Rankings, on-page audit, PageSpeed Insights
  ads.py                         Meta Ad Library, Google Transparency, channel inference
  reviews.py                     Google Business Profile, Trustpilot
  social/
    base.py                      Shared profile shape and parsing helpers
    instagram.py facebook.py tiktok.py twitter.py youtube.py linkedin.py
utils/
  competitor_exporter.py         Excel, JSON and HTML reports
```

Every collector returns the same envelope:

```python
{'status': 'ok' | 'partial' | 'skipped' | 'error',
 'source': 'SerpApi',
 'note': 'why data is missing, if it is',
 'data': {...}}
```

That is why a missing key never breaks a run, and why the Data Sources sheet can
always tell you exactly what was and was not collected.

### Using it as a library

```python
from competitor_research import CompetitorResearcher

researcher = CompetitorResearcher(keywords=['crm software'], location='London, UK')
profiles = researcher.research(['hubspot.com', 'salesforce.com'])

for profile in profiles:
    print(profile['input']['brand'], profile['summary']['footprint_score'])

researcher.export(profiles, {'competitors': ['hubspot.com']}, ['xlsx', 'html'])
```

Individual collectors work standalone too:

```python
from research.website import WebsiteFootprintCollector
from research.social import COLLECTORS

footprint = WebsiteFootprintCollector().collect('shopify.com')
print(footprint['data']['marketing_stack'])

instagram = COLLECTORS['instagram']().collect('shopify')
print(instagram['data']['followers'], instagram['note'])
```
