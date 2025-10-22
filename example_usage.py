#!/usr/bin/env python3
"""
Example usage of the Lead Generator as a Python module
"""
from lead_generator import LeadGenerator

def example_basic_search():
    """Example: Basic lead generation"""
    print("Example 1: Basic Search")
    print("-" * 60)

    generator = LeadGenerator()

    output_file = generator.generate_leads(
        keywords=["coffee shop"],
        location="San Francisco, CA",
        radius=3000,
        scrape_websites=True,
        find_linkedin=True
    )

    print(f"Results saved to: {output_file}")


def example_multiple_keywords():
    """Example: Search multiple keywords"""
    print("\nExample 2: Multiple Keywords")
    print("-" * 60)

    generator = LeadGenerator()

    output_file = generator.generate_leads(
        keywords=["dentist", "orthodontist", "oral surgeon"],
        location="Austin, TX",
        radius=5000,
        scrape_websites=True,
        find_linkedin=True,
        output_filename="austin_dental_professionals.xlsx"
    )

    print(f"Results saved to: {output_file}")


def example_quick_search():
    """Example: Quick search without website scraping"""
    print("\nExample 3: Quick Search (No Scraping)")
    print("-" * 60)

    generator = LeadGenerator()

    output_file = generator.generate_leads(
        keywords=["restaurant"],
        location="Miami, FL",
        radius=2000,
        scrape_websites=False,  # Skip website scraping for speed
        find_linkedin=False,    # Skip LinkedIn search for speed
        output_filename="miami_restaurants_quick.xlsx"
    )

    print(f"Results saved to: {output_file}")


def main():
    """Run examples"""
    print("=" * 60)
    print("Lead Generator - Python Module Usage Examples")
    print("=" * 60)

    # Uncomment the example you want to run:

    # Example 1: Basic search
    # example_basic_search()

    # Example 2: Multiple keywords
    # example_multiple_keywords()

    # Example 3: Quick search without scraping
    # example_quick_search()

    print("\nUncomment the example you want to run in this file.")


if __name__ == "__main__":
    main()
