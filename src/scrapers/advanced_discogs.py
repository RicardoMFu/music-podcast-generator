"""Discogs高级爬虫 v2.2 - httpx访问API + curl_cffi访问网页"""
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


class DiscogsAdvancedScraper(BaseAdvancedScraper):
    """Discogs高级爬虫 - API搜索 + 网页详情"""

    name = "discogs"
    base_url = "https://www.discogs.com"
    api_base = "https://api.discogs.com"
    _api_json_cache: dict = {}

    def __init__(self, engine: str = "curl", api_token: str = ""):
        super().__init__(engine)
        self.api_token = api_token
        self.request_delay = 1.5

    def _get_api_headers(self) -> dict:
        """获取Discogs API请求头"""
        headers = {
            "User-Agent": "MusicPodcastGenerator/1.0",
            "Accept": "application/json",
        }
        if self.api_token:
            headers["Authorization"] = f"Discogs token={self.api_token}"
        return headers

    def _allowed_request_hosts(self) -> List[str]:
        return ["discogs.com", "www.discogs.com", "api.discogs.com"]

    async def _api_get_json(self, client, url: str) -> dict:
        """GET Discogs JSON with a small 429 backoff."""
        use_cache = str(getattr(client.__class__, "__module__", "")).startswith("httpx")
        if use_cache and url in self._api_json_cache:
            return self._api_json_cache[url]
        headers = self._get_api_headers()
        last_error = None
        for attempt in range(3):
            response = await client.get(url, headers=headers)
            status_code = getattr(response, "status_code", 200)
            if status_code == 429:
                retry_after = getattr(response, "headers", {}).get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else 2.0 + attempt * 2.0
                except ValueError:
                    delay = 2.0 + attempt * 2.0
                logger.warning(f"[Discogs API] 429 限流，{delay:.1f}s 后重试: {url}")
                await asyncio.sleep(delay)
                last_error = response
                continue
            response.raise_for_status()
            data = response.json()
            if use_cache:
                self._api_json_cache[url] = data
            return data
        if last_error is not None:
            last_error.raise_for_status()
        return {}

    async def search_api(self, query: str, limit: int = 10) -> List[AlbumMetadata]:
        """使用Discogs官方API搜索"""
        import urllib.parse
        import httpx

        logger.info(f"[Discogs API] 搜索: {query}")

        encoded_query = urllib.parse.quote(query)
        master_url = f"{self.api_base}/database/search?q={encoded_query}&type=master&per_page={min(limit, 50)}"
        release_url = f"{self.api_base}/database/search?q={encoded_query}&type=release&per_page={min(limit, 50)}"

        try:
            headers = self._get_api_headers()

            async with httpx.AsyncClient(timeout=30.0) as client:
                data = await self._api_get_json(client, master_url)

                master_albums = await self._master_search_candidates(
                    client,
                    data.get("results", []),
                    query=query,
                    limit=limit,
                )

                if master_albums:
                    logger.info(f"[Discogs API] 搜索到 {len(master_albums)} 个 master 结果")
                    return master_albums[:limit]

                data = await self._api_get_json(client, release_url)

            albums = []
            for item in data.get("results", [])[:limit]:
                # 从title中分离艺术家和专辑名（格式：'Artist - Title'）
                title_full = item.get("title", "")
                parts = title_full.split(" - ", 1) if " - " in title_full else [title_full, "Unknown"]

                album = AlbumMetadata(
                    title=parts[-1] if len(parts) > 1 else title_full,
                    artist=parts[0] if len(parts) > 0 else "Unknown",
                    url=f"{self.base_url}/release/{item.get('id', '')}",
                    source="discogs",
                    scraped_at=__import__('datetime').datetime.now().isoformat(),
                )

                if "year" in item and item["year"]:
                    album.release_date = str(item["year"])

                if "genre" in item:
                    album.genres = item["genre"][:5] if isinstance(item["genre"], list) else [item["genre"]]
                if "style" in item:
                    album.styles = item["style"][:5] if isinstance(item["style"], list) else [item["style"]]

                # 封面图
                if "cover_image" in item:
                    album.personnel["cover_image"] = item["cover_image"]

                albums.append(album)

            logger.info(f"[Discogs API] 搜索到 {len(albums)} 个结果")
            return albums

        except Exception as e:
            logger.error(f"[Discogs API] 搜索失败: {e}")
            return []

    def _compact_identity(self, value: str) -> str:
        return "".join(char for char in (value or "").casefold() if char.isalnum())

    def _album_from_master_search_summary(self, item: dict) -> Optional[AlbumMetadata]:
        """Build a cheap master candidate before the service selects one target."""
        title_full = str(item.get("title") or "").strip()
        if not title_full:
            return None
        parts = title_full.split(" - ", 1) if " - " in title_full else ["Unknown", title_full]
        master_id = item.get("master_id") or item.get("id")
        album = AlbumMetadata(
            title=parts[-1].strip(),
            artist=parts[0].strip() or "Unknown",
            url=f"{self.base_url}/master/{master_id}" if master_id else self._absolute_discogs_url(item.get("uri", "")),
            source="discogs",
            scraped_at=__import__('datetime').datetime.now().isoformat(),
        )
        if item.get("year"):
            album.release_date = str(item["year"])
        if item.get("genre"):
            album.genres = item["genre"][:5] if isinstance(item["genre"], list) else [item["genre"]]
        if item.get("style"):
            album.styles = item["style"][:5] if isinstance(item["style"], list) else [item["style"]]
        album.popularity["discogs_master_id"] = master_id
        return album

    async def _master_search_candidates(
        self,
        client,
        results: List[dict],
        *,
        query: str,
        limit: int,
    ) -> List[AlbumMetadata]:
        """Return the whole recall pool, resolving only a direct identity hit."""
        items = list(results or [])[:max(1, min(limit, 50))]
        query_key = self._compact_identity(query)
        direct_matches: List[dict] = []
        for item in items:
            title_full = str(item.get("title") or "")
            parts = title_full.split(" - ", 1) if " - " in title_full else ["", title_full]
            full_key = self._compact_identity(title_full)
            title_key = self._compact_identity(parts[-1])
            if query_key and query_key in {full_key, title_key}:
                direct_matches.append(item)

        if direct_matches:
            try:
                resolved = await self._album_from_master_search_result(client, direct_matches[0])
            except Exception as exc:
                logger.warning(f"[Discogs API] master直接命中解析失败: {exc}")
                resolved = None
            if resolved:
                return [resolved]

        return [
            album
            for album in (self._album_from_master_search_summary(item) for item in items)
            if album is not None
        ]

    async def _album_from_master_search_result(self, client, item: dict) -> Optional[AlbumMetadata]:
        """Convert a Discogs master hit to the earliest release version candidate."""
        title_full = item.get("title", "")
        parts = title_full.split(" - ", 1) if " - " in title_full else [item.get("title", ""), ""]
        artist = parts[0] if parts else "Unknown"
        title = parts[-1] if len(parts) > 1 else item.get("title", "")
        master_id = item.get("master_id") or item.get("id")
        try:
            versions = await self._earliest_versions_for_master(client, str(master_id)) if master_id else []
        except Exception as exc:
            logger.warning(f"[Discogs API] master versions不可用: {master_id} {exc}")
            return None
        if not versions:
            return None
        version = versions[0] if versions else None

        album = AlbumMetadata(
            title=version.get("title", title) if version else title,
            artist=artist or "Unknown",
            url=f"{self.base_url}/release/{version.get('id')}" if version and version.get("id") else self._absolute_discogs_url(item.get("uri", "")),
            source="discogs",
            scraped_at=__import__('datetime').datetime.now().isoformat(),
        )

        source_item = version or item
        released = source_item.get("released") or source_item.get("year") or item.get("year")
        if released:
            album.release_date = str(released)
        album.format_types = self._format_values_from_versions(versions) or self._format_values_from_versions([source_item])
        label_value = source_item.get("label") or item.get("label") or []
        if isinstance(label_value, str):
            album.label = label_value
        elif label_value:
            album.label = ", ".join(str(value) for value in label_value[:4])
        catno = source_item.get("catno")
        if catno:
            album.catalog_number = str(catno)
        if item.get("genre"):
            album.genres = item["genre"][:5] if isinstance(item["genre"], list) else [item["genre"]]
        if item.get("style"):
            album.styles = item["style"][:5] if isinstance(item["style"], list) else [item["style"]]
        country = source_item.get("country") or item.get("country")
        if country:
            album.release_region = self._country_code_to_name(str(country))

        album.popularity.update({
            "discogs_master_id": master_id,
            "discogs_primary_release_id": version.get("id") if version else "",
            "discogs_earliest_version_ids": [entry.get("id") for entry in versions if entry.get("id")][:8],
            "discogs_version_basis": "master_versions_released_asc_official_tiebreak",
        })
        if album.url:
            album.source_evidence.append({
                "field": "release_detail",
                "source": "Discogs",
                "note": "master versions first-release candidates",
                "location": "首发版本、发行格式、厂牌与曲目",
                "url": album.url,
            })
        return album

    async def _first_version_for_master(self, client, master_id: str) -> Optional[dict]:
        """Return the first Discogs version when versions are sorted by release date."""
        versions = await self._earliest_versions_for_master(client, master_id)
        return versions[0] if versions else None

    async def _earliest_versions_for_master(self, client, master_id: str) -> List[dict]:
        """Return first-release-year Discogs versions sorted by release date.

        Discogs often stores only a year for older releases, so several formats
        can share the same earliest date. Keeping the first version as the
        primary release while carrying sibling format signals prevents the UI
        from dropping CD/LP/Digital information because of an arbitrary tie.
        """
        if not master_id:
            return []
        url = f"{self.api_base}/masters/{master_id}/versions?per_page=25&sort=released&sort_order=asc"
        versions = (await self._api_get_json(client, url)).get("versions", [])
        if not versions:
            return []
        main_release_id = await self._master_main_release_id(client, master_id)
        official_versions = [
            version for version in versions
            if self._version_priority(version, main_release_id)[:3] == (0, 0, 0)
        ] or versions
        first_key = self._release_year_key(official_versions[0].get("released") or official_versions[0].get("year"))
        if not first_key:
            return sorted(official_versions[:1], key=lambda version: self._version_priority(version, main_release_id))
        earliest = [
            version for version in official_versions
            if self._release_year_key(version.get("released") or version.get("year")) == first_key
        ]
        earliest = sorted(earliest, key=lambda version: self._version_priority(version, main_release_id))
        return earliest[:8] or sorted(official_versions[:1], key=lambda version: self._version_priority(version, main_release_id))

    async def _master_main_release_id(self, client, master_id: str) -> str:
        """Fetch Discogs main_release when available; ignore failures."""
        try:
            value = (await self._api_get_json(client, f"{self.api_base}/masters/{master_id}")).get("main_release")
            return str(value) if value else ""
        except Exception:
            return ""

    def _version_priority(self, version: dict, main_release_id: str = "") -> tuple:
        text = " ".join(
            str(value)
            for value in [
                version.get("title", ""),
                version.get("format", ""),
                version.get("label", ""),
                version.get("catno", ""),
                version.get("country", ""),
            ]
        ).lower()
        suspicious = int(any(token in text for token in ["unofficial", "bootleg", "counterfeit"]))
        reissue = int(any(token in text for token in ["reissue", "repress", "remaster", "remastered"]))
        promo = int(any(token in text for token in ["promo", "sampler", "test pressing"]))
        main_penalty = 0 if main_release_id and str(version.get("id", "")) == str(main_release_id) else 1
        released = str(version.get("released") or "")
        date_precision = 0 if re.fullmatch(r"\d{4}-\d{2}-\d{2}", released) else 1
        country = str(version.get("country") or "").lower()
        country_penalty = 0 if any(token in country for token in ["uk", "europe", "eu", "us", "united states"]) else 1
        catalog_penalty = 0 if version.get("catno") else 1
        return (suspicious, reissue, promo, main_penalty, date_precision, country_penalty, catalog_penalty)

    async def scrape_release(self, release_id: str) -> Optional[AlbumMetadata]:
        """通过API获取专辑详情"""
        import httpx

        logger.info(f"[Discogs API] 获取专辑: {release_id}")

        url = f"{self.api_base}/releases/{release_id}"
        headers = self._get_api_headers()

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                data = await self._api_get_json(client, url)

            return self._parse_api_response(data)

        except Exception as e:
            logger.error(f"[Discogs API] 获取详情失败: {e}")
            return None

    def _extract_release_id(self, url_or_id: str) -> str:
        """从Discogs release URL或纯数字中提取release id。"""
        value = (url_or_id or "").strip()
        if value.isdigit():
            return value
        match = re.search(r"/release/(\d+)", value)
        return match.group(1) if match else ""

    def _extract_master_id(self, url_or_id: str) -> str:
        """从 Discogs master URL 或纯数字 master id 中提取 master id。"""
        value = (url_or_id or "").strip()
        match = re.search(r"(?:^|/)master/(\d+)", value)
        return match.group(1) if match else ""

    def _absolute_discogs_url(self, value: str) -> str:
        value = (value or "").strip()
        if value.startswith("http"):
            return value if self._safe_request_url(value) else ""
        if value.startswith("/"):
            return f"{self.base_url}{value}"
        return value

    def _release_year_key(self, value) -> str:
        match = re.search(r"(19|20)\d{2}", str(value or ""))
        return match.group(0) if match else ""

    def _format_values_from_versions(self, versions: List[dict]) -> List[str]:
        values: List[str] = []
        for version in versions or []:
            raw_format = version.get("format") or []
            candidates = [raw_format] if isinstance(raw_format, str) else list(raw_format or [])
            catno = str(version.get("catno") or "")
            joined = " ".join(str(item) for item in candidates + [catno]).lower()
            candidates.extend(self._infer_format_tokens(joined))
            for candidate in candidates:
                text = str(candidate).strip()
                if text and text.lower() != "album" and text not in values:
                    values.append(text)
        return values[:8]

    def _infer_format_tokens(self, text: str) -> List[str]:
        inferred: List[str] = []
        if re.search(r"\bcd\b|compact disc|[a-z]+cd\d+", text):
            inferred.append("CD")
        if re.search(r"\blp\b|vinyl|[a-z]+lp\d+", text):
            inferred.append("Vinyl LP")
        if "digital" in text or "file" in text:
            inferred.append("Digital")
        return inferred

    def _parse_api_response(self, data: dict) -> AlbumMetadata:
        """解析API响应数据"""
        album = AlbumMetadata()
        album.source = "discogs"
        album.scraped_at = __import__('datetime').datetime.now().isoformat()

        # 基础信息
        album.title = data.get("title", "")
        album.url = data.get("uri") or data.get("resource_url", "")

        # 艺术家
        artists = data.get("artists", [])
        if artists:
            album.artist = " / ".join([a.get("name", "") for a in artists])
        else:
            album.artist = data.get("artists_sort", "Unknown")

        # 发行信息
        album.release_date = data.get("released", "")

        # 厂牌
        labels = data.get("labels", [])
        if labels:
            album.label = ", ".join([l.get("name", "") for l in labels])
            catnos = [l.get("catno", "") for l in labels if l.get("catno")]
            if catnos:
                album.catalog_number = catnos[0]

        # 格式
        formats = data.get("formats", [])
        album.format_types = [self._format_release_format(f) for f in formats if f.get("name")]

        # 流派
        album.genres = data.get("genres", [])
        album.styles = data.get("styles", [])

        # 曲目
        tracklist = data.get("tracklist", [])
        for t in tracklist:
            track_type = (t.get("type_", "") or "track").lower()
            if track_type in {"heading", "index", "subtotal"}:
                continue
            track = {
                "title": t.get("title", ""),
                "position": t.get("position", ""),
                "duration": t.get("duration", ""),
                "type": track_type,
            }
            album.tracks.append(track)
        album.track_count = len(album.tracks)

        # 时长计算
        durations = []
        for t in album.tracks:
            dur = t.get("duration", "")
            if dur:
                parts = dur.split(":")
                if len(parts) == 2:
                    try:
                        durations.append(int(parts[0]) * 60 + int(parts[1]))
                    except ValueError:
                        pass

        if durations:
            total = sum(durations)
            mins, secs = divmod(total, 60)
            album.duration = f"{mins}:{secs:02d}"

        # 评分
        community = data.get("community", {})
        have_count = community.get("have", 0) or 0
        want_count = community.get("want", 0) or 0
        rating = community.get("rating", {}) or {}
        release_id = data.get("id") or self._extract_release_id(album.url)
        master_id = data.get("master_id") or ""
        source_url = f"{self.base_url}/release/{release_id}" if release_id else album.url
        album.scores["discogs"] = {
            "score": rating.get("average", 0) or 0,
            "count": rating.get("count", 0) or 0,
            "max": 5.0,
            "have": have_count,
            "want": want_count,
            "scope": "release",
            "release_id": release_id,
            "master_id": master_id,
            "source_url": source_url,
            "retrieved_at": album.scraped_at,
        }
        album.popularity.update({
            "discogs_have": have_count,
            "discogs_want": want_count,
        })

        # 封面图
        images = data.get("images", [])
        if images:
            for img in images:
                if img.get("type") == "primary":
                    album.personnel["cover_image"] = img.get("uri", "")
                    break

        self._parse_extraartists(data.get("extraartists", []), album)

        country = data.get("country", "")
        if country:
            album.release_region = self._country_code_to_name(country)

        if album.url:
            album.source_evidence.append({
                "field": "release_detail",
                "source": "Discogs",
                "note": "release API detail",
                "location": f"具体发行版本 #{release_id} 的格式、厂牌、曲目与版本评分" if release_id else "具体发行版本的格式、厂牌、曲目与版本评分",
                "url": source_url,
            })

        return album

    def _format_release_format(self, item: dict) -> str:
        name = item.get("name", "")
        descriptions = item.get("descriptions") or []
        if descriptions:
            return f"{name} ({', '.join(descriptions)})"
        return name

    def _parse_extraartists(self, extraartists: list, album: AlbumMetadata) -> None:
        production = []
        engineering = []
        mixing = []
        mastering = []
        for item in extraartists or []:
            name = item.get("name", "")
            role = item.get("role", "")
            role_lower = role.lower()
            if not name:
                continue
            if "producer" in role_lower:
                production.append(name)
            if "engineer" in role_lower:
                engineering.append(name)
            if "mix" in role_lower:
                mixing.append(name)
            if "master" in role_lower or "lacquer" in role_lower:
                mastering.append(name)
        if production:
            album.personnel["production"] = list(dict.fromkeys(production))[:6]
        if engineering:
            album.personnel["engineering"] = list(dict.fromkeys(engineering))[:6]
        if mixing:
            album.personnel["mixing"] = list(dict.fromkeys(mixing))[:4]
        if mastering:
            album.personnel["mastering"] = list(dict.fromkeys(mastering))[:4]

    def _country_code_to_name(self, code: str) -> str:
        countries = {
            "US": "美国",
            "GB": "英国",
            "UK": "英国",
            "JP": "日本",
            "DE": "德国",
            "FR": "法国",
            "CA": "加拿大",
            "AU": "澳大利亚",
            "NL": "荷兰",
            "BE": "比利时",
            "AT": "奥地利",
            "CH": "瑞士",
            "BR": "巴西",
            "MX": "墨西哥",
            "AR": "阿根廷",
            "PL": "波兰",
            "RU": "俄罗斯",
            "EU": "欧洲",
            "XE": "欧洲",
        }
        return countries.get((code or "").upper(), code)

    async def scrape_album(self, url_or_id: str) -> Optional[AlbumMetadata]:
        """爬取专辑详情"""
        logger.info(f"[Discogs] 爬取: {url_or_id}")

        # 优先尝试API获取详情
        release_id = self._extract_release_id(url_or_id)
        if release_id:
            album = await self.scrape_release(release_id)
            if album:
                return album
        master_id = self._extract_master_id(url_or_id)
        if master_id:
            import httpx

            async with httpx.AsyncClient(timeout=30.0) as client:
                version = await self._first_version_for_master(client, master_id)
            if version and version.get("id"):
                album = await self.scrape_release(str(version["id"]))
                if album:
                    album.popularity.update({
                        "discogs_master_id": master_id,
                        "discogs_primary_release_id": version.get("id"),
                        "discogs_version_basis": "master_versions_released_asc_official_tiebreak",
                    })
                    return album

        # 回退到网页解析
        if url_or_id.startswith("http") or url_or_id.startswith("/"):
            url = self._absolute_discogs_url(url_or_id)
        else:
            url = f"{self.base_url}/release/{url_or_id}"
        if not url or not self._safe_request_url(url):
            logger.warning(f"[Discogs] 拒绝不安全或非Discogs URL: {url_or_id}")
            return None

        html = await self.request(url)
        if not html:
            return None

        return self._parse_release_page(html, url)

    def _parse_release_page(self, html: str, url: str) -> Optional[AlbumMetadata]:
        """解析专辑页面"""
        soup = BeautifulSoup(html, "lxml")
        album = AlbumMetadata()
        album.url = url
        album.source = "discogs"
        album.scraped_at = __import__('datetime').datetime.now().isoformat()

        try:
            title_elem = soup.select_one("h1[class*='title'], h1.title, .release-title")
            if title_elem:
                album.title = title_elem.get_text(strip=True)

            artist_elem = soup.select_one("h1 a[href*='/artist/'], a[class*='artist'], .artist_name")
            if artist_elem:
                album.artist = artist_elem.get_text(strip=True)

            year_elem = soup.select_one(".year, [class*='year'], .release_date")
            if year_elem:
                album.release_date = str(extract_year(year_elem.get_text()))

            label_elem = soup.select_one(".label a, [class*='label']")
            if label_elem:
                album.label = label_elem.get_text(strip=True)

            format_elems = soup.select(".format a, [class*='format']")
            album.format_types = [f.get_text(strip=True) for f in format_elems[:3]]

            genre_elems = soup.select(".genre a, [class*='genre'] a")
            album.genres = [g.get_text(strip=True) for g in genre_elems[:5]]

            styles_elems = soup.select(".style a, [class*='style'] a")
            album.styles = [s.get_text(strip=True) for s in styles_elems[:5]]

            for row in soup.select(".tracklist tr, .tracklist-item"):
                position = row.select_one(".position, .track_pos")
                title_td = row.select_one(".title")
                duration = row.select_one(".duration")

                if title_td:
                    track = {
                        "position": position.get_text(strip=True) if position else "",
                        "title": title_td.get_text(strip=True),
                        "duration": duration.get_text(strip=True) if duration else "",
                    }
                    album.tracks.append(track)

            album.track_count = len(album.tracks)

            rating_elem = soup.select_one(".community_rating, [class*='rating'] .score")
            if rating_elem:
                score_text = rating_elem.get_text(strip=True)
                score_match = re.search(r'([\d.]+)', score_text)
                if score_match:
                    release_id = self._extract_release_id(url)
                    if release_id:
                        album.scores["discogs"] = {
                            "score": float(score_match.group()),
                            "max": 5.0,
                            "scope": "release",
                            "release_id": release_id,
                            "source_url": f"{self.base_url}/release/{release_id}",
                            "retrieved_at": album.scraped_at,
                        }

            if not album.title and not album.artist:
                logger.debug(f"[Discogs] 页面未解析出有效发行身份，忽略: {url}")
                return None

            logger.info(f"[Discogs] 解析成功: {album.title} - {album.artist}")
            return album

        except Exception as e:
            logger.error(f"[Discogs] 解析页面失败: {e}")
            return None

    async def search(self, query: str, limit: int = 10) -> List[AlbumMetadata]:
        """搜索专辑"""
        return await self.search_api(query, limit)

    async def get_top_albums(self, limit: int = 20) -> List[AlbumMetadata]:
        """获取热门专辑"""
        logger.info(f"[Discogs] 获取Top {limit} 专辑")
        # 通过API搜索经典专辑
        return await self.search_api("classic rock vinyl", limit)
