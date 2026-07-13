"""爬虫基类 v2 - 使用curl_cffi绕过反爬"""
import asyncio
import time
from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass, field
from loguru import logger

try:
    from curl_cffi import requests as curl_requests
except ImportError:
    curl_requests = None

from src.config import settings


@dataclass
class ScrapedAlbum:
    """专辑数据结构"""
    title: str
    artist: str
    year: int
    score: Optional[float] = None
    genre: list = field(default_factory=list)
    url: str = ""
    source: str = ""
    raw_data: dict = field(default_factory=dict)


@dataclass
class ScrapedTrack:
    """曲目数据结构"""
    title: str
    artist: str
    album: str
    duration: Optional[int] = None
    track_number: int = 0


class BaseScraper(ABC):
    """爬虫基类"""

    name: str = "base"
    base_url: str = ""

    def __init__(self):
        self.last_request_time = 0.0
        self.session = None

    def _get_headers(self) -> dict:
        """获取请求头 - 模拟真实浏览器"""
        return {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        }

    async def _request(self, url: str, **kwargs) -> Optional[str]:
        """统一请求方法，使用curl_cffi"""
        # 请求间隔控制
        elapsed = time.time() - self.last_request_time
        if elapsed < settings.request_delay:
            await asyncio.sleep(settings.request_delay - elapsed)

        headers = kwargs.pop("headers", self._get_headers())

        for attempt in range(settings.max_retries):
            try:
                self.last_request_time = time.time()

                if curl_requests:
                    # 使用curl_cffi - 模拟浏览器TLS
                    response = curl_requests.get(
                        url,
                        headers=headers,
                        impersonate="chrome",
                        timeout=30,
                        allow_redirects=True,
                    )
                else:
                    # 回退到httpx
                    import httpx
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        response = await client.get(url, headers=headers)

                response.raise_for_status()
                return response.text

            except Exception as e:
                logger.warning(f"[{self.name}] 请求失败 (尝试 {attempt + 1}/{settings.max_retries}): {e}")
                if attempt < settings.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
                else:
                    logger.error(f"[{self.name}] 请求最终失败: {url}")
                    return None

    @abstractmethod
    async def get_top_albums(self, limit: int = 20) -> list[ScrapedAlbum]:
        """获取高分专辑列表"""
        pass

    @abstractmethod
    async def search_album(self, query: str) -> list[ScrapedAlbum]:
        """搜索专辑"""
        pass

    def to_dict(self, album: ScrapedAlbum) -> dict:
        """转换为可序列化的字典"""
        return {
            "title": album.title,
            "artist": album.artist,
            "year": album.year,
            "score": album.score,
            "genre": album.genre,
            "url": album.url,
            "source": album.source,
        }
