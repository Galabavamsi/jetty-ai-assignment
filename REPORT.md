# Multi-Source Data Scraping & Trust Scoring — Technical Report

---

## 1. Scraping Strategy

The pipeline collects structured data from three distinct source types — blogs, YouTube, and PubMed — each requiring a specialized approach.

### Blog Scraping
Blogs are the most heterogeneous source. The scraper uses a **three-tier fallback chain**:

1. **Newspaper3k** — Performs best on standard article pages. It uses NLP-based heuristics to identify the main body, author byline, publish date, and generates a summary with keyword extraction.
2. **Trafilatura** — A robust, actively maintained library optimized for news and blog articles. Handles edge cases like misformatted HTML better than newspaper3k.
3. **BeautifulSoup** — A manual fallback using CSS selector heuristics (`<article>`, `[role="main"]`, `.entry-content`, `.post-content`) with aggressive ad/nav removal.

Each tier filters out navigation, sidebars, ads, comments, and social widgets before extracting text content.

### YouTube Scraping
YouTube presents two challenges: metadata and transcripts.

- **Metadata** is extracted from the `ytInitialData` / `ytInitialPlayerResponse` JSON object embedded in every watch page. This provides structured access to video title, channel name, view count, publish date, and description. When the JSON parse fails, the scraper falls back to Schema.org `meta` tags (`itemprop`).
- **Transcripts** use the `youtube-transcript-api` library, which calls YouTube's internal timedtext API. It prioritizes manually created English transcripts, then auto-generated ones.

### PubMed Scraping
PubMed is accessed exclusively through the **NCBI E-utilities API**, which returns structured XML:

1. `esearch` — Searches by query string, returns ranked PMID list.
2. `efetch` — Fetches full article metadata as XML: title, abstract, authors (with affiliations), journal, MeSH headings, and publication date (Year/Month/Day).

XML parsing via `ElementTree` handles the PubMed DTD structure robustly.

---

## 2. Topic Tagging Method

The topic tagger uses a **curated keyword dictionary** approach. The system maintains 15 topic categories, each containing 10–25 seed keywords selected for high semantic precision.

**Algorithm:**
1. Combine the article title (weighted 2x) with the full body text.
2. For each topic category, compile its keywords into a case-insensitive regex with word boundaries.
3. Count occurrences of each keyword family in the combined text.
4. Return the top N topics (default 5) that meet the minimum match threshold.

**Topic Categories:**
AI & ML, Data Science, Healthcare & Medicine, Technology, Programming, Cybersecurity, Cloud Computing, Blockchain & Web3, Robotics & IoT, Science, Ethics & Policy, Business, Design, Mobile Development, Education, Environment.

This keyword-based approach balances simplicity with effectiveness. It produces stable, explainable tags without requiring pre-trained embedding models or GPU resources.

---

## 3. Trust Score Design

### Formula

```
Trust Score = 0.20 × author_credibility
            + 0.15 × citation_count
            + 0.20 × domain_authority
            + 0.15 × recency
            + 0.30 × medical_disclaimer_presence
```

The score ranges from **0 (completely unreliable) to 1 (highly trustworthy)**.

### Component Breakdown

#### Author Credibility (weight: 0.20)
Evaluates whether the author is verifiable and reputable:
- Pre-defined known-expert database (AI researchers, scientists) → 0.90—0.95
- PubMed authors (peer-reviewed context implies credibility) → 0.75
- Organizational/institutional authors → 0.65
- Generic usernames with no verifiable identity → 0.40
- Missing or anonymous → 0.15

#### Citation Count (weight: 0.15)
Proxies for external validation:
- **PubMed**: `min(log(citations + 1) / log(101), 1.0)` — log-normalized to avoid domination by highly-cited papers
- **YouTube**: normalized engagement = `min(log(views + likes×10 + 1) / log(1,000,001), 1.0)`
- **Blogs**: flat 0.30 (citation data unavailable without external APIs)

#### Domain Authority (weight: 0.20)
Evaluates the publisher's reputation:
- Government health agencies (`nih.gov`, `cdc.gov`) → 1.0
- Educational institutions (`.edu`) → 0.90—0.95
- Major journals (`nature.com`, `science.org`) → 0.95
- Established media → 0.70—0.85
- Known platforms (`medium.com`) → 0.60—0.65
- Unknown domains → 0.25

#### Recency (weight: 0.15)
Information freshness matters, especially for medical/tech content:
- ≤6 months → 1.0
- 6—12 months → 0.90
- 1—2 years → 0.70
- 2—5 years → 0.40
- >5 years → 0.10
- Missing date → 0.30

#### Medical Disclaimer (weight: 0.30)
The highest-weight factor, reflecting the risk of medical misinformation:
- Non-medical content → 1.0 (no penalty)
- Medical content with documented disclaimer → 1.0
- Medical content on trusted domains → 1.0
- Medical content without disclaimer → **0.05** (severe penalty)

This binary penalty ensures that sources making health claims without standard legal/ethical disclaimers are flagged as unreliable.

### Edge Cases
| Scenario | Resolution |
|---|---|
| Author missing | Default credibility = 0.15 |
| Date missing | Recency defaults to 0.30 |
| Multiple authors | Uses average credibility of all authors (string match against known DB) |
| Non-English content | Language auto-detected; trust scoring is language-agnostic |
| Empty content | All components default to minimum, score ≈ 0.05 |
| Network timeout | Empty result with explicit trust_score = 0.05, not missing |

### Abuse Prevention
1. **Fake Author Names**: Cross-checked against known-author dictionary; generic names receive low baseline; institutional affiliations raise credibility only when detected in the author field.
2. **SEO Spam Blogs**: Low domain authority score (0.25) penalizes unknown/low-reputation sites regardless of content quality claims.
3. **Misleading Medical Content**: The 0.05 penalty for undislaimed medical content makes it infeasible to score well while making health claims without standard disclaimers.
4. **Citation Gaming**: Log normalization prevents massive citation counts from dominating the score; YouTube engagement uses logarithmic scaling.
5. **Date Manipulation**: Only structured metadata is trusted; no JS-injected dates. Missing dates score lower than any valid date.
6. **Rate-Limited Scraping**: Intentional delays (1—2s) prevent triggering anti-bot measures and respect server load.

---

## 4. Output Format

The pipeline produces a single JSON file (`output/scraped_data.json`) containing an array of objects:

```json
[
  {
    "source_url": "https://...",
    "source_type": "blog",
    "author": "Jane Doe",
    "published_date": "2024-06-15",
    "language": "en",
    "region": "US",
    "topic_tags": ["AI & Machine Learning", "Healthcare & Medicine"],
    "trust_score": 0.6850,
    "content_chunks": ["Paragraph 1...", "Paragraph 2..."]
  }
]
```

All six sources (3 blogs + 2 YouTube + 1 PubMed) are included in a single array, with consistent schema across source types.

---

## 5. Limitations & Future Work

- **Semantic tagging**: Keyword matching lacks semantic understanding. Future: use sentence-transformers for embedding-based topic classification.
- **Citation tracking**: Blog/YouTube "citation counts" are proxied by domain authority. Future: integrate Google Scholar, CrossRef APIs.
- **YouTube metadata**: Depends on YouTube's page JSON structure, which may change without notice.
- **Region detection**: Heuristic only; would benefit from IP geolocation or author affiliation parsing.
- **Medical content detection**: Keyword-based; could miss novel medical terminology or deliberately obfuscated claims.
