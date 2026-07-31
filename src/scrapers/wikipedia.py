"""Wikipedia album fact supplement.

This module fills fields that structured music databases often do not expose:
recording time, concise release background, chart tables, and compact personnel
credits. It only adds facts that are explicitly present on the page.
"""
from __future__ import annotations

from datetime import datetime
import re
import urllib.parse
from typing import Any, List, Optional

from bs4 import BeautifulSoup
from loguru import logger

from src.scrapers.advanced_base import AlbumMetadata

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None


class WikipediaAlbumSupplement:
    base_url = "https://en.wikipedia.org"
    dbpedia_base_url = "https://dbpedia.org"

    async def apply(self, album: AlbumMetadata) -> bool:
        """Fetch and apply a likely Wikipedia album page."""
        source_status = album.popularity.setdefault("source_status", {})
        if not httpx or not album.title:
            source_status["charts"] = {
                "status": "unavailable",
                "reason": "Wikipedia supplement runtime or album identity unavailable",
            }
            return False

        headers = {
            "User-Agent": "MusicPodcastGenerator/1.0 (contact:fubinshu@supremind.com)",
            "Accept": "text/html,application/xhtml+xml",
        }

        try:
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
                searched_url = await self._search_page(client, album, headers)
                candidate_urls = [url for url in [searched_url, self.page_url_for(album)] if url]
                seen = set()
                for url in candidate_urls:
                    if url in seen:
                        continue
                    seen.add(url)
                    response = await client.get(url, headers=headers)
                    if response.status_code == 404:
                        continue
                    response.raise_for_status()
                    if self.apply_html(album, response.text, str(response.url)):
                        source_status["charts"] = {
                            "status": "present" if album.chart_positions else "verified_none",
                            "reason": "Wikipedia album page parsed",
                            "url": str(response.url),
                        }
                        return True
        except Exception as exc:
            logger.debug(f"[Wikipedia] supplement failed for {album.artist} - {album.title}: {exc}")

        changed = await self.apply_dbpedia(album)
        source_status["charts"] = {
            "status": "present" if album.chart_positions else "unavailable",
            "reason": "Wikipedia chart table unavailable; DBpedia fallback checked",
        }
        return changed

    async def apply_dbpedia(self, album: AlbumMetadata) -> bool:
        """Fallback to DBpedia's Wikipedia-derived structured mirror."""
        if not httpx or not album.title:
            return False
        slug = self._dbpedia_slug(album)
        if not slug:
            return False
        url = f"{self.dbpedia_base_url}/data/{slug}.json"
        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                response = await client.get(url, headers={"User-Agent": "MusicPodcastGenerator/1.0"})
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            logger.debug(f"[DBpedia] supplement failed for {album.artist} - {album.title}: {exc}")
            return False

        resource_url = f"http://dbpedia.org/resource/{slug}"
        resource = data.get(resource_url, {})
        if not resource:
            return False
        if not self._dbpedia_identity_matches(album, resource):
            return False

        changed = self.apply_dbpedia_resource(album, resource)
        if changed:
            album.source_evidence.append({
                "field": "supplemental_facts",
                "source": "DBpedia",
                "note": "dbpedia structured facts supplement",
                "location": "录制时间、发行事实与媒体索引",
                "url": f"{self.dbpedia_base_url}/page/{slug}",
            })
        return changed

    def apply_dbpedia_resource(self, album: AlbumMetadata, resource: dict) -> bool:
        changed = False
        released = self._dbpedia_first_value(resource, "http://dbpedia.org/property/released")
        if released and self._should_replace_release_date(album.release_date, released):
            album.release_date = released
            changed = True

        recorded = self._dbpedia_first_value(resource, "http://dbpedia.org/property/recorded")
        if recorded and self._is_blank(album.recording_year):
            album.recording_year = recorded
            changed = True

        label = self._dbpedia_resource_label(self._dbpedia_first_value(resource, "http://dbpedia.org/property/label"))
        if label and self._is_blank(album.label):
            album.label = label
            changed = True

        studio = self._dbpedia_resource_label(self._dbpedia_first_value(resource, "http://dbpedia.org/property/studio"))
        if studio:
            album.personnel.setdefault("studio", [])
            if studio not in album.personnel["studio"]:
                album.personnel["studio"].append(studio)
                changed = True

        producer = self._dbpedia_first_value(resource, "http://dbpedia.org/property/producer")
        if producer:
            album.personnel.setdefault("production", [])
            for name in [part.strip() for part in producer.split(",") if part.strip()]:
                if name not in album.personnel["production"]:
                    album.personnel["production"].append(name)
                    changed = True

        for value in self._dbpedia_values(resource, "http://dbpedia.org/property/genre"):
            genre = self._dbpedia_resource_label(value)
            if genre and genre not in album.genres:
                album.genres.append(genre)
                changed = True

        review_sources = [
            self._dbpedia_resource_label(value)
            for value in self._dbpedia_values(resource, "http://dbpedia.org/property/rev")
        ]
        review_sources = [item for item in review_sources if item]
        if review_sources and not any(review.get("source") == "DBpedia review index" for review in album.reviews):
            album.reviews.append({
                "source": "DBpedia review index",
                "quote": "DBpedia 的专业评价索引列出 " + "、".join(review_sources[:6]) + " 等媒体，可作为后续媒体评价核对入口。",
                "url": f"{self.dbpedia_base_url}/page/{self._dbpedia_slug(album)}",
            })
            changed = True

        return changed

    def _dbpedia_slug(self, album: AlbumMetadata) -> str:
        return urllib.parse.quote((album.title or "").replace(" ", "_"))

    def _dbpedia_identity_matches(self, album: AlbumMetadata, resource: dict) -> bool:
        if not album.artist:
            return True
        artist_values = self._dbpedia_values(resource, "http://dbpedia.org/property/artist")
        if not artist_values:
            return True
        artist_norm = self._norm(album.artist)
        return any(artist_norm in self._norm(self._dbpedia_resource_label(value)) for value in artist_values)

    def _dbpedia_values(self, resource: dict, key: str) -> List[str]:
        values = []
        for item in resource.get(key, []) or []:
            value = item.get("value", "")
            if value:
                values.append(str(value))
        return values

    def _dbpedia_first_value(self, resource: dict, key: str) -> str:
        values = self._dbpedia_values(resource, key)
        return values[0] if values else ""

    def _dbpedia_resource_label(self, value: str) -> str:
        if not value:
            return ""
        if value.startswith("http://dbpedia.org/resource/"):
            value = value.rsplit("/", 1)[-1]
        return urllib.parse.unquote(value).replace("_", " ").strip()

    def page_url_for(self, album: AlbumMetadata) -> str:
        slug = urllib.parse.quote((album.title or "").replace(" ", "_"))
        return f"{self.base_url}/wiki/{slug}"

    async def _search_page(self, client: Any, album: AlbumMetadata, headers: dict) -> str:
        query = f"{album.artist} {album.title} album".strip()
        params = {"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 5}
        response = await client.get(f"{self.base_url}/w/api.php", params=params, headers=headers)
        response.raise_for_status()
        results = response.json().get("query", {}).get("search", [])
        for item in results:
            title = item.get("title", "")
            if self._norm(album.title) in self._norm(title):
                return f"{self.base_url}/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        return ""

    def apply_html(self, album: AlbumMetadata, html: str, url: str) -> bool:
        soup = BeautifulSoup(html, "lxml")
        changed = False

        infobox = soup.select_one("table.infobox")
        if infobox:
            changed = self._apply_infobox(album, infobox) or changed

        changed = self._apply_background(album, soup) or changed
        changed = self._apply_personnel(album, soup) or changed
        changed = self._apply_charts(album, soup) or changed
        album.popularity.setdefault("source_status", {})["charts"] = {
            "status": "present" if album.chart_positions else "verified_none",
            "reason": "Wikipedia album page parsed",
            "url": url,
        }

        if changed:
            album.source_evidence.append({
                "field": "supplemental_facts",
                "source": "Wikipedia",
                "note": "infobox, charts and personnel supplement",
                "location": "录制时间、榜单与背景",
                "url": url,
            })
        return changed

    def _apply_infobox(self, album: AlbumMetadata, infobox: BeautifulSoup) -> bool:
        changed = False
        for row in infobox.select("tr"):
            header = row.find("th")
            cell = row.find("td")
            if not header or not cell:
                continue
            key = self._clean(header.get_text(" ", strip=True)).lower()
            value = self._clean(cell.get_text(" ", strip=True))
            if not value:
                continue
            if key == "released":
                parsed = self._parse_english_date(value)
                if parsed and self._should_replace_release_date(album.release_date, parsed):
                    album.release_date = parsed
                    if album.release_region in {"美国", "US"}:
                        album.release_region = ""
                    changed = True
            elif key == "recorded" and self._is_blank(album.recording_year):
                album.recording_year = value
                changed = True
            elif key == "studio":
                album.personnel.setdefault("studio", [])
                if value not in album.personnel["studio"]:
                    album.personnel["studio"].append(value)
                    changed = True
            elif key == "genre":
                for genre in self._cell_values(cell):
                    if genre and genre not in album.genres:
                        album.genres.append(genre)
                        changed = True
            elif key == "length" and self._is_blank(album.duration):
                duration = self._parse_duration(value)
                if duration:
                    album.duration = duration
                    changed = True
            elif key == "label" and self._is_blank(album.label):
                album.label = value
                changed = True
            elif key == "producer":
                producers = self._cell_values(cell)
                if producers:
                    album.personnel.setdefault("production", [])
                    for producer in producers:
                        if producer not in album.personnel["production"]:
                            album.personnel["production"].append(producer)
                            changed = True
        return changed

    def _apply_background(self, album: AlbumMetadata, soup: BeautifulSoup) -> bool:
        if not self._is_blank(album.background):
            return False
        for paragraph in soup.select("p"):
            text = self._clean(paragraph.get_text(" ", strip=True))
            if len(text) < 80:
                continue
            if self._norm(album.title) in self._norm(text) or "album" in self._norm(text):
                album.background = text[:700]
                return True
        return False

    def _apply_personnel(self, album: AlbumMetadata, soup: BeautifulSoup) -> bool:
        changed = False
        text_blocks: List[str] = []
        for table in soup.select("table.col-begin"):
            text_blocks.append(self._clean(table.get_text(" ", strip=True)))
        for heading in soup.find_all(["h2", "h3"]):
            if "Personnel" not in heading.get_text(" ", strip=True):
                continue
            node = heading.find_next_sibling()
            while node and node.name not in {"h2", "h3"}:
                if node.name in {"ul", "p", "table"}:
                    text_blocks.append(self._clean(node.get_text(" ", strip=True)))
                node = node.find_next_sibling()

        for text in text_blocks:
            for name, roles in self._personnel_pairs(text):
                target_groups = []
                role_norm = self._norm(roles)
                if "production" in role_norm or "producer" in role_norm:
                    target_groups.append("production")
                if "engineering" in role_norm or "engineer" in role_norm:
                    target_groups.append("engineering")
                if "mixing" in role_norm or "mixed" in role_norm:
                    target_groups.append("mixing")
                for group in target_groups:
                    album.personnel.setdefault(group, [])
                    if name not in album.personnel[group]:
                        album.personnel[group].append(name)
                        changed = True
        return changed

    def _apply_charts(self, album: AlbumMetadata, soup: BeautifulSoup) -> bool:
        changed = False
        for table in soup.find_all("table"):
            caption = table.find("caption")
            if not caption or "Chart" not in caption.get_text(" ", strip=True):
                continue
            for row in table.select("tr"):
                cells = [self._clean(cell.get_text(" ", strip=True)) for cell in row.find_all(["th", "td"])]
                if len(cells) < 2 or "Chart" in cells[0]:
                    continue
                position_match = re.search(r"\d+", cells[1])
                if not position_match:
                    continue
                self._add_chart(album, cells[0], position_match.group(0))
                changed = True

        body_text = self._clean(soup.get_text(" ", strip=True))
        if "Billboard 200" in body_text:
            match = re.search(r"number\s+(\d+)\s+on\s+the\s+Billboard\s+200", body_text, re.I)
            if match:
                changed = self._add_chart(album, "Billboard 200", match.group(1)) or changed
        if "Top Heatseekers" in body_text and "topped" in body_text:
            changed = self._add_chart(album, "Top Heatseekers Albums", "1") or changed
        if "UK Albums Chart" in body_text:
            match = re.search(r"number\s+(\d+)\s+on\s+the\s+UK\s+Albums\s+Chart", body_text, re.I)
            if match:
                changed = self._add_chart(album, "UK Albums Chart", match.group(1)) or changed
        return changed

    def _add_chart(self, album: AlbumMetadata, chart: str, position: str) -> bool:
        chart = re.sub(r"\s*\[\s*\d+\s*\]\s*", "", chart).strip()
        item = {"chart": chart, "position": position}
        if item not in album.chart_positions:
            album.chart_positions.append(item)
            return True
        return False

    def _personnel_pairs(self, text: str) -> List[tuple[str, str]]:
        text = re.sub(r"\s+", " ", text)
        pattern = re.compile(r"([A-Z][A-Za-z0-9.'\"& ]{1,60}?)\s+[–-]\s+([^–-]+?)(?=\s+[A-Z][A-Za-z0-9.'\"& ]{1,60}?\s+[–-]\s+|$)")
        pairs = []
        for match in pattern.finditer(text):
            name = match.group(1).strip()
            roles = match.group(2).strip()
            name = re.sub(r"^(The Kills|Technical personnel)\s+", "", name).strip()
            if name and roles:
                pairs.append((name, roles))
        return pairs

    def _cell_values(self, cell: BeautifulSoup) -> List[str]:
        links = [self._clean(link.get_text(" ", strip=True)) for link in cell.find_all("a")]
        if links:
            return [item for item in links if item and not item.startswith("[")]
        text = self._clean(cell.get_text(" ", strip=True))
        return [part.strip() for part in re.split(r",|/|;", text) if part.strip()]

    def _parse_english_date(self, value: str) -> str:
        cleaned = re.sub(r"\s*\[\s*\d+\s*\]", "", value).strip()
        for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%Y"):
            try:
                parsed = datetime.strptime(cleaned, fmt)
            except ValueError:
                continue
            if fmt == "%Y":
                return str(parsed.year)
            return parsed.strftime("%Y-%m-%d")
        year_match = re.search(r"(19|20)\d{2}", cleaned)
        return year_match.group(0) if year_match else ""

    def _should_replace_release_date(self, current: Any, candidate: str) -> bool:
        if self._is_blank(candidate):
            return False
        if self._is_blank(current):
            return True
        current_text = str(current or "").strip()
        if re.fullmatch(r"(19|20)\d{2}", current_text) and re.match(r"^(19|20)\d{2}-\d{2}-\d{2}", candidate):
            return True
        current_date = self._date_tuple(current_text)
        candidate_date = self._date_tuple(candidate)
        if current_date and candidate_date:
            return candidate_date < current_date
        return False

    def _date_tuple(self, value: str) -> Optional[tuple[int, int, int]]:
        match = re.match(r"^((?:19|20)\d{2})-(\d{2})-(\d{2})", value or "")
        if not match:
            return None
        return (int(match.group(1)), int(match.group(2)), int(match.group(3)))

    def _parse_duration(self, value: str) -> str:
        match = re.search(r"(\d+)\s*:\s*(\d{2})", value)
        if match:
            return f"{int(match.group(1))}:{match.group(2)}"
        return ""

    def _clean(self, value: str) -> str:
        value = re.sub(r"\[\s*\d+\s*\]", "", value or "")
        value = value.replace("\xa0", " ")
        return re.sub(r"\s+", " ", value).strip()

    def _norm(self, value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()

    def _is_blank(self, value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str):
            return value.strip() in {"", "Unknown", "unknown", "待查", "未知", "N/A"}
        if isinstance(value, (list, dict)):
            return len(value) == 0
        return False
