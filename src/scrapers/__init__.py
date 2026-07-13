"""Scrapers模块 - 音乐数据采集 v2.0

支持多种爬虫引擎：
- curl_cffi: 模拟浏览器TLS指纹，推荐
- httpx: 异步HTTP客户端
- Playwright: 浏览器自动化（绕过Cloudflare）
"""
from src.scrapers.base import BaseScraper, ScrapedAlbum, ScrapedTrack
from src.scrapers.musicbrainz import MusicBrainzScraper

# 基础爬虫
from src.scrapers.rym import RateYourMusicScraper
from src.scrapers.pitchfork import PitchforkScraper
from src.scrapers.discogs import DiscogsScraper

# 高级爬虫（支持curl_cffi）
from src.scrapers.advanced_base import (
    BaseAdvancedScraper,
    AlbumMetadata,
    DataExporter,
    create_scraper,
    safe_get,
    extract_year,
    parse_duration,
)
from src.scrapers.advanced_rym import RYMAdvancedScraper
from src.scrapers.advanced_discogs import DiscogsAdvancedScraper
from src.scrapers.advanced_pitchfork import PitchforkAdvancedScraper

# Playwright爬虫（用于绕过Cloudflare）
from src.scrapers.playwright_scraper import (
    PlaywrightScraper,
    RYMPlaywrightScraper,
    PitchforkPlaywrightScraper,
    DiscogsPlaywrightScraper,
)

# 精英级采集器（半自动实例质量）
from src.scrapers.elite_scraper import (
    EliteAlbumScraper,
    ElitePodcastScriptGenerator,
    scrape_elite_album,
    scrape_and_generate_script,
)
from src.scrapers.service import (
    ScrapeResult,
    build_collection_summary,
    fetch_albums,
    merge_album_metadata,
    normalize_engine,
    normalize_source,
)

__all__ = [
    # 基础爬虫
    "BaseScraper",
    "ScrapedAlbum",
    "ScrapedTrack",
    "MusicBrainzScraper",
    "RateYourMusicScraper",
    "PitchforkScraper",
    "DiscogsScraper",
    # 高级爬虫
    "BaseAdvancedScraper",
    "AlbumMetadata",
    "DataExporter",
    "create_scraper",
    "RYMAdvancedScraper",
    "DiscogsAdvancedScraper",
    "PitchforkAdvancedScraper",
    # 精英级采集器
    "EliteAlbumScraper",
    "ElitePodcastScriptGenerator",
    "scrape_elite_album",
    "scrape_and_generate_script",
    "ScrapeResult",
    "build_collection_summary",
    "fetch_albums",
    "merge_album_metadata",
    "normalize_engine",
    "normalize_source",
    # 工具函数
    "safe_get",
    "extract_year",
    "parse_duration",
    # Playwright爬虫
    "PlaywrightScraper",
    "RYMPlaywrightScraper",
    "PitchforkPlaywrightScraper",
    "DiscogsPlaywrightScraper",
]
