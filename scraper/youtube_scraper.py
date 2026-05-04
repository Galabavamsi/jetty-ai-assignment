"""
YouTube scraper — extracts video metadata and transcripts
using youtube-transcript-api and page scraping.
"""

import re
import time
import json
import requests
from datetime import datetime
from bs4 import BeautifulSoup
from langdetect import detect, DetectorFactory

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled

from utils.tagging import TopicTagger
from utils.chunking import ContentChunker

DetectorFactory.seed = 0

TARGET_VIDEOS = [
    {
        "video_id": "aircAruvnKk",
        "title": "But what is a neural network? | Deep learning chapter 1",
        "fallback_id": "IHZwWFHWa-w",
    },
    {
        "video_id": "IHZwWFHWa-w",
        "title": "Gradient descent, how neural networks learn | Deep learning chapter 2",
        "fallback_id": "Ilg3gGewQ5U",
    },
]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


class YouTubeScraper:
    def __init__(self):
        self.tagger = TopicTagger()
        self.chunker = ContentChunker()

    def scrape_all(self):
        results = []
        for i, target in enumerate(TARGET_VIDEOS):
            video_id = target["video_id"]
            print(f"[YouTube {i+1}/2] Scraping: {video_id}")
            result = self._scrape_one(video_id, target)
            if result:
                results.append(result)
            time.sleep(2)
        return results

    def _scrape_one(self, video_id, target):
        result = self._try_scrape(video_id)
        if result and result.get("author", ""):
            return result

        fallback_id = target.get("fallback_id")
        if fallback_id:
            print(f"  Fallback to: {fallback_id}")
            result = self._try_scrape(fallback_id)
            if result:
                return result

        if not result:
            return self._empty_result(video_id)
        return result

    def _try_scrape(self, video_id):
        url = f"https://www.youtube.com/watch?v={video_id}"

        try:
            transcript = self._get_transcript(video_id)
        except Exception as e:
            print(f"  Transcript failed: {e}")
            transcript = ""

        try:
            metadata = self._scrape_metadata(video_id)
        except Exception as e:
            print(f"  Metadata scrape failed: {e}")
            metadata = {}

        channel = metadata.get("channel", "")
        title = metadata.get("title", "")
        description = metadata.get("description", "")
        published_str = metadata.get("published_date", "")
        view_count = metadata.get("view_count", 0)
        like_count = metadata.get("like_count", 0)

        published = self._parse_date(published_str)

        full_text = f"{title}\n{description}\n{transcript}"
        try:
            language = detect(full_text[:1000] if len(full_text) > 1000 else full_text)
        except Exception:
            language = "en"

        topic_tags = self.tagger.extract_tags(full_text, title=title)
        chunks = self.chunker.chunk_text(transcript) if transcript else self.chunker.chunk_text(description)

        region = self._infer_region(language)

        from scoring.trust_score import TrustScoreCalculator

        source_data = {
            "source_url": url,
            "source_type": "youtube",
            "author": channel,
            "published_date": published.strftime("%Y-%m-%d") if published else "",
            "language": language,
            "region": region,
            "topic_tags": topic_tags,
            "content_chunks": chunks,
            "citation_count": 0,
            "_extra": {
                "view_count": view_count,
                "like_count": like_count,
                "video_id": video_id,
            },
        }

        calc = TrustScoreCalculator()
        trust_score = calc.calculate(source_data)
        source_data["trust_score"] = trust_score
        source_data.pop("_extra", None)
        source_data.pop("citation_count", None)

        return source_data

    def _get_transcript(self, video_id):
        try:
            yt = YouTubeTranscriptApi()
            entries = yt.fetch(video_id)
            full_text = " ".join(entry.text for entry in entries)
            return full_text
        except Exception:
            raise

    def _scrape_metadata(self, video_id):
        url = f"https://www.youtube.com/watch?v={video_id}"
        headers = {"User-Agent": USER_AGENT}
        resp = requests.get(url, headers=headers, timeout=30)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")

        metadata = {}

        # Extract from ytInitialData / ytInitialPlayerResponse
        for script in soup.find_all("script"):
            if not script.string:
                continue
            for prefix in ("var ytInitialData = ", "var ytInitialPlayerResponse = ",
                           "window.ytInitialData = ", "window.ytInitialPlayerResponse = "):
                if prefix in script.string:
                    try:
                        idx = script.string.index(prefix) + len(prefix)
                        raw = script.string[idx:].rstrip(";").rstrip()
                        data = json.loads(raw)
                        if "videoDetails" in data:
                            vd = data["videoDetails"]
                            metadata["title"] = vd.get("title", "")
                            metadata["channel"] = vd.get("author", "")
                            metadata["view_count"] = int(vd.get("viewCount", 0))
                        elif "contents" in data:
                            self._extract_from_initial_data(data, metadata)
                        break
                    except (json.JSONDecodeError, KeyError):
                        continue

        # Title
        if not metadata.get("title"):
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text(strip=True)
                title = title.replace(" - YouTube", "").strip()
                metadata["title"] = title

        # Description
        desc_tag = soup.find("meta", attrs={"name": "description"})
        if desc_tag:
            metadata["description"] = desc_tag.get("content", "")

        # Channel
        if not metadata.get("channel"):
            channel_el = soup.select_one("#owner yt-formatted-string, ytd-channel-name yt-formatted-string")
            if channel_el:
                metadata["channel"] = channel_el.get_text(strip=True)

        # Date
        date_el = soup.select_one('meta[itemprop="datePublished"]')
        if date_el:
            metadata["published_date"] = date_el.get("content", "")

        # Views
        if not metadata.get("view_count"):
            view_el = soup.select_one('meta[itemprop="interactionCount"]')
            if view_el:
                try:
                    metadata["view_count"] = int(view_el.get("content", 0))
                except ValueError:
                    pass

        return metadata

    def _extract_from_initial_data(self, data, metadata):
        try:
            contents = data.get("contents", {})
            results = contents.get("twoColumnWatchNextResults", {})
            results_container = results.get("results", {}).get("results", {}).get("contents", [])

            for item in results_container:
                video_primary = item.get("videoPrimaryInfoRenderer", {})
                if video_primary:
                    if not metadata.get("title"):
                        title_run = video_primary.get("title", {}).get("runs", [{}])
                        if title_run:
                            metadata["title"] = title_run[0].get("text", "")
                    if not metadata.get("view_count"):
                        view_str = video_primary.get("viewCount", {}).get("videoViewCountRenderer", {}).get("viewCount", {}).get("simpleText", "")
                        if view_str:
                            metadata["view_count"] = self._parse_view_count(view_str)
                    if not metadata.get("published_date"):
                        date_text = video_primary.get("dateText", {}).get("simpleText", "")
                        metadata["published_date"] = date_text

                video_secondary = item.get("videoSecondaryInfoRenderer", {})
                if video_secondary:
                    if not metadata.get("channel"):
                        owner = video_secondary.get("owner", {}).get("videoOwnerRenderer", {})
                        channel_name = owner.get("title", {}).get("runs", [{}])
                        if channel_name:
                            metadata["channel"] = channel_name[0].get("text", "")
                    if not metadata.get("description"):
                        desc_runs = video_secondary.get("description", {}).get("runs", [])
                        metadata["description"] = " ".join(r.get("text", "") for r in desc_runs)

                if metadata.get("view_count"):
                    like_buttons = item.get("videoPrimaryInfoRenderer", {}).get(
                        "videoActions", {}).get("menuRenderer", {}).get("topLevelButtons", [])
                    for btn in like_buttons:
                        toggle = btn.get("segmentedLikeDislikeButtonRenderer") or btn.get("toggleButtonRenderer", {})
                        accessibility = toggle.get("defaultText", {}).get("accessibility", {}).get("accessibilityData", {}).get("label", "")
                        if accessibility:
                            import re
                            num_match = re.search(r'([\d,.]+)\s*(?:likes|like)', accessibility, re.IGNORECASE)
                            if num_match:
                                metadata["like_count"] = self._parse_view_count(num_match.group(1))
        except Exception:
            pass

    def _parse_view_count(self, view_str):
        if isinstance(view_str, (int, float)):
            return int(view_str)
        if not isinstance(view_str, str):
            return 0
        view_str = view_str.replace(",", "").replace(" ", "").lower()
        match = re.match(r'([\d.]+)\s*([kmbt]?)', view_str)
        if match:
            num = float(match.group(1))
            mult = match.group(2)
            multipliers = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "t": 1_000_000_000_000}
            if mult in multipliers:
                num *= multipliers[mult]
            return int(num)
        try:
            return int(view_str)
        except ValueError:
            return 0

    def _parse_date(self, date_val):
        if not date_val:
            return None
        if isinstance(date_val, datetime):
            return date_val
        if isinstance(date_val, str):
            date_val = date_val.strip()
            for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ",
                        "%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%Y/%m/%d"):
                try:
                    return datetime.strptime(date_val, fmt)
                except ValueError:
                    continue
            match = re.search(r'(\d{4})-(\d{2})-(\d{2})', date_val)
            if match:
                return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        return None

    def _infer_region(self, language):
        lang_region = {"en": "US", "hi": "IN", "es": "ES", "pt": "BR",
                       "fr": "FR", "de": "DE", "ja": "JP", "ko": "KR"}
        return lang_region.get(language, "")

    def _empty_result(self, video_id):
        url = f"https://www.youtube.com/watch?v={video_id}"
        return {
            "source_url": url,
            "source_type": "youtube",
            "author": "",
            "published_date": "",
            "language": "en",
            "region": "",
            "topic_tags": [],
            "trust_score": 0.05,
            "content_chunks": ["Transcript unavailable."],
        }
