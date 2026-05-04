"""
Trust Score Calculator

Computes a credibility score (0—1) for scraped content based on five dimensions:

    Trust Score = f(author_credibility, citation_count, domain_authority,
                    recency, medical_disclaimer_presence)

Each dimension is normalized to [0, 1] and combined via weighted sum.
"""

import math
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

KNOWN_DOMAINS = {
    "government": {
        "nih.gov": 1.0, "cdc.gov": 1.0, "fda.gov": 1.0, "who.int": 1.0,
        "gov.uk": 0.95, "europa.eu": 0.95, "nasa.gov": 0.95, "nsf.gov": 0.95,
        "pubmed.ncbi.nlm.nih.gov": 1.0, "ncbi.nlm.nih.gov": 1.0
    },
    "education": {
        "edu": 0.9, "ac.uk": 0.9, "mit.edu": 0.95, "stanford.edu": 0.95,
        "harvard.edu": 0.95, "ox.ac.uk": 0.95, "cam.ac.uk": 0.95
    },
    "established_media": {
        "bbc.com": 0.85, "bbc.co.uk": 0.85, "nytimes.com": 0.85,
        "theguardian.com": 0.85, "reuters.com": 0.9, "apnews.com": 0.9,
        "nature.com": 0.95, "science.org": 0.95, "scientificamerican.com": 0.9,
        "theatlantic.com": 0.8, "economist.com": 0.8, "wired.com": 0.75,
        "arstechnica.com": 0.8, "techcrunch.com": 0.7, "theverge.com": 0.7,
        "arxiv.org": 0.88, "geeksforgeeks.org": 0.65,
    },
    "known_platforms": {
        "medium.com": 0.65, "dev.to": 0.6, "hashnode.com": 0.6,
        "towardsdatascience.com": 0.65, "freecodecamp.org": 0.7,
        "youtube.com": 0.4, "youtu.be": 0.4, "github.com": 0.7,
        "wikipedia.org": 0.85, "arxiv.org": 0.85,
    }
}

KNOWN_AUTHORS = {
    "andrew ng": 0.95, "geoffrey hinton": 0.95, "yann lecun": 0.95,
    "fei-fei li": 0.95, "demis hassabis": 0.95, "ian goodfellow": 0.9,
    "yoshua bengio": 0.95, "juergen schmidhuber": 0.9, "sam altman": 0.7,
    "elon musk": 0.5, "bill gates": 0.8, "tim berners-lee": 0.9,
    "wikipedia contributors": 0.75, "3blue1brown": 0.80,
    "geeksforgeeks contributors": 0.65,
}

MEDICAL_KEYWORDS = [
    "medical", "medicine", "clinical", "diagnosis", "treatment", "disease",
    "patient", "surgery", "cancer", "diabetes", "therapy", "drug", "vaccine",
    "pharmaceutical", "radiology", "pathology", "symptom", "prescription",
    "dosage", "contraindication", "side effect", "clinical trial", "fda approved",
    "healthcare", "mental health", "cardiology", "neurology", "oncology",
    "pediatrics", "epidemiology", "pandemic", "infection", "immune"
]

MEDICAL_DISCLAIMER_PATTERNS = [
    r"not medical advice",
    r"medical disclaimer",
    r"consult (with )?(a |your )?(doctor|physician|healthcare provider|medical professional)",
    r"for informational purposes only",
    r"does not constitute medical advice",
    r"seek (the )?advice of (a |your )?(doctor|physician|healthcare provider)",
    r"not intended to be a substitute for professional medical advice",
    r"educational purposes only",
]


class TrustScoreCalculator:
    def __init__(self, weights=None):
        self.weights = weights or {
            "author_credibility": 0.20,
            "citation_count": 0.15,
            "domain_authority": 0.20,
            "recency": 0.15,
            "medical_disclaimer_presence": 0.30,
        }

    def calculate(self, source_data):
        author = source_data.get("author", "")
        source_type = source_data.get("source_type", "blog")
        source_url = source_data.get("source_url", "")
        published_date = source_data.get("published_date", "")
        content = " ".join(source_data.get("content_chunks", []))
        topic_tags = source_data.get("topic_tags", [])
        citation_count = source_data.get("citation_count", 0)
        extra = source_data.get("_extra", {})

        scores = {}
        scores["author_credibility"] = self._author_credibility(author, source_type)
        scores["citation_count"] = self._citation_score(citation_count, source_type, extra)
        scores["domain_authority"] = self._domain_authority(source_url)
        scores["recency"] = self._recency(published_date)
        scores["medical_disclaimer_presence"] = self._medical_disclaimer(
            content, topic_tags, source_url
        )

        weighted_sum = sum(self.weights[k] * scores[k] for k in self.weights)
        return round(min(max(weighted_sum, 0.0), 1.0), 4)

    def detailed_scores(self, source_data):
        author = source_data.get("author", "")
        source_type = source_data.get("source_type", "blog")
        source_url = source_data.get("source_url", "")
        published_date = source_data.get("published_date", "")
        content = " ".join(source_data.get("content_chunks", []))
        topic_tags = source_data.get("topic_tags", [])
        citation_count = source_data.get("citation_count", 0)
        extra = source_data.get("_extra", {})

        scores = {}
        scores["author_credibility"] = self._author_credibility(author, source_type)
        scores["citation_count"] = self._citation_score(citation_count, source_type, extra)
        scores["domain_authority"] = self._domain_authority(source_url)
        scores["recency"] = self._recency(published_date)
        scores["medical_disclaimer_presence"] = self._medical_disclaimer(
            content, topic_tags, source_url
        )

        weighted = {k: round(self.weights[k] * v, 4) for k, v in scores.items()}
        total = round(sum(weighted.values()), 4)

        return {
            "components": scores,
            "weighted_components": weighted,
            "weights": self.weights,
            "total_score": total,
        }

    # ── author credibility ──────────────────────────────────────────────
    def _author_credibility(self, author, source_type):
        if not author or author.strip().lower() in ("unknown", "n/a", "anonymous"):
            return 0.15

        author_lower = author.strip().lower()

        for known, score in KNOWN_AUTHORS.items():
            if known in author_lower:
                return score

        if source_type == "pubmed":
            return 0.75

        org_indicators = ["university", "institute", "hospital", "research center",
                          "college", "laboratory", "clinic", "foundation", "organization"]
        if any(org in author_lower for org in org_indicators):
            return 0.65

        return 0.40

    # ── citation score ───────────────────────────────────────────────────
    def _citation_score(self, citation_count, source_type, extra):
        if citation_count is None:
            citation_count = 0

        if source_type == "pubmed":
            return min(math.log(citation_count + 1) / math.log(100 + 1), 1.0)

        if source_type == "youtube":
            views = extra.get("view_count", 0) or 0
            likes = extra.get("like_count", 0) or 0
            engagement = views + likes * 10
            return min(math.log(engagement + 1) / math.log(1000000 + 1), 1.0)

        return 0.3

    # ── domain authority ─────────────────────────────────────────────────
    def _domain_authority(self, source_url):
        if not source_url:
            return 0.20

        try:
            parsed = urlparse(source_url)
            hostname = parsed.hostname or parsed.netloc or ""
            hostname = hostname.lower().lstrip("www.")
        except Exception:
            return 0.20

        for category, domains in KNOWN_DOMAINS.items():
            for known_domain, score in domains.items():
                if known_domain == "edu" or known_domain == "ac.uk":
                    if hostname.endswith(known_domain):
                        return score
                elif hostname == known_domain or hostname.endswith("." + known_domain):
                    return score

        return 0.25

    # ── recency ──────────────────────────────────────────────────────────
    def _recency(self, published_date):
        if not published_date:
            return 0.30

        try:
            if isinstance(published_date, str):
                for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ",
                            "%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%Y", "%Y-%m"):
                    try:
                        parsed = datetime.strptime(published_date.strip(), fmt)
                        break
                    except ValueError:
                        continue
                else:
                    date_match = re.search(r'(\d{4})', str(published_date))
                    if date_match:
                        parsed = datetime(int(date_match.group(1)), 1, 1)
                    else:
                        return 0.30
            else:
                parsed = published_date

            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)

            now = datetime.now(timezone.utc)
            age_days = (now - parsed).days

            if age_days < 0:
                return 1.0
            elif age_days <= 180:
                return 1.0
            elif age_days <= 365:
                return 0.90
            elif age_days <= 730:
                return 0.70
            elif age_days <= 1825:
                return 0.40
            else:
                return 0.10
        except Exception:
            return 0.30

    # ── medical disclaimer ───────────────────────────────────────────────
    def _medical_disclaimer(self, content, topic_tags, source_url):
        is_medical = self._is_medical_content(content, topic_tags, source_url)
        if not is_medical:
            return 1.0

        if not content:
            return 0.10

        content_lower = content.lower()
        for pattern in MEDICAL_DISCLAIMER_PATTERNS:
            if re.search(pattern, content_lower):
                return 1.0

        try:
            parsed = urlparse(source_url or "")
            hostname = (parsed.hostname or "").lower()
            high_trust_domains = ["nih.gov", "cdc.gov", "fda.gov", "who.int", "pubmed"]
            if any(d in hostname for d in high_trust_domains):
                return 1.0
            academic_patterns = [".edu", "arxiv.org", "nature.com", "science.org",
                                 "springer.com", "wiley.com", "ieee.org", "acm.org"]
            if any(p in hostname for p in academic_patterns):
                return 0.85
        except Exception:
            pass

        return 0.05

    def _is_medical_content(self, content, topic_tags, source_url):
        if "Healthcare & Medicine" in topic_tags:
            return True

        if not content:
            return False

        content_lower = content.lower()
        medical_hits = 0
        for kw in MEDICAL_KEYWORDS:
            if kw in content_lower:
                medical_hits += 1
        return medical_hits >= 3
