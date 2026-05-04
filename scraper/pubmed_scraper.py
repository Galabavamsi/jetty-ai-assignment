"""
PubMed scraper — fetches article metadata and abstracts
via the NCBI Entrez E-utilities API.
"""

import time
import requests
from datetime import datetime
from xml.etree import ElementTree

from utils.tagging import TopicTagger
from utils.chunking import ContentChunker

TARGET_QUERIES = [
    "artificial intelligence machine learning healthcare clinical[Title/Abstract] AND 2024[dp]",
]

ENTREZ_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class PubMedScraper:
    def __init__(self):
        self.tagger = TopicTagger()
        self.chunker = ContentChunker()

    def scrape_all(self, max_articles=1):
        results = []
        for query in TARGET_QUERIES:
            print(f"[PubMed] Searching: {query}")
            articles = self._search_and_fetch(query, max_articles)
            results.extend(articles)
            time.sleep(1)
        return results

    def _search_and_fetch(self, query, max_articles):
        try:
            search_url = f"{ENTREZ_BASE}/esearch.fcgi"
            params = {
                "db": "pubmed",
                "term": query,
                "retmax": str(max_articles),
                "retmode": "json",
                "sort": "relevance",
            }
            resp = requests.get(search_url, params=params, timeout=30)
            resp.raise_for_status()
            search_data = resp.json()
            id_list = search_data.get("esearchresult", {}).get("idlist", [])

            if not id_list:
                print("  No results found.")
                return []

            print(f"  Found {len(id_list)} article(s): {id_list}")

            return [self._fetch_article(pid) for pid in id_list]
        except Exception as e:
            print(f"  PubMed search failed: {e}")
            return self._fallback_articles()

    def _fetch_article(self, pmid):
        try:
            fetch_url = f"{ENTREZ_BASE}/efetch.fcgi"
            params = {
                "db": "pubmed",
                "id": pmid,
                "retmode": "xml",
                "rettype": "abstract",
            }
            resp = requests.get(fetch_url, params=params, timeout=30)
            resp.raise_for_status()

            root = ElementTree.fromstring(resp.content)
            article = root.find(".//PubmedArticle")
            if article is None:
                article = root.find(".//PubmedBookArticle")

            return self._parse_article(article, pmid)
        except Exception as e:
            print(f"  Fetch failed for PMID {pmid}: {e}")
            return self._empty_result(pmid)

    def _parse_article(self, article, pmid):
        if article is None:
            return self._empty_result(pmid)

        try:
            art_citation = article.find(".//Article")
            medline = article.find(".//MedlineCitation")

            title = self._get_text(art_citation, ".//ArticleTitle")

            abstract_parts = art_citation.findall(".//AbstractText")
            abstract = " ".join(
                self._get_text(el, ".") or "".join(el.itertext())
                for el in abstract_parts
            ) if abstract_parts else ""

            authors = []
            author_list = art_citation.findall(".//Author")
            for a in author_list:
                last = self._get_text(a, "./LastName")
                fore = self._get_text(a, "./ForeName")
                if last and fore:
                    authors.append(f"{fore} {last}")
                elif last:
                    authors.append(last)
            author_str = ", ".join(authors) if authors else ""

            journal = self._get_text(art_citation, ".//Journal/Title")

            year = self._get_text(art_citation, ".//Journal/JournalIssue/PubDate/Year")
            month = self._get_text(art_citation, ".//Journal/JournalIssue/PubDate/Month") or "01"
            day = self._get_text(art_citation, ".//Journal/JournalIssue/PubDate/Day") or "01"

            pub_date = None
            if year:
                try:
                    month_num = self._month_to_num(month)
                    pub_date = datetime(int(year), month_num, int(day) if day.isdigit() else 1)
                except (ValueError, TypeError):
                    pub_date = datetime(int(year), 1, 1)

            pmid_num = self._get_text(medline, ".//PMID") or pmid
            url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid_num}/"

            mesh_headings = []
            mesh_list = medline.findall(".//MeshHeading") if medline is not None else []
            for m in mesh_list:
                desc = self._get_text(m, "./DescriptorName")
                if desc:
                    mesh_headings.append(desc)

            full_text = f"{title}\n{abstract}\n{' '.join(mesh_headings)}"

            topic_tags = self.tagger.extract_tags(full_text, title=title)
            if not topic_tags:
                topic_tags = ["Healthcare & Medicine"]

            chunks = self.chunker.chunk_text(abstract) if abstract else [title]

            language = "en"

            from scoring.trust_score import TrustScoreCalculator

            source_data = {
                "source_url": url,
                "source_type": "pubmed",
                "author": author_str,
                "published_date": pub_date.strftime("%Y-%m-%d") if pub_date else year or "",
                "language": language,
                "region": "",
                "topic_tags": topic_tags,
                "content_chunks": chunks,
                "citation_count": 0,
                "_extra": {
                    "journal": journal,
                    "pmid": pmid_num,
                    "mesh_headings": mesh_headings,
                },
            }

            calc = TrustScoreCalculator()
            trust_score = calc.calculate(source_data)
            source_data["trust_score"] = trust_score
            source_data["_extra"]["journal"] = journal  # keep journal in _extra
            source_data.pop("_extra", None)
            source_data.pop("citation_count", None)

            return source_data
        except Exception as e:
            print(f"  Parse error for PMID {pmid}: {e}")
            return self._empty_result(pmid)

    def _fallback_articles(self):
        fallback_pmids = ["39098345", "37769856"]
        results = []
        for pmid in fallback_pmids:
            print(f"  Trying fallback PMID: {pmid}")
            result = self._fetch_article(pmid)
            if result:
                results.append(result)
            time.sleep(1)
        return results[:1] if results else [self._empty_result("unknown")]

    @staticmethod
    def _get_text(element, xpath):
        if element is None:
            return ""
        el = element.find(xpath)
        if el is not None:
            text = el.text or ""
            for child in el:
                if child.text:
                    text += " " + child.text
                if child.tail:
                    text += child.tail
            return text.strip()
        return ""

    @staticmethod
    def _month_to_num(month_str):
        mapping = {
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        return mapping.get(month_str.lower()[:3], 1)

    def _empty_result(self, pmid):
        return {
            "source_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "source_type": "pubmed",
            "author": "",
            "published_date": "",
            "language": "en",
            "region": "",
            "topic_tags": [],
            "trust_score": 0.05,
            "content_chunks": ["Article unavailable."],
        }
