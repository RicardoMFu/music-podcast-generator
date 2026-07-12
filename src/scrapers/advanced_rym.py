"""RYM高级爬虫 v2.1 - 增强反爬绕过"""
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


class RYMAdvancedScraper(BaseAdvancedScraper):
    """RateYourMusic高级爬虫 - 多种请求策略"""

    name = "rym"
    base_url = "https://rateyourmusic.com"

    def __init__(self, engine: str = "auto"):
        super().__init__(engine)
        self.request_delay = 3.0  # RYM需要更长的请求间隔

    def _get_rym_headers(self) -> dict:
        """RYM专用请求头"""
        return {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
            "DNT": "1",
            "Sec-Ch-Ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"macOS"',
        }

    async def _request_with_retry(self, url: str, max_retries: int = 3) -> Optional[str]:
        """带重试的请求"""
        import httpx

        for attempt in range(max_retries):
            try:
                # 使用httpx并模拟完整浏览器
                headers = self._get_rym_headers()

                async with httpx.AsyncClient(
                    timeout=30.0,
                    follow_redirects=True,
                    headers=headers,
                ) as client:
                    response = await client.get(url)

                    if response.status_code == 200:
                        return response.text
                    elif response.status_code == 403:
                        logger.warning(f"[RYM] 403访问被拒绝，尝试{attempt + 1}/{max_retries}")
                        await asyncio.sleep(5 * (attempt + 1))  # 递增等待
                    else:
                        logger.error(f"[RYM] HTTP {response.status_code}")
                        return None

            except Exception as e:
                logger.error(f"[RYM] 请求失败 (尝试 {attempt + 1}): {e}")
                await asyncio.sleep(2)

        return None

    async def request(self, url: str, **kwargs) -> Optional[str]:
        """统一请求入口"""
        if not self._safe_request_url(url):
            logger.warning(f"[RYM] 拒绝不安全或非白名单URL: {url}")
            return None
        await self._wait_for_rate_limit()
        if self.engine in {"scrapling", "scrapling_static", "scrapling_dynamic", "scrapling_stealth"}:
            return await self._request_scrapling(
                url,
                self.engine,
                headers=self._get_rym_headers(),
                wait_selector="body",
                timeout_ms=90000,
                solve_cloudflare=True,
                block_webrtc=True,
            )
        return await self._request_with_retry(url)

    async def scrape_album(self, url_or_id: str) -> Optional[AlbumMetadata]:
        """抓取单个专辑详情"""
        logger.info(f"[RYM] 抓取专辑: {url_or_id}")

        if url_or_id.startswith("http"):
            url = url_or_id
        else:
            url = f"{self.base_url}/release/album/{url_or_id}"

        html = await self.request(url)
        if not html:
            return None

        return self._parse_album_page(html, url)

    def _parse_album_page(self, html: str, url: str) -> Optional[AlbumMetadata]:
        """解析专辑页面"""
        soup = BeautifulSoup(html, "lxml")
        album = AlbumMetadata()
        album.url = url
        album.source = "rym"
        album.scraped_at = __import__('datetime').datetime.now().isoformat()

        try:
            # 标题和艺术家
            title_elem = soup.select_one("h1.album_title, h1[class*='title']")
            if title_elem:
                album.title = title_elem.get_text(strip=True)

            artist_elem = soup.select_one("h2.album_artist a, h2[class*='artist'] a, a.artist")
            if artist_elem:
                album.artist = artist_elem.get_text(strip=True)

            # 专辑类型
            type_elem = soup.select_one(".album_type, [class*='type']")
            if type_elem:
                album.album_type = type_elem.get_text(strip=True)

            # 发行日期
            date_elem = soup.select_one(".release_date, [class*='date'], .rym-release-date")
            if date_elem:
                date_text = date_elem.get_text(strip=True)
                date_match = re.search(r'(\d{4})-(\d{2})-(\d{2})', date_text)
                if date_match:
                    album.release_date = date_match.group()
                else:
                    album.release_date = date_text

            # 厂牌
            label_elem = soup.select_one(".label a, [class*='label'] a")
            if label_elem:
                album.label = label_elem.get_text(strip=True)

            # 流派
            genre_elems = soup.select(".genre a, [class*='genre'] a, .style a")
            album.genres = [g.get_text(strip=True) for g in genre_elems[:5]]

            # 评分
            score_elem = soup.select_one(".avg_rating, .score, [class*='score']")
            if score_elem:
                score_text = score_elem.get_text(strip=True)
                score_match = re.search(r'([\d.]+)', score_text)
                if score_match:
                    score = float(score_match.group())
                    album.scores["rym"] = {"score": score}

                    count_elem = soup.select_one(".num_ratings, [class*='count']")
                    if count_elem:
                        count_match = re.search(r'[\d,]+', count_elem.get_text())
                        if count_match:
                            album.scores["rym"]["count"] = count_match.group()

            # 曲目列表
            track_rows = soup.select(".tracklist tr, .track row, [class*='track']")
            for row in track_rows:
                track_num = row.select_one(".track_num, [class*='number']")
                track_title = row.select_one(".track_title a, .title a, [class*='title']")
                track_dur = row.select_one(".duration, [class*='duration']")

                if track_title:
                    track = {
                        "title": track_title.get_text(strip=True),
                        "number": int(track_num.get_text(strip=True)) if track_num else 0,
                        "duration": track_dur.get_text(strip=True) if track_dur else "",
                    }
                    album.tracks.append(track)

            album.track_count = len(album.tracks)

            # 时长计算
            if album.tracks:
                total_seconds = 0
                for t in album.tracks:
                    dur = t.get("duration", "")
                    if ":" in dur:
                        parts = dur.split(":")
                        if len(parts) == 2:
                            try:
                                total_seconds += int(parts[0]) * 60 + int(parts[1])
                            except ValueError:
                                pass
                        elif len(parts) == 3:
                            try:
                                total_seconds += int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
                            except ValueError:
                                pass
                if total_seconds:
                    mins, secs = divmod(total_seconds, 60)
                    hours = mins // 60
                    mins = mins % 60
                    if hours:
                        album.duration = f"{hours}:{mins:02d}:{secs:02d}"
                    else:
                        album.duration = f"{mins}:{secs:02d}"

            # 媒体评价
            review_elems = soup.select(".review, [class*='review']")
            for review in review_elems[:3]:
                source = review.select_one("[class*='source'], .publication")
                quote = review.select_one("[class*='quote'], .text")
                if source and quote:
                    album.reviews.append({
                        "source": source.get_text(strip=True),
                        "quote": quote.get_text(strip=True)[:200],
                    })

            logger.info(f"[RYM] 解析成功: {album.title} - {album.artist}")
            return album

        except Exception as e:
            logger.error(f"[RYM] 解析页面失败: {e}")
            return None

    async def search(self, query: str, limit: int = 10) -> List[AlbumMetadata]:
        """搜索专辑"""
        logger.info(f"[RYM] 搜索: {query}")

        url = f"{self.base_url}/search/search.php?search_term={query}&search_type=albums"
        html = await self.request(url)

        if not html:
            return []

        soup = BeautifulSoup(html, "lxml")
        results = []

        for item in soup.select(".search_result, .result-item, tr[class*='release']")[:limit]:
            try:
                title_elem = item.select_one(".title a, .album_title a, h3 a")
                artist_elem = item.select_one(".artist a, h4 a")

                if not title_elem:
                    continue

                href = title_elem.get("href", "")

                album = AlbumMetadata(
                    title=title_elem.get_text(strip=True),
                    artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                    url=href if href.startswith("http") else self.base_url + href,
                    source="rym",
                    scraped_at=__import__('datetime').datetime.now().isoformat(),
                )

                score_elem = item.select_one(".score, [class*='score']")
                if score_elem:
                    score_match = re.search(r'([\d.]+)', score_elem.get_text())
                    if score_match:
                        album.scores["rym"] = {"score": float(score_match.group())}

                year_elem = item.select_one(".year, [class*='year']")
                if year_elem:
                    album.release_date = str(extract_year(year_elem.get_text()))

                results.append(album)

            except Exception as e:
                logger.error(f"[RYM] 解析搜索结果失败: {e}")
                continue

        logger.info(f"[RYM] 搜索到 {len(results)} 个结果")
        return results

    async def get_top_albums(self, limit: int = 20) -> List[AlbumMetadata]:
        """获取高分专辑榜单 - RYM有严格反爬，使用搜索代替"""
        logger.info(f"[RYM] 获取Top {limit} 专辑（通过搜索）")

        # RYM有严格的反爬，使用搜索作为替代方案
        # 搜索经典专辑关键词
        search_queries = ["classic rock", "jazz", "electronic", "experimental", "indie"]

        all_albums = []
        for query in search_queries:
            results = await self.search(query, limit=limit // len(search_queries) + 1)
            all_albums.extend(results)

            # 去重
            seen = set()
            unique_albums = []
            for a in all_albums:
                key = f"{a.title}{a.artist}"
                if key not in seen:
                    seen.add(key)
                    unique_albums.append(a)

            if len(unique_albums) >= limit:
                break

        result = unique_albums[:limit]
        logger.info(f"[RYM] 获取到 {len(result)} 张专辑")
        return result

    async def get_user_collection(self, username: str, limit: int = 50) -> List[AlbumMetadata]:
        """获取用户收藏"""
        logger.info(f"[RYM] 获取用户收藏: {username}")

        url = f"{self.base_url}/collection/{username}/"
        html = await self.request(url)

        if not html:
            return []

        soup = BeautifulSoup(html, "lxml")
        albums = []

        for item in soup.select(".collection_item, .album_item")[:limit]:
            try:
                title_elem = item.select_one(".title a, .album_title a")
                artist_elem = item.select_one(".artist a")

                if not title_elem:
                    continue

                href = title_elem.get("href", "")

                album = AlbumMetadata(
                    title=title_elem.get_text(strip=True),
                    artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                    url=self.base_url + href if href.startswith("/") else href,
                    source="rym",
                    scraped_at=__import__('datetime').datetime.now().isoformat(),
                )

                albums.append(album)

            except Exception as e:
                continue

        logger.info(f"[RYM] 获取用户 {username} 收藏 {len(albums)} 张")
        return albums
