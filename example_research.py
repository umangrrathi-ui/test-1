#!/usr/bin/env python3
"""
Example usage of the Competitor Research tool as a Python module
"""
from competitor_research import CompetitorResearcher
from research.social import COLLECTORS
from research.website import WebsiteFootprintCollector


def example_full_research():
    """Example: Full research on two competitors"""
    print("Example 1: Full Research")
    print("-" * 60)

    researcher = CompetitorResearcher(
        keywords=["crm software", "sales pipeline tool"],
        location="London, UK"
    )

    profiles = researcher.research(["hubspot.com", "zoho.com"])

    for profile in profiles:
        summary = profile['summary']
        print(f"{profile['input']['brand']}: score {summary['footprint_score']}, "
              f"{summary['total_followers'] or 0:,} followers, "
              f"{summary['keywords_top10']} keywords in top 10")

    files = researcher.export(
        profiles,
        {'competitors': ['hubspot.com', 'zoho.com'], 'keywords': ['crm software']},
        formats=['xlsx', 'html']
    )
    print(f"Reports: {files}")


def example_social_only():
    """Example: Social profiles only, skipping the slower collectors"""
    print("\nExample 2: Social Only")
    print("-" * 60)

    researcher = CompetitorResearcher(platforms=['instagram', 'tiktok', 'youtube'])
    profiles = researcher.research(
        ["gymshark.com"],
        skip=['rankings', 'pagespeed', 'ads', 'reviews']
    )

    for platform, result in profiles[0]['social'].items():
        data = result['data']
        print(f"{platform:<12} @{data['handle']:<20} {data['followers'] or 'n/a'} "
              f"({result['status']})")


def example_single_collector():
    """Example: Use one collector on its own"""
    print("\nExample 3: Website Footprint Only")
    print("-" * 60)

    result = WebsiteFootprintCollector().collect("shopify.com")
    data = result['data']

    print(f"Tech stack: {', '.join(data.get('tech_stack', []))}")
    print(f"Ad pixels:  {', '.join(data.get('marketing_stack', {}))}")
    print(f"Socials:    {', '.join(data.get('social_profiles', {}))}")


def example_one_platform():
    """Example: Check a single social account"""
    print("\nExample 4: One Platform")
    print("-" * 60)

    result = COLLECTORS['tiktok']().collect("gymshark")
    data = result['data']

    print(f"{data['name']}: {data['followers']} followers, {data['posts_count']} videos")
    if result['note']:
        print(f"Note: {result['note']}")


def main():
    """Run examples"""
    print("=" * 60)
    print("Competitor Research - Python Module Usage Examples")
    print("=" * 60)

    # Uncomment the example you want to run:

    # example_full_research()
    # example_social_only()
    # example_single_collector()
    # example_one_platform()

    print("\nUncomment the example you want to run in this file.")


if __name__ == "__main__":
    main()
