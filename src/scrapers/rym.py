"""RateYourMusic 爬虫"""
import re
import json
from typing import Optional, List
from loguru import logger
from bs4 import BeautifulSoup

from src.scrapers.base import BaseScraper, ScrapedAlbum


class RateYourMusicScraper(BaseScraper):
    """RYM爬虫"""

    name = "rym"
    base_url = "https://rateyourmusic.com"

    async def get_top_albums(self, limit: int = 20) -> list[ScrapedAlbum]:
        """获取RYM高分专辑（Chart页面）"""
        logger.info("[RYM] 开始获取高分专辑...")

        # 尝试从RYM Chart获取
        url = f"{self.base_url}/charts/top/albums/all-time/"
        logger.info(f"[RYM] 请求URL: {url}")

        html = await self._request(url)

        if not html:
            logger.error("[RYM] 请求返回空内容")
            return []

        logger.info(f"[RYM] 获取到HTML，长度: {len(html)} 字符")

        # 尝试多种CSS选择器
        selectors = [
            ".chart-detail-list-table tr",
            ".chart_release",
            ".release-row",
            ".chart_list tbody tr",
            "tr[class*='release']",
            ".rym-chart tbody tr",
        ]

        albums = []
        soup = BeautifulSoup(html, "lxml")

        # 保存HTML片段用于调试（只在开发时使用）
        if logger.level_value("DEBUG") >= 10:
            debug_file = f"/tmp/rym_debug_{int(__import__('time').time())}.html"
            with open(debug_file, "w", encoding="utf-8") as f:
                f.write(html)
            logger.debug(f"[RYM] HTML已保存到: {debug_file}")

        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"[RYM] 选择器 '{selector}' 匹配到 {len(elements)} 个元素")
                break
        else:
            # 如果都没匹配到，显示页面结构
            logger.warning("[RYM] 未匹配到已知选择器，分析页面结构...")
            all_classes = set()
            for elem in soup.find_all(class_=True):
                all_classes.update(elem.get('class', []))
            logger.warning(f"[RYM] 页面中的class类名: {list(all_classes)[:20]}")
            return []

        # 尝试解析
        for row in soup.select(".chart-detail-list-table tr")[:limit]:
            try:
                release_link = row.select_one(".release-title a, .title a, .album-title a")
                artist_link = row.select_one(".artist a, .performer a")

                if not release_link:
                    continue

                title = release_link.get_text(strip=True)
                artist = artist_link.get_text(strip=True) if artist_link else "Unknown"
                url = release_link.get("href", "")

                # 获取评分 - 尝试多种选择器
                score_elem = row.select_one(".score, .avg_score, [class*='score']")
                score = None
                if score_elem:
                    score_text = score_elem.get_text(strip=True)
                    score_match = re.search(r"[\d.]+", score_text)
                    if score_match:
                        score = float(score_match.group())

                # 获取年份
                year = 2023
                year_elem = row.select_one(".year, .release-year, [class*='year']")
                if year_elem:
                    year_match = re.search(r"\d{4}", year_elem.get_text())
                    if year_match:
                        year = int(year_match.group())

                # 获取流派
                genre_list = [g.get_text(strip=True) for g in row.select(".genre a, .style a")]

                if title and title != "Release":
                    albums.append(ScrapedAlbum(
                        title=title,
                        artist=artist,
                        year=year,
                        score=score,
                        genre=genre_list,
                        url=self.base_url + url if url.startswith("/") else url,
                        source="rym",
                    ))
                    logger.debug(f"[RYM] 解析: {title} - {artist}")

            except Exception as e:
                logger.error(f"[RYM] 解析专辑行失败: {e}")
                continue

        logger.info(f"[RYM] 共获取到 {len(albums)} 张专辑")
        return albums

    async def search_album(self, query: str) -> list[ScrapedAlbum]:
        """搜索专辑"""
        url = f"{self.base_url}/search/search.php?search_term={query}&search_type=albums"
        html = await self._request(url)

        if not html:
            logger.error("[RYM] 搜索请求返回空内容")
            return []

        soup = BeautifulSoup(html, "lxml")
        albums = []

        for item in soup.select(".search_result, .result-item")[:10]:
            try:
                title_elem = item.select_one(".title, .headline")
                artist_elem = item.select_one(".artist, .performer")

                if not title_elem:
                    continue

                albums.append(ScrapedAlbum(
                    title=title_elem.get_text(strip=True),
                    artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                    year=0,
                    url=title_elem.get("href", ""),
                    source="rym",
                ))
            except Exception as e:
                logger.error(f"[RYM] 解析搜索结果失败: {e}")
                continue

        return albums
