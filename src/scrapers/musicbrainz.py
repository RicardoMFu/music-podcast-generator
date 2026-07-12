"""MusicBrainz开放API爬虫 - 完全免费，无需认证"""
from typing import Optional, List
from loguru import logger
import httpx
import re

from src.scrapers.base import BaseScraper, ScrapedAlbum
from src.scrapers.advanced_base import AlbumMetadata


class MusicBrainzScraper(BaseScraper):
    """MusicBrainz爬虫 - 开放音乐数据库"""

    name = "musicbrainz"
    base_url = "https://musicbrainz.org"
    api_url = "https://musicbrainz.org/ws/2"

    def __init__(self):
        super().__init__()
        self.request_delay = 1.1  # MusicBrainz要求每秒请求

    async def get_releases_by_year(self, year: int, limit: int = 20) -> List[ScrapedAlbum]:
        """按年份获取专辑"""
        logger.info(f"[MusicBrainz] 获取 {year} 年专辑...")

        params = {
            "query": f"date:{year} AND type:album AND status:official",
            "limit": min(limit, 100),
            "fmt": "json",
        }

        headers = {
            "User-Agent": "MusicPodcastGenerator/0.1 (contact:fubinshu@supremind.com)",
            "Accept": "application/json",
        }

        return await self._fetch_albums(params, headers, limit)

    async def get_recent_releases(self, limit: int = 30) -> List[ScrapedAlbum]:
        """获取近期新专辑"""
        logger.info("[MusicBrainz] 获取近期新专辑...")

        params = {
            "query": "type:album AND status:official",
            "limit": min(limit, 100),
            "fmt": "json",
            "sort": "release-date",
        }

        headers = {
            "User-Agent": "MusicPodcastGenerator/0.1 (contact:fubinshu@supremind.com)",
            "Accept": "application/json",
        }

        return await self._fetch_albums(params, headers, limit)

    async def search_by_genre(self, genre: str, limit: int = 20) -> List[ScrapedAlbum]:
        """按流派搜索专辑"""
        logger.info(f"[MusicBrainz] 搜索流派: {genre}")

        params = {
            "query": f"tag:{genre} AND type:album AND status:official",
            "limit": min(limit, 100),
            "fmt": "json",
        }

        headers = {
            "User-Agent": "MusicPodcastGenerator/0.1 (contact:fubinshu@supremind.com)",
            "Accept": "application/json",
        }

        return await self._fetch_albums(params, headers, limit)

    async def search_album(self, query: str, limit: int = 20) -> List[ScrapedAlbum]:
        """搜索专辑"""
        logger.info(f"[MusicBrainz] 搜索: {query}")

        params = {
            "query": f"{query} AND type:album",
            "limit": min(limit, 100),
            "fmt": "json",
        }

        headers = {
            "User-Agent": "MusicPodcastGenerator/0.1 (contact:fubinshu@supremind.com)",
            "Accept": "application/json",
        }

        return await self._fetch_albums(params, headers, limit)

    async def get_top_albums(self, limit: int = 20) -> List[ScrapedAlbum]:
        """获取近期高分专辑"""
        # MusicBrainz没有评分功能，返回近期专辑
        return await self.get_recent_releases(limit)

    async def scrape_album(self, url_or_id: str) -> Optional[AlbumMetadata]:
        """按 release-group 获取一个代表发行的详情，用于补厂牌/曲目。"""
        release_group_id = self._extract_release_group_id(url_or_id)
        if not release_group_id:
            return None

        params = {
            "release-group": release_group_id,
            "fmt": "json",
            "inc": "labels+recordings+media+artist-credits",
            "limit": 5,
        }
        headers = {
            "User-Agent": "MusicPodcastGenerator/0.1 (contact:fubinshu@supremind.com)",
            "Accept": "application/json",
        }

        import asyncio
        await asyncio.sleep(self.request_delay)

        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(f"{self.api_url}/release", params=params, headers=headers)
                response.raise_for_status()
                data = response.json()
        except Exception as e:
            logger.error(f"[MusicBrainz] 详情请求失败: {e}")
            return None

        releases = data.get("releases", [])
        if not releases:
            return None

        release = self._pick_best_release(releases)
        return self._parse_release_detail(release, release_group_id)

    def _extract_release_group_id(self, url_or_id: str) -> str:
        value = (url_or_id or "").strip()
        if re.fullmatch(r"[0-9a-fA-F-]{36}", value):
            return value
        match = re.search(r"/release-group/([0-9a-fA-F-]{36})", value)
        return match.group(1) if match else ""

    def _pick_best_release(self, releases: list) -> dict:
        official = [item for item in releases if item.get("status", "").lower() == "official"]
        candidates = official or releases
        return sorted(candidates, key=lambda item: item.get("date", "9999"))[0]

    def _parse_release_detail(self, release: dict, release_group_id: str) -> AlbumMetadata:
        artist = ""
        if release.get("artist-credit"):
            artist = release["artist-credit"][0].get("name", "")

        album = AlbumMetadata(
            title=release.get("title", ""),
            artist=artist,
            release_date=release.get("date", ""),
            release_region=release.get("country", ""),
            url=f"{self.base_url}/release-group/{release_group_id}",
            source="musicbrainz",
        )

        labels = []
        for item in release.get("label-info", []) or []:
            label = item.get("label") or {}
            name = label.get("name", "")
            if name and name not in labels:
                labels.append(name)
        if labels:
            album.label = ", ".join(labels[:3])

        tracks = []
        total_ms = 0
        formats = []
        for medium in release.get("media", []) or []:
            media_format = medium.get("format", "")
            if media_format and media_format not in formats:
                formats.append(media_format)
            for track in medium.get("tracks", []) or []:
                length = track.get("length") or 0
                total_ms += length
                duration = ""
                if length:
                    seconds = length // 1000
                    mins, secs = divmod(seconds, 60)
                    duration = f"{mins}:{secs:02d}"
                tracks.append({
                    "position": track.get("position", len(tracks) + 1),
                    "title": track.get("title", ""),
                    "duration": duration,
                })
        if tracks:
            album.tracks = tracks
            album.track_count = len(tracks)
        if formats:
            album.format_types = formats
        if total_ms:
            seconds = total_ms // 1000
            mins, secs = divmod(seconds, 60)
            album.duration = f"{mins}:{secs:02d}"

        album.source_evidence.append({
            "field": "release_detail",
            "source": "MusicBrainz",
            "note": "release-group representative release",
            "url": album.url,
        })
        return album

    async def _fetch_albums(self, params: dict, headers: dict, limit: int = 20) -> List[ScrapedAlbum]:
        """通用获取专辑方法"""
        import asyncio
        await asyncio.sleep(self.request_delay)  # 遵守速率限制

        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(
                    f"{self.api_url}/release-group",
                    params=params,
                    headers=headers
                )
                response.raise_for_status()
                data = response.json()

            albums = []
            for rg in data.get("release-groups", []):
                if len(albums) >= limit:
                    break
                try:
                    year = rg.get("first-release-date", "")
                    year_int = int(year[:4]) if year and year[:4].isdigit() else 2023

                    artist_name = "Unknown"
                    if rg.get("artist-credit"):
                        artist_name = rg["artist-credit"][0].get("name", "Unknown")

                    albums.append(ScrapedAlbum(
                        title=rg.get("title", "Unknown"),
                        artist=artist_name,
                        year=year_int,
                        genre=rg.get("tags", [])[:5] if rg.get("tags") else [],
                        url=f"{self.base_url}/release-group/{rg['id']}",
                        source="musicbrainz",
                    ))
                except Exception as e:
                    logger.debug(f"解析专辑失败: {e}")
                    continue

            logger.info(f"[MusicBrainz] 获取到 {len(albums)} 张专辑")
            return albums

        except Exception as e:
            logger.error(f"[MusicBrainz] API请求失败: {e}")
            return []
