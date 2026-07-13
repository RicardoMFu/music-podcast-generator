"""Playwright爬虫 - 绕过Cloudflare反爬"""
import asyncio
from typing import Optional, List
from loguru import logger

try:
    from playwright.async_api import async_playwright, Browser, Page
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from src.scrapers.base import ScrapedAlbum


class PlaywrightScraper:
    """使用Playwright的爬虫 - 绕过Cloudflare"""

    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context = None

    async def __aenter__(self):
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError(
                "Playwright未安装，请运行:\n"
                "  pip install playwright\n"
                "  playwright install chromium"
            )

        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--disable-blink-features=AutomationControlled']
        )
        self.context = await self.browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            locale="en-US",
            viewport={"width": 1920, "height": 1080},
        )
        # 移除webdriver属性
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    async def fetch(self, url: str, wait_selector: str = None, timeout: int = 60000) -> Optional[str]:
        """获取页面HTML"""
        page = await self.context.new_page()

        try:
            logger.info(f"[Playwright] 正在访问: {url}")

            # 设置额外头
            await page.set_extra_http_headers({
                "Accept-Language": "en-US,en;q=0.9",
            })

            response = await page.goto(url, timeout=timeout, wait_until="networkidle")

            if response.status != 200:
                logger.error(f"[Playwright] HTTP状态码: {response.status}")
                return None

            # 等待Cloudflare挑战完成（如果有）
            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=30000)
                except Exception as e:
                    logger.warning(f"[Playwright] 未找到选择器: {wait_selector}, 继续...")

            # 等待额外加载
            await page.wait_for_timeout(2000)

            html = await page.content()
            logger.info(f"[Playwright] 获取到HTML: {len(html)} 字符")
            return html

        except Exception as e:
            logger.error(f"[Playwright] 请求失败: {e}")
            return None

        finally:
            await page.close()


class RYMPlaywrightScraper:
    """RYM Playwright爬虫"""

    name = "rym"
    base_url = "https://rateyourmusic.com"

    async def get_top_albums(self, limit: int = 20) -> List[ScrapedAlbum]:
        """获取RYM高分专辑"""
        logger.info("[RYM] 开始采集...")

        albums = []
        url = f"{self.base_url}/charts/top/albums/all-time/"

        try:
            async with PlaywrightScraper() as scraper:
                html = await scraper.fetch(url, wait_selector=".chart_detail_list")

                if not html:
                    logger.error("[RYM] 获取HTML失败")
                    return []

                # 解析（需要在事件循环中执行BeautifulSoup）
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "lxml")

                # 尝试多种选择器
                selectors = [
                    ".chart_detail_list tr.release",
                    ".chart-release",
                    ".rym-chart tbody tr",
                    "[class*='chart'] tr",
                ]

                rows = None
                for selector in selectors:
                    rows = soup.select(selector)
                    if rows:
                        logger.info(f"[RYM] 选择器 '{selector}' 匹配到 {len(rows)} 行")
                        break

                if not rows:
                    # 分析页面结构
                    all_classes = set()
                    for elem in soup.find_all(class_=True)[:50]:
                        all_classes.update(elem.get('class', []))
                    logger.info(f"[RYM] 页面类名样本: {list(all_classes)[:15]}")

                for row in (rows or [])[:limit]:
                    try:
                        title_elem = row.select_one(".album_title a, .title a, h3 a")
                        artist_elem = row.select_one(".album_artist a, .artist a, h4 a")

                        if not title_elem:
                            continue

                        title = title_elem.get_text(strip=True)
                        artist = artist_elem.get_text(strip=True) if artist_elem else "Unknown"

                        albums.append(ScrapedAlbum(
                            title=title,
                            artist=artist,
                            year=2024,
                            url=title_elem.get("href", ""),
                            source="rym",
                        ))
                    except Exception as e:
                        logger.debug(f"[RYM] 解析行失败: {e}")

        except Exception as e:
            logger.error(f"[RYM] 采集失败: {e}")

        logger.info(f"[RYM] 获取到 {len(albums)} 张专辑")
        return albums


class PitchforkPlaywrightScraper:
    """Pitchfork Playwright爬虫"""

    name = "pitchfork"
    base_url = "https://pitchfork.com"

    async def get_top_albums(self, limit: int = 20) -> List[ScrapedAlbum]:
        """获取Pitchfork Best New Music"""
        logger.info("[Pitchfork] 开始采集...")

        albums = []
        url = f"{self.base_url}/reviews/bestnewalbums/"

        try:
            async with PlaywrightScraper() as scraper:
                html = await scraper.fetch(url, wait_selector=".review")

                if not html:
                    return []

                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "lxml")

                for card in soup.select(".review")[:limit]:
                    try:
                        title_elem = card.select_one("h2, h3")
                        artist_elem = card.select_one("[class*='artist']")

                        if not title_elem:
                            continue

                        albums.append(ScrapedAlbum(
                            title=title_elem.get_text(strip=True),
                            artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                            year=2024,
                            source="pitchfork",
                        ))
                    except:
                        continue

        except Exception as e:
            logger.error(f"[Pitchfork] 采集失败: {e}")

        logger.info(f"[Pitchfork] 获取到 {len(albums)} 张专辑")
        return albums


class DiscogsPlaywrightScraper:
    """Discogs Playwright爬虫"""

    name = "discogs"
    base_url = "https://www.discogs.com"

    async def get_top_albums(self, limit: int = 20) -> List[ScrapedAlbum]:
        """获取Discogs热门专辑"""
        logger.info("[Discogs] 开始采集...")

        albums = []
        url = f"{self.base_url}/charts/top/albums"

        try:
            async with PlaywrightScraper() as scraper:
                html = await scraper.fetch(url, wait_selector=".chart-item")

                if not html:
                    return []

                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "lxml")

                for item in soup.select(".chart-item")[:limit]:
                    try:
                        title_elem = item.select_one(".title a, a[href*='/release/']")
                        artist_elem = item.select_one(".artist a")

                        if not title_elem:
                            continue

                        albums.append(ScrapedAlbum(
                            title=title_elem.get_text(strip=True),
                            artist=artist_elem.get_text(strip=True) if artist_elem else "Unknown",
                            year=2024,
                            source="discogs",
                        ))
                    except:
                        continue

        except Exception as e:
            logger.error(f"[Discogs] 采集失败: {e}")

        logger.info(f"[Discogs] 获取到 {len(albums)} 张专辑")
        return albums
