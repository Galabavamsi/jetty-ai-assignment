# Multi-Source Scraper & Trust Scoring Pipeline

Scrapes structured content from **3 blog posts**, **2 YouTube videos**, and **1 PubMed article**, then evaluates each source using a multi-factor trust scoring algorithm.

---

## Architecture Overview

```mermaid
flowchart TB
    A[main.py] --> B[Blog Scraper]
    A --> C[YouTube Scraper]
    A --> D[PubMed Scraper]

    B --> B1[newspaper3k]
    B --> B2[trafilatura]
    B --> B3[BeautifulSoup]

    C --> C1[Transcript API]
    C --> C2[Page Metadata Parser]

    D --> D1[NCBI E-utilities]
    D --> D2[XML Parser]

    B --> E[Topic Tagger]
    C --> E
    D --> E

    B --> F[Content Chunker]
    C --> F
    D --> F

    B --> G[Trust Score Calculator]
    C --> G
    D --> G

    G --> H[scraped_data.json]
```

## Project Structure

```
project/
├── main.py                     # Orchestrator — runs all scrapers, outputs JSON
├── scraper/
│   ├── __init__.py
│   ├── blog_scraper.py         # Blog scraper (newspaper3k → trafilatura → BS4)
│   ├── youtube_scraper.py      # YouTube transcript & metadata scraper
│   └── pubmed_scraper.py       # PubMed NCBI Entrez API scraper
├── scoring/
│   ├── __init__.py
│   └── trust_score.py          # Trust Score calculator (0—1)
├── utils/
│   ├── __init__.py
│   ├── tagging.py              # Keyword-based topic tagger (15 categories)
│   └── chunking.py             # Paragraph/sentence content chunker
├── output/
│   └── scraped_data.json       # Generated output (all 6 sources)
├── requirements.txt
├── README.md
└── REPORT.md
```

---

## Data Flow

```mermaid
flowchart LR
    subgraph Sources
        S1[Wikipedia]
        S2[GeeksforGeeks]
        S3[arXiv]
        S4[YouTube #1]
        S5[YouTube #2]
        S6[PubMed]
    end

    subgraph Extraction
        E1[Metadata Extraction]
        E2[Content Extraction]
        E3[Language Detection]
        E4[Region Inference]
    end

    subgraph Processing
        P1[Topic Tagging]
        P2[Content Chunking]
    end

    subgraph Scoring
        T1[Author Credibility]
        T2[Citation Count]
        T3[Domain Authority]
        T4[Recency]
        T5[Medical Disclaimer]
    end

    S1 & S2 & S3 --> E1 & E2
    S4 & S5 --> E1 & E2
    S6 --> E1 & E2

    E1 & E2 --> E3 & E4 --> P1 & P2 --> T1 & T2 & T3 & T4 & T5 --> O[Output JSON]
```

---

## Tools & Libraries

| Library | Purpose |
|---|---|
| `newspaper3k` | Primary blog/article extraction (metadata, NLP, summary) |
| `trafilatura` | Fallback article extraction with metadata |
| `beautifulsoup4` + `lxml` | HTML parsing and fallback scraping |
| `requests` | HTTP requests for all scrapers |
| `youtube-transcript-api` | Fetch YouTube video transcripts |
| `langdetect` | Automatic language detection |
| `lxml` | Fast XML/HTML parser |

---

## Scraping Approach

### Blog Scraper (3 posts)

```mermaid
flowchart TD
    A[URL Input] --> B{newspaper3k}
    B -->|Success + content >= 200 chars| C[Enrich with trafilatura metadata]
    C --> D[Build Result]
    B -->|Fail / Short content| E{trafilatura}
    E -->|Success + content >= 200 chars| D
    E -->|Fail| F{BeautifulSoup}
    F -->|Success + content >= 200 chars| D
    F -->|Fail| G[Try Fallback URL]
    G --> B
    D --> H[Apply Tags + Chunking + Trust Score]
```

**Scraped Blogs:**
| # | URL | Type | Description |
|---|---|---|---|
| 1 | Wikipedia - Machine Learning | Encyclopedia | Comprehensive ML overview |
| 2 | GeeksforGeeks - Machine Learning | Tutorial | ML tutorial & guide |
| 3 | arXiv - Measurement Error Models | Research | Academic statistics paper |

### YouTube Scraper (2 videos)

```mermaid
flowchart TD
    A[Video ID] --> B{Transcript API}
    B -->|Success| C[Parse Transcript Text]
    B -->|Fail| D[Use Fallback Video ID]
    D --> B

    E[Watch Page] --> F[Parse ytInitialData JSON]
    F --> G[Extract Channel, Title, Date, Views]

    C & G --> H[Build Result]
```

**Scraped Videos:**
| # | Video ID | Channel | Title |
|---|---|---|---|
| 1 | `aircAruvnKk` | 3Blue1Brown | But what is a neural network? |
| 2 | `IHZwWFHWa-w` | 3Blue1Brown | Gradient descent, how neural networks learn |

### PubMed Scraper (1 article)

```mermaid
flowchart TD
    A[Search Query] --> B[NCBI esearch API]
    B --> C[Get PMID List]
    C --> D[NCBI efetch API]
    D --> E[Parse XML]
    E --> F[Extract: Title, Authors, Journal, Abstract, MeSH, Date]
    F --> G[Build Result]
```

**Scraped Article:**
| PMID | Title | Journal | Year |
|---|---|---|---|
| 38814164 | Deep learning in medicine: advancing healthcare | (varies) | 2024 |

---

## Trust Score Design

```mermaid
flowchart LR
    subgraph "Trust Score = Σ(weight × component)"
        A[Author Credibility<br/>weight: 0.20]
        B[Citation Count<br/>weight: 0.15]
        C[Domain Authority<br/>weight: 0.20]
        D[Recency<br/>weight: 0.15]
        E[Medical Disclaimer<br/>weight: 0.30]
    end

    A & B & C & D & E --> F[Weighted Sum]
    F --> G[Final Score: 0.00 — 1.00]
```

### Component Details

| Component | Weight | Logic |
|---|---|---|
| `author_credibility` | 0.20 | Known author DB (0.95) → institutional (0.75) → platform (0.65) → generic (0.40) → anonymous (0.15) |
| `citation_count` | 0.15 | PubMed: log-normalized citations; YouTube: views+likes; Blogs: flat 0.30 |
| `domain_authority` | 0.20 | .gov/.nih (1.0) → .edu (0.90) → journals (0.85–0.95) → platforms (0.60–0.85) → unknown (0.25) |
| `recency` | 0.15 | <6mo: 1.0 → <1yr: 0.90 → <2yr: 0.70 → <5yr: 0.40 → >5yr: 0.10 |
| `medical_disclaimer` | 0.30 | Non-medical: 1.0; Medical + disclaimer/.gov/.edu: 1.0/0.85; Medical, no disclaimer: 0.05 |

---

## Results

### Trust Score Summary

| # | Source | Type | Trust Score | Author | Date | Tags |
|---|---|---|---|---|---|---|
| 1 | Wikipedia ML | blog | **0.3950** | Wikipedia contributors | 2003-05-25 | AI & ML, Education, Science |
| 2 | GeeksforGeeks ML | blog | **0.7100** | GeeksforGeeks contributors | 2024-06-11 | AI & ML, Education, Data Science |
| 3 | arXiv preprint | blog | **0.6160** | Chen, Ruohui et al. | 2024-03-01 | Science, Healthcare, Data Science |
| 4 | 3Blue1Brown NN | youtube | **0.7050** | 3Blue1Brown | 2017-10-05 | AI & ML, Education, Science |
| 5 | 3Blue1Brown GD | youtube | **0.7050** | 3Blue1Brown | 2017-10-16 | AI & ML, Programming, Education |
| 6 | PubMed AI/Healthcare | pubmed | **0.7550** | Wei, Deng, Sun et al. | 2024-06-20 | Healthcare, AI & ML, Science |

### Score Distribution

```mermaid
xychart-beta
    title "Trust Score Distribution"
    x-axis ["Wikipedia", "GeeksforGeeks", "arXiv", "3B1B NN", "3B1B GD", "PubMed"]
    y-axis "Score" 0 --> 0.8
    bar [0.395, 0.710, 0.616, 0.705, 0.705, 0.755]
```

### Key Observations

- **PubMed** scores highest (0.755) — peer-reviewed, established journal, recent, multiple authors with affiliations
- **GeeksforGeeks & 3Blue1Brown** score similarly (0.705–0.710) — known educational sources with clear authorship
- **arXiv** scores moderate (0.616) — academic preprint server, recent, but lacks peer review
- **Wikipedia** scores lowest (0.395) — community authorship, old publication date (2003), but high domain authority

---

## Edge Cases Handled

| Scenario | Resolution |
|---|---|
| Missing Author | Default credibility = 0.15 |
| Missing Date | Recency defaults to 0.30 |
| Multiple Authors | Uses average credibility (string match against known DB) |
| Non-English Content | `langdetect` auto-detects language |
| Missing Transcript | Falls back to video description for chunking |
| Empty/Malformed Content | Returns empty result with `trust_score = 0.05` |
| Network Failures | Graceful fallback chain (3 tiers + fallback URLs) |
| Wikipedia Anonymous | Treated as "Wikipedia contributors" with 0.75 credibility |
| Medical Content Detection | Keyword-based; academic domains get 0.85 partial exemption |

## Abuse Prevention

| Attack Vector | Mitigation |
|---|---|
| **Fake Authors** | Cross-check against known-author DB; penalize anonymous/generic names |
| **SEO Spam Blogs** | Domain authority scoring penalizes low-reputation domains (0.25) |
| **Misleading Medical Content** | Heavy penalty (0.05) for medical topics without disclaimer |
| **Citation Gaming** | Log normalization prevents massive counts from dominating score |
| **Date Manipulation** | Only structured metadata trusted; missing dates score 0.30 |
| **Transcript Tampering** | YouTube transcripts fetched via official API |
| **Bot Scraping** | 1—2s delays between requests; proper User-Agent headers |

---

## How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the pipeline
python main.py
```

**Output:** `output/scraped_data.json` — contains all 6 sources in structured JSON format.

---

## Limitations

- **Blog scraping** depends on `newspaper3k` which may fail on JS-heavy or paywalled pages.
- **YouTube** scraping relies on page-embedded JSON which YouTube may change; transcript API may fail for geo-restricted videos.
- **PubMed** requires internet and is subject to NCBI rate limits (3 req/s without API key).
- **Language detection** uses `langdetect` which struggles with very short texts.
- **Region inference** is heuristic (domain TLD + language), not always reliable.
- **Topic tagging** is keyword-based and misses semantic relationships (no embeddings).
- **Trust scores** are rule-based approximations, not ML-driven.
