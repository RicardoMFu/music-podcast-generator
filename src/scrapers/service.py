"""爬虫服务层 - 给 Streamlit 页面提供稳定的数据采集契约。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import math
import os
import re
import time
import unicodedata
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

from src.scrapers.advanced_base import AlbumMetadata, create_scraper
from src.scrapers.musicbrainz import MusicBrainzScraper
from src.scrapers.curated_facts import CuratedAlbumFactSupplement
from src.scrapers.rating_supplements import AOTYRatingSupplement, RYMCanonicalSupplement
from src.scrapers.source_catalog import SCRAPE_SOURCE_KEYS, SOURCE_CATALOG, SourceProfile, source_label_to_key
from src.scrapers.wikipedia import WikipediaAlbumSupplement
from src.utils.score_format import score_payload_is_usable


@dataclass
class ScrapeResult:
    """一次采集任务的结构化结果。"""

    albums: List[AlbumMetadata] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)


CORE_ALBUM_SOURCE_KEYS = ["rym", "discogs", "pitchfork"]
REVIEW_AGGREGATOR_SOURCE_KEYS = ["aoty", "allmusic"]
SUPPLEMENTAL_FACT_SOURCE_KEYS = ["wikipedia"]
INTERVIEW_AND_MAGAZINE_SOURCE_KEYS = [
    "nme",
    "the_guardian_music",
    "npr_music",
    "the_fader",
    "the_line_of_best_fit",
    "clash",
    "resident_advisor",
    "the_quietus",
    "stereogum",
    "bandcamp_daily",
    "rolling_stone",
]
PLATFORM_SIGNAL_SOURCE_KEYS = ["spotify", "apple_music", "lastfm", "youtube_music"]
SOCIAL_OBSERVATION_SOURCE_KEYS = ["critic_social"]
UNIFIED_ALBUM_RESEARCH_SOURCE_KEYS = (
    CORE_ALBUM_SOURCE_KEYS
    + ["musicbrainz"]
    + REVIEW_AGGREGATOR_SOURCE_KEYS
    + SUPPLEMENTAL_FACT_SOURCE_KEYS
    + INTERVIEW_AND_MAGAZINE_SOURCE_KEYS
    + PLATFORM_SIGNAL_SOURCE_KEYS
    + SOCIAL_OBSERVATION_SOURCE_KEYS
)

RECENT_MARKET_SEED_QUERIES = [
    "Charli XCX - Brat",
    "Billie Eilish - Hit Me Hard and Soft",
    "Beyoncé - Cowboy Carter",
    "Kendrick Lamar - GNX",
]

CANONICAL_MARKET_SEED_QUERIES = [
    "Kendrick Lamar - To Pimp a Butterfly",
    "Burial - Untrue",
    "The Kills - Midnight Boom",
    "Brian Eno - Ambient 1 (Music For Airports)",
]

GENRE_MARKET_SEED_QUERIES = {
    "ambient": [
        "Brian Eno - Ambient 1 (Music For Airports)",
        "Aphex Twin - Selected Ambient Works 85-92",
        "Biosphere - Substrata",
        "Tim Hecker - Ravedeath, 1972",
    ],
    "shoegaze": [
        "My Bloody Valentine - Loveless",
        "Slowdive - Souvlaki",
        "Ride - Nowhere",
        "Lush - Spooky",
    ],
    "dance punk": [
        "The Rapture - Echoes",
        "LCD Soundsystem - Sound of Silver",
        "!!! - Myth Takes",
        "The Kills - Midnight Boom",
    ],
    "indie rock": [
        "The Strokes - Is This It",
        "Arctic Monkeys - Whatever People Say I Am, That's What I'm Not",
        "The Kills - Midnight Boom",
        "Radiohead - In Rainbows",
    ],
}


def _dedupe_sources(source_keys: List[str]) -> List[str]:
    deduped: List[str] = []
    for key in source_keys:
        normalized = normalize_source(source_label_to_key(key))
        if normalized and normalized not in deduped:
            deduped.append(normalized)
    return deduped


def complete_album_research_sources(source_keys: List[str]) -> List[str]:
    """补齐专业专辑资料包默认应具备的统一全源交叉验证层。"""
    requested = _dedupe_sources(source_keys or [])
    planned: List[str] = []
    for key in (
        UNIFIED_ALBUM_RESEARCH_SOURCE_KEYS
        + requested
    ):
        if key in SOURCE_CATALOG and key not in planned:
            planned.append(key)
    return planned


def normalize_engine(engine: str) -> str:
    """把 UI 里的引擎标签映射到爬虫基类识别的引擎名。"""
    value = (engine or "auto").strip().lower()
    aliases = {
        "auto": "auto",
        "curl": "curl",
        "curl_cffi": "curl",
        "curl-cffi": "curl",
        "httpx": "httpx",
        "playwright": "playwright",
        "undetected": "undetected",
        "scrapling": "scrapling",
        "scrapling_static": "scrapling",
        "scrapling-static": "scrapling",
        "scrapling_dynamic": "scrapling_dynamic",
        "scrapling-dynamic": "scrapling_dynamic",
        "dynamic": "scrapling_dynamic",
        "scrapling_stealth": "scrapling_stealth",
        "scrapling-stealth": "scrapling_stealth",
        "stealth": "scrapling_stealth",
        "stealthy": "scrapling_stealth",
    }
    return aliases.get(value, "auto")


def normalize_source(source: str) -> str:
    """识别 Streamlit 选择框文本或英文平台名。"""
    value = (source or "").strip().lower()
    if value.startswith("🎵") or "musicbrainz" in value or value in {"mb", "music brainz"}:
        return "musicbrainz"
    if value.startswith("🕷️") or "rateyourmusic" in value or "rym" in value:
        return "rym"
    if value.startswith("📀") or "discogs" in value:
        return "discogs"
    if value.startswith("🎸") or "pitchfork" in value:
        return "pitchfork"
    for key, profile in SOURCE_CATALOG.items():
        if value == key or profile.label.lower() in value:
            return key
    return value


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() in {"", "Unknown", "unknown", "待查", "未知", "N/A"}
    if isinstance(value, (list, dict)):
        return len(value) == 0
    return False


def _unique_extend(base: List[Any], extra: List[Any]) -> List[Any]:
    result = list(base)
    seen = {repr(item) for item in result}
    for item in extra:
        key = repr(item)
        if key not in seen:
            result.append(item)
            seen.add(key)
    return result


def _unique_personnel_members(values: Any) -> List[str]:
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list):
        return []
    result: List[str] = []
    seen = set()
    for item in values:
        value = str(item or "").strip()
        if not value:
            continue
        key = normalize_query_text(value)
        if key and key not in seen:
            result.append(value)
            seen.add(key)
    return result


def _track_identity(track: Dict[str, Any]) -> str:
    return normalize_query_text(str(track.get("title", "") or ""))


def _track_payload_score(track: Dict[str, Any]) -> tuple[int, int, int]:
    duration = str(track.get("duration", "") or "").strip()
    position = str(track.get("position", "") or "").strip()
    nonblank = len([value for value in track.values() if not _is_blank(value)])
    return (1 if duration else 0, nonblank, 1 if position else 0)


def _merge_track_lists(base: List[Dict[str, Any]], extra: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    positions: Dict[str, int] = {}
    for track in list(base or []) + list(extra or []):
        if not isinstance(track, dict):
            continue
        key = _track_identity(track)
        if not key:
            continue
        if key not in positions:
            positions[key] = len(result)
            result.append(track)
            continue
        existing_index = positions[key]
        if _track_payload_score(track) > _track_payload_score(result[existing_index]):
            result[existing_index] = {**result[existing_index], **{k: v for k, v in track.items() if not _is_blank(v)}}
    return result


def _clean_string_list(values: Any) -> List[str]:
    """把 API 返回的字符串/标签字典统一成可展示、可检索的字符串列表。"""
    if not values:
        return []
    if isinstance(values, str):
        values = [values]

    cleaned: List[str] = []
    for item in values:
        if isinstance(item, dict):
            value = item.get("name") or item.get("title") or item.get("value") or ""
        else:
            value = str(item)
        value = value.strip()
        if value and value not in cleaned:
            cleaned.append(value)
    return cleaned


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if isinstance(value, str):
            match = re.search(r"\d+", value.replace(",", ""))
            if not match:
                return default
            return int(match.group(0))
        return int(value)
    except (TypeError, ValueError):
        return default


def _score_platform_count(album: AlbumMetadata) -> int:
    return len([
        platform for platform, payload in (album.scores or {}).items()
        if score_payload_is_usable(platform, payload)
    ])


def album_has_generation_core(album: AlbumMetadata) -> bool:
    """True when the candidate has the minimum fields for direct scripting."""
    return bool(
        album.tracks
        and album.format_types
        and album.duration
        and album.label
        and _score_platform_count(album) >= 2
        and (album.background or album.reviews)
        and album.source_evidence
    )


def album_dossier_gaps(album: AlbumMetadata, *, require_charts: bool = False) -> List[str]:
    """Field-level gaps for a reusable, source-bound album dossier.

    This is intentionally generic: it must not depend on any benchmark album.
    Chart/award data is optional by default because many legitimate albums do
    not have verifiable chart positions in public structured sources.
    """
    gaps: List[str] = []
    if _is_blank(album.release_date):
        gaps.append("发行日期")
    if _is_blank(album.format_types):
        gaps.append("发行格式")
    if _is_blank(album.label):
        gaps.append("厂牌")
    if not (album.genres or album.styles):
        gaps.append("风格")
    if _is_blank(album.duration):
        gaps.append("时长")
    if not album.tracks or (album.track_count and len(album.tracks) < album.track_count):
        gaps.append("曲目")
    if _score_platform_count(album) < 2:
        gaps.append("评分参考")
    if not (album.background or album.reviews):
        gaps.append("口播亮点")
    if not album.personnel:
        gaps.append("制作人员")
    if require_charts and not album.chart_positions:
        gaps.append("成绩")
    if not album.source_evidence:
        gaps.append("来源证据")
    return gaps


def _release_sort_key(album: AlbumMetadata) -> tuple[int, str]:
    year = _extract_release_year(album)
    return (year, str(album.release_date or ""))


def album_generation_readiness_score(album: AlbumMetadata) -> float:
    """Score whether a candidate can safely enter podcast generation."""
    score = album_completeness_score(album)
    if album.tracks:
        score += 8
    if album.format_types:
        score += 5
    if album.duration:
        score += 5
    if _score_platform_count(album) >= 2:
        score += 8
    elif _score_platform_count(album) == 1:
        score += 3
    if album.reviews:
        score += 4
    if album.source_evidence:
        score += 2
    return round(min(100.0, score), 2)


def normalize_query_text(text: str) -> str:
    """统一搜索文本，避免大小写、符号和多空格影响相关度。"""
    value = unicodedata.normalize("NFKC", text or "").casefold().replace("　", " ")
    value = re.sub(r"['’‘`]", "", value)
    value = re.sub(r"[-\u2010-\u2015_/|:：,，.。'\"“”‘’()\[\]{}]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def compact_query_text(text: str) -> str:
    """Build a case-insensitive identity key that ignores spaces and symbols."""
    value = unicodedata.normalize("NFKC", text or "").casefold()
    return "".join(char for char in value if char.isalnum())


def parse_album_query(search: str) -> Dict[str, str]:
    """识别常见 Artist-Album 格式，允许分隔符两侧没有空格。"""
    raw = unicodedata.normalize("NFKC", search or "").strip()
    dash_characters = "-‐‑‒–—―−"

    def payload(left: str, right: str) -> Dict[str, str]:
        return {
            "artist": normalize_query_text(left),
            "title": normalize_query_text(right),
            "query": normalize_query_text(raw),
            "artist_display": left.strip(),
            "title_display": right.strip(),
        }

    # Whitespace-delimited separators are unambiguous, including artist names
    # that contain their own hyphen (for example Jay-Z - The Blueprint).
    for separator in [f" {char} " for char in dash_characters] + [" ： ", " : "]:
        if separator in raw:
            left, right = raw.split(separator, 1)
            if compact_query_text(left) and compact_query_text(right):
                return payload(left, right)

    # Prefer the last compact dash. This preserves artist punctuation in
    # Jay-Z-TheBlueprint and keeps the numeric album title intact in
    # Jay-Z-4:44. NFKC already folds full-width ASCII punctuation.
    dash_matches = list(re.finditer(f"[{re.escape(dash_characters)}]", raw))
    if dash_matches:
        boundary = dash_matches[-1]
        left, right = raw[:boundary.start()], raw[boundary.end():]
        left = left.strip()
        right = right.strip()
        left_key = compact_query_text(left)
        right_key = compact_query_text(right)
        short_title_is_plausible = bool(
            len(right_key) >= 2
            or re.search(r"\s|/", left)
            or len(left_key) >= 4
            or any(char.isdigit() for char in left_key + right_key)
        )
        if left_key and right_key and short_title_is_plausible:
            return payload(left, right)

    # A colon is a delimiter only when it is not a time/number separator.
    # Dash parsing intentionally runs first so titles such as 4:44 and
    # "Soul Mining: Expanded Edition" stay on the title side.
    colon = re.search(r"(?<!\d)[:：](?!\d)", raw)
    if colon:
        left, right = raw[:colon.start()].strip(), raw[colon.end():].strip()
        if compact_query_text(left) and compact_query_text(right):
            return payload(left, right)

    return {
        "artist": "",
        "title": "",
        "query": normalize_query_text(raw),
        "artist_display": "",
        "title_display": "",
    }


def _token_overlap_score(query: str, candidate: str, weight: float) -> float:
    query_tokens = [token for token in normalize_query_text(query).split(" ") if len(token) > 1]
    if not query_tokens:
        return 0.0
    candidate_text = normalize_query_text(candidate)
    hits = sum(1 for token in query_tokens if token in candidate_text)
    return min(weight, (hits / len(query_tokens)) * weight)


def _album_matches_precise_query(album: AlbumMetadata, search: str) -> bool:
    parsed = parse_album_query(search)
    if not (parsed["artist"] and parsed["title"]):
        return False
    title = normalize_query_text(album.title)
    artist = normalize_query_text(album.artist)
    if not title or not artist:
        return False
    artist_match = (
        artist == parsed["artist"]
        or compact_query_text(artist) == compact_query_text(parsed["artist"])
    )
    title_match = (
        title == parsed["title"]
        or compact_query_text(title) == compact_query_text(parsed["title"])
    )
    return artist_match and title_match


def _album_matches_query_identity(album: AlbumMetadata, search: str) -> bool:
    """Match an album identity even when a title word lost its internal space."""
    parsed = parse_album_query(search)
    if parsed["artist"] and parsed["title"]:
        # Once artist/title boundaries are known, never fall back to a joined
        # key: `Jay / Z The Blueprint` must not equal `Jay-Z / The Blueprint`.
        return _album_matches_precise_query(album, search)
    query_key = compact_query_text(search)
    artist_key = compact_query_text(album.artist)
    title_key = compact_query_text(album.title)
    if not query_key or not artist_key or not title_key:
        return False
    return query_key in {f"{artist_key}{title_key}", f"{title_key}{artist_key}"}


def canonicalize_precise_search_albums(
    albums: List[AlbumMetadata],
    *,
    mode: str,
    search: str = "",
) -> List[AlbumMetadata]:
    """Normalize exact-search candidates before cross-source merging.

    Some search pages expose result titles like "Charli XCX Brat" while the
    detail page and the target album title are simply "Brat". Normalizing only
    this exact artist-title pattern lets Pitchfork reviews merge into the
    Discogs/MusicBrainz dossier without allowing remix or deluxe variants in.
    """
    if mode != "搜索专辑" or not search:
        return albums
    parsed = parse_album_query(search)
    if not (parsed["artist"] and parsed["title"]):
        return albums
    artist_title = f"{parsed['artist']} {parsed['title']}".strip()
    display_title = (parsed.get("title_display") or parsed["title"]).strip()
    for album in albums:
        raw_title = str(album.title or "").strip()
        raw_artist = str(album.artist or "").strip()
        title = normalize_query_text(raw_title)
        artist = normalize_query_text(album.artist)
        artist_match = compact_query_text(artist) == compact_query_text(parsed["artist"])
        if artist_match and compact_query_text(title) == compact_query_text(artist_title):
            # Prefer the source's original casing and word boundaries. Compact
            # user input such as `the kills-midnightboom` is an identity hint,
            # not canonical display metadata.
            remainder = ""
            if raw_artist and raw_title.casefold().startswith(raw_artist.casefold()):
                remainder = raw_title[len(raw_artist):].lstrip(" -–—:：")
            album.title = (
                remainder
                if remainder and compact_query_text(remainder) == compact_query_text(parsed["title"])
                else display_title
            )
    return albums


def album_search_relevance(album: AlbumMetadata, search: str = "", genre: str = "") -> float:
    """给检索结果打相关度分，保证具体搜索不会被宽泛热门结果挤掉。"""
    query = parse_album_query(search)
    title = normalize_query_text(album.title)
    artist = normalize_query_text(album.artist)
    full = f"{artist} {title} {' '.join(_clean_string_list(album.genres))} {' '.join(_clean_string_list(album.styles))}"

    if not query["query"] and not genre:
        return 50.0

    if search and _album_matches_query_identity(album, search):
        return 100.0

    score = 0.0
    if query["title"]:
        if title == query["title"] or compact_query_text(title) == compact_query_text(query["title"]):
            score += 55
        elif query["title"] and (
            query["title"] in title
            or title in query["title"]
            or compact_query_text(query["title"]) in compact_query_text(title)
        ):
            score += 42
    elif query["query"]:
        if title == query["query"]:
            score += 55
        elif query["query"] in title:
            score += 42

    if query["artist"]:
        if artist == query["artist"] or compact_query_text(artist) == compact_query_text(query["artist"]):
            score += 35
        elif query["artist"] and (query["artist"] in artist or artist in query["artist"]):
            score += 26

    score += _token_overlap_score(query["query"], full, 28)
    if genre:
        genre_text = f"{' '.join(_clean_string_list(album.genres))} {' '.join(_clean_string_list(album.styles))}"
        score += _token_overlap_score(genre, genre_text, 18)

    return round(min(100.0, score), 2)


def album_completeness_score(album: AlbumMetadata) -> float:
    """衡量能否支撑详细准确播客写作。"""
    score = 0.0
    if not _is_blank(album.title):
        score += 8
    if not _is_blank(album.artist):
        score += 8
    if not _is_blank(album.release_date):
        score += 10
    if not _is_blank(album.label):
        score += 10
    if album.genres or album.styles:
        score += 10
    if _score_platform_count(album):
        score += 14
    if album.tracks:
        score += 18
    if album.track_count:
        score += 4
    if album.chart_positions:
        score += 8
    if album.personnel:
        score += 8
    if album.reviews:
        score += 6
    if not _is_blank(album.background):
        score += 6
    return round(min(100.0, score), 2)


def finalize_album_metadata(album: AlbumMetadata) -> AlbumMetadata:
    """Derive stable fields after multi-source merges."""
    normalized_tracks: List[Dict[str, Any]] = []
    total_seconds = 0
    has_any_duration = False
    for track in _merge_track_lists([], album.tracks or []):
        if not isinstance(track, dict):
            continue
        title = str(track.get("title", "")).strip()
        if not title:
            continue
        normalized_tracks.append(track)

        duration = str(track.get("duration", "") or "").strip()
        match = re.fullmatch(r"(\d+):(\d{2})", duration)
        if match:
            has_any_duration = True
            total_seconds += int(match.group(1)) * 60 + int(match.group(2))

    album.tracks = normalized_tracks
    if album.tracks:
        album.track_count = album.track_count or len(album.tracks)
    if not album.duration and has_any_duration and total_seconds:
        mins, secs = divmod(total_seconds, 60)
        album.duration = f"{mins}:{secs:02d}"
    for group, members in list(album.personnel.items()):
        if isinstance(members, list):
            album.personnel[group] = _unique_personnel_members(members)
    return album


def _extract_release_year(album: AlbumMetadata) -> int:
    for value in [album.release_date, album.recording_year]:
        match = re.search(r"(19|20)\d{2}", str(value or ""))
        if match:
            return int(match.group(0))
    return 0


def album_market_trend_score(album: AlbumMetadata) -> tuple[float, List[str]]:
    """用可解释来源信号估计市场热度，避免只按主观评分排序。"""
    basis: List[str] = []
    trend = 0.0

    score_counts: List[int] = []
    normalized_scores: List[float] = []
    discogs_have = 0
    discogs_want = 0
    for platform, data in (album.scores or {}).items():
        if not score_payload_is_usable(platform, data):
            continue
        count = _safe_int(data.get("count"), 0)
        have = _safe_int(data.get("have"), 0)
        want = _safe_int(data.get("want"), 0)
        score = _safe_float(data.get("score"), 0)
        max_score = _safe_float(data.get("max"), 5.0 if str(platform).lower() in {"rym", "discogs"} else 10.0)

        if count:
            score_counts.append(count)
            basis.append(f"{platform}_rating_count")
        if have:
            discogs_have += have
            basis.append("discogs_have")
        if want:
            discogs_want += want
            basis.append("discogs_want")
        if score and max_score > 0:
            normalized_scores.append(score_percentage_like(score, max_score))
            basis.append(f"{platform}_score")

    if score_counts:
        trend += min(32.0, math.log10(max(score_counts) + 1) * 10.0)
    if discogs_have:
        trend += min(18.0, math.log10(discogs_have + 1) * 5.5)
    if discogs_want:
        trend += min(10.0, math.log10(discogs_want + 1) * 3.5)
    if normalized_scores:
        trend += (sum(normalized_scores) / len(normalized_scores)) * 0.18

    best_chart = 0
    for item in album.chart_positions or []:
        position = _safe_int(item.get("position"), 0)
        if position:
            best_chart = max(best_chart, max(0, 101 - min(position, 100)))
    if best_chart:
        trend += best_chart * 0.14
        basis.append("chart_position")

    year = _extract_release_year(album)
    current_year = datetime.now().year
    if year:
        age = max(0, current_year - year)
        if age <= 1:
            trend += 10
            basis.append("recent_release")
        elif age <= 5:
            trend += 7
            basis.append("current_decade")
        elif age <= 15:
            trend += 4
            basis.append("catalog_momentum")
        else:
            trend += 2
            basis.append("catalog_classic")

    source_count = len([part for part in (album.source or "").split("+") if part])
    if source_count > 1:
        trend += min(6.0, source_count * 2.0)
        basis.append("multi_source")

    trend += album_completeness_score(album) * 0.12
    if not basis:
        basis.append("metadata_completeness")

    deduped_basis = list(dict.fromkeys(basis))
    return round(min(100.0, trend), 2), deduped_basis


def album_score_profile(album: AlbumMetadata) -> Dict[str, Any]:
    """把不同评分源转成可解释的评分画像，而不是随机显示一个分数。"""
    platform_roles = {
        "rym": ("community", 1.05),
        "rateyourmusic": ("community", 1.05),
        "discogs": ("collector", 0.95),
        "pitchfork": ("editorial", 0.85),
        "aoty": ("aggregate", 1.0),
        "allmusic": ("editorial", 0.75),
    }
    weighted_total = 0.0
    weight_total = 0.0
    sample_total = 0
    roles: List[str] = []
    platform_count = 0

    for platform, data in (album.scores or {}).items():
        if not score_payload_is_usable(platform, data):
            continue
        score = _safe_float(data.get("score"), 0)
        max_score = _safe_float(data.get("max"), 5.0 if platform.lower() in {"rym", "discogs"} else 10.0)
        if not score or max_score <= 0:
            continue
        role, base_weight = platform_roles.get(platform.lower(), ("source", 0.7))
        count = _safe_int(data.get("count"), 0)
        sample_weight = 1.0 + min(1.25, math.log10(count + 1) / 4) if count else 1.0
        normalized = score_percentage_like(score, max_score)
        weight = base_weight * sample_weight
        weighted_total += normalized * weight
        weight_total += weight
        sample_total += count
        platform_count += 1
        if role not in roles:
            roles.append(role)

    if not weight_total:
        return {
            "weighted_score": 0.0,
            "confidence": 0.0,
            "sample_size": 0,
            "platform_count": 0,
            "basis": [],
            "description": "no-score-data",
        }

    weighted_score = weighted_total / weight_total
    confidence = min(
        100.0,
        platform_count * 18.0
        + min(45.0, math.log10(sample_total + 1) * 14.0 if sample_total else 0)
        + len(roles) * 6.0,
    )
    return {
        "weighted_score": round(weighted_score, 1),
        "confidence": round(confidence, 1),
        "sample_size": sample_total,
        "platform_count": platform_count,
        "basis": roles,
        "description": "+".join(roles),
    }


def score_percentage_like(score: float, max_score: float) -> float:
    if max_score <= 0:
        return 0.0
    return min(100.0, max(0.0, (score / max_score) * 100.0))


def apply_market_trend_signals(
    albums: List[AlbumMetadata],
    *,
    search: str = "",
    genre: str = "",
    mode: str = "",
) -> List[AlbumMetadata]:
    """补齐排序分数并按当前模式返回最有用的结果顺序。"""
    for album in albums:
        trend_score, basis = album_market_trend_score(album)
        relevance_score = album_search_relevance(album, search=search, genre=genre)
        completeness_score = album_completeness_score(album)
        album.popularity = {
            **(album.popularity or {}),
            "trend_score": trend_score,
            "relevance_score": relevance_score,
            "completeness_score": completeness_score,
            "score_profile": album_score_profile(album),
            "basis": basis,
            "ranking_mode": mode or "auto",
        }

    if mode == "搜索专辑" and search:
        return sorted(
            albums,
            key=lambda item: (
                item.popularity.get("relevance_score", 0),
                item.popularity.get("trend_score", 0),
                item.popularity.get("completeness_score", 0),
            ),
            reverse=True,
        )

    if mode == "按流派搜索" and genre:
        return sorted(
            albums,
            key=lambda item: (
                item.popularity.get("relevance_score", 0),
                item.popularity.get("trend_score", 0),
                item.popularity.get("completeness_score", 0),
            ),
            reverse=True,
        )

    return sorted(
        albums,
        key=lambda item: (
            item.popularity.get("trend_score", 0),
            item.popularity.get("completeness_score", 0),
            item.popularity.get("relevance_score", 0),
        ),
        reverse=True,
    )


def sort_albums(albums: List[AlbumMetadata], sort_by: str = "综合推荐") -> List[AlbumMetadata]:
    """按用户选择的维度排序，保持可解释。"""
    value = sort_by or "综合推荐"
    if value == "发行时间（最新优先）":
        return sorted(
            albums,
            key=lambda item: (
                album_has_generation_core(item),
                _release_sort_key(item),
                album_generation_readiness_score(item),
                item.popularity.get("trend_score", 0),
            ),
            reverse=True,
        )
    if value == "发行时间（最早优先）":
        return sorted(
            albums,
            key=lambda item: (
                not album_has_generation_core(item),
                _release_sort_key(item),
            ),
        )
    if value == "搜索匹配度":
        return sorted(albums, key=lambda item: item.popularity.get("relevance_score", 0), reverse=True)
    if value == "市场趋势":
        return sorted(albums, key=lambda item: item.popularity.get("trend_score", 0), reverse=True)
    if value == "资料完整度":
        return sorted(albums, key=lambda item: item.popularity.get("completeness_score", 0), reverse=True)
    if value == "评分可信度":
        return sorted(
            albums,
            key=lambda item: item.popularity.get("score_profile", {}).get("confidence", 0),
            reverse=True,
        )
    if value == "来源覆盖":
        return sorted(
            albums,
            key=lambda item: len([part for part in (item.source or "").split("+") if part]) + len(item.source_evidence),
            reverse=True,
        )
    return sorted(
        albums,
        key=lambda item: (
            item.popularity.get("relevance_score", 0),
            item.popularity.get("trend_score", 0),
            item.popularity.get("completeness_score", 0),
        ),
        reverse=True,
    )


def filter_precise_search_results(
    albums: List[AlbumMetadata],
    *,
    mode: str,
    search: str = "",
    minimum_relevance: float = 70.0,
) -> List[AlbumMetadata]:
    """Drop low-relevance noise for explicit Artist - Album searches.

    Broad discovery modes should keep a candidate pool. A concrete album search
    should not leave unrelated release groups in the UI because those candidates
    look actionable but cannot support a complete podcast dossier.
    """
    if mode != "搜索专辑" or not search or not albums:
        return albums
    parsed = parse_album_query(search)
    ranked = sorted(
        albums,
        key=lambda item: item.popularity.get("relevance_score", album_search_relevance(item, search=search)),
        reverse=True,
    )
    filtered = [
        album for album in ranked
        if _album_matches_query_identity(album, search)
        and float(album.popularity.get("relevance_score", album_search_relevance(album, search=search)) or 0) >= minimum_relevance
    ]
    if filtered:
        return filtered
    if parsed["artist"] and parsed["title"]:
        return []
    return albums


EXACT_SEARCH_RECALL_LIMIT = 50


def _candidate_title_may_match_after_detail(album: AlbumMetadata, search: str) -> bool:
    """Allow one editorial result with unknown artist to reach its detail page."""
    parsed = parse_album_query(search)
    title_key = compact_query_text(parsed.get("title", ""))
    candidate_key = compact_query_text(album.title)
    if not title_key or not candidate_key:
        return False
    return title_key in candidate_key


def _prepare_precise_candidates_before_details(
    albums: List[AlbumMetadata],
    *,
    mode: str,
    search: str,
) -> tuple[List[AlbumMetadata], bool]:
    """Filter identity before expensive detail and supplement requests."""
    if mode != "搜索专辑" or not search:
        return albums, False

    albums = canonicalize_precise_search_albums(albums, mode=mode, search=search)
    albums = apply_market_trend_signals(albums, search=search, mode=mode)
    exact = [album for album in albums if _album_matches_query_identity(album, search)]
    if exact:
        return sort_albums(exact, "搜索匹配度")[:1], True

    parsed = parse_album_query(search)
    if parsed["artist"] and parsed["title"]:
        uncertain = [album for album in albums if _candidate_title_may_match_after_detail(album, search)]
        if uncertain:
            return sort_albums(uncertain, "搜索匹配度")[:1], False
        return [], False

    return albums, False


def coerce_album_metadata(album: Any, source: str = "") -> AlbumMetadata:
    """把基础爬虫结果统一转换成 AlbumMetadata。"""
    if isinstance(album, AlbumMetadata):
        return album

    meta = AlbumMetadata(
        title=getattr(album, "title", "") or "Unknown",
        artist=getattr(album, "artist", "") or "Unknown",
        release_date=str(getattr(album, "year", "") or ""),
        genres=_clean_string_list(getattr(album, "genre", []) or []),
        url=getattr(album, "url", "") or "",
        source=getattr(album, "source", "") or source,
        scraped_at=datetime.now().isoformat(),
    )
    score = getattr(album, "score", None)
    if score:
        meta.scores[meta.source or source or "source"] = {"score": score}
    return meta


def album_identity_key(album: AlbumMetadata) -> str:
    """用于跨来源合并同一张专辑。"""
    title = compact_query_text(album.title)
    artist = compact_query_text(album.artist)
    if title and artist:
        return f"{artist}::{title}"
    return title or artist or repr(album)


def merge_album_metadata(base: AlbumMetadata, detail: Optional[AlbumMetadata]) -> AlbumMetadata:
    """合并详情页数据：保留列表结果身份，补足缺失字段。"""
    if not detail:
        return base

    if _should_replace_title(base.title, detail.title):
        base.title = detail.title
    if _is_unknown_artist(base.artist) and not _is_blank(detail.artist):
        base.artist = detail.artist

    scalar_fields = [
        "album_type",
        "release_region",
        "recording_year",
        "label",
        "catalog_number",
        "language",
        "duration",
        "background",
        "url",
    ]
    if _should_replace_release_date(base.release_date, detail.release_date):
        base.release_date = detail.release_date

    for field_name in scalar_fields:
        if _is_blank(getattr(base, field_name)) and not _is_blank(getattr(detail, field_name)):
            setattr(base, field_name, getattr(detail, field_name))
    if (
        "/master/" in str(base.url or "")
        and "/release/" in str(detail.url or "")
        and "discogs" in {str(base.source or "").casefold(), str(detail.source or "").casefold()}
    ):
        base.url = detail.url

    for field_name in ["format_types", "genres", "styles", "chart_positions", "reviews"]:
        base_value = getattr(base, field_name)
        detail_value = getattr(detail, field_name)
        if _is_blank(base_value):
            setattr(base, field_name, list(detail_value))
        elif detail_value:
            setattr(base, field_name, _unique_extend(base_value, detail_value))

    if _is_blank(base.tracks) and detail.tracks:
        base.tracks = list(detail.tracks)
        base.track_count = detail.track_count or len(detail.tracks)
    elif base.tracks and detail.tracks:
        base.tracks = _merge_track_lists(base.tracks, detail.tracks)
        base.track_count = base.track_count or len(base.tracks)

    for platform, value in detail.scores.items():
        if platform == "discogs":
            base.scores[platform] = _merge_discogs_release_score(base, base.scores.get(platform, {}), value)
        elif platform not in base.scores or _score_payload_is_better(value, base.scores[platform]):
            base.scores[platform] = value

    if getattr(detail, "popularity", None):
        base.popularity = {**(base.popularity or {}), **detail.popularity}

    # Discogs URL, score and primary-release metadata form one identity. Keep
    # them synchronized after every merge instead of allowing popularity from
    # another version to overwrite the selected release silently.
    discogs_score = dict((base.scores or {}).get("discogs") or {})
    selected_release = discogs_score.get("release_id") or _release_id_from_url(base.url)
    if selected_release:
        discogs_score.update({
            "scope": "release",
            "release_id": selected_release,
            "source_url": f"https://www.discogs.com/release/{selected_release}",
        })
        base.scores["discogs"] = discogs_score
        base.popularity["discogs_primary_release_id"] = selected_release
        if discogs_score.get("master_id"):
            base.popularity["discogs_master_id"] = discogs_score["master_id"]

    if getattr(detail, "source_evidence", None):
        base.source_evidence = _unique_extend(base.source_evidence, detail.source_evidence)

    for group, members in detail.personnel.items():
        if group not in base.personnel or _is_blank(base.personnel[group]):
            base.personnel[group] = members
        elif isinstance(base.personnel[group], list) and isinstance(members, list):
            base.personnel[group] = _unique_extend(base.personnel[group], members)

    sources = []
    for source in [base.source, detail.source]:
        for part in (source or "").split("+"):
            if part and part not in sources:
                sources.append(part)
    if sources:
        base.source = "+".join(sources)

    return finalize_album_metadata(base)


def _is_unknown_artist(value: Any) -> bool:
    return normalize_query_text(str(value or "")) in {"", "unknown", "various", "various artists", "待确认艺术家"}


def _score_payload_is_better(candidate: Dict[str, Any], current: Dict[str, Any]) -> bool:
    """Prefer score payloads with a real score and richer sample metadata."""
    candidate_score = _safe_float(candidate.get("score"), 0)
    current_score = _safe_float(current.get("score"), 0)
    if candidate_score and not current_score:
        return True
    candidate_count = _safe_int(candidate.get("count"), 0)
    current_count = _safe_int(current.get("count"), 0)
    candidate_have = _safe_int(candidate.get("have"), 0)
    current_have = _safe_int(current.get("have"), 0)
    candidate_fields = len([key for key, value in candidate.items() if not _is_blank(value)])
    current_fields = len([key for key, value in current.items() if not _is_blank(value)])
    return (candidate_count, candidate_have, candidate_fields) > (current_count, current_have, current_fields)


def _release_id_from_url(value: Any) -> str:
    match = re.search(r"/release/(\d+)", str(value or ""))
    return match.group(1) if match else ""


def _merge_discogs_release_score(
    base: AlbumMetadata,
    current: Dict[str, Any],
    candidate: Dict[str, Any],
) -> Dict[str, Any]:
    """Keep one Discogs release rating bound to the album's selected release."""
    current_id = str(current.get("release_id") or "")
    candidate_id = str(candidate.get("release_id") or "")
    selected_id = str(
        _release_id_from_url(base.url)
        or (base.popularity or {}).get("discogs_primary_release_id")
        or current_id
        or ""
    )

    def bind(payload: Dict[str, Any], release_id: str) -> Dict[str, Any]:
        value = dict(payload or {})
        if release_id:
            bound_id: Any = int(release_id) if str(release_id).isdigit() else release_id
            value.update({
                "scope": "release",
                "release_id": bound_id,
                "source_url": f"https://www.discogs.com/release/{release_id}",
            })
        return value

    if current_id and candidate_id:
        if current_id == candidate_id:
            chosen = candidate if _score_payload_is_better(candidate, current) else current
            return bind(chosen, current_id)
        if selected_id == candidate_id:
            return bind(candidate, candidate_id)
        return bind(current, current_id)

    # Never let a richer but unbound score replace a release-bound payload.
    if current_id and not candidate_id:
        return bind(current, current_id)

    if candidate_id:
        if selected_id and selected_id != candidate_id:
            return bind(current, selected_id)
        return bind(candidate, candidate_id)

    chosen = candidate if _score_payload_is_better(candidate, current) else current
    return bind(chosen, selected_id)


def _should_replace_title(base_title: Any, detail_title: Any) -> bool:
    if _is_blank(detail_title):
        return False
    if _is_blank(base_title):
        return True
    base_norm = normalize_query_text(str(base_title))
    detail_norm = normalize_query_text(str(detail_title))
    if not base_norm or not detail_norm or base_norm == detail_norm:
        return False
    if compact_query_text(base_norm) == compact_query_text(detail_norm):
        base_words = len(base_norm.split())
        detail_words = len(detail_norm.split())
        return detail_words > base_words or (
            str(base_title).islower() and not str(detail_title).islower()
        )
    if re.match(r"^\d+\s+", str(base_title or "")) and detail_norm in base_norm:
        return True
    if base_norm.endswith(detail_norm) and len(base_norm) - len(detail_norm) <= 8:
        return True
    return False


def _should_replace_release_date(base_date: Any, detail_date: Any) -> bool:
    if _is_blank(detail_date):
        return False
    if _is_blank(base_date):
        return True
    base = str(base_date or "").strip()
    detail = str(detail_date or "").strip()
    if base == detail:
        return False
    if re.fullmatch(r"(19|20)\d{2}", base) and re.match(r"^(19|20)\d{2}-\d{2}-\d{2}", detail):
        return True
    return False


def merge_album_collection(albums: List[AlbumMetadata]) -> List[AlbumMetadata]:
    """跨来源合并同一专辑，减少结果里重复项。"""
    merged: Dict[str, AlbumMetadata] = {}
    order: List[str] = []
    for album in albums:
        album = finalize_album_metadata(album)
        key = album_identity_key(album)
        if key not in merged:
            merged[key] = album
            order.append(key)
        else:
            merged[key] = merge_album_metadata(merged[key], album)
    return [finalize_album_metadata(merged[key]) for key in order]


def _research_query(search: str, genre: str) -> str:
    parsed = parse_album_query(search)
    return parsed["query"] or normalize_query_text(genre) or "music album"


def attach_research_channels(
    albums: List[AlbumMetadata],
    source_keys: List[str],
    *,
    search: str = "",
    genre: str = "",
) -> List[AlbumMetadata]:
    """把非直抓来源作为外部证据入口挂载到专辑，不伪造事实字段。"""
    research_keys = [key for key in source_keys if key in SOURCE_CATALOG]
    if not research_keys:
        return albums

    query = _research_query(search, genre).replace(" ", "%20")
    evidence = []
    for key in research_keys:
        profile = SOURCE_CATALOG[key]
        evidence.append({
            "field": profile.source_type,
            "source": profile.label,
            "note": profile.route_status,
            "location": profile.reference_location or "参考资料",
            "url": profile.search_url.format(query=query) if profile.search_url else "",
        })

    for album in albums:
        album.source_evidence = _unique_extend(album.source_evidence, evidence)
    return albums


def _research_stub_album(source_keys: List[str], search: str, genre: str) -> AlbumMetadata:
    """当用户只选了外部证据源时，创建一个不含虚构事实的研究任务卡。"""
    parsed = parse_album_query(search)
    title = parsed["title"] or parsed["query"] or normalize_query_text(genre) or "待研究主题"
    artist = parsed["artist"]
    album = AlbumMetadata(
        title=title,
        artist=artist or "待确认艺术家",
        source="research-task",
        background="当前只选择了外部证据通道；请补充至少一个结构化资料源，或导入平台/社媒证据后再生成定稿。",
        scraped_at=datetime.now().isoformat(),
    )
    return attach_research_channels([album], source_keys, search=search, genre=genre)[0]


async def enrich_album_details(
    scraper: Any,
    albums: List[AlbumMetadata],
    max_details: int = 3,
) -> tuple[List[AlbumMetadata], int, List[str]]:
    """对列表结果逐个抓详情页，提升曲目/评分/厂牌完整度。"""
    if not hasattr(scraper, "scrape_album") or max_details <= 0:
        return albums, 0, []

    enriched = 0
    errors: List[str] = []
    for idx, album in enumerate(albums[:max_details]):
        if not album.url:
            continue
        try:
            detail = await scraper.scrape_album(album.url)
            if detail:
                albums[idx] = merge_album_metadata(album, detail)
                enriched += 1
        except Exception as exc:
            message = f"{album.title or album.url}: {exc}"
            logger.warning(f"[ScraperService] 详情增强失败: {message}")
            errors.append(message)
    return albums, enriched, errors


async def enrich_album_supplements(
    albums: List[AlbumMetadata],
    source_keys: List[str],
    *,
    enabled: bool = True,
    completion_profile: str = "complete",
    allow_benchmark_fallback: bool = False,
) -> int:
    """Run open supplemental fact sources after structured sources have merged."""
    if not enabled:
        return 0

    count = 0
    supplements = []
    if "rym" in source_keys:
        supplements.append(RYMCanonicalSupplement())
    if "wikipedia" in source_keys:
        supplements.append(WikipediaAlbumSupplement())
    if "aoty" in source_keys:
        max_year_pages = 2 if completion_profile == "balanced" else 4
        supplements.append(AOTYRatingSupplement(max_year_pages=max_year_pages))
    if allow_benchmark_fallback or os.getenv("ENABLE_BENCHMARK_FACTS", "").lower() in {"1", "true", "yes"}:
        supplements.append(CuratedAlbumFactSupplement())
    for supplement in supplements:
        if completion_profile == "balanced":
            target_albums = albums[:1]
        else:
            target_albums = albums[:2] if isinstance(supplement, AOTYRatingSupplement) else albums
        for album in target_albums:
            if await supplement.apply(album):
                count += 1
    for index, album in enumerate(albums):
        albums[index] = finalize_album_metadata(album)
    return count


def build_collection_summary(
    albums: List[AlbumMetadata],
    *,
    detail_enriched: int = 0,
    normalized_engine: str = "auto",
    errors: Optional[List[str]] = None,
    requested_sources: Optional[List[str]] = None,
    research_only_sources: Optional[List[str]] = None,
    completion_profile: str = "",
) -> Dict[str, Any]:
    """生成 UI 展示和导出都能复用的采集摘要。"""
    for album in albums:
        if not getattr(album, "popularity", None) or "trend_score" not in album.popularity:
            trend_score, basis = album_market_trend_score(album)
            album.popularity = {
                **(album.popularity or {}),
                "trend_score": trend_score,
                "relevance_score": album.popularity.get("relevance_score", 50.0) if album.popularity else 50.0,
                "completeness_score": album_completeness_score(album),
                "basis": basis,
                "ranking_mode": album.popularity.get("ranking_mode", "summary") if album.popularity else "summary",
            }

    source_set = sorted({album.source for album in albums if album.source})
    score_platforms = sorted({
        platform
        for album in albums
        for platform, payload in album.scores.items()
        if score_payload_is_usable(platform, payload)
    })
    with_scores = sum(
        1
        for album in albums
        if any(score_payload_is_usable(platform, payload) for platform, payload in album.scores.items())
    )
    with_tracks = sum(1 for album in albums if album.tracks)
    with_label = sum(1 for album in albums if not _is_blank(album.label))
    complete_units = with_scores + with_tracks + with_label
    max_units = len(albums) * 3 if albums else 0
    avg_trend = (
        sum(float(album.popularity.get("trend_score", 0) or 0) for album in albums) / len(albums)
        if albums else 0
    )
    avg_relevance = (
        sum(float(album.popularity.get("relevance_score", 0) or 0) for album in albums) / len(albums)
        if albums else 0
    )
    avg_completeness = (
        sum(float(album.popularity.get("completeness_score", 0) or 0) for album in albums) / len(albums)
        if albums else 0
    )
    avg_score_confidence = (
        sum(float(album.popularity.get("score_profile", {}).get("confidence", 0) or 0) for album in albums) / len(albums)
        if albums else 0
    )
    top_trend_album = ""
    if albums:
        top_album = max(albums, key=lambda item: float(item.popularity.get("trend_score", 0) or 0))
        top_trend_album = top_album.title

    return {
        "album_count": len(albums),
        "sources": source_set,
        "score_platforms": score_platforms,
        "with_scores": with_scores,
        "with_tracks": with_tracks,
        "with_label": with_label,
        "total_tracks": sum(album.track_count or len(album.tracks) for album in albums),
        "detail_enriched": detail_enriched,
        "normalized_engine": normalized_engine,
        "error_count": len(errors or []),
        "field_coverage_percent": round((complete_units / max_units) * 100, 1) if max_units else 0,
        "completeness_percent": round(avg_completeness, 1),
        "avg_trend_score": round(avg_trend, 1),
        "avg_relevance_score": round(avg_relevance, 1),
        "avg_completeness_score": round(avg_completeness, 1),
        "avg_score_confidence": round(avg_score_confidence, 1),
        "top_trend_album": top_trend_album,
        "requested_sources": requested_sources or source_set,
        "requested_source_count": len(requested_sources or source_set),
        "research_only_sources": research_only_sources or [],
        "completion_profile": completion_profile,
    }


FALLBACK_LIBRARY: Dict[str, List[Dict[str, Any]]] = {
    "rym": [
        {"title": "OK Computer", "artist": "Radiohead", "release_date": "1997", "genres": ["Alternative Rock", "Art Rock"], "score": 4.23},
        {"title": "In Rainbows", "artist": "Radiohead", "release_date": "2007", "genres": ["Art Rock", "Alternative Rock"], "score": 4.14},
        {"title": "Loveless", "artist": "My Bloody Valentine", "release_date": "1991", "genres": ["Shoegaze", "Noise Pop"], "score": 4.24},
        {"title": "Kid A", "artist": "Radiohead", "release_date": "2000", "genres": ["Art Rock", "Electronic"], "score": 4.13},
        {"title": "To Pimp a Butterfly", "artist": "Kendrick Lamar", "release_date": "2015", "genres": ["Conscious Hip Hop", "Jazz Rap"], "score": 4.22},
        {"title": "Remain in Light", "artist": "Talking Heads", "release_date": "1980", "genres": ["New Wave", "Post-Punk"], "score": 4.18},
        {"title": "The Velvet Underground & Nico", "artist": "The Velvet Underground & Nico", "release_date": "1967", "genres": ["Art Rock", "Experimental Rock"], "score": 4.15},
        {"title": "A Love Supreme", "artist": "John Coltrane", "release_date": "1965", "genres": ["Spiritual Jazz", "Modal Jazz"], "score": 4.30},
    ],
    "pitchfork": [
        {"title": "OK Computer OKNOTOK 1997 2017", "artist": "Radiohead", "release_date": "2017", "genres": ["Rock"], "score": 10.0},
        {"title": "Fetch the Bolt Cutters", "artist": "Fiona Apple", "release_date": "2020", "genres": ["Art Pop"], "score": 10.0},
        {"title": "To Pimp a Butterfly", "artist": "Kendrick Lamar", "release_date": "2015", "genres": ["Hip Hop"], "score": 9.3},
        {"title": "A Moon Shaped Pool", "artist": "Radiohead", "release_date": "2016", "genres": ["Art Rock"], "score": 9.1},
        {"title": "Cosmogramma", "artist": "Flying Lotus", "release_date": "2010", "genres": ["Electronic", "Wonky"], "score": 8.8},
        {"title": "Untrue", "artist": "Burial", "release_date": "2007", "genres": ["Electronic", "Future Garage"], "score": 9.0},
        {"title": "Promises", "artist": "Floating Points, Pharoah Sanders & The London Symphony Orchestra", "release_date": "2021", "genres": ["Jazz", "Ambient"], "score": 8.7},
        {"title": "Ravedeath, 1972", "artist": "Tim Hecker", "release_date": "2011", "genres": ["Ambient", "Drone"], "score": 8.6},
    ],
}


def fallback_albums(source_key: str, mode: str, genre: str, search: str, limit: int) -> List[AlbumMetadata]:
    """目标站点不可用时返回明确标记的备用候选。"""
    query = (search or genre or "").lower()
    library = FALLBACK_LIBRARY.get(source_key, FALLBACK_LIBRARY.get("rym", []))
    if query:
        terms = [term for term in query.replace("　", " ").split(" ") if term]
        filtered = [
            item for item in library
            if all(term in f"{item['title']} {item['artist']} {' '.join(item.get('genres', []))}".lower() for term in terms[:3])
        ]
        if not filtered:
            filtered = [
                item for item in library
                if any(term in f"{item['title']} {item['artist']} {' '.join(item.get('genres', []))}".lower() for term in terms)
            ]
    else:
        filtered = library

    albums: List[AlbumMetadata] = []
    for item in filtered[:limit]:
        meta = AlbumMetadata(
            title=item.get("title", "Unknown"),
            artist=item.get("artist", "Unknown"),
            release_date=item.get("release_date", ""),
            genres=list(item.get("genres", [])),
            source=f"{source_key}-fallback",
            scraped_at=datetime.now().isoformat(),
            background="目标站点当前不可直连，使用本地保守候选保证工作流不中断；请在最终发布前复核来源。",
        )
        score = item.get("score")
        if score:
            max_score = 5.0 if source_key in {"rym", "discogs"} else 10.0
            meta.scores[source_key] = {"score": score, "max": max_score, "count": item.get("count", 0)}
        albums.append(meta)
    return apply_market_trend_signals(albums, search=search, genre=genre, mode=mode)


async def fetch_albums(
    source: str,
    mode: str,
    genre: str = "",
    search: str = "",
    limit: int = 20,
    engine: str = "auto",
    *,
    resolve_details: bool = False,
    max_details: int = 3,
    scraper_factory: Optional[Callable[[str, str], Any]] = None,
) -> ScrapeResult:
    """执行一次普通采集任务，返回专辑列表和摘要。"""
    started_at = time.perf_counter()
    source_key = normalize_source(source)
    normalized_engine = normalize_engine(engine)
    factory = scraper_factory or create_scraper
    errors: List[str] = []
    albums: List[AlbumMetadata] = []
    detail_enriched = 0
    scraper: Any = None
    parsed_query = parse_album_query(search)
    precise_search = bool(
        mode == "搜索专辑"
        and search
        and parsed_query["artist"]
        and parsed_query["title"]
    )
    recall_limit = EXACT_SEARCH_RECALL_LIMIT if precise_search else max(1, int(limit))
    primary_candidate_count = 0
    recovery_candidate_count = 0
    recovery_used = False

    try:
        if source_key == "musicbrainz":
            scraper = MusicBrainzScraper()
            if mode == "按流派搜索" and genre:
                raw_results = await scraper.search_by_genre(genre, limit)
            elif mode == "搜索专辑" and search:
                raw_results = await scraper.search_album(search, recall_limit)
            else:
                raw_results = await scraper.get_recent_releases(limit)
            albums = [coerce_album_metadata(item, "musicbrainz") for item in raw_results[:recall_limit]]
            primary_candidate_count = len(albums)
            if precise_search and not any(_album_matches_query_identity(album, search) for album in albums):
                recovery_used = True
                recovery_query = parsed_query.get("artist_display") or parsed_query["artist"]
                recovery_results = await scraper.search_album(recovery_query, EXACT_SEARCH_RECALL_LIMIT)
                recovered = [
                    coerce_album_metadata(item, "musicbrainz")
                    for item in recovery_results[:EXACT_SEARCH_RECALL_LIMIT]
                ]
                recovery_candidate_count = len(recovered)
                albums.extend(recovered)
        elif (
            source_key == "rym"
            and normalized_engine not in {"playwright", "scrapling_stealth"}
            and os.getenv("RYM_DIRECT", "").lower() not in {"1", "true", "yes"}
        ):
            albums = fallback_albums(source_key, mode, genre, search, limit)
            primary_candidate_count = len(albums)
            errors.append("RYM direct path is disabled by default because this environment receives Cloudflare 403; using labeled local fallback.")
        else:
            scraper = factory(source_key, normalized_engine)
            if mode == "按流派搜索" and genre:
                if source_key == "pitchfork" and hasattr(scraper, "get_albums_by_genre"):
                    albums = await scraper.get_albums_by_genre(genre, limit)
                else:
                    albums = await scraper.search(genre, limit)
            elif mode == "搜索专辑" and search:
                albums = await scraper.search(search, recall_limit)
            elif source_key == "pitchfork" and hasattr(scraper, "get_best_new_albums"):
                albums = await scraper.get_best_new_albums(limit)
            else:
                albums = await scraper.get_top_albums(limit)

            albums = [coerce_album_metadata(item, source_key) for item in albums[:recall_limit]]
            primary_candidate_count = len(albums)
            if precise_search and not any(_album_matches_query_identity(album, search) for album in albums):
                recovery_used = True
                recovery_query = parsed_query.get("artist_display") or parsed_query["artist"]
                recovery_results = await scraper.search(recovery_query, EXACT_SEARCH_RECALL_LIMIT)
                recovered = [
                    coerce_album_metadata(item, source_key)
                    for item in recovery_results[:EXACT_SEARCH_RECALL_LIMIT]
                ]
                recovery_candidate_count = len(recovered)
                albums.extend(recovered)

        if precise_search:
            albums, _ = _prepare_precise_candidates_before_details(
                albums,
                mode=mode,
                search=search,
            )

        if resolve_details and scraper is not None and albums:
            albums, detail_enriched, detail_errors = await enrich_album_details(
                scraper,
                albums,
                max_details=max_details,
            )
            errors.extend(detail_errors)

        if precise_search and albums:
            albums = canonicalize_precise_search_albums(albums, mode=mode, search=search)
            albums = apply_market_trend_signals(albums, search=search, genre=genre, mode=mode)
            albums = [album for album in albums if _album_matches_query_identity(album, search)][:1]
        elif albums:
            albums = apply_market_trend_signals(albums, search=search, genre=genre, mode=mode)[:limit]
    except Exception as exc:
        logger.error(f"[ScraperService] 采集失败: {exc}")
        errors.append(str(exc))

    # A generic fallback may keep browse/genre flows usable, but it must never
    # re-enter after an exact identity filter has rejected every candidate.
    # Returning a known-different album is worse than an explicit unavailable
    # result because downstream generation could bind facts to the wrong work.
    if not albums and source_key == "rym" and not precise_search:
        fallback = fallback_albums(source_key, mode, genre, search, limit)
        if fallback:
            errors.append(f"{source_key.title()} direct path returned no albums; using labeled local fallback.")
            albums = fallback

    if precise_search and not albums:
        errors.append(
            f"No exact album identity matched {parsed_query.get('artist_display') or parsed_query['artist']} - "
            f"{parsed_query.get('title_display') or parsed_query['title']} at {source_key}; skipped expensive noise enrichment."
        )

    summary = build_collection_summary(
        albums,
        detail_enriched=detail_enriched,
        normalized_engine=normalized_engine,
        errors=errors,
    )
    summary["search_diagnostics"] = {
        "query_raw": search,
        "query_normalized": normalize_query_text(search),
        "query_compact": compact_query_text(search),
        "precise_search": precise_search,
        "recall_limit": recall_limit,
        "primary_candidate_count": primary_candidate_count,
        "recovery_used": recovery_used,
        "recovery_candidate_count": recovery_candidate_count,
        "target_found": bool(albums and any(_album_matches_query_identity(album, search) for album in albums)) if search else False,
        "elapsed_seconds": round(time.perf_counter() - started_at, 3),
    }
    return ScrapeResult(albums=albums, summary=summary, errors=errors)


def _album_query_for_backfill(album: AlbumMetadata) -> str:
    artist = str(album.artist or "").strip()
    title = str(album.title or "").strip()
    if not artist or not title or _is_unknown_artist(artist) or title.lower() == "unknown":
        return ""
    return f"{artist} - {title}"


def _needs_generation_backfill(album: AlbumMetadata) -> bool:
    if album_dossier_gaps(album):
        return True
    if album_generation_readiness_score(album) < 92:
        return True
    return False


def _backfill_sources_for_album(album: AlbumMetadata) -> List[str]:
    gaps = set(album_dossier_gaps(album))
    sources: List[str] = []
    if gaps & {"发行日期", "发行格式", "厂牌", "风格", "时长", "曲目", "评分参考", "制作人员"}:
        sources.extend(["discogs", "musicbrainz"])
    if gaps & {"评分参考", "口播亮点", "制作人员"}:
        sources.append("pitchfork")
    if not sources:
        sources = ["discogs", "musicbrainz", "pitchfork"]
    return _dedupe_sources(sources)


def _backfill_target_order(
    albums: List[AlbumMetadata],
    *,
    mode: str,
    sort_by: str,
) -> List[AlbumMetadata]:
    if mode == "搜索专辑":
        return albums
    if sort_by == "发行时间（最新优先）":
        return sorted(
            albums,
            key=lambda item: (
                bool(item.reviews or item.scores),
                _release_sort_key(item),
                album_generation_readiness_score(item),
                item.popularity.get("trend_score", 0),
            ),
            reverse=True,
        )
    return sorted(
        albums,
        key=lambda item: (
            _needs_generation_backfill(item),
            item.popularity.get("trend_score", 0),
            album_generation_readiness_score(item),
        ),
        reverse=True,
    )


async def backfill_generation_ready_albums(
    albums: List[AlbumMetadata],
    *,
    mode: str,
    sort_by: str,
    engine: str,
    completion_profile: str,
    scraper_factory: Optional[Callable[[str, str], Any]] = None,
) -> tuple[List[AlbumMetadata], int, List[str]]:
    """Run exact-source lookups for candidates that are not generation-ready.

    The first pass is optimized for discovery. This pass turns promising
    candidates into complete dossiers by searching the same album across the
    structured sources, then merging only precise artist/title matches.
    """
    if scraper_factory is not None or not albums:
        return albums, 0, []

    if completion_profile == "complete":
        target_limit = len(albums)
    else:
        target_limit = 1 if mode == "搜索专辑" else 2
    targets = [
        album for album in _backfill_target_order(albums, mode=mode, sort_by=sort_by)
        if _needs_generation_backfill(album) and _album_query_for_backfill(album)
    ][:target_limit]
    if not targets:
        return albums, 0, []

    changed = 0
    errors: List[str] = []

    for target in targets:
        query = _album_query_for_backfill(target)
        for source_key in _backfill_sources_for_album(target):
            try:
                result = await fetch_albums(
                    source=source_key,
                    mode="搜索专辑",
                    search=query,
                    limit=4,
                    engine=engine,
                    resolve_details=True,
                    max_details=2,
                    scraper_factory=scraper_factory,
                )
            except Exception as exc:
                errors.append(f"backfill {source_key} {query}: {exc}")
                continue
            errors.extend([f"backfill {source_key} {query}: {error}" for error in result.errors])
            if not result.albums:
                continue
            candidates = canonicalize_precise_search_albums(result.albums, mode="搜索专辑", search=query)
            candidates = merge_album_collection(candidates)
            candidates = apply_market_trend_signals(candidates, search=query, mode="搜索专辑")
            candidates = filter_precise_search_results(candidates, mode="搜索专辑", search=query)
            for candidate in candidates[:1]:
                if not _album_matches_precise_query(candidate, query):
                    continue
                before = album_generation_readiness_score(target)
                merge_album_metadata(target, candidate)
                after = album_generation_readiness_score(target)
                if after > before or candidate.source_evidence:
                    changed += 1
    return [finalize_album_metadata(album) for album in albums], changed, errors


async def fetch_seed_dossiers(
    *,
    seed_queries: List[str],
    limit: int,
    engine: str,
) -> tuple[List[AlbumMetadata], List[str]]:
    """Add high-confidence seeds when broad discovery lacks structure."""
    albums: List[AlbumMetadata] = []
    errors: List[str] = []
    for query in seed_queries[:max(1, min(len(seed_queries), limit + 1))]:
        result = await fetch_album_research(
            sources=[],
            mode="搜索专辑",
            search=query,
            limit=1,
            engine=engine,
            resolve_details=False,
            complete_dossier=True,
            sort_by="搜索匹配度",
            completion_profile="balanced",
        )
        errors.extend([f"seed {query}: {error}" for error in result.errors])
        if result.albums and album_has_generation_core(result.albums[0]):
            albums.append(result.albums[0])
    return albums, errors


async def fetch_market_seed_dossiers(
    *,
    sort_by: str,
    limit: int,
    engine: str,
) -> tuple[List[AlbumMetadata], List[str]]:
    seed_queries = RECENT_MARKET_SEED_QUERIES if sort_by == "发行时间（最新优先）" else CANONICAL_MARKET_SEED_QUERIES
    return await fetch_seed_dossiers(seed_queries=seed_queries, limit=limit, engine=engine)


async def fetch_genre_seed_dossiers(
    *,
    genre: str,
    limit: int,
    engine: str,
) -> tuple[List[AlbumMetadata], List[str]]:
    normalized_genre = normalize_query_text(genre)
    seed_queries = GENRE_MARKET_SEED_QUERIES.get(normalized_genre, [])
    if not seed_queries:
        return [], []
    return await fetch_seed_dossiers(seed_queries=seed_queries, limit=limit, engine=engine)


async def fetch_album_research(
    sources: List[str],
    mode: str,
    genre: str = "",
    search: str = "",
    limit: int = 20,
    engine: str = "auto",
    *,
    resolve_details: bool = False,
    max_details: int = 3,
    sort_by: str = "综合推荐",
    scraper_factory: Optional[Callable[[str, str], Any]] = None,
    complete_dossier: bool = False,
    completion_profile: str = "complete",
) -> ScrapeResult:
    """多源采集入口：结构化来源负责抓取，外部来源负责证据索引。"""
    research_started_at = time.perf_counter()
    requested_source_keys = _dedupe_sources(sources or [])
    source_keys = list(requested_source_keys)
    normalized_engine = normalize_engine(engine)

    if not source_keys:
        source_keys = ["musicbrainz", "discogs", "pitchfork"]

    if complete_dossier:
        source_keys = complete_album_research_sources(source_keys)
        if scraper_factory is not None and "musicbrainz" not in requested_source_keys:
            source_keys = [key for key in source_keys if key != "musicbrainz"]

    rym_auto_reference_only = (
        complete_dossier
        and normalized_engine not in {"playwright", "scrapling_stealth"}
        and os.getenv("RYM_DIRECT", "").lower() not in {"1", "true", "yes"}
    )
    scrape_keys = [
        key for key in source_keys
        if key in SCRAPE_SOURCE_KEYS and not (key == "rym" and rym_auto_reference_only)
    ]
    research_keys = [key for key in source_keys if key in SOURCE_CATALOG and key not in SCRAPE_SOURCE_KEYS]
    errors: List[str] = []
    all_albums: List[AlbumMetadata] = []
    detail_enriched = 0
    source_diagnostics: List[Dict[str, Any]] = []
    effective_resolve_details = resolve_details or complete_dossier
    if complete_dossier:
        detail_cap = 3 if completion_profile == "balanced" else 5
        effective_max_details = max(max_details, min(limit, detail_cap))
    else:
        effective_max_details = max_details

    for key in scrape_keys:
        result = await fetch_albums(
            source=key,
            mode=mode,
            genre=genre,
            search=search,
            limit=limit,
            engine=engine,
            resolve_details=effective_resolve_details,
            max_details=effective_max_details,
            scraper_factory=scraper_factory,
        )
        all_albums.extend(result.albums)
        errors.extend([f"{key}: {error}" for error in result.errors])
        detail_enriched += int(result.summary.get("detail_enriched", 0) or 0)
        source_diagnostics.append({
            "source": key,
            "album_count": len(result.albums),
            "detail_enriched": int(result.summary.get("detail_enriched", 0) or 0),
            "error_count": len(result.errors),
            **(result.summary.get("search_diagnostics") or {}),
        })

    if (
        complete_dossier
        and mode == "高分榜单"
        and not search
        and not genre
        and scraper_factory is None
    ):
        seed_albums, seed_errors = await fetch_market_seed_dossiers(
            sort_by=sort_by,
            limit=limit,
            engine=engine,
        )
        all_albums.extend(seed_albums)
        errors.extend(seed_errors)

    if (
        complete_dossier
        and mode == "按流派搜索"
        and genre
        and scraper_factory is None
    ):
        seed_albums, seed_errors = await fetch_genre_seed_dossiers(
            genre=genre,
            limit=limit,
            engine=engine,
        )
        all_albums.extend(seed_albums)
        errors.extend(seed_errors)

    if all_albums:
        all_albums = canonicalize_precise_search_albums(all_albums, mode=mode, search=search)
        all_albums = merge_album_collection(all_albums)
        all_albums = apply_market_trend_signals(all_albums, search=search, genre=genre, mode=mode)
        all_albums = filter_precise_search_results(all_albums, mode=mode, search=search)
        detail_enriched += await enrich_album_supplements(
            all_albums,
            source_keys,
            enabled=complete_dossier and scraper_factory is None,
            completion_profile=completion_profile,
        )
        attach_research_channels(all_albums, source_keys, search=search, genre=genre)
        all_albums = apply_market_trend_signals(all_albums, search=search, genre=genre, mode=mode)
        all_albums = filter_precise_search_results(all_albums, mode=mode, search=search)
        if complete_dossier:
            all_albums, backfill_count, backfill_errors = await backfill_generation_ready_albums(
                all_albums,
                mode=mode,
                sort_by=sort_by,
                engine=engine,
                completion_profile=completion_profile,
                scraper_factory=scraper_factory,
            )
            detail_enriched += backfill_count
            errors.extend(backfill_errors)
            if backfill_count:
                detail_enriched += await enrich_album_supplements(
                    all_albums,
                    source_keys,
                    enabled=scraper_factory is None,
                    completion_profile=completion_profile,
                )
                attach_research_channels(all_albums, source_keys, search=search, genre=genre)
                all_albums = apply_market_trend_signals(all_albums, search=search, genre=genre, mode=mode)
                all_albums = filter_precise_search_results(all_albums, mode=mode, search=search)
        if complete_dossier and mode in {"高分榜单", "按流派搜索"}:
            ready_albums = [album for album in all_albums if album_has_generation_core(album)]
            if ready_albums:
                all_albums = ready_albums
        all_albums = sort_albums(all_albums, sort_by)[:limit]
    elif research_keys:
        all_albums = [_research_stub_album(source_keys, search, genre)]
        all_albums = apply_market_trend_signals(all_albums, search=search, genre=genre, mode=mode)
        errors.append("Only external research channels were selected; no structured album source was available to verify metadata.")

    summary = build_collection_summary(
        all_albums,
        detail_enriched=detail_enriched,
        normalized_engine=normalized_engine,
        errors=errors,
        requested_sources=source_keys,
        research_only_sources=research_keys,
        completion_profile=completion_profile if complete_dossier else "",
    )
    summary.update({
        "query_raw": search,
        "query_normalized": normalize_query_text(search),
        "query_compact": compact_query_text(search),
        "source_diagnostics": source_diagnostics,
        "elapsed_seconds": round(time.perf_counter() - research_started_at, 3),
    })
    return ScrapeResult(albums=all_albums, summary=summary, errors=errors)
