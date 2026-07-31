"""Rating supplement channels that are not primary structured scrapers."""
from __future__ import annotations

from dataclasses import dataclass
import re
import urllib.parse
from typing import Any, Optional

from loguru import logger

from src.scrapers.advanced_base import AlbumMetadata

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None


@dataclass
class AOTYHit:
    url: str
    critic_score: float = 0.0
    critic_count: int = 0
    user_score: float = 0.0
    user_count: int = 0


class AOTYRatingSupplement:
    """Read AOTY public text pages through a reader fallback.

    Direct AOTY pages currently present Cloudflare challenges to normal HTTP
    clients. The Jina Reader route gives us an auditable text representation of
    public pages without changing how we store source links.
    """

    base_url = "https://www.albumoftheyear.org"
    reader_prefix = "https://r.jina.ai/http://"

    def __init__(self, *, max_year_pages: int = 6):
        self.max_year_pages = max_year_pages
        self._page_cache: dict[str, str] = {}

    async def apply(self, album: AlbumMetadata) -> bool:
        if not httpx or not album.title:
            return False

        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                hit = await self._discover_album(client, album)
                if not hit:
                    return False
                changed = self._apply_hit(album, hit)
                detail_text = await self._reader_get(client, hit.url)
                changed = self._apply_reviews(album, detail_text, hit.url) or changed
                if changed:
                    album.source_evidence.append({
                        "field": "rating",
                        "source": "AOTY",
                        "note": "public reader fallback",
                        "location": "评分参考",
                        "url": hit.url,
                    })
                return changed
        except Exception as exc:
            logger.debug(f"[AOTY] supplement failed for {album.artist} - {album.title}: {exc}")
            return False

    async def _discover_album(self, client: Any, album: AlbumMetadata) -> Optional[AOTYHit]:
        year = self._release_year(album.release_date)
        if not year:
            return None

        for page_num in range(1, self.max_year_pages + 1):
            url = f"{self.base_url}/{year}/releases/" if page_num == 1 else f"{self.base_url}/{year}/releases/{page_num}/"
            text = await self._reader_get(client, url)
            hit = self._find_hit_in_release_page(album, text)
            if hit:
                return hit
            if f"{year}/releases/{page_num + 1}/" not in text and page_num >= 2:
                break
        return None

    async def _reader_get(self, client: Any, url: str) -> str:
        if url in self._page_cache:
            return self._page_cache[url]
        reader_url = self.reader_prefix + url
        response = await client.get(reader_url, headers={"User-Agent": "MusicPodcastGenerator/1.0"})
        response.raise_for_status()
        text = response.text
        self._page_cache[url] = text
        return text

    def _find_hit_in_release_page(self, album: AlbumMetadata, text: str) -> Optional[AOTYHit]:
        target_title = self._norm(album.title)
        target_artist = self._norm(album.artist)
        album_link_pattern = re.compile(r"\[([^\]]+)\]\((https://www\.albumoftheyear\.org/album/\d+-[^)]+)\)")
        for match in album_link_pattern.finditer(text):
            link_title = match.group(1)
            if self._norm(link_title).startswith("image "):
                continue
            url = match.group(2)
            context = text[max(0, match.start() - 350):match.end() + 120]
            score_block = text[match.end():match.end() + 350]
            if target_title not in self._norm(link_title):
                continue
            if target_artist and target_artist not in self._norm(context):
                continue

            hit = AOTYHit(url=url)
            critic = re.search(r"(\d+(?:\.\d+)?)\s*\n\s*critic score\s*\n\s*\(([\d,.Kk]+)\)", score_block)
            user = re.search(r"(\d+(?:\.\d+)?)\s*\n\s*user score\s*\n\s*\(([\d,.Kk]+)\)", score_block)
            if critic:
                hit.critic_score = float(critic.group(1))
                hit.critic_count = self._parse_count(critic.group(2))
            if user:
                hit.user_score = float(user.group(1))
                hit.user_count = self._parse_count(user.group(2))
            return hit
        return None

    def _apply_hit(self, album: AlbumMetadata, hit: AOTYHit) -> bool:
        changed = False
        if hit.critic_score and "aoty" not in album.scores:
            album.scores["aoty"] = {
                "score": hit.critic_score,
                "max": 100.0,
                "count": hit.critic_count,
                "kind": "Critic Score",
            }
            changed = True
        elif hit.user_score and "aoty" not in album.scores:
            album.scores["aoty"] = {
                "score": hit.user_score,
                "max": 100.0,
                "count": hit.user_count,
                "kind": "User Score",
                "is_user_score": True,
            }
            changed = True
        if hit.user_score:
            payload = album.scores.setdefault("aoty", {})
            payload.setdefault("user_score", hit.user_score)
            payload.setdefault("user_count", hit.user_count)
            album.popularity.setdefault("aoty_user_score", hit.user_score)
            album.popularity.setdefault("aoty_user_count", hit.user_count)
            changed = True
        return changed

    def _apply_reviews(self, album: AlbumMetadata, text: str, url: str) -> bool:
        changed = False
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for idx, line in enumerate(lines):
            if not re.fullmatch(r"\d{2,3}", line):
                continue
            score = int(line)
            if score > 100:
                continue
            publication = ""
            quote = ""
            for lookahead in lines[idx + 1:idx + 8]:
                image_match = re.search(r"Image \d+: ([^\]]+)", lookahead)
                if image_match:
                    publication = image_match.group(1).strip()
                    continue
                if lookahead.startswith("[") or lookahead.startswith("![") or "http" in lookahead:
                    continue
                if len(lookahead) >= 50:
                    quote = lookahead.strip("_ ")
                    break
            if not publication or not quote:
                continue
            item = {"source": f"AOTY / {publication}", "quote": quote[:500], "score": str(score), "url": url}
            if item not in album.reviews:
                album.reviews.append(item)
                changed = True
            if len([review for review in album.reviews if str(review.get("source", "")).startswith("AOTY /")]) >= 3:
                break
        return changed

    def _release_year(self, value: str) -> str:
        match = re.search(r"(19|20)\d{2}", value or "")
        return match.group(0) if match else ""

    def _parse_count(self, value: str) -> int:
        cleaned = (value or "").replace(",", "").strip()
        multiplier = 1
        if cleaned.lower().endswith("k"):
            multiplier = 1000
            cleaned = cleaned[:-1]
        try:
            return int(float(cleaned) * multiplier)
        except ValueError:
            return 0

    def _norm(self, value: str) -> str:
        value = urllib.parse.unquote(value or "").lower()
        value = re.sub(r"&amp;", "and", value)
        value = re.sub(r"[^a-z0-9]+", " ", value)
        return re.sub(r"\s+", " ", value).strip()


class RYMCanonicalSupplement:
    """Attach a RateYourMusic canonical release URL as a version/rating reference.

    RYM is Cloudflare-protected in this environment, so this supplement does not
    invent structured ratings. It gives the workflow a stable primary-release
    URL that users can open or use as a reverse-search seed.
    """

    base_url = "https://rateyourmusic.com"

    async def apply(self, album: AlbumMetadata) -> bool:
        if not album.title or not album.artist:
            return False
        url = self.release_url_for(album)
        if not url:
            return False
        source_status = album.popularity.setdefault("source_status", {})
        rym_status = {
            "status": "unavailable",
            "reason": "automated access blocked; canonical page retained for manual verification",
            "url": url,
        }
        changed = source_status.get("rym") != rym_status
        source_status["rym"] = rym_status
        album.popularity.setdefault("rym_primary_url", url)
        evidence = {
            "field": "rating",
            "source": "RateYourMusic",
            "note": "canonical release reference",
            "location": "RYM评分、风格标签与版本参考",
            "url": url,
        }
        if evidence not in album.source_evidence:
            album.source_evidence.append(evidence)
            changed = True
        return changed

    def release_url_for(self, album: AlbumMetadata) -> str:
        artist_slug = self._rym_slug(album.artist)
        title_slug = self._rym_slug(album.title)
        if not artist_slug or not title_slug:
            return ""
        return f"{self.base_url}/release/album/{artist_slug}/{title_slug}/"

    def _rym_slug(self, value: str) -> str:
        value = urllib.parse.unquote(value or "").lower()
        value = value.replace("&", " and ")
        value = re.sub(r"['’`]", "", value)
        value = re.sub(r"[^a-z0-9]+", "-", value)
        return value.strip("-")
