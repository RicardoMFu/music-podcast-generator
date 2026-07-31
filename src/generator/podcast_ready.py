"""Generation-stage album completion.

The collection page already builds full dossiers, but users can still reach the
generator with older/stale album objects. This module gives the generation
buttons a final safety pass before writing shownotes or scripts.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Awaitable, Dict, List, Optional

from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.service import ScrapeResult, fetch_album_research, merge_album_metadata
from src.utils.score_format import score_payload_is_usable


FetchAlbumResearch = Callable[..., Awaitable[ScrapeResult]]


def _unique_track_title_count(album: AlbumMetadata) -> int:
    seen = set()
    for track in album.tracks or []:
        if not isinstance(track, dict):
            continue
        title = str(track.get("title", "")).strip()
        if not title:
            continue
        key = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
        if key:
            seen.add(key)
    return len(seen)


def _normalize_album_tracks(album: AlbumMetadata) -> AlbumMetadata:
    normalized_tracks: List[Dict[str, Any]] = []
    seen = set()
    for track in album.tracks or []:
        if not isinstance(track, dict):
            continue
        title = str(track.get("title", "")).strip()
        if not title:
            continue
        key = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
        if key in seen:
            continue
        normalized_tracks.append(track)
        seen.add(key)
        if album.track_count and len(normalized_tracks) >= album.track_count:
            break
    album.tracks = normalized_tracks
    if album.tracks and not album.track_count:
        album.track_count = len(album.tracks)
    return album


def podcast_missing_fields(album: Optional[AlbumMetadata]) -> List[str]:
    """Return fields that would make a professional oral brief visibly thin."""
    if not album:
        return ["专辑对象"]

    missing: List[str] = []
    track_title_count = _unique_track_title_count(album)
    if not album.tracks or (album.track_count and track_title_count < album.track_count):
        missing.append("曲目")
    if not album.format_types:
        missing.append("发行格式")
    scored_platforms = [
        platform for platform, payload in (album.scores or {}).items()
        if score_payload_is_usable(platform, payload)
    ]
    if len(scored_platforms) < 2:
        missing.append("评分参考")
    if not album.duration:
        missing.append("时长")
    if not album.label:
        missing.append("厂牌")
    if not album.background and not album.reviews:
        missing.append("口播亮点")
    if not album.tracks:
        missing.append("核心单曲讲解")
    return missing


def podcast_ready_report(album: Optional[AlbumMetadata]) -> Dict[str, Any]:
    missing = podcast_missing_fields(album)
    return {
        "ready": not missing,
        "missing": missing,
        "track_count": (album.track_count or len(album.tracks)) if album else 0,
        "format_count": len(album.format_types) if album else 0,
        "score_platforms": sorted(
            platform for platform, payload in (album.scores or {}).items()
            if score_payload_is_usable(platform, payload)
        ) if album else [],
    }


def podcast_brief_defects(text: str) -> List[str]:
    """Detect visible fallback language that should trigger a second fetch pass."""
    checks = {
        "曲目": r"数据源未提供曲目总数|如果没有完整曲目资料|已抓到曲目包括",
        "发行格式": r"发行格式：数据源未提供",
        "评分参考": r"评分参考：数据源未提供评分|本稿不编造评分",
        "核心单曲讲解": r"数据源未提供核心单曲信息",
        "成绩": r"成绩：数据源未提供榜单或奖项信息",
        "发行背景": r"发行背景：数据源未提供发行背景",
        "问题式亮点": r"把资料转成问题|为什么在这个阶段成立|靠什么声音细节",
        "空引用通道": (
            r"https://(?:www\.)?(?:stereogum\.com/search|open\.spotify\.com/search|"
            r"music\.apple\.com/search|x\.com/search|nme\.com/search|"
            r"theguardian\.com/music/search|npr\.org/search|thefader\.com/search)"
        ),
    }
    defects: List[str] = []
    for label, pattern in checks.items():
        if re.search(pattern, text, flags=re.IGNORECASE):
            defects.append(label)
    return defects


def _query_for_album(album: AlbumMetadata) -> str:
    parts = [album.artist, album.title]
    return " - ".join(part for part in parts if part).strip()


async def prepare_album_for_podcast_generation(
    album: AlbumMetadata,
    *,
    max_rounds: int = 2,
    fetcher: FetchAlbumResearch = fetch_album_research,
    force_refresh: bool = False,
    completion_profile: str = "balanced",
) -> tuple[AlbumMetadata, Dict[str, Any]]:
    """Auto-complete a bound album before generation.

    The loop stops when all critical oral-brief fields are present or when a
    fetch round no longer improves the missing-field set.
    """
    current = _normalize_album_tracks(album)
    initial_missing = podcast_missing_fields(album)
    rounds: List[Dict[str, Any]] = []
    previous_missing: Optional[List[str]] = None

    for round_index in range(max_rounds):
        before = podcast_missing_fields(current)
        should_force_this_round = force_refresh and round_index == 0
        if not before and not should_force_this_round:
            break
        if before == previous_missing and round_index > 0:
            break
        previous_missing = list(before)

        query = _query_for_album(current)
        if not query:
            break

        result = await fetcher(
            sources=[],
            mode="搜索专辑",
            search=query,
            limit=5,
            engine="auto",
            resolve_details=False,
            complete_dossier=True,
            sort_by="搜索匹配度",
            completion_profile=completion_profile,
        )
        if not result.albums:
            rounds.append({
                "round": round_index + 1,
                "query": query,
                "before": before,
                "after": before,
                "album_count": 0,
                "errors": result.errors,
                "completion_profile": completion_profile,
                "forced": should_force_this_round,
            })
            break

        current = _normalize_album_tracks(merge_album_metadata(current, result.albums[0]))
        after = podcast_missing_fields(current)
        rounds.append({
            "round": round_index + 1,
            "query": query,
            "before": before,
            "after": after,
            "album_count": len(result.albums),
            "summary": result.summary,
            "errors": result.errors,
            "completion_profile": completion_profile,
            "forced": should_force_this_round,
        })
        if len(after) >= len(before) and set(after) == set(before):
            break

    current = _normalize_album_tracks(current)
    return current, {
        "ready": not podcast_missing_fields(current),
        "missing_before": initial_missing,
        "missing_after": podcast_missing_fields(current),
        "rounds": rounds,
    }
