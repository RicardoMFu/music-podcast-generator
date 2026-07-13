"""Discogs 爬虫"""
import re
from typing import Optional, List
from loguru import logger
from bs4 import BeautifulSoup

from src.scrapers.base import BaseScraper, ScrapedAlbum


class DiscogsScraper(BaseScraper):
    """Discogs爬虫"""

    name = "discogs"
    base_url = "https://www.discogs.com"

    async def get_top_albums(self, limit: int = 20) -> list[ScrapedAlbum]:
        """获取Discogs热门专辑"""
        logger.info("[Discogs] 开始获取热门专辑...")

        url = f"{self.base_url}/charts/top/albums"
        logger.info(f"[Discogs] 请求URL: {url}")

        html = await self._request(url)

        if not html:
            logger.error("[Discogs] 请求返回空内容")
            return []

        logger.info(f"[Discogs] 获取到HTML，长度: {len(html)} 字符")

        soup = BeautifulSoup(html, "lxml")
        albums = []

        # 尝试多种选择器
        selectors = [
            ".chart_item",
            "[class*='chart-release']",
            ".chart-table-row",
            "tr[class*='release']",
        ]

        found_selector = None
        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"[Discogs] 选择器 '{selector}' 匹配到 {len(elements)} 个元素")
                found_selector = selector
                break

        if not found_selector:
            logger.warning("[Discogs] 未匹配到已知选择器，分析页面结构...")
            all_classes = set()
            for elem in soup.find_all(class_=True):
                all_classes.update(elem.get('class', []))
            logger.warning(f"[Discogs] 页面中的class类名: {list(all_classes)[:30]}")

        # 尝试从表格行解析
        for row in soup.select("tr[class*='release'], .chart-table-row")[:limit]:
            try:
                title_elem = row.select_one(".title a, .chart-title a, a[href*='/release/']")
                artist_elem = row.select_one(".artist a, .chart-artist a")

                if not title_elem:
                    continue

                title = title_elem.get_text(strip=True)
                artist = artist_elem.get_text(strip=True) if artist_elem else "Unknown"
                href = title_elem.get("href", "")

                # 获取年份
                year = 2023
                year_elem = row.select_one(".year, .chart-year")
                if year_elem:
                    year_match = re.search(r"\d{4}", year_elem.get_text())
                    if year_match:
                        year = int(year_match.group())

                if title:
                    albums.append(ScrapedAlbum(
                        title=title,
                        artist=artist,
                        year=year,
                        url=self.base_url + href if href.startswith("/") else href,
                        source="discogs",
                    ))
                    logger.debug(f"[Discogs] 解析: {title} - {artist}")

            except Exception as e:
                logger.error(f"[Discogs] 解析行失败: {e}")
                continue

        logger.info(f"[Discogs] 共获取到 {len(albums)} 张专辑")
        return albums

    async def search_album(self, query: str) -> list[ScrapedAlbum]:
        """搜索专辑"""
        url = f"{self.base_url}/search/?q={query}&type=release"
        html = await self._request(url)

        if not html:
            logger.error("[Discogs] 搜索请求返回空内容")
            return []

        soup = BeautifulSoup(html, "lxml")
        albums = []

        for item in soup.select(".search_result, .result-item")[:10]:
            try:
                title_elem = item.select_one(".title, .headline")
                artist_elem = item.select_one(".artist")

                if not title_elem:
                    continue

                albums.append(ScrapedAlbum(
                    title=title_elem.get_text(strip=True),
                    artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                    year=0,
                    url=self.base_url + title_elem.get("href", ""),
                    source="discogs",
                ))
            except Exception as e:
                logger.error(f"[Discogs] 解析搜索结果失败: {e}")
                continue

        return albums
