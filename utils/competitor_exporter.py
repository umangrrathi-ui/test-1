"""
Export competitor research results to Excel, JSON and a standalone HTML report
"""
import html as html_lib
import json
import logging
import os
from datetime import datetime
from typing import Dict, List

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill

import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HEADER_FILL = '1F3864'
ACCENT_FILL = '2E75B6'


class CompetitorExporter:
    """Turn collected research into shareable reports"""

    def __init__(self, output_dir: str = None):
        """
        Initialize exporter

        Args:
            output_dir: Directory to write reports into
        """
        self.output_dir = output_dir or config.RESEARCH_OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Excel
    # ------------------------------------------------------------------
    def export_excel(self, profiles: List[Dict], run_params: Dict, filename: str = None) -> str:
        """
        Write the full research workbook

        Args:
            profiles: Competitor profiles from the orchestrator
            run_params: Parameters used for the run
            filename: Optional output filename

        Returns:
            Path to the created workbook
        """
        filename = filename or self._default_name(run_params, 'xlsx')
        filepath = os.path.join(self.output_dir, filename)

        sheets = {
            'Summary': self._summary_rows(profiles),
            'Digital Footprint': self._footprint_rows(profiles),
            'SEO Rankings': self._ranking_rows(profiles),
            'SERP Landscape': self._serp_rows(profiles),
            'Site Audit': self._audit_rows(profiles),
            'Ad Creatives': self._ad_rows(profiles),
            'Ad Channels': self._channel_rows(profiles),
            'Social Profiles': self._social_rows(profiles),
            'Social Posts': self._post_rows(profiles),
            'Tech & Pixels': self._tech_rows(profiles),
            'Reviews': self._review_rows(profiles),
            'Data Sources': self._source_rows(profiles),
        }

        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            for sheet_name, rows in sheets.items():
                frame = pd.DataFrame(rows) if rows else pd.DataFrame({'Note': ['No data collected']})
                frame.to_excel(writer, sheet_name=sheet_name[:31], index=False)

                worksheet = writer.sheets[sheet_name[:31]]
                self._format_header(worksheet)
                self._auto_adjust_columns(worksheet)
                if rows:
                    worksheet.auto_filter.ref = worksheet.dimensions
                worksheet.freeze_panes = 'A2'

            self._add_run_sheet(writer.book, run_params, profiles)

        logger.info(f"Excel report written to {filepath}")
        return filepath

    def _summary_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the head-to-head summary sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            summary = profile.get('summary', {})
            rows.append({
                'Brand': profile['input'].get('brand', ''),
                'Domain': profile['input'].get('domain', ''),
                'Footprint Score': summary.get('footprint_score'),
                'Total Followers': summary.get('total_followers'),
                'Platforms Active': summary.get('platforms_active'),
                'Instagram': summary.get('followers_by_platform', {}).get('instagram'),
                'Facebook': summary.get('followers_by_platform', {}).get('facebook'),
                'TikTok': summary.get('followers_by_platform', {}).get('tiktok'),
                'X (Twitter)': summary.get('followers_by_platform', {}).get('twitter'),
                'YouTube': summary.get('followers_by_platform', {}).get('youtube'),
                'LinkedIn': summary.get('followers_by_platform', {}).get('linkedin'),
                'Keywords Tracked': summary.get('keywords_tracked'),
                'Top 3': summary.get('keywords_top3'),
                'Top 10': summary.get('keywords_top10'),
                'Avg Position': summary.get('average_position'),
                'Paid Channels': ', '.join(summary.get('paid_channels', [])),
                'Ads Found': summary.get('ads_found'),
                'Ads Running': summary.get('ads_running'),
                'Perf Score (mobile)': summary.get('performance_score'),
                'On-page SEO Score': summary.get('onpage_score'),
                'Indexed URLs': summary.get('indexed_urls'),
                'Posts Last 90d': summary.get('published_last_90_days'),
                'Google Rating': summary.get('google_rating'),
                'Google Reviews': summary.get('google_reviews'),
                'CMS / Stack': ', '.join(summary.get('tech_stack', [])[:5]),
            })

        return rows

    def _footprint_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the digital footprint sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            website = profile.get('website', {}).get('data', {}) or {}
            identity = website.get('identity', {}) or {}
            content = website.get('content', {}) or {}
            dns = website.get('dns', {}) or {}
            ssl_info = website.get('ssl', {}) or {}
            robots = website.get('robots', {}) or {}
            contact = website.get('contact', {}) or {}
            socials = website.get('social_profiles', {}) or {}
            key_pages = website.get('key_pages', {}) or {}

            rows.append({
                'Brand': profile['input'].get('brand', ''),
                'Domain': profile['input'].get('domain', ''),
                'Reachable': website.get('reachable'),
                'Final URL': website.get('final_url', ''),
                'HTTPS': website.get('https'),
                'Response (ms)': website.get('response_time_ms'),
                'Page Size (KB)': website.get('page_size_kb'),
                'Title': identity.get('title', ''),
                'Meta Description': identity.get('meta_description', ''),
                'Homepage H1': identity.get('tagline', ''),
                'Language': identity.get('language', ''),
                'Emails': ', '.join(contact.get('emails', [])),
                'Phones': ', '.join(contact.get('phones', [])),
                'Social Profiles Found': ', '.join(f"{k}:{v['handle']}" for k, v in socials.items()),
                'Blog URL': key_pages.get('blog', ''),
                'Pricing URL': key_pages.get('pricing', ''),
                'Careers URL': key_pages.get('careers', ''),
                'Case Studies URL': key_pages.get('case_studies', ''),
                'Indexed URLs': content.get('total_urls'),
                'Blog URLs': content.get('blog_urls'),
                'Product URLs': content.get('product_urls'),
                'Last Published': content.get('last_modified', ''),
                'Published Last 90d': content.get('published_last_90_days'),
                'Sitemaps': ', '.join(robots.get('sitemaps', [])[:3]),
                'Blocks AI Crawlers': robots.get('blocks_ai_crawlers'),
                'Server': website.get('server', ''),
                'IP Addresses': ', '.join(dns.get('a', [])),
                'Nameservers': ', '.join(dns.get('ns', [])),
                'Email Provider': dns.get('email_provider', ''),
                'SSL Issuer': ssl_info.get('issuer', ''),
                'SSL Expires': ssl_info.get('valid_until', ''),
            })

        return rows

    def _ranking_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the keyword ranking sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            rankings = profile.get('rankings', {}).get('data') or []
            for entry in rankings:
                rows.append({
                    'Brand': profile['input'].get('brand', ''),
                    'Domain': entry.get('domain', ''),
                    'Keyword': entry.get('keyword', ''),
                    'Position': entry.get('position'),
                    'Status': entry.get('status', ''),
                    'Ranking URL': entry.get('ranking_url', ''),
                    'Results Checked': entry.get('results_checked'),
                    'Source': profile.get('rankings', {}).get('source', ''),
                })

        return rows

    def _serp_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the SERP landscape sheet - who actually owns each keyword

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        seen = set()

        for profile in profiles:
            for entry in profile.get('rankings', {}).get('data') or []:
                keyword = entry.get('keyword', '')
                if keyword in seen:
                    continue
                seen.add(keyword)

                for result in entry.get('top_results', []):
                    rows.append({
                        'Keyword': keyword,
                        'Position': result.get('position'),
                        'Domain': result.get('domain', ''),
                        'Title': result.get('title', ''),
                    })

        return rows

    def _audit_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the technical site audit sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            audit = profile.get('seo_audit', {}).get('data', {}) or {}
            speed = profile.get('pagespeed', {}).get('data', {}) or {}

            rows.append({
                'Brand': profile['input'].get('brand', ''),
                'Domain': profile['input'].get('domain', ''),
                'On-page Score': audit.get('score'),
                'Title Length': audit.get('title_length'),
                'Meta Desc Length': audit.get('meta_description_length'),
                'H1 Count': audit.get('h1_count'),
                'Word Count': audit.get('word_count'),
                'Images': audit.get('images'),
                'Images Missing Alt': audit.get('images_missing_alt'),
                'Internal Links': audit.get('internal_links'),
                'External Links': audit.get('external_links'),
                'Canonical': audit.get('has_canonical'),
                'Structured Data': ', '.join(audit.get('schema_types', [])),
                'Hreflang Tags': audit.get('hreflang_count'),
                'Issues': '; '.join(audit.get('issues', [])),
                'Perf Score': speed.get('performance_score'),
                'SEO Score (Lighthouse)': speed.get('seo_score'),
                'Accessibility': speed.get('accessibility_score'),
                'Best Practices': speed.get('best_practices_score'),
                'LCP': speed.get('largest_contentful_paint', ''),
                'CLS': speed.get('cumulative_layout_shift', ''),
                'TBT': speed.get('total_blocking_time', ''),
            })

        return rows

    def _ad_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the ad creatives sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            ads = (profile.get('ads', {}).get('data', {}) or {}).get('ads', [])
            for ad in ads:
                rows.append({
                    'Brand': profile['input'].get('brand', ''),
                    'Platform': ad.get('platform', ''),
                    'Advertiser': ad.get('advertiser', ''),
                    'Headline': ad.get('headline', ''),
                    'Ad Copy': ad.get('body', ''),
                    'Started': ad.get('started', ''),
                    'Ended': ad.get('ended', ''),
                    'Still Running': ad.get('still_running'),
                    'Placements': ad.get('placements', ''),
                    'Impressions': ad.get('impressions', ''),
                    'Spend': ad.get('spend', ''),
                    'Ad URL': ad.get('url', ''),
                })

        return rows

    def _channel_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the paid channel sheet, including manual research links

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            ads = profile.get('ads', {}).get('data', {}) or {}
            links = ads.get('manual_links', {}) or {}
            channels = ads.get('active_channels', []) or []

            if not channels:
                rows.append({
                    'Brand': profile['input'].get('brand', ''),
                    'Channel': 'No advertising pixels detected',
                    'Evidence': '',
                    'Account ID': '',
                    'Meta Ad Library': links.get('meta_ad_library', ''),
                    'Google Transparency': links.get('google_ads_transparency', ''),
                    'TikTok Ad Library': links.get('tiktok_ads_library', ''),
                })
                continue

            for channel in channels:
                rows.append({
                    'Brand': profile['input'].get('brand', ''),
                    'Channel': channel.get('channel', ''),
                    'Evidence': channel.get('evidence', ''),
                    'Account ID': channel.get('account_id', ''),
                    'Meta Ad Library': links.get('meta_ad_library', ''),
                    'Google Transparency': links.get('google_ads_transparency', ''),
                    'TikTok Ad Library': links.get('tiktok_ads_library', ''),
                })

        return rows

    def _social_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the social profile sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            for platform, result in (profile.get('social') or {}).items():
                data = result.get('data', {}) or {}
                extra = data.get('extra', {}) or {}

                rows.append({
                    'Brand': profile['input'].get('brand', ''),
                    'Platform': platform,
                    'Handle': data.get('handle', ''),
                    'Profile URL': data.get('profile_url', ''),
                    'Display Name': data.get('name', ''),
                    'Bio': (data.get('bio') or '')[:300],
                    'Verified': data.get('verified'),
                    'Followers': data.get('followers'),
                    'Following': data.get('following'),
                    'Posts': data.get('posts_count'),
                    'Engagement Rate %': extra.get('engagement_rate_pct'),
                    'Total Likes': extra.get('total_likes'),
                    'Total Views': extra.get('total_views'),
                    'Employees': extra.get('employees'),
                    'Page Likes': extra.get('likes'),
                    'Category': extra.get('category') or extra.get('business_category', ''),
                    'Data Status': result.get('status', ''),
                    'Source': result.get('source', ''),
                    'Note': result.get('note', ''),
                })

        return rows

    def _post_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the recent social posts sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            for platform, result in (profile.get('social') or {}).items():
                data = result.get('data', {}) or {}
                for post in data.get('recent_posts', []):
                    rows.append({
                        'Brand': profile['input'].get('brand', ''),
                        'Platform': platform,
                        'Posted': post.get('posted_at', ''),
                        'Type': post.get('type', ''),
                        'Caption': post.get('caption', ''),
                        'Likes': post.get('likes'),
                        'Comments': post.get('comments'),
                        'Shares': post.get('shares'),
                        'Views': post.get('views'),
                        'Hashtags': post.get('hashtags', ''),
                        'URL': post.get('url', ''),
                    })

        return rows

    def _tech_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the technology and tracking pixel sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            website = profile.get('website', {}).get('data', {}) or {}
            brand = profile['input'].get('brand', '')

            for tech in website.get('tech_stack', []):
                rows.append({'Brand': brand, 'Type': 'Technology', 'Name': tech, 'Identifier': ''})

            for tracker, identifier in (website.get('marketing_stack') or {}).items():
                rows.append({'Brand': brand, 'Type': 'Tracking / Ads', 'Name': tracker, 'Identifier': identifier})

        return rows

    def _review_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the reputation sheet

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            reviews = profile.get('reviews', {}).get('data', {}) or {}
            google = reviews.get('google_business', {}) or {}
            trustpilot = reviews.get('trustpilot', {}) or {}

            rows.append({
                'Brand': profile['input'].get('brand', ''),
                'Google Listing': google.get('name', ''),
                'Google Rating': google.get('rating'),
                'Google Reviews': google.get('reviews_count'),
                'Address': google.get('address', ''),
                'Phone': google.get('phone', ''),
                'Business Status': google.get('business_status', ''),
                'Maps URL': google.get('maps_url', ''),
                'Trustpilot Score': trustpilot.get('score'),
                'Trustpilot Reviews': trustpilot.get('reviews_count'),
                'Trustpilot URL': trustpilot.get('url', ''),
                'Sample Review': (google.get('recent_reviews') or [{}])[0].get('text', ''),
            })

        return rows

    def _source_rows(self, profiles: List[Dict]) -> List[Dict]:
        """
        Build the data coverage sheet so gaps are visible, not hidden

        Args:
            profiles: Competitor profiles

        Returns:
            List of row dictionaries
        """
        rows = []
        for profile in profiles:
            brand = profile['input'].get('brand', '')

            for key in ('website', 'seo_audit', 'pagespeed', 'rankings', 'ads', 'reviews'):
                result = profile.get(key)
                if not result:
                    continue
                rows.append({
                    'Brand': brand,
                    'Collector': key,
                    'Status': result.get('status', ''),
                    'Source': result.get('source', ''),
                    'Note': result.get('note', ''),
                })

            for platform, result in (profile.get('social') or {}).items():
                rows.append({
                    'Brand': brand,
                    'Collector': f'social:{platform}',
                    'Status': result.get('status', ''),
                    'Source': result.get('source', ''),
                    'Note': result.get('note', ''),
                })

        return rows

    def _add_run_sheet(self, workbook, run_params: Dict, profiles: List[Dict]):
        """
        Add a sheet describing how the run was configured

        Args:
            workbook: openpyxl workbook
            run_params: Run parameters
            profiles: Competitor profiles
        """
        worksheet = workbook.create_sheet('Run Info')

        worksheet['A1'] = 'Competitor Research Report'
        worksheet['A1'].font = Font(bold=True, size=14)

        row = 3
        worksheet[f'A{row}'] = 'Run Parameters'
        worksheet[f'A{row}'].font = Font(bold=True)
        row += 1

        for key, value in run_params.items():
            worksheet[f'A{row}'] = key.replace('_', ' ').title()
            worksheet[f'B{row}'] = ', '.join(value) if isinstance(value, list) else str(value)
            row += 1

        row += 1
        worksheet[f'A{row}'] = 'Competitors Analysed'
        worksheet[f'A{row}'].font = Font(bold=True)
        row += 1
        worksheet[f'A{row}'] = 'Count'
        worksheet[f'B{row}'] = len(profiles)
        row += 1
        worksheet[f'A{row}'] = 'Generated'
        worksheet[f'B{row}'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        worksheet.column_dimensions['A'].width = 28
        worksheet.column_dimensions['B'].width = 70

    def _format_header(self, worksheet):
        """
        Apply the report header style

        Args:
            worksheet: Excel worksheet
        """
        fill = PatternFill(start_color=HEADER_FILL, end_color=HEADER_FILL, fill_type='solid')
        font = Font(bold=True, color='FFFFFF', size=11)

        for cell in worksheet[1]:
            cell.fill = fill
            cell.font = font
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    def _auto_adjust_columns(self, worksheet):
        """
        Size columns to their content, capped so wide text stays readable

        Args:
            worksheet: Excel worksheet
        """
        for column in worksheet.columns:
            longest = 0
            letter = column[0].column_letter

            for cell in column:
                if cell.value is not None:
                    longest = max(longest, len(str(cell.value)))

            worksheet.column_dimensions[letter].width = min(max(longest + 2, 10), 55)

    # ------------------------------------------------------------------
    # JSON
    # ------------------------------------------------------------------
    def export_json(self, profiles: List[Dict], run_params: Dict, filename: str = None) -> str:
        """
        Write the raw research payload as JSON

        Args:
            profiles: Competitor profiles
            run_params: Run parameters
            filename: Optional output filename

        Returns:
            Path to the created file
        """
        filename = filename or self._default_name(run_params, 'json')
        filepath = os.path.join(self.output_dir, filename)

        payload = {
            'generated_at': datetime.now().isoformat(timespec='seconds'),
            'run_params': run_params,
            'competitors': profiles,
        }

        with open(filepath, 'w', encoding='utf-8') as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False, default=str)

        logger.info(f"JSON report written to {filepath}")
        return filepath

    # ------------------------------------------------------------------
    # HTML
    # ------------------------------------------------------------------
    def export_html(self, profiles: List[Dict], run_params: Dict, filename: str = None) -> str:
        """
        Write a standalone HTML dashboard

        Args:
            profiles: Competitor profiles
            run_params: Run parameters
            filename: Optional output filename

        Returns:
            Path to the created file
        """
        filename = filename or self._default_name(run_params, 'html')
        filepath = os.path.join(self.output_dir, filename)

        sections = '\n'.join(self._html_competitor(profile) for profile in profiles)
        generated = datetime.now().strftime('%d %b %Y, %H:%M')
        keywords = ', '.join(run_params.get('keywords', []) or []) or 'none'

        document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Competitor Research Report</title>
<style>
  :root {{ --bg:#f5f6f8; --card:#fff; --ink:#1a1d23; --muted:#5d6470; --line:#e3e6eb; --accent:#1f3864; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:32px 20px; background:var(--bg); color:var(--ink);
         font:15px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif; }}
  .wrap {{ max-width:1180px; margin:0 auto; }}
  h1 {{ font-size:26px; margin:0 0 4px; }}
  h2 {{ font-size:20px; margin:0 0 2px; }}
  h3 {{ font-size:14px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:22px 0 8px; }}
  .sub {{ color:var(--muted); margin-bottom:24px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:22px; margin-bottom:20px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ background:var(--accent); color:#fff; font-weight:600; position:sticky; top:0; }}
  .scroll {{ overflow-x:auto; }}
  .metrics {{ display:flex; flex-wrap:wrap; gap:10px; margin:14px 0 4px; }}
  .metric {{ flex:1 1 150px; background:#f8f9fb; border:1px solid var(--line); border-radius:8px; padding:12px 14px; }}
  .metric .v {{ font-size:22px; font-weight:600; }}
  .metric .k {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }}
  .tag {{ display:inline-block; background:#eef2f9; border:1px solid #d8e0ee; color:#28406b;
          border-radius:999px; padding:3px 10px; font-size:12px; margin:0 6px 6px 0; }}
  .tag.warn {{ background:#fdf2e6; border-color:#f2d9b8; color:#8a5a12; }}
  a {{ color:#1f5fbf; }}
  .muted {{ color:var(--muted); font-size:13px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Competitor Research Report</h1>
  <p class="sub">{len(profiles)} competitors &middot; keywords: {html_lib.escape(keywords)} &middot; generated {generated}</p>
  <div class="card">
    <h2>Head to head</h2>
    <div class="scroll">{self._html_summary_table(profiles)}</div>
  </div>
  {sections}
  <p class="muted">Generated by the competitor research tool. Blank cells mean the source was
  unavailable for that competitor - see the Data Sources sheet in the Excel workbook for the reason.</p>
</div>
</body>
</html>"""

        with open(filepath, 'w', encoding='utf-8') as handle:
            handle.write(document)

        logger.info(f"HTML report written to {filepath}")
        return filepath

    def _html_summary_table(self, profiles: List[Dict]) -> str:
        """
        Render the head-to-head comparison table

        Args:
            profiles: Competitor profiles

        Returns:
            HTML table markup
        """
        columns = [
            ('Brand', 'Brand'), ('Domain', 'Domain'), ('Footprint Score', 'Score'),
            ('Total Followers', 'Followers'), ('Platforms Active', 'Platforms'),
            ('Top 10', 'Kw Top 10'), ('Avg Position', 'Avg Pos'),
            ('Paid Channels', 'Paid Channels'), ('Ads Found', 'Ads'),
            ('Perf Score (mobile)', 'Perf'), ('On-page SEO Score', 'On-page'),
            ('Google Rating', 'GMB'),
        ]

        head = ''.join(f'<th>{html_lib.escape(label)}</th>' for _, label in columns)
        body = ''
        for row in self._summary_rows(profiles):
            cells = ''.join(f'<td>{self._cell(row.get(key))}</td>' for key, _ in columns)
            body += f'<tr>{cells}</tr>'

        return f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'

    def _html_competitor(self, profile: Dict) -> str:
        """
        Render one competitor card

        Args:
            profile: Competitor profile

        Returns:
            HTML markup
        """
        brand = html_lib.escape(profile['input'].get('brand', ''))
        domain = html_lib.escape(profile['input'].get('domain', ''))
        summary = profile.get('summary', {})
        website = profile.get('website', {}).get('data', {}) or {}
        identity = website.get('identity', {}) or {}

        metrics = ''.join(
            f'<div class="metric"><div class="v">{self._cell(value)}</div><div class="k">{label}</div></div>'
            for label, value in [
                ('Footprint score', summary.get('footprint_score')),
                ('Total followers', summary.get('total_followers')),
                ('Keywords top 10', summary.get('keywords_top10')),
                ('Ads found', summary.get('ads_found')),
                ('Perf score', summary.get('performance_score')),
                ('Indexed URLs', summary.get('indexed_urls')),
            ]
        )

        tech = ''.join(f'<span class="tag">{html_lib.escape(t)}</span>' for t in website.get('tech_stack', [])[:12])
        pixels = ''.join(
            f'<span class="tag warn">{html_lib.escape(name)}{" &middot; " + html_lib.escape(str(v)) if v else ""}</span>'
            for name, v in (website.get('marketing_stack') or {}).items()
        )

        social = self._html_social_table(profile)
        rankings = self._html_ranking_table(profile)
        ads = self._html_ads_table(profile)

        return f"""
  <div class="card">
    <h2>{brand}</h2>
    <p class="muted"><a href="https://{domain}" target="_blank" rel="noopener">{domain}</a>
      &middot; {html_lib.escape(identity.get('title', '')[:120])}</p>
    <div class="metrics">{metrics}</div>
    <h3>Tech stack</h3><div>{tech or '<span class="muted">Not detected</span>'}</div>
    <h3>Tracking &amp; ad pixels</h3><div>{pixels or '<span class="muted">None detected</span>'}</div>
    <h3>Social presence</h3><div class="scroll">{social}</div>
    <h3>Keyword rankings</h3><div class="scroll">{rankings}</div>
    <h3>Advertising</h3><div class="scroll">{ads}</div>
  </div>"""

    def _html_social_table(self, profile: Dict) -> str:
        """
        Render a competitor's social table

        Args:
            profile: Competitor profile

        Returns:
            HTML markup
        """
        rows = ''
        for platform, result in (profile.get('social') or {}).items():
            data = result.get('data', {}) or {}
            extra = data.get('extra', {}) or {}
            url = html_lib.escape(data.get('profile_url', ''))
            handle = html_lib.escape(data.get('handle', ''))
            rows += (
                f'<tr><td>{html_lib.escape(platform)}</td>'
                f'<td><a href="{url}" target="_blank" rel="noopener">@{handle}</a></td>'
                f'<td>{self._cell(data.get("followers"))}</td>'
                f'<td>{self._cell(data.get("posts_count"))}</td>'
                f'<td>{self._cell(extra.get("engagement_rate_pct"))}</td>'
                f'<td>{html_lib.escape(result.get("status", ""))}</td></tr>'
            )

        if not rows:
            return '<p class="muted">No social profiles discovered.</p>'

        return (
            '<table><thead><tr><th>Platform</th><th>Handle</th><th>Followers</th>'
            '<th>Posts</th><th>Eng. %</th><th>Data</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
        )

    def _html_ranking_table(self, profile: Dict) -> str:
        """
        Render a competitor's keyword ranking table

        Args:
            profile: Competitor profile

        Returns:
            HTML markup
        """
        entries = profile.get('rankings', {}).get('data') or []
        if not entries:
            return '<p class="muted">No keywords tracked.</p>'

        rows = ''
        for entry in entries:
            position = entry.get('position')
            rows += (
                f'<tr><td>{html_lib.escape(entry.get("keyword", ""))}</td>'
                f'<td>{position if position else "&mdash;"}</td>'
                f'<td>{html_lib.escape(entry.get("status", ""))}</td>'
                f'<td class="muted">{html_lib.escape((entry.get("ranking_url") or "")[:90])}</td></tr>'
            )

        return (
            '<table><thead><tr><th>Keyword</th><th>Position</th><th>Status</th>'
            f'<th>Ranking URL</th></tr></thead><tbody>{rows}</tbody></table>'
        )

    def _html_ads_table(self, profile: Dict) -> str:
        """
        Render a competitor's advertising table

        Args:
            profile: Competitor profile

        Returns:
            HTML markup
        """
        ads_data = profile.get('ads', {}).get('data', {}) or {}
        channels = ads_data.get('active_channels', []) or []
        links = ads_data.get('manual_links', {}) or {}

        channel_tags = ''.join(
            f'<span class="tag warn">{html_lib.escape(c.get("channel", ""))}</span>' for c in channels
        ) or '<span class="muted">No paid channels detected from pixels</span>'

        ads = ads_data.get('ads', []) or []
        if ads:
            rows = ''
            for ad in ads[:15]:
                rows += (
                    f'<tr><td>{html_lib.escape(ad.get("platform", ""))}</td>'
                    f'<td>{html_lib.escape((ad.get("headline") or "")[:90])}</td>'
                    f'<td>{html_lib.escape((ad.get("body") or "")[:180])}</td>'
                    f'<td>{html_lib.escape(str(ad.get("started", "")))}</td></tr>'
                )
            table = (
                '<table><thead><tr><th>Platform</th><th>Headline</th><th>Copy</th>'
                f'<th>Started</th></tr></thead><tbody>{rows}</tbody></table>'
            )
        else:
            table = (
                '<p class="muted">No ad creatives retrieved. Check manually: '
                f'<a href="{html_lib.escape(links.get("meta_ad_library", ""))}" target="_blank" rel="noopener">Meta Ad Library</a> &middot; '
                f'<a href="{html_lib.escape(links.get("google_ads_transparency", ""))}" target="_blank" rel="noopener">Google Ads Transparency</a> &middot; '
                f'<a href="{html_lib.escape(links.get("tiktok_ads_library", ""))}" target="_blank" rel="noopener">TikTok Ad Library</a></p>'
            )

        return f'<div>{channel_tags}</div>{table}'

    def _cell(self, value) -> str:
        """
        Format a value for an HTML table cell

        Args:
            value: Any cell value

        Returns:
            Escaped display string
        """
        if value is None or value == '':
            return '&mdash;'
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        if isinstance(value, int) and not isinstance(value, bool):
            return f'{value:,}'
        return html_lib.escape(str(value))

    def _default_name(self, run_params: Dict, extension: str) -> str:
        """
        Build a default output filename

        Args:
            run_params: Run parameters
            extension: File extension without the dot

        Returns:
            Filename
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        first = (run_params.get('competitors') or ['competitors'])[0]
        safe = ''.join(c if c.isalnum() else '_' for c in str(first))[:30]
        return f'competitor_research_{safe}_{timestamp}.{extension}'
