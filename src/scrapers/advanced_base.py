"""高级爬虫方案 v2.0 - 2024-2025最新技术栈"""
import asyncio
import ipaddress
import json
import time
import re
import unicodedata
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from pathlib import Path
from loguru import logger
from datetime import datetime
from urllib.parse import urlparse
from src.scrapers.scrapling_adapter import ScraplingClient, ScraplingRequestProfile, ScraplingFetchResult

# ============================================================
# 核心爬虫库选择策略
# ============================================================

# 1. curl_cffi - 模拟浏览器TLS指纹，最推荐
try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    logger.warning("[Scraper] curl_cffi未安装，部分站点可能无法访问")

# 2. httpx - 异步HTTP客户端
try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

# 3. undetected-chromedriver - 反检测Chrome
try:
    import undetected_chromedriver as uc
    UNDETECTED_AVAILABLE = True
except ImportError:
    UNDETECTED_AVAILABLE = False
    logger.warning("[Scraper] undetected-chromedriver未安装")

# 4. Playwright - 浏览器自动化
try:
    from playwright.async_api import async_playwright, Browser
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning("[Scraper] Playwright未安装")


# ============================================================
# 数据结构 - 按半自动参考格式
# ============================================================

@dataclass
class AlbumMetadata:
    """专辑元数据 - 完整格式"""
    # 基础信息
    title: str = ""
    artist: str = ""
    album_type: str = "Studio Album"  # Studio Album / Live Album / Compilation
    release_date: str = ""  # 格式: YYYY-MM-DD
    release_region: str = ""  # 例如: 美国, 英国, 日本
    recording_year: str = ""

    # 格式与发行
    format_types: List[str] = field(default_factory=list)  # CD, LP, Digital
    label: str = ""
    catalog_number: str = ""

    # 风格与语言
    genres: List[str] = field(default_factory=list)
    styles: List[str] = field(default_factory=list)
    language: str = "英语"

    # 时长与曲目
    duration: str = ""  # 格式: HH:MM:SS
    track_count: int = 0
    tracks: List[Dict[str, Any]] = field(default_factory=list)

    # 评分数据
    scores: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # 格式: {"rym": {"score": 3.44, "count": 2344}, "pitchfork": {"score": 6.8}, "discogs": {"score": 4.04}}

    # 市场热度与排序依据
    popularity: Dict[str, Any] = field(default_factory=dict)
    # 格式: {"trend_score": 82.5, "relevance_score": 95.0, "basis": ["discogs_have", "chart_position"]}

    # 可追溯信息源摘要
    source_evidence: List[Dict[str, str]] = field(default_factory=list)
    # 格式: [{"field": "tracks", "source": "discogs", "note": "12 tracks"}]

    # 榜单成绩
    chart_positions: List[Dict[str, str]] = field(default_factory=list)
    # 格式: [{"chart": "Billboard 200", "position": "133"}, ...]

    # 背景故事
    background: str = ""

    # 制作团队
    personnel: Dict[str, List[str]] = field(default_factory=dict)
    # 格式: {"production": [], "engineering": [], "mixing": []}

    # 媒体评价
    reviews: List[Dict[str, str]] = field(default_factory=list)
    # 格式: [{"source": "AllMusic", "quote": "..."}, ...]

    # 技术信息
    url: str = ""
    source: str = ""
    scraped_at: str = ""

    def to_podcast_format(self) -> str:
        """转换为播客口播格式"""
        # 评分文本
        score_texts = []
        for platform, data in self.scores.items():
            score = data.get("score", "N/A")
            count = data.get("count", "")
            count_text = f"（{count}条评分）" if count else ""
            score_texts.append(f"{platform.upper()}：{score}{count_text}")

        # 代表曲目
        highlights = []
        if self.tracks:
            for t in self.tracks[:3]:
                if isinstance(t, dict):
                    highlights.append(t.get("title", ""))

        # 榜单文本
        chart_texts = []
        for c in self.chart_positions[:5]:
            chart_texts.append(f"{c.get('chart', '')} 第{c.get('position', '')}位")

        result = f"""📀 专辑简介：《{self.title}》— {self.artist}
• 类型：{self.album_type}
• 发行日期：{self.release_date}
• 发行格式：{' / '.join(self.format_types) if self.format_types else '未知'}
• 厂牌：{self.label}
• 风格：{' / '.join(self.genres[:3]) if self.genres else '未知'}
• 语言：{self.language}
• 时长：{self.duration}
• 评分参考：{'；'.join(score_texts)}
• 曲目：共{self.track_count}首"""

        if highlights:
            result += f"（含代表作{'、'.join(highlights)}等）"

        if chart_texts:
            result += f"\n• 成绩：{'；'.join(chart_texts)}"

        if self.background:
            result += f"\n• 发行背景：{self.background[:200]}..."

        if self.personnel.get("production"):
            result += f"\n• 制作人员：{'、'.join(self.personnel['production'][:3])}"

        return result

    def to_json(self) -> Dict[str, Any]:
        """导出为JSON"""
        return asdict(self)

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "AlbumMetadata":
        """从JSON导入"""
        return cls(**data)


@dataclass
class ScrapedAlbum:
    """简化的专辑数据结构 - 向后兼容"""
    title: str
    artist: str
    year: int
    score: Optional[float] = None
    genre: List[str] = field(default_factory=list)
    url: str = ""
    source: str = ""
    raw_data: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# 爬虫基类 - 多种引擎支持
# ============================================================

class BaseAdvancedScraper(ABC):
    """高级爬虫基类 - 支持多种请求引擎"""

    name: str = "base"
    base_url: str = ""

    def __init__(self, engine: str = "auto"):
        """
        初始化爬虫
        engine: "auto" | "curl" | "httpx" | "scrapling" | "scrapling_dynamic" | "scrapling_stealth"
        """
        self.engine = engine
        self.session = None
        self.last_request_time = 0.0
        self.request_delay = 1.0  # 请求间隔（秒）
        self.max_retries = 3
        self._scrapling_client = ScraplingClient()

    def _allowed_request_hosts(self) -> List[str]:
        hosts = []
        for attr in ("base_url", "api_base"):
            host = _normalized_host(str(getattr(self, attr, "") or ""))
            if host and host not in hosts:
                hosts.append(host)
        return hosts

    def _safe_request_url(self, url: str) -> bool:
        return is_safe_fetch_url(url, self._allowed_request_hosts())

    def _get_browser_headers(self) -> Dict[str, str]:
        """获取模拟浏览器的请求头"""
        return {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
            "DNT": "1",
        }

    async def _wait_for_rate_limit(self):
        """速率限制"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_delay:
            await asyncio.sleep(self.request_delay - elapsed)
        self.last_request_time = time.time()

    async def _request_curl(self, url: str, **kwargs) -> Optional[str]:
        """使用 curl_cffi 请求"""
        if not CURL_CFFI_AVAILABLE:
            logger.error(f"[{self.name}] curl_cffi 不可用")
            return None

        headers = kwargs.pop("headers", self._get_browser_headers())

        try:
            response = curl_requests.get(
                url,
                headers=headers,
                impersonate="chrome",  # 模拟Chrome浏览器
                timeout=30,
                allow_redirects=True,
            )
            response.raise_for_status()
            return response.text
        except Exception as e:
            logger.error(f"[{self.name}] curl请求失败: {e}")
            return None

    async def _request_httpx(self, url: str, **kwargs) -> Optional[str]:
        """使用 httpx 异步请求"""
        if not HTTPX_AVAILABLE:
            logger.error(f"[{self.name}] httpx 不可用")
            return None

        headers = kwargs.pop("headers", self._get_browser_headers())

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url, headers=headers)
                response.raise_for_status()
                return response.text
        except Exception as e:
            logger.error(f"[{self.name}] httpx请求失败: {e}")
            return None

    def _looks_blocked(self, html: Optional[str]) -> bool:
        """Detect anti-bot/challenge pages so auto mode can escalate."""
        if not html:
            return False
        return ScraplingFetchResult(status=200, html=html).is_blocked

    async def _request_scrapling(self, url: str, engine: str = "scrapling", **kwargs) -> Optional[str]:
        """Use Scrapling's static/dynamic/stealth fetchers when available."""
        headers = kwargs.pop("headers", self._get_browser_headers())
        profile = ScraplingRequestProfile(
            headers=headers,
            wait_selector=kwargs.pop("wait_selector", ""),
            timeout_ms=int(kwargs.pop("timeout_ms", 60000)),
            adaptive_domain=kwargs.pop("adaptive_domain", self.name or ""),
            real_chrome=bool(kwargs.pop("real_chrome", True)),
            disable_resources=bool(kwargs.pop("disable_resources", True)),
            network_idle=bool(kwargs.pop("network_idle", True)),
            solve_cloudflare=bool(kwargs.pop("solve_cloudflare", True)),
            block_webrtc=bool(kwargs.pop("block_webrtc", True)),
        )
        result = await self._scrapling_client.fetch(url, engine=engine, profile=profile)
        if result.ok:
            logger.info(f"[{self.name}] Scrapling {result.mode} 请求成功: {url}")
            return result.html
        logger.warning(f"[{self.name}] Scrapling {result.mode} 请求未成功: status={result.status} reason={result.reason}")
        return None

    async def request(self, url: str, **kwargs) -> Optional[str]:
        """统一请求入口 - 自动选择最佳引擎"""
        if not self._safe_request_url(url):
            logger.warning(f"[{self.name}] 拒绝不安全或非白名单URL: {url}")
            return None
        await self._wait_for_rate_limit()

        if self.engine == "curl":
            return await self._request_curl(url, **kwargs)
        elif self.engine == "httpx":
            return await self._request_httpx(url, **kwargs)
        elif self.engine in {"scrapling", "scrapling_static", "scrapling_dynamic", "scrapling_stealth"}:
            return await self._request_scrapling(url, self.engine, **kwargs)
        else:
            # 自动选择：curl_cffi 快速探测；遇到阻断页再升级到 Scrapling；最后退回 httpx。
            if CURL_CFFI_AVAILABLE:
                result = await self._request_curl(url, **kwargs)
                if result and not self._looks_blocked(result):
                    return result
                if result and self._looks_blocked(result):
                    logger.warning(f"[{self.name}] curl 返回疑似反爬页面，升级 Scrapling: {url}")
                    scrapling_result = await self._request_scrapling(url, "scrapling_auto", **kwargs)
                    if scrapling_result:
                        return scrapling_result
            else:
                scrapling_result = await self._request_scrapling(url, "scrapling_auto", **kwargs)
                if scrapling_result:
                    return scrapling_result
            if HTTPX_AVAILABLE:
                result = await self._request_httpx(url, **kwargs)
                if result and not self._looks_blocked(result):
                    return result
            return None

    @abstractmethod
    async def scrape_album(self, url_or_id: str) -> Optional[AlbumMetadata]:
        """抓取单个专辑"""
        pass

    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> List[AlbumMetadata]:
        """搜索专辑"""
        pass


# ============================================================
# 通用解析工具
# ============================================================

def parse_duration(duration_str: str) -> str:
    """解析时长字符串为标准格式"""
    # 支持多种格式: "33:57", "33分57秒", "0:33:57"
    duration_str = duration_str.strip()

    if ":" in duration_str:
        parts = duration_str.split(":")
        if len(parts) == 3:
            return f"{parts[0]}小时{parts[1]}分{parts[2]}秒"
        elif len(parts) == 2:
            return f"{parts[0]}分{parts[1]}秒"
    elif "分" in duration_str or "秒" in duration_str:
        return duration_str
    else:
        return duration_str


def clean_html_text(html: str) -> str:
    """清理HTML标签，获取纯文本"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    return soup.get_text(separator=" ", strip=True)


def extract_year(text: str) -> int:
    """从文本中提取年份"""
    match = re.search(r"\b(19|20)\d{2}\b", text)
    return int(match.group()) if match else 0


def safe_get(d: Dict, *keys, default=None):
    """安全获取嵌套字典值"""
    for key in keys:
        if isinstance(d, dict):
            d = d.get(key, default)
        else:
            return default
    return d


LOCAL_FETCH_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def _normalized_host(value: str) -> str:
    parsed = urlparse(value or "")
    return (parsed.hostname or "").strip().lower()


def _host_is_private(host: str) -> bool:
    host = (host or "").strip().lower()
    if not host or host in LOCAL_FETCH_HOSTS or host.endswith(".localhost") or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast


def is_safe_fetch_url(url: str, allowed_hosts: Optional[List[str]] = None) -> bool:
    """Validate crawler targets before HTTP, browser, or sidecar fetches."""
    parsed = urlparse(url or "")
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower()
    if _host_is_private(host):
        return False
    allowed = [host_value.lower() for host_value in (allowed_hosts or []) if host_value]
    if not allowed:
        return True
    return any(host == allowed_host or host.endswith(f".{allowed_host}") for allowed_host in allowed)


def safe_path_component(value: str, fallback: str = "export", max_length: int = 80, reject_path: bool = True) -> str:
    """Return a filesystem-safe single path component, rejecting traversal."""
    raw = unicodedata.normalize("NFKC", str(value or "")).strip()
    if not raw:
        raw = fallback
    if reject_path and (Path(raw).is_absolute() or "/" in raw or "\\" in raw or ".." in raw):
        raise ValueError("名称不能包含路径、斜杠或 '..'")
    cleaned = re.sub(r'[\s<>:"/\\|?*\x00-\x1f]+', "_", raw).strip("._- ")
    if not cleaned:
        cleaned = fallback
    return cleaned[:max_length]


# ============================================================
# 数据导出与打包
# ============================================================

class DataExporter:
    """数据导出器"""

    def __init__(self, output_dir: str = "data/raw"):
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _safe_file_path(self, filename: str, suffix: str) -> Path:
        stem = safe_path_component(filename)
        filepath = (self.output_dir / f"{stem}{suffix}").resolve()
        if self.output_dir != filepath and self.output_dir not in filepath.parents:
            raise ValueError("导出路径越界")
        return filepath

    def _safe_package_dir(self, package_name: str) -> Path:
        stem = safe_path_component(package_name, fallback="package")
        package_dir = (self.output_dir / stem).resolve()
        if self.output_dir != package_dir and self.output_dir not in package_dir.parents:
            raise ValueError("数据包路径越界")
        return package_dir

    def _podcast_brief(self, album: AlbumMetadata) -> str:
        from src.scrapers.elite_scraper import ElitePodcastScriptGenerator

        return ElitePodcastScriptGenerator().generate_professional_album_brief(album)

    def export_json(self, albums: List[AlbumMetadata], filename: str) -> Path:
        """导出为JSON"""
        filepath = self._safe_file_path(filename, ".json")
        data = [a.to_json() for a in albums]

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"[Exporter] 已导出 {len(albums)} 张专辑到 {filepath}")
        return filepath

    def export_markdown(self, album: AlbumMetadata, filename: str) -> Path:
        """导出为Markdown格式（适合直接阅读）"""
        filepath = self._safe_file_path(filename, ".md")

        content = f"""# {album.title}

**艺术家**: {album.artist}
**发行日期**: {album.release_date} ({album.release_region})
**类型**: {album.album_type}
**厂牌**: {album.label}
**风格**: {', '.join(album.genres)}
**语言**: {album.language}
**时长**: {album.duration}
**曲目数**: {album.track_count}

---

## 评分

"""
        for platform, data in album.scores.items():
            score = data.get("score", "N/A")
            count = data.get("count", "")
            count_text = f"（{count}条评分）" if count else ""
            content += f"- **{platform.upper()}**: {score}{count_text}\n"

        if album.chart_positions:
            content += "\n## 榜单成绩\n\n"
            for c in album.chart_positions:
                content += f"- {c.get('chart', '')}: 第{c.get('position', '')}位\n"

        if album.background:
            content += f"\n## 发行背景\n\n{album.background}\n"

        if album.personnel.get("production"):
            content += f"\n## 制作人员\n\n"
            content += f"- 制作: {', '.join(album.personnel['production'][:5])}\n"

        if album.reviews:
            content += "\n## 媒体评价\n\n"
            for r in album.reviews:
                content += f"> {r.get('quote', '')} — *{r.get('source', '')}*\n\n"

        content += f"\n---\n\n*数据来源: {album.source}*\n*抓取时间: {album.scraped_at}*\n"

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"[Exporter] 已导出专辑到 {filepath}")
        return filepath

    def export_podcast_notes(self, album: AlbumMetadata, filename: str) -> Path:
        """导出为播客口播格式"""
        filepath = self._safe_file_path(f"{filename}_podcast", ".md")
        content = self._podcast_brief(album)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"[Exporter] 已导出播客素材到 {filepath}")
        return filepath

    def create_package(self, albums: List[AlbumMetadata], package_name: str) -> Path:
        """创建完整数据包"""
        package_dir = self._safe_package_dir(package_name)
        package_dir.mkdir(parents=True, exist_ok=True)

        # 元数据
        meta = {
            "package_name": package_name,
            "album_count": len(albums),
            "created_at": datetime.now().isoformat(),
            "sources": list(set(a.source for a in albums)),
        }

        with open(package_dir / "meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        # 每个专辑单独文件
        for album in albums:
            safe_name = safe_path_component(album.title, fallback="album", max_length=50, reject_path=False)
            album_dir = package_dir / safe_name
            album_dir.mkdir(exist_ok=True)

            # JSON格式
            with open(album_dir / "data.json", "w", encoding="utf-8") as f:
                json.dump(album.to_json(), f, ensure_ascii=False, indent=2)

            # Markdown格式
            with open(album_dir / "notes.md", "w", encoding="utf-8") as f:
                f.write(self._podcast_brief(album))

        # 汇总JSON
        all_data = {
            "meta": meta,
            "albums": [a.to_json() for a in albums],
        }

        with open(package_dir / "all_albums.json", "w", encoding="utf-8") as f:
            json.dump(all_data, f, ensure_ascii=False, indent=2)

        logger.info(f"[Exporter] 已创建数据包: {package_dir}")
        return package_dir


# ============================================================
# 工具函数
# ============================================================

def create_scraper(source: str, engine: str = "auto") -> BaseAdvancedScraper:
    """工厂函数：创建对应平台的爬虫"""
    source = source.lower()

    if source in ["rym", "rateyourmusic"]:
        from src.scrapers.advanced_rym import RYMAdvancedScraper
        return RYMAdvancedScraper(engine=engine)
    elif source in ["pitchfork"]:
        from src.scrapers.advanced_pitchfork import PitchforkAdvancedScraper
        return PitchforkAdvancedScraper(engine=engine)
    elif source in ["discogs"]:
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper
        return DiscogsAdvancedScraper(engine=engine)
    elif source in ["musicbrainz", "mb"]:
        from src.scrapers.musicbrainz import MusicBrainzScraper
        return MusicBrainzScraper()
    else:
        raise ValueError(f"未知的数据源: {source}")
