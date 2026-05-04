"""
Blog scraper — extracts article metadata, content, and structure
from blog posts using newspaper3k with trafilatura fallback.
"""

import re
import time
import requests
from datetime import datetime
from bs4 import BeautifulSoup
from langdetect import detect, DetectorFactory

from utils.tagging import TopicTagger
from utils.chunking import ContentChunker

DetectorFactory.seed = 0

TARGET_BLOGS = [
    {
        "url": "https://en.wikipedia.org/wiki/Machine_learning",
        "fallback_urls": [
            "https://en.wikipedia.org/wiki/Deep_learning",
            "https://en.wikipedia.org/wiki/Artificial_intelligence"
        ]
    },
    {
        "url": "https://www.geeksforgeeks.org/machine-learning/",
        "fallback_urls": [
            "https://en.wikipedia.org/wiki/Artificial_intelligence",
            "https://en.wikipedia.org/wiki/Data_science"
        ]
    },
    {
        "url": "https://arxiv.org/abs/2403.01000",
        "fallback_urls": [
            "https://arxiv.org/abs/2301.00001",
            "https://en.wikipedia.org/wiki/Artificial_intelligence_in_healthcare"
        ]
    },
]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


class BlogScraper:
    def __init__(self):
        self.tagger = TopicTagger()
        self.chunker = ContentChunker()

    def scrape_all(self):
        results = []
        for i, target in enumerate(TARGET_BLOGS):
            print(f"[Blog {i+1}/3] Scraping: {target['url']}")
            result = self._scrape_one(target)
            if result:
                results.append(result)
            time.sleep(1.5)
        return results

    def _scrape_one(self, target):
        url = target["url"]
        fallback_urls = target.get("fallback_urls", [])

        result = self._try_scrape(url)
        if result:
            return result

        for fb_url in fallback_urls:
            print(f"  Fallback to: {fb_url}")
            result = self._try_scrape(fb_url)
            if result:
                return result

        print(f"  All attempts failed for: {url}")
        return self._empty_result(url)

    def _try_scrape(self, url):
        result = self._newspaper_scrape(url)
        if result:
            return result

        result = self._trafilatura_scrape(url)
        if result:
            return result

        result = self._bs4_scrape(url)
        if result:
            return result

        return None

    def _newspaper_scrape(self, url):
        try:
            import newspaper
            article = newspaper.Article(url, language="en", keep_article_html=True)
            article.download()
            article.parse()

            content = article.text or ""
            authors = article.authors or []
            author = ", ".join(authors) if authors else self._extract_author_html(article.html, url)
            published = self._parse_date(article.publish_date)
            title = article.title or ""
            description = article.meta_description or ""

            if len(content) < 200:
                return None

            if not author or not published:
                enriched = self._enrich_metadata(url)
                if enriched:
                    if not author:
                        author = enriched.get("author", author)
                    if not published:
                        published = self._parse_date(enriched.get("date"))

            return self._build_result(url, author, published, title, description, content, "blog")
        except Exception as e:
            print(f"  newspaper3k failed: {e}")
            return None

    def _enrich_metadata(self, url):
        try:
            import trafilatura, json
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                return None
            result = trafilatura.extract(downloaded, output_format="json",
                                         with_metadata=True, include_comments=False)
            if not result:
                return None
            return json.loads(result)
        except Exception:
            return None

    def _trafilatura_scrape(self, url):
        try:
            import trafilatura
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                return None

            result = trafilatura.extract(downloaded, output_format="json",
                                         with_metadata=True, include_comments=False)
            if not result:
                return None

            import json
            data = json.loads(result)
            content = data.get("text", "") or data.get("raw_text", "")
            title = data.get("title", "")
            author = data.get("author", "")
            published_str = data.get("date", "")

            published = None
            if published_str:
                published = self._parse_date(published_str)

            if len(content) < 200:
                return None

            return self._build_result(
                url, author or "", published, title or "",
                data.get("description", ""), content, "blog"
            )
        except Exception as e:
            print(f"  trafilatura failed: {e}")
            return None

    def _bs4_scrape(self, url):
        try:
            headers = {"User-Agent": USER_AGENT}
            resp = requests.get(url, headers=headers, timeout=30)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")

            for selector in ["article", '[role="main"]', "main", ".post-content",
                             ".article-content", ".entry-content", ".content", "#mw-content-text"]:
                article_el = soup.select_one(selector)
                if article_el:
                    soup = article_el
                    break

            for tag in soup.select("script, style, nav, footer, .sidebar, .ad, "
                                   ".advertisement, .comments, .related-posts, "
                                   ".social-share, noscript, .references, .navbox, "
                                   ".mw-editsection, .sisterproject"):
                tag.decompose()

            title_tag = soup.find("title")
            title = title_tag.get_text(strip=True) if title_tag else ""

            content = soup.get_text(separator="\n", strip=True)
            content = re.sub(r'\n{3,}', '\n\n', content)

            if len(content) < 200:
                return None

            author = self._extract_author_html(str(soup), url)
            published = self._extract_date_html(soup, url)
            desc_tag = soup.find("meta", attrs={"name": "description"})
            description = desc_tag.get("content", "") if desc_tag else ""

            return self._build_result(url, author or "", published, title, description, content, "blog")
        except Exception as e:
            print(f"  bs4 fallback failed: {e}")
            return None

    def _build_result(self, url, author, published, title, description, content, source_type):
        from scoring.trust_score import TrustScoreCalculator

        if "wikipedia.org" in url and (not author or "control" in str(author).lower()):
            author = "Wikipedia contributors"
        if "geeksforgeeks.org" in url and not author:
            author = "GeeksforGeeks contributors"
        if author:
            author = re.sub(r'\s*;\s*', ', ', author)
            author = re.sub(r',\s*,', ',', author)
            author = re.sub(r'\s{2,}', ' ', author)
            author = author.strip().strip(',')

        combined_text = f"{title}\n{description}\n{content}"
        try:
            language = detect(combined_text[:1000] if len(combined_text) > 1000 else combined_text)
        except Exception:
            language = "en"

        topic_tags = self.tagger.extract_tags(content, title=title)
        chunks = self.chunker.chunk_text(content)

        region = self._infer_region(url, language)

        source_data = {
            "source_url": url,
            "source_type": source_type,
            "author": author,
            "published_date": published.strftime("%Y-%m-%d") if published else "",
            "language": language,
            "region": region,
            "topic_tags": topic_tags,
            "content_chunks": chunks,
            "citation_count": 0,
            "_extra": {},
        }

        calc = TrustScoreCalculator()
        trust_score = calc.calculate(source_data)
        source_data["trust_score"] = trust_score
        source_data.pop("_extra", None)
        source_data.pop("citation_count", None)

        return source_data

    def _empty_result(self, url):
        return {
            "source_url": url,
            "source_type": "blog",
            "author": "",
            "published_date": "",
            "language": "en",
            "region": "",
            "topic_tags": [],
            "trust_score": 0.05,
            "content_chunks": ["Scraping failed -- content unavailable."],
        }

    def _extract_author_html(self, html, url):
        if not html:
            return ""
        soup = BeautifulSoup(html, "lxml")

        if "wikipedia.org" in url:
            return "Wikipedia contributors"

        for selector in ['meta[name="author"]', '[rel="author"]',
                         '.author-name', '.byline-name', '.entry-author',
                         'a[rel="author"]', '.post-author']:
            el = soup.select_one(selector)
            if el:
                if el.name == "meta":
                    return el.get("content", "")
                return el.get_text(strip=True)
        return ""

    def _extract_date_html(self, soup, url):
        for selector in ['meta[property="article:published_time"]',
                         'meta[name="date"]', 'time[datetime]',
                         '.published-date', '.post-date', '.entry-date']:
            el = soup.select_one(selector)
            if el:
                if el.name == "meta":
                    return self._parse_date(el.get("content", ""))
                if el.get("datetime"):
                    return self._parse_date(el["datetime"])
                return self._parse_date(el.get_text(strip=True))
        return None

    def _parse_date(self, date_val):
        if not date_val:
            return None
        if isinstance(date_val, datetime):
            return date_val
        if isinstance(date_val, str):
            date_val = date_val.strip()
            for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ",
                        "%Y-%m-%dT%H:%M:%S%z", "%B %d, %Y", "%b %d, %Y",
                        "%d %B %Y", "%d %b %Y", "%Y/%m/%d", "%m/%d/%Y", "%Y"):
                try:
                    return datetime.strptime(date_val, fmt)
                except ValueError:
                    continue
            match = re.search(r'(\d{4})-(\d{2})-(\d{2})', date_val)
            if match:
                return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        return None

    def _infer_region(self, url, language):
        try:
            from urllib.parse import urlparse
            hostname = urlparse(url).hostname or ""
            tld = hostname.rsplit(".", 1)[-1] if "." in hostname else ""
            tld_region = {
                "uk": "GB", "de": "DE", "fr": "FR", "jp": "JP",
                "in": "IN", "ca": "CA", "au": "AU", "br": "BR",
            }
            if tld in tld_region:
                return tld_region[tld]
            if tld in ("com", "org", "net", "io", "ai"):
                return "US"
            if language == "en":
                return "US"
        except Exception:
            pass
        return ""
