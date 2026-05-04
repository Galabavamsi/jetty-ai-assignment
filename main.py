"""
Multi-Source Scraper & Trust Scoring Pipeline

Scrapes 3 blog posts, 2 YouTube videos, and 1 PubMed article;
applies topic tagging, content chunking, and trust scoring;
outputs a unified structured JSON file.
"""

import json
import os
import sys

from scraper.blog_scraper import BlogScraper
from scraper.youtube_scraper import YouTubeScraper
from scraper.pubmed_scraper import PubMedScraper


OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "scraped_data.json")


def main():
    print("=" * 60)
    print("  Multi-Source Scraper & Trust Scoring Pipeline")
    print("=" * 60)

    all_data = []

    # -- Blogs --
    print("\n-- Scraping Blog Posts (3) --")
    blog_scraper = BlogScraper()
    blogs = blog_scraper.scrape_all()
    all_data.extend(blogs)
    print(f"  OK  Scraped {len(blogs)} blog post(s)")

    # -- YouTube --
    print("\n-- Scraping YouTube Videos (2) --")
    yt_scraper = YouTubeScraper()
    videos = yt_scraper.scrape_all()
    all_data.extend(videos)
    print(f"  OK  Scraped {len(videos)} YouTube video(s)")

    # -- PubMed --
    print("\n-- Scraping PubMed Articles (1) --")
    pm_scraper = PubMedScraper()
    articles = pm_scraper.scrape_all(max_articles=1)
    all_data.extend(articles)
    print(f"  OK  Scraped {len(articles)} PubMed article(s)")

    # -- Output --
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, indent=2, ensure_ascii=False)

    print(f"\n{'=' * 60}")
    print(f"  Output saved to: {OUTPUT_FILE}")
    print(f"  Total sources: {len(all_data)}")
    print(f"{'=' * 60}")

    # -- Summary --
    print("\n-- Trust Score Summary --")
    for item in all_data:
        print(f"  [{item['source_type']:6s}] {item['trust_score']:.4f}  {item['source_url']}")


if __name__ == "__main__":
    main()
