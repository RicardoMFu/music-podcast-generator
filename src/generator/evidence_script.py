"""Evidence-bound Chinese album brief and spoken-script generator.

This replaces the former album-specific f-string profile. It allocates each
evidence type to one section, omits unsupported sections, and lets a separate
quality gate judge repetition and style.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from src.generator.style_corpus import (
    GENRE_ACTION_SENTENCES,
    apply_approved_revisions,
    rewrite_ai_phrases,
)
from src.utils.score_format import platform_score_text, score_payload_is_usable

if TYPE_CHECKING:
    from src.scrapers.advanced_base import AlbumMetadata


class EvidenceBoundPodcastScriptGenerator:
    """Generate concise scripts from structured evidence without case copy."""

    def __init__(self, profile: Optional[Dict[str, Any]] = None):
        self.profile = dict(profile or {})
        self.last_section_plan: List[Dict[str, str]] = []

    def _has_fact(self, value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, str):
            return value.strip() not in {"", "Unknown", "unknown", "待查", "未知", "N/A"}
        if isinstance(value, (list, dict)):
            return bool(value)
        return True

    def _fact(self, value: Any, fallback: str = "数据源未提供") -> str:
        if not self._has_fact(value):
            return fallback
        if isinstance(value, list):
            return "、".join(str(item) for item in value if self._has_fact(item)) or fallback
        return str(value).strip()

    def _track_titles(self, album: AlbumMetadata, limit: int = 24) -> List[str]:
        titles: List[str] = []
        seen = set()
        for track in album.tracks or []:
            if not isinstance(track, dict):
                continue
            title = str(track.get("title") or "").strip()
            key = self._norm(title)
            if title and key and key not in seen:
                titles.append(title)
                seen.add(key)
            if len(titles) >= limit:
                break
        return titles

    def _norm(self, value: str) -> str:
        return re.sub(r"[^a-z0-9\u3400-\u9fff]+", "", (value or "").casefold())

    def _clean_genres(self, values: List[str]) -> List[str]:
        blocked = {"american", "british", "uk", "united states", "united kingdom", "albums", "web"}
        cleaned: List[str] = []
        for raw in values or []:
            value = str(raw).strip()
            key = value.casefold().replace("_", " ")
            if not value or key in blocked:
                continue
            if key == "rock" and any("rock" in item.casefold() and item.casefold() != "rock" for item in cleaned):
                continue
            if value not in cleaned:
                cleaned.append(value)
        return cleaned

    def _format_date(self, value: str) -> str:
        value = (value or "").strip()
        match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", value)
        if match:
            return f"{match.group(1)}年{match.group(2)}月{match.group(3)}日"
        year = re.search(r"(19|20)\d{2}", value)
        return f"{year.group(0)}年" if year else self._fact(value)

    def _format_duration(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            return "数据源未提供"
        parts = value.split(":")
        try:
            if len(parts) == 2:
                minutes, seconds = int(parts[0]), int(parts[1])
                return f"约{minutes}分{seconds:02d}秒" if seconds else f"约{minutes}分钟"
            if len(parts) == 3:
                hours, minutes, seconds = map(int, parts)
                total_minutes = hours * 60 + minutes
                return f"约{total_minutes}分{seconds:02d}秒" if seconds else f"约{total_minutes}分钟"
        except ValueError:
            pass
        return value if value.startswith("约") else f"约{value}"

    def _format_genres(self, genres: List[str]) -> str:
        mapping = {
            "indie rock": "独立摇滚 / Indie Rock",
            "garage rock": "车库摇滚 / Garage Rock",
            "dance-punk": "舞曲朋克 / Dance-Punk",
            "dance punk": "舞曲朋克 / Dance-Punk",
            "alternative rock": "另类摇滚 / Alternative Rock",
            "lo-fi": "低保真 / Lo-Fi",
            "rock": "摇滚 / Rock",
            "electronic": "电子 / Electronic",
            "future garage": "未来车库 / Future Garage",
            "ambient": "氛围 / Ambient",
            "progressive rock": "前卫摇滚 / Progressive Rock",
            "art rock": "艺术摇滚 / Art Rock",
            "post-punk": "后朋克 / Post-Punk",
            "jazz": "爵士 / Jazz",
            "hip hop": "嘻哈 / Hip Hop",
        }
        result: List[str] = []
        for raw in self._clean_genres(genres):
            item = raw if "/" in raw else mapping.get(raw.casefold().replace("_", " "), raw)
            if item not in result:
                result.append(item)
        return "，".join(result[:5]) if result else "数据源未提供"

    def _source_status(self, album: AlbumMetadata, key: str) -> Dict[str, Any]:
        statuses = (album.popularity or {}).get("source_status", {}) or {}
        return dict(statuses.get(key, {}) or {})

    def _has_source_reference(self, album: AlbumMetadata, source_name: str) -> bool:
        source_key = re.sub(r"[^a-z0-9]+", "", source_name.casefold())
        return any(
            source_key in re.sub(r"[^a-z0-9]+", "", str(item.get("source") or "").casefold())
            for item in album.source_evidence or []
        )

    def _format_score_reference(self, album: AlbumMetadata) -> str:
        order = ["aoty", "rym", "discogs", "pitchfork", "allmusic"]
        parts: List[str] = []
        seen = set()
        for platform in order + list((album.scores or {}).keys()):
            key = str(platform).casefold()
            if key == "metacritic" or key in seen or platform not in (album.scores or {}):
                continue
            payload = album.scores[platform]
            if score_payload_is_usable(platform, payload):
                seen.add(key)
                parts.append(platform_score_text(platform, payload))
            elif key == "discogs" and payload.get("score") not in {None, "", 0}:
                seen.add(key)
                parts.append("Discogs：版本未绑定，暂不采用")

        if "rym" not in seen and (
            self._source_status(album, "rym").get("status") == "unavailable"
            or self._has_source_reference(album, "rateyourmusic")
        ):
            parts.insert(1 if parts else 0, "RYM：当前未获取结构化评分（自动访问受限，已保留人工复核链接）")
        return "；".join(parts) if parts else "数据源未提供评分；本稿不编造评分。"

    def _chart_priority(self, item: Dict[str, str]) -> Tuple[int, str]:
        chart = (item.get("chart") or "").casefold()
        if "billboard 200" in chart:
            return (0, chart)
        if "heatseekers" in chart:
            return (1, chart)
        if "uk albums" in chart:
            return (2, chart)
        if "billboard" in chart:
            return (3, chart)
        return (9, chart)

    def _format_charts(self, album: AlbumMetadata, limit: int = 8) -> str:
        parts: List[str] = []
        for item in sorted(album.chart_positions or [], key=self._chart_priority)[:limit]:
            chart = str(item.get("chart") or "").strip()
            position = str(item.get("position") or "").strip()
            award = str(item.get("award") or "").strip()
            if chart and position:
                parts.append(f"{chart} 第{position}位")
            elif award:
                parts.append(award)
        return "；".join(parts) if parts else "未检出可核验榜单或奖项。"

    def _format_track_overview(self, album: AlbumMetadata) -> str:
        count = album.track_count or len(album.tracks or [])
        count_text = f"共{count}首" if count else "数据源未提供曲目总数"
        if "compilation" in (album.album_type or "").casefold():
            return f"{count_text}；作为精选或合辑，本稿不展开完整曲目，重点说明精选逻辑与市场策略。"
        titles = self._track_titles(album, max(count or 0, len(album.tracks or []), 24))
        if count:
            titles = titles[:count]
        if titles:
            prefix = "曲目包括" if not count or len(titles) >= count else "已抓到曲目包括"
            return f"{count_text}，{prefix}{'、'.join(titles)}。"
        return f"{count_text}。"

    def _short_text(self, text: str, max_sentences: int = 2, max_length: int = 64) -> str:
        sentences = [part.strip() for part in re.split(r"(?<=[。！？!?])\s+|\n+", text or "") if part.strip()]
        output: List[str] = []
        for sentence in sentences[:max_sentences]:
            if len(sentence) > max_length:
                cut = sentence[:max_length].rsplit("，", 1)[0].strip() or sentence[:max_length].strip()
                sentence = cut.rstrip("。！？!?，,") + "。"
            output.append(sentence)
        return "".join(output)

    def _review_summary(self, source: str, quote: str) -> str:
        text = re.sub(r"\s+", " ", quote or "").strip("。 ")
        source_key = (source or "").casefold()
        if "pitchfork" in source_key and "classic rock template" in text.casefold():
            return "Pitchfork 把前两张专辑视作参照，并指出乐队继续推动那套经典摇滚模板。"
        if "allmusic" in source_key and ("consistent" in text.casefold() or "连贯" in text):
            return "AllMusic 认为这张专辑更连贯，也容纳了更多变化。"
        if re.search(r"[\u4e00-\u9fff]", text):
            text = re.sub(r"^(?:评论)?认为[，,：:]?\s*", "", text)
            text = re.sub(r"^(?:指出|称)[，,：:]?\s*", "", text)
            return self._short_text(f"{source}指出，{text}。", 1) if text else ""
        return ""

    def _format_personnel_reviews(self, album: AlbumMetadata) -> str:
        parts: List[str] = []
        production = list(album.personnel.get("production", []) or [])
        engineering = list(album.personnel.get("engineering", []) or [])
        mixing = list(album.personnel.get("mixing", []) or [])
        if production:
            parts.append(f"制作：{'、'.join(production[:4])}")
        if engineering:
            parts.append(f"工程：{'、'.join(engineering[:4])}")
        if mixing:
            parts.append(f"混音：{'、'.join(mixing[:3])}")
        seen_reviews = set()
        for review in (album.reviews or [])[:4]:
            summary = self._review_summary(str(review.get("source") or ""), str(review.get("quote") or ""))
            summary_key = self._norm(summary)
            if summary and summary_key not in seen_reviews:
                parts.append(summary.rstrip("。"))
                seen_reviews.add(summary_key)
        return "；".join(parts) if parts else "数据源未提供制作人员或可转述的权威乐评。"

    def _format_single_story(self, album: AlbumMetadata) -> str:
        lines: List[str] = []
        for track in album.tracks or []:
            if not isinstance(track, dict):
                continue
            title = str(track.get("title") or "").strip()
            note = str(track.get("note") or "").strip()
            if title and note:
                lines.append(f"{title}：{note.rstrip('。')}。")
            if len(lines) >= 3:
                break
        if lines:
            return "".join(lines)
        return "当前曲目表没有逐曲证据；本稿不补写未经来源支持的听感。"

    def _podcast_highlight(self, album: AlbumMetadata) -> str:
        # Every structured evidence type is already allocated above. Do not
        # turn a genre label into a concrete sound claim merely to fill a field.
        return "现有证据已分配到发行、评分、曲目与媒体字段；不额外生成无来源的听感判断。"

    def _join_names(self, names: List[str], conjunction: bool = False) -> str:
        cleaned = [str(name).strip() for name in names if str(name).strip()]
        if conjunction and len(cleaned) == 2:
            return f"{cleaned[0]} 与 {cleaned[1]}"
        return "、".join(cleaned)

    def _looks_like_search_url(self, url: str) -> bool:
        parsed = urlparse(url or "")
        path = (parsed.path or "").casefold()
        if "/search" in path:
            return True
        if path.rstrip("/") in {"", "/search"}:
            return bool(set(parse_qs(parsed.query)) & {"q", "query", "s", "search", "searchterm", "term"})
        return False

    def _reference_links(self, album: AlbumMetadata) -> List[str]:
        references: List[Tuple[str, str]] = []
        seen = set()
        trusted_notes = {
            "public reader fallback",
            "release API detail",
            "master versions first-release candidates",
            "release-group representative release",
            "infobox, charts and personnel supplement",
            "dbpedia structured facts supplement",
            "verified benchmark fact cache",
            "canonical release reference",
        }
        for item in album.source_evidence or []:
            url = str(item.get("url") or "").strip()
            note = str(item.get("note") or "").strip()
            if not url or url in seen or self._looks_like_search_url(url):
                continue
            if note not in trusted_notes and not item.get("field"):
                continue
            location = str(item.get("location") or item.get("field") or item.get("source") or "正文相关位置")
            references.append((url, location))
            seen.add(url)
        for review in album.reviews or []:
            url = str(review.get("url") or "").strip()
            if url and review.get("quote") and url not in seen and not self._looks_like_search_url(url):
                references.append((url, str(review.get("source") or "媒体评价")))
                seen.add(url)
        return [f"参考链接 {index}: {url}（{location}）" for index, (url, location) in enumerate(references, 1)]

    def generate_professional_album_brief(self, album: AlbumMetadata) -> str:
        date = self._format_date(album.release_date)
        if self._has_fact(album.release_region) and date != "数据源未提供":
            date = f"{date}（{album.release_region}）"
        formats = " / ".join(album.format_types) if album.format_types else "数据源未提供"
        background = self._fact(
            album.background,
            "当前未检出可核验发行背景；本稿只依据已抓取的发行、曲目、评分和媒体证据展开。",
        )
        lines = [
            f"专辑简介：《{album.title}》— {album.artist}",
            f"类型：{self._fact(album.album_type)}",
            f"发行日期：{date}",
            f"录制时间：{self._fact(album.recording_year)}",
            f"发行格式：{formats}",
            f"厂牌：{self._fact(album.label)}",
            f"风格：{self._format_genres((album.styles or []) + (album.genres or []))}",
            f"语言：{self._fact(album.language)}",
            f"时长：{self._format_duration(album.duration)}",
            f"评分参考：{self._format_score_reference(album)}",
            f"曲目：{self._format_track_overview(album)}",
            f"成绩：{self._format_charts(album)}",
            f"发行背景：{background}",
            f"制作人员 / 媒体评价：{self._format_personnel_reviews(album)}",
            f"核心单曲讲解：{self._format_single_story(album)}",
            f"播客口播亮点：{self._podcast_highlight(album)}",
        ]
        lines.extend(self._reference_links(album))
        return "\n".join(line.strip() for line in lines if line.strip())

    def generate_complete(self, album: AlbumMetadata) -> str:
        return self.generate_professional_album_brief(album)

    def _genre_actions(self, genres: List[str], limit: int = 3) -> List[str]:
        actions: List[str] = []
        for genre in genres:
            key = genre.casefold().replace("_", " ").strip()
            if "/" in key:
                key = key.split("/")[-1].strip()
            for sentence in GENRE_ACTION_SENTENCES.get(key, []):
                if sentence not in actions:
                    actions.append(sentence)
                if len(actions) >= limit:
                    return actions
        return actions

    def _focus_sentence(self) -> str:
        focus = str(self.profile.get("episode_focus") or "").strip()
        if not focus:
            return ""
        focus = re.sub(r"^(?:本期切入角度|事实边界)\s*[：:]\s*", "", focus)
        focus = re.sub(r"^(?:本期|这期)?(?:只讲|重点讲|聚焦于?|围绕)\s*", "", focus)
        focus = self._short_text(focus.rstrip("。") + "。", 1, 54)
        return f"这次先听{focus.rstrip('。')}。" if focus else ""

    def _release_section(self, album: AlbumMetadata) -> str:
        sentences: List[str] = []
        date = self._format_date(album.release_date) if self._has_fact(album.release_date) else ""
        if date and self._has_fact(album.label):
            sentences.append(f"《{album.title}》于{date}发行，{album.label}负责发行。")
        elif date:
            sentences.append(f"《{album.title}》于{date}发行。")
        count = album.track_count or len(album.tracks or [])
        if self._has_fact(album.duration) and count:
            sentences.append(f"全长{self._format_duration(album.duration)}，收录{count}首歌。")
        genres = self._clean_genres((album.styles or []) + (album.genres or []))
        if genres:
            sentences.append(f"资料把它归入{'、'.join(genres[:3])}。")
        return "".join(sentences)

    def _reception_section(self, album: AlbumMetadata) -> str:
        sentences: List[str] = []
        for platform in ["aoty", "rym", "discogs", "pitchfork", "allmusic"]:
            payload = (album.scores or {}).get(platform)
            if payload and score_payload_is_usable(platform, payload):
                sentences.append(platform_score_text(platform, payload) + "。")
            # 评分平台各自表达不同受众；最多保留三项，既不
            # 淹没口播，也不会因为 AOTY/Discogs 在前而隐去 Pitchfork。
            if len(sentences) >= 3:
                break
        for item in sorted(album.chart_positions or [], key=self._chart_priority)[:2]:
            chart = str(item.get("chart") or "").strip()
            position = str(item.get("position") or "").strip()
            if chart and position:
                sentences.append(f"榜单记录显示：{chart} 第{position}位。")
        return "".join(sentences)

    def _context_section(self, album: AlbumMetadata) -> str:
        parts: List[str] = []
        if album.background and re.search(r"[\u4e00-\u9fff]", album.background):
            parts.append(self._short_text(album.background, 2))
        return "".join(part for part in parts if part)

    def _sound_section(self, album: AlbumMetadata) -> str:
        depth = str(self.profile.get("analysis_depth") or "")
        limit = {"技术细节": 2, "中等深度": 1, "通俗易懂": 1}.get(depth, 2)
        summaries: List[str] = []
        seen = set()
        for review in album.reviews or []:
            summary = self._review_summary(str(review.get("source") or ""), str(review.get("quote") or ""))
            key = self._norm(summary)
            if summary and key not in seen:
                summaries.append(summary)
                seen.add(key)
            if len(summaries) >= limit:
                break
        return "".join(summaries)

    def _track_section(self, album: AlbumMetadata) -> str:
        paragraphs: List[str] = []
        for track in album.tracks or []:
            if not isinstance(track, dict):
                continue
            title = str(track.get("title") or "").strip()
            note = str(track.get("note") or "").strip()
            if not title or not note:
                continue
            note = self._short_text(note.rstrip("。") + "。", 1, 58)
            paragraphs.append(f"先听《{title}》。{note}")
            if len(paragraphs) >= 4:
                break
        return "\n\n".join(paragraphs)

    def _production_section(self, album: AlbumMetadata) -> str:
        production = list(album.personnel.get("production", []) or [])
        engineering = list(album.personnel.get("engineering", []) or [])
        mixing = list(album.personnel.get("mixing", []) or [])
        parts: List[str] = []
        if production:
            parts.append(f"{self._join_names(production[:2], conjunction=True)}负责制作。")
        if engineering:
            parts.append(f"{'、'.join(engineering[:2])}处理录音工程。")
        if mixing:
            parts.append(f"{'、'.join(mixing[:2])}完成混音。")
        return "".join(parts)

    def _closing_section(self, album: AlbumMetadata) -> str:
        # A generic ending would only restate genres, tracks or production.
        # Omit it until a distinct closing claim is available.
        return ""

    def build_section_plan(self, album: AlbumMetadata) -> List[Dict[str, str]]:
        candidates = [
            ("发行坐标", "release_facts", self._release_section(album)),
            ("接受度与榜单", "reception", self._reception_section(album)),
            ("发行语境", "context", self._context_section(album)),
            ("声音组织", "sound_mechanics", self._sound_section(album)),
            ("曲目推进", "track_specific_evidence", self._track_section(album)),
            ("制作分工", "production_credits", self._production_section(album)),
            ("收束", "closing_judgment", self._closing_section(album)),
        ]
        plan = [
            {"heading": heading, "axis": axis, "body": body.strip()}
            for heading, axis, body in candidates
            if body and body.strip()
        ]
        self.last_section_plan = plan
        return plan

    def generate_script_format(self, album: AlbumMetadata, topic: str = "") -> str:
        focus = self._focus_sentence()
        tone = str(self.profile.get("tone_style") or "")
        if "犀利" in tone or "直接" in tone:
            intro_parts = [f"直接听 {album.artist} 的《{album.title}》。"]
        elif "温暖" in tone or "治愈" in tone:
            intro_parts = [f"今天慢慢听 {album.artist} 的《{album.title}》。"]
        else:
            intro_parts = [f"今天聊 {album.artist} 的《{album.title}》。"]
        if topic and topic.strip() and album.title.casefold() not in topic.casefold():
            intro_parts.append(self._short_text(topic.rstrip("。") + "。", 1, 54))
        if focus:
            intro_parts.append(focus)

        sections = [f"## 开场\n\n{''.join(intro_parts)}"]
        sections.extend(
            f"## {item['heading']}\n\n{item['body']}"
            for item in self.build_section_plan(album)
        )
        doc = f"# 播客口播终稿 - {topic or album.title}\n\n" + "\n\n".join(sections)
        rewritten = rewrite_ai_phrases(doc)
        return apply_approved_revisions(
            rewritten,
            list(self.profile.get("approved_style_revisions") or []),
        )
