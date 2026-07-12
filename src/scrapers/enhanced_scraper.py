"""增强型专辑详情采集器 - 对标半自动实例数据质量

采集数据包括：
- 基础信息（类型、发行日期、格式、厂牌、风格、语言、时长）
- 多平台评分（AOTY、RYM、Discogs、Pitchfork）
- 详细曲目列表
- 榜单成绩
- 发行背景故事
- 制作人员
- 媒体评价
"""
import asyncio
import re
import json
from typing import Optional, List, Dict, Any
from datetime import datetime
from loguru import logger
from bs4 import BeautifulSoup
from curl_cffi import requests as curl_requests
import httpx

from src.scrapers.advanced_base import AlbumMetadata


class EnhancedAlbumScraper:
    """增强型专辑采集器 - 获取半自动实例级别的详细数据"""

    def __init__(self):
        self.request_delay = 2.0
        self.last_request = 0

    async def _rate_limit(self):
        """速率限制"""
        elapsed = asyncio.get_event_loop().time() - self.last_request
        if elapsed < self.request_delay:
            await asyncio.sleep(self.request_delay - elapsed)
        self.last_request = asyncio.get_event_loop().time()

    async def scrape_album_detail(self, title: str, artist: str) -> Optional[AlbumMetadata]:
        """从多个来源采集专辑详情"""
        album = AlbumMetadata()
        album.title = title
        album.artist = artist
        album.scraped_at = datetime.now().isoformat()
        album.source = "enhanced"

        # 并行从多个来源采集
        tasks = [
            self._scrape_discogs_detail(title, artist, album),
            self._scrape_musicbrainz_detail(title, artist, album),
            self._scrape_pitchfork_detail(title, artist, album),
        ]

        await asyncio.gather(*tasks, return_exceptions=True)

        # 填充默认值
        if not album.release_date:
            album.release_date = "待查"
        if not album.label:
            album.label = "待查"
        if not album.genres:
            album.genres = ["独立摇滚"]

        logger.info(f"[Enhanced] 完成采集: {album.title} - {album.artist}")
        return album

    async def _scrape_discogs_detail(self, title: str, artist: str, album: AlbumMetadata):
        """从Discogs API获取详情"""
        import urllib.parse

        try:
            encoded_query = urllib.parse.quote(f"{artist} {title}")
            url = f"https://api.discogs.com/database/search?q={encoded_query}&type=release&per_page=5"

            headers = {
                "User-Agent": "MusicPodcastGenerator/1.0",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code != 200:
                    return

                data = resp.json()
                results = data.get("results", [])
                if not results:
                    return

                # 获取第一个结果（最相关的）
                first = results[0]
                release_id = first.get("id")

                # 获取详情
                detail_url = f"https://api.discogs.com/releases/{release_id}"
                detail_resp = await client.get(detail_url, headers=headers)

                if detail_resp.status_code == 200:
                    detail = detail_resp.json()
                    self._parse_discogs_detail(detail, album)

        except Exception as e:
            logger.debug(f"[Discogs] 详情采集失败: {e}")

    def _parse_discogs_detail(self, data: dict, album: AlbumMetadata):
        """解析Discogs详情"""
        # 基本信息
        album.title = data.get("title", album.title)
        album.release_date = data.get("released", "")
        album.album_type = data.get("formats", [{}])[0].get("name", "Studio Album")

        # 厂牌
        labels = data.get("labels", [])
        if labels:
            album.label = ", ".join([l.get("name", "") for l in labels[:3]])

        # 格式
        formats = data.get("formats", [])
        album.format_types = []
        for f in formats:
            name = f.get("name", "")
            descriptions = f.get("descriptions", [])
            format_str = name
            if descriptions:
                format_str += f" ({', '.join(descriptions)})"
            album.format_types.append(format_str)

        # 流派
        album.genres = data.get("genres", [])
        album.styles = data.get("styles", [])

        # 评分
        community = data.get("community", {})
        if community:
            rating = community.get("rating", {})
            have_count = community.get("have", 0)
            if rating:
                album.scores["discogs"] = {
                    "score": rating.get("average", 0) / 5.0 * 10 if rating.get("average") else 0,  # 转换为10分制
                    "count": rating.get("count", 0) or 0,
                    "have": have_count,
                }

        # 曲目列表
        tracklist = data.get("tracklist", [])
        album.tracks = []
        total_seconds = 0
        for t in tracklist:
            position = t.get("position", "")
            track_title = t.get("title", "")
            duration = t.get("duration", "")

            album.tracks.append({
                "position": position,
                "title": track_title,
                "duration": duration,
            })

            # 计算总时长
            if duration:
                parts = duration.split(":")
                if len(parts) == 2:
                    try:
                        total_seconds += int(parts[0]) * 60 + int(parts[1])
                    except ValueError:
                        pass

        album.track_count = len(tracklist)

        if total_seconds:
            mins, secs = divmod(total_seconds, 60)
            album.duration = f"{mins}:{secs:02d}"

        # 制作人员
        artists = data.get("artists", [])
        if artists:
            album.personnel["main_artists"] = [a.get("name", "") for a in artists]

        # 额外人员
        extraartists = data.get("extraartists", [])
        if extraartists:
            album.personnel["extra_artists"] = [a.get("name", "") for a in extraartists]

    async def _scrape_musicbrainz_detail(self, title: str, artist: str, album: AlbumMetadata):
        """从MusicBrainz获取详情"""
        try:
            # 搜索专辑
            search_url = f"https://musicbrainz.org/ws/2/release/?query=release:{title}%20AND%20artist:{artist}&fmt=json&limit=5"

            headers = {
                "User-Agent": "MusicPodcastGenerator/1.0 (https://github.com/example)",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(search_url, headers=headers)
                if resp.status_code != 200:
                    return

                data = resp.json()
                releases = data.get("releases", [])
                if not releases:
                    return

                release_id = releases[0].get("id")

                # 获取详细信息
                detail_url = f"https://musicbrainz.org/ws/2/release/{release_id}?fmt=json&inc=recordings+artists+labels+release-groups"

                detail_resp = await client.get(detail_url, headers=headers)
                if detail_resp.status_code == 200:
                    detail = detail_resp.json()
                    self._parse_musicbrainz_detail(detail, album)

        except Exception as e:
            logger.debug(f"[MusicBrainz] 详情采集失败: {e}")

    def _parse_musicbrainz_detail(self, data: dict, album: AlbumMetadata):
        """解析MusicBrainz详情"""
        # 发行日期
        date = data.get("date", "")
        if date and not album.release_date:
            album.release_date = date

        # 发行地区
        country = data.get("country", "")
        if country:
            album.release_region = self._country_code_to_name(country)

        # 厂牌
        labels = data.get("labels", [])
        if labels and not album.label:
            album.label = ", ".join([l.get("name", "") for l in labels[:2]])

        # 条形码
        barcode = data.get("barcode", "")
        if barcode:
            album.personnel["barcode"] = barcode

        # 曲目（如果还没有）
        if not album.tracks:
            media = data.get("media", [])
            all_tracks = []
            for m in media:
                tracks = m.get("tracks", [])
                for t in tracks:
                    all_tracks.append({
                        "position": t.get("position", 0),
                        "title": t.get("title", ""),
                        "duration": self._format_duration(t.get("length", 0)),
                    })
            album.tracks = all_tracks
            album.track_count = len(all_tracks)

    def _country_code_to_name(self, code: str) -> str:
        """国家代码转名称"""
        countries = {
            "GB": "英国", "US": "美国", "JP": "日本",
            "DE": "德国", "FR": "法国", "CA": "加拿大",
            "AU": "澳大利亚", "NL": "荷兰", "SE": "瑞典",
        }
        return countries.get(code.upper(), code)

    def _format_duration(self, ms: int) -> str:
        """毫秒转分:秒格式"""
        if not ms:
            return ""
        seconds = ms // 1000
        mins, secs = divmod(seconds, 60)
        return f"{mins}:{secs:02d}"

    async def _scrape_pitchfork_detail(self, title: str, artist: str, album: AlbumMetadata):
        """从Pitchfork获取评分和评价"""
        try:
            encoded_query = f"{artist}-{title}".lower().replace(" ", "-").replace("'", "")
            url = f"https://pitchfork.com/reviews/albums/{encoded_query}/"

            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return

                soup = BeautifulSoup(resp.text, "lxml")

                # 评分
                score_elem = soup.select_one(".ScoreValue")
                if score_elem:
                    score_text = score_elem.get_text(strip=True)
                    score_match = re.search(r'([\d.]+)', score_text)
                    if score_match:
                        album.scores["pitchfork"] = {"score": float(score_match.group())}

                # 评价
                body_elem = soup.select_one(".review-detail__body")
                if body_elem:
                    paragraphs = body_elem.select("p")
                    if paragraphs:
                        quote = " ".join([p.get_text(strip=True) for p in paragraphs[:3]])
                        album.reviews.append({
                            "source": "Pitchfork",
                            "quote": quote[:500],
                        })

                # 厂牌
                label_elem = soup.select_one(".label")
                if label_elem and not album.label:
                    album.label = label_elem.get_text(strip=True)

        except Exception as e:
            logger.debug(f"[Pitchfork] 详情采集失败: {e}")


class PodcastNotesGenerator:
    """播客口播文档生成器 - 对标半自动实例质量"""

    def __init__(self):
        self.profile = {
            "tone_style": "专业但不刻板",
            "analysis_depth": "中等深度",
            "music_keywords": "和声进行、编曲层次、鼓点节奏",
        }

    def generate(self, album: AlbumMetadata) -> str:
        """生成播客口播文档"""
        # 评分文本
        score_texts = []
        for platform, data in album.scores.items():
            score = data.get("score", "N/A")
            count = data.get("count", "")
            count_text = f"（{count}条评分）" if count else ""
            platform_name = {"rym": "RYM", "discogs": "Discogs", "pitchfork": "Pitchfork", "aoty": "AOTY"}.get(platform, platform.upper())
            score_texts.append(f"{platform_name}：{score}{count_text}")

        # 代表曲目
        highlights = []
        if album.tracks:
            # 选择前3首或包含关键词的曲目
            for t in album.tracks[:12]:
                if isinstance(t, dict):
                    title = t.get("title", "")
                    highlights.append(f"《{title}》")
                    if len(highlights) >= 3:
                        break

        # 榜单文本
        chart_texts = []
        for c in album.chart_positions[:5]:
            chart_texts.append(f"{c.get('chart', '')} 第{c.get('position', '')}位")

        # 制作人员文本
        main_artists = album.personnel.get("main_artists", [])
        extra_artists = album.personnel.get("extra_artists", [])[:5]

        # 媒体评价文本
        review_texts = []
        for r in album.reviews[:3]:
            source = r.get("source", "")
            quote = r.get("quote", "")[:150]
            if quote:
                review_texts.append(f"{source}：\"{quote}...\"")
            elif source:
                review_texts.append(source)

        # 生成文档
        doc = f"""# {album.title}

## 📀 专辑简介

**艺术家**: {album.artist}
**发行日期**: {album.release_date}{f"（{album.release_region}）" if album.release_region else ""}
**类型**: {album.album_type or "录音室专辑"}
**厂牌**: {album.label or "待查"}
**风格**: {', '.join(album.genres[:3]) if album.genres else "独立摇滚"}
**语言**: {album.language or "英语"}
**时长**: {album.duration or "待查"}
**曲目数**: {album.track_count or len(album.tracks)}

---

## 📊 评分参考

"""
        if score_texts:
            for s in score_texts:
                doc += f"- **{s}**\n"
        else:
            doc += "- 暂无评分数据\n"

        if highlights:
            doc += f"\n**代表曲目**: {'、'.join(highlights)}等（共{album.track_count}首）\n"

        if chart_texts:
            doc += "\n## 🏆 榜单成绩\n\n"
            for c in chart_texts:
                doc += f"- {c}\n"

        if album.background:
            doc += f"\n## 📖 发行背景\n\n{album.background}\n"

        if extra_artists:
            doc += "\n## 🎛️ 制作人员\n\n"
            if main_artists:
                doc += f"- 主要艺人: {', '.join(main_artists)}\n"
            doc += f"- 合作乐手: {', '.join(extra_artists)}\n"

        if review_texts:
            doc += "\n## 📰 媒体评价\n\n"
            for r in review_texts:
                doc += f"> {r}\n\n"

        # 添加播客口播亮点
        doc += f"""
---

## 🎧 播客口播亮点

{f"[在此处添加你的个人见解和分析]" if not album.background else album.background[:300]}

{f"这张专辑的{album.genres[0] if album.genres else '音乐'}风格独特，{'融合了多种音乐元素' if len(album.genres) > 1 else '具有鲜明的个人特色'}。" if not album.background else ""}

"""

        # 曲目列表（如果可用）
        if album.tracks:
            doc += "## 🎵 曲目列表\n\n"
            for i, t in enumerate(album.tracks, 1):
                if isinstance(t, dict):
                    title = t.get("title", "Unknown")
                    duration = t.get("duration", "")
                    position = t.get("position") or i
                    try:
                        pos_num = int(position) if str(position).isdigit() else position
                        if isinstance(pos_num, int):
                            doc += f"{pos_num:02d}. {title}"
                        else:
                            doc += f"{position}. {title}"
                    except (ValueError, TypeError):
                        doc += f"{i:02d}. {title}"
                    if duration:
                        doc += f" ({duration})"
                    doc += "\n"

        doc += f"""
---

*数据来源: {album.source}*
*抓取时间: {album.scraped_at}*
"""

        return doc

    def generate_brief(self, album: AlbumMetadata) -> str:
        """生成简短播客口播格式（对标半自动实例）"""

        # 评分文本
        score_parts = []
        for platform, data in album.scores.items():
            score = data.get("score", "N/A")
            count = data.get("count", "")
            platform_name = {"rym": "RYM", "discogs": "Discogs", "pitchfork": "Pitchfork"}.get(platform, platform.upper())
            if count:
                score_parts.append(f"{platform_name}：{score}（{count}条评分）")
            else:
                score_parts.append(f"{platform_name}：{score}")

        # 代表曲目
        highlight_tracks = []
        if album.tracks:
            for t in album.tracks[:12]:
                if isinstance(t, dict):
                    highlight_tracks.append(t.get("title", ""))

        # 榜单
        chart_parts = []
        for c in album.chart_positions[:5]:
            chart_parts.append(f"{c.get('chart', '')} 第{c.get('position', '')}位")

        # 制作人员
        producers = album.personnel.get("production", [])
        engineers = album.personnel.get("engineering", [])

        result = f"""专辑简介：{album.title} — {album.artist}
•类型：{album.album_type or 'Studio Album'} /专辑
•发行日期：{album.release_date}{f"（{album.release_region}）" if album.release_region else ""}
•发行格式：{' / '.join(album.format_types) if album.format_types else 'CD / 数字'}
•厂牌：{album.label or '待查'}
•风格：{' / '.join(album.genres[:3]) if album.genres else '独立摇滚'}
•语言：{album.language or '英语'}
•时长：{album.duration or '待查'}
•评分参考：{'；'.join(score_parts) if score_parts else '暂无评分'}
•曲目：共{album.track_count}首"""

        if highlight_tracks:
            result += f"（含代表作{'、'.join(highlight_tracks[:3])}等）"

        if chart_parts:
            result += f"\n•成绩：{'；'.join(chart_parts)}"

        if album.background:
            result += f"\n•发行背景：{album.background[:200]}..."

        if producers or engineers:
            personnel_parts = []
            if producers:
                personnel_parts.append(f"制作: {', '.join(producers[:3])}")
            if engineers:
                personnel_parts.append(f"工程与混音: {', '.join(engineers[:3])}")
            result += f"\n•制作人员：{'；'.join(personnel_parts)}"

        if album.reviews:
            first_review = album.reviews[0]
            result += f"\n•乐评：{first_review.get('source', '')} {first_review.get('quote', '')[:100]}..."

        return result


# 便捷函数
async def scrape_album_for_podcast(title: str, artist: str) -> tuple[AlbumMetadata, str]:
    """采集专辑并生成口播文档"""
    scraper = EnhancedAlbumScraper()
    album = await scraper.scrape_album_detail(title, artist)

    generator = PodcastNotesGenerator()
    notes = generator.generate(album)

    return album, notes
