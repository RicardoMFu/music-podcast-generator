"""Pitchfork 爬虫"""
import re
from typing import Optional, List
from loguru import logger
from bs4 import BeautifulSoup

from src.scrapers.base import BaseScraper, ScrapedAlbum


class PitchforkScraper(BaseScraper):
    """Pitchfork爬虫"""

    name = "pitchfork"
    base_url = "https://pitchfork.com"

    async def get_top_albums(self, limit: int = 20) -> list[ScrapedAlbum]:
        """获取Pitchfork Best New Music"""
        logger.info("[Pitchfork] 开始获取Best New Music...")

        url = f"{self.base_url}/reviews/bestnewalbums/"
        logger.info(f"[Pitchfork] 请求URL: {url}")

        html = await self._request(url)

        if not html:
            logger.error("[Pitchfork] 请求返回空内容")
            return []

        logger.info(f"[Pitchfork] 获取到HTML，长度: {len(html)} 字符")

        soup = BeautifulSoup(html, "lxml")
        albums = []

        # 尝试多种选择器
        selectors = [
            ".review",
            "[class*='review-card']",
            ".album-review",
            ".best-new-album",
        ]

        found_selector = None
        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                logger.info(f"[Pitchfork] 选择器 '{selector}' 匹配到 {len(elements)} 个元素")
                found_selector = selector
                break

        if not found_selector:
            # 分析页面结构
            logger.warning("[Pitchfork] 未匹配到已知选择器，分析页面结构...")
            all_classes = set()
            for elem in soup.find_all(class_=True):
                all_classes.update(elem.get('class', []))
            logger.warning(f"[Pitchfork] 页面中的class类名: {list(all_classes)[:30]}")

            # 尝试直接从a标签获取
            for link in soup.find_all("a", href=True)[:50]:
                href = link.get("href", "")
                if "/reviews/" in href and "album" in href.lower():
                    logger.info(f"[Pitchfork] 发现评论链接: {href}")

        # 通用解析：查找所有评论卡片
        review_selectors = [
            "article[class*='review']",
            "[class*='Review']",
            ".album-review",
        ]

        for selector in review_selectors:
            for card in soup.select(selector)[:limit]:
                try:
                    title_elem = card.select_one("h2, h3, [class*='title']")
                    artist_elem = card.select_one("[class*='artist'], [class*='performer']")

                    if not title_elem:
                        continue

                    title = title_elem.get_text(strip=True)
                    artist = artist_elem.get_text(strip=True) if artist_elem else "Unknown"

                    # 获取评分
                    score_elem = card.select_one("[class*='Score'], [class*='score'], .score")
                    score = None
                    if score_elem:
                        score_text = score_elem.get_text(strip=True)
                        score_match = re.search(r"[\d.]+", score_text)
                        if score_match:
                            score = float(score_match.group()) / 10

                    if title:
                        albums.append(ScrapedAlbum(
                            title=title,
                            artist=artist,
                            year=2024,
                            score=score,
                            genre=[],
                            url=self.base_url + href if (href := card.select_one("a") and card.select_one("a").get("href", "")).startswith("/") else "",
                            source="pitchfork",
                        ))
                        logger.debug(f"[Pitchfork] 解析: {title} - {artist}")

                except Exception as e:
                    logger.error(f"[Pitchfork] 解析卡片失败: {e}")
                    continue

        logger.info(f"[Pitchfork] 共获取到 {len(albums)} 张专辑")
        return albums

    async def search_album(self, query: str) -> list[ScrapedAlbum]:
        """搜索专辑"""
        url = f"{self.base_url}/search/?query={query}"
        html = await self._request(url)

        if not html:
            logger.error("[Pitchfork] 搜索请求返回空内容")
            return []

        soup = BeautifulSoup(html, "lxml")
        albums = []

        for item in soup.select(".search-result")[:10]:
            try:
                title_elem = item.select_one("h3, .title")
                artist_elem = item.select_one(".artist")

                if not title_elem:
                    continue

                albums.append(ScrapedAlbum(
                    title=title_elem.get_text(strip=True),
                    artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                    year=0,
                    url=self.base_url + title_elem.get("href", ""),
                    source="pitchfork",
                ))
            except Exception as e:
                logger.error(f"[Pitchfork] 解析搜索结果失败: {e}")
                continue

        return albums
