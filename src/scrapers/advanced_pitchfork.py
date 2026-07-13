"""Pitchfork高级爬虫 v3.1 - JSON-LD解析 + 详情页增强"""
import re
import json
import asyncio
from typing import Optional, List
from loguru import logger
from bs4 import BeautifulSoup

from src.scrapers.advanced_base import (
    BaseAdvancedScraper, AlbumMetadata, DataExporter,
    extract_year, parse_duration, clean_html_text, safe_get
)


class PitchforkAdvancedScraper(BaseAdvancedScraper):
    """Pitchfork高级爬虫 - JSON-LD + 详情页解析"""

    name = "pitchfork"
    base_url = "https://pitchfork.com"

    def __init__(self, engine: str = "curl"):
        super().__init__(engine)
        self.request_delay = 2.0

    async def scrape_album(self, url_or_id: str) -> Optional[AlbumMetadata]:
        """爬取专辑详情"""
        logger.info(f"[Pitchfork] 爬取: {url_or_id}")

        if url_or_id.startswith("http"):
            url = url_or_id
        else:
            url = f"{self.base_url}/reviews/albums/{url_or_id}/"

        html = await self.request(url)
        if not html:
            return None

        return self._parse_review_page(html, url)

    def _parse_review_page(self, html: str, url: str) -> Optional[AlbumMetadata]:
        """解析评论页面"""
        soup = BeautifulSoup(html, "lxml")
        album = AlbumMetadata()
        album.url = url
        album.source = "pitchfork"
        album.scraped_at = __import__('datetime').datetime.now().isoformat()

        try:
            self._parse_json_ld_review(soup, html, album)

            # 标题
            title_elem = soup.select_one("h1[class*='title']")
            if title_elem:
                album.title = title_elem.get_text(strip=True)

            # 艺术家
            artist_elem = soup.select_one("h2[class*='artist']")
            if artist_elem:
                album.artist = artist_elem.get_text(strip=True)

            # 厂牌
            label_elem = soup.select_one(".label")
            if label_elem:
                album.label = label_elem.get_text(strip=True)

            # 流派
            genre_elem = soup.select_one(".genre")
            if genre_elem:
                album.genres = [g.get_text(strip=True) for g in genre_elem.find_all("a")]

            # 评分 (Pitchfork使用10分制)
            score_elem = soup.select_one(".ScoreValue")
            if score_elem:
                score_text = score_elem.get_text(strip=True)
                score_match = re.search(r'([\d.]+)', score_text)
                if score_match:
                    score = float(score_match.group())
                    album.scores["pitchfork"] = {"score": score, "max": 10.0}

                    bnm_elem = soup.select_one(".bnm")
                    if bnm_elem:
                        album.personnel["awards"] = ["Best New Music"]

            # 发行日期
            date_elem = soup.select_one(".pub-date")
            if date_elem:
                album.release_date = date_elem.get_text(strip=True)

            # 编辑评价
            body_elem = soup.select_one(".review-detail__body")
            if body_elem:
                paragraphs = body_elem.select("p")
                if paragraphs:
                    album.reviews.append({
                        "source": "Pitchfork",
                        "quote": paragraphs[0].get_text(strip=True)[:300],
                        "url": url,
                    })

            logger.info(f"[Pitchfork] 解析成功: {album.title} - {album.artist}")
            return album

        except Exception as e:
            logger.error(f"[Pitchfork] 解析页面失败: {e}")
            return None

    def _parse_json_ld_review(self, soup: BeautifulSoup, html: str, album: AlbumMetadata) -> None:
        """解析 Pitchfork 当前页面里的 JSON-LD Review 数据。"""
        for script in soup.find_all("script", type="application/ld+json"):
            raw = script.string or script.get_text() or ""
            if not raw.strip():
                continue
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                continue

            candidates = payload if isinstance(payload, list) else [payload]
            for data in candidates:
                if not isinstance(data, dict) or data.get("@type") != "Review":
                    continue

                headline = data.get("headline") or ""
                if headline:
                    album.title = headline.strip()

                reviewed = data.get("itemReviewed") or {}
                reviewed_name = reviewed.get("name", "") if isinstance(reviewed, dict) else ""
                if reviewed_name and ":" in reviewed_name:
                    artist, title = reviewed_name.split(":", 1)
                    if artist.strip():
                        album.artist = artist.strip()
                    if title.strip():
                        album.title = title.strip()

                authors = data.get("author") or []
                if isinstance(authors, dict):
                    authors = [authors]
                author_names = [item.get("name", "") for item in authors if isinstance(item, dict) and item.get("name")]

                quote_parts = []
                summary = data.get("description") or data.get("alternativeHeadline") or ""
                if summary:
                    quote_parts.append(summary)
                review_body = data.get("reviewBody") or ""
                if review_body:
                    quote_parts.append(review_body[:700])
                quote = " ".join(dict.fromkeys(part.strip() for part in quote_parts if part and part.strip()))
                if quote and not album.reviews:
                    source = "Pitchfork"
                    if author_names:
                        source = f"Pitchfork / {', '.join(author_names[:2])}"
                    album.reviews.append({
                        "source": source,
                        "quote": re.sub(r"\s+", " ", quote).strip(),
                        "url": data.get("url") or album.url,
                    })

                if data.get("datePublished"):
                    album.personnel["review_date"] = data.get("datePublished", "")[:10]

        if "pitchfork" not in album.scores:
            rating_match = re.search(r'"rating"\s*:\s*([0-9]+(?:\.[0-9]+)?)', html)
            if rating_match:
                score = float(rating_match.group(1))
                if 0 <= score <= 10:
                    album.scores["pitchfork"] = {"score": score, "max": 10.0}

    async def search(self, query: str, limit: int = 10) -> List[AlbumMetadata]:
        """搜索专辑"""
        logger.info(f"[Pitchfork] 搜索: {query}")

        import urllib.parse
        encoded_query = urllib.parse.quote(query)
        url = f"{self.base_url}/search/?q={encoded_query}"

        html = await self.request(url)
        if not html:
            return []

        results = self._parse_search_results(html, limit)
        logger.info(f"[Pitchfork] 搜索到 {len(results)} 个结果")
        return results

    def _parse_search_results(self, html: str, limit: int = 10) -> List[AlbumMetadata]:
        """解析Pitchfork当前搜索页结构。"""
        soup = BeautifulSoup(html, "lxml")
        results: List[AlbumMetadata] = []
        seen_urls = set()

        # 从JSON-LD提取
        ld_scripts = soup.find_all('script', type='application/ld+json')
        for script in ld_scripts:
            try:
                data = json.loads(script.string)
                if 'itemListElement' in data:
                    for item in data['itemListElement'][:limit]:
                        url_str = item.get('url', '')
                        name = item.get('name', '')

                        # 清理标题（移除markdown斜体格式 *title*）
                        clean_name = re.sub(r'^\*|\*$', '', name)

                        album = AlbumMetadata(
                            title=clean_name or 'Unknown',
                            artist="Unknown",
                            url=url_str if url_str.startswith('http') else self.base_url + url_str,
                            source="pitchfork",
                            scraped_at=__import__('datetime').datetime.now().isoformat(),
                        )
                        if album.url not in seen_urls and "/reviews/albums/" in album.url:
                            results.append(album)
                            seen_urls.add(album.url)
                            if len(results) >= limit:
                                return results
            except:
                continue

        # 从当前HTML结果提取。Pitchfork搜索页会把标题包在 article 内的 review 链接里。
        for link in soup.select("a[href*='/reviews/albums/']"):
            href = link.get("href", "")
            if href == "/reviews/albums/":
                continue

            url = self.base_url + href if href.startswith("/") else href
            if url in seen_urls:
                continue

            title_elem = link.select_one("h1, h2, h3, h4")
            title = title_elem.get_text(" ", strip=True) if title_elem else link.get_text(" ", strip=True)
            if not title:
                title = url.rstrip("/").split("/")[-1].replace("-", " ").title()

            artist = "Unknown"
            container = link.find_parent(["article", "li", "div"])
            if container:
                for candidate in container.select("p, span"):
                    text = candidate.get_text(" ", strip=True)
                    if text and text != title and len(text) < 80:
                        artist = text
                        break

            results.append(AlbumMetadata(
                title=title,
                artist=artist,
                url=url,
                source="pitchfork",
                scraped_at=__import__('datetime').datetime.now().isoformat(),
            ))
            seen_urls.add(url)
            if len(results) >= limit:
                break

        return results

    async def get_best_new_albums(self, limit: int = 20) -> List[AlbumMetadata]:
        """获取Best New Albums"""
        logger.info(f"[Pitchfork] 获取Best New Albums ({limit}张)")

        url = f"{self.base_url}/reviews/albums/"
        html = await self.request(url)

        if not html:
            return []

        soup = BeautifulSoup(html, "lxml")
        albums = []

        # 从JSON-LD提取
        ld_scripts = soup.find_all('script', type='application/ld+json')
        for script in ld_scripts:
            try:
                data = json.loads(script.string)
                if 'itemListElement' in data:
                    for item in data['itemListElement'][:limit]:
                        url_str = item.get('url', '')
                        name = item.get('name', '')

                        # 清理标题
                        clean_name = re.sub(r'^\*|\*$', '', name)

                        album = AlbumMetadata(
                            title=clean_name or 'Unknown',
                            artist="Unknown",
                            url=url_str if url_str.startswith('http') else self.base_url + url_str,
                            source="pitchfork",
                            scraped_at=__import__('datetime').datetime.now().isoformat(),
                        )
                        albums.append(album)
            except Exception as e:
                logger.debug(f"[Pitchfork] JSON-LD解析失败: {e}")
                continue

        # 从HTML提取作为回退
        if not albums:
            for h in soup.select("h2, h3")[:limit]:
                link = h.select_one("a[href*='/reviews/albums/']")
                if link:
                    href = link.get("href", "")
                    album = AlbumMetadata(
                        title=link.get_text(strip=True),
                        artist="Unknown",
                        url=self.base_url + href if href.startswith("/") else href,
                        source="pitchfork",
                        scraped_at=__import__('datetime').datetime.now().isoformat(),
                    )
                    albums.append(album)

        logger.info(f"[Pitchfork] 获取到 {len(albums)} 张专辑")
        return albums

    async def get_top_albums(self, limit: int = 20) -> List[AlbumMetadata]:
        """获取高分专辑"""
        return await self.get_best_new_albums(limit)

    async def get_albums_by_genre(self, genre: str, limit: int = 20) -> List[AlbumMetadata]:
        """按流派获取专辑"""
        logger.info(f"[Pitchfork] 获取{genre}流派专辑")
        albums = await self.search(f"{genre} album review", limit)
        for album in albums:
            if genre not in album.genres:
                album.genres.append(genre)
        logger.info(f"[Pitchfork] 获取到 {len(albums)} 张{genre}专辑")
        return albums
