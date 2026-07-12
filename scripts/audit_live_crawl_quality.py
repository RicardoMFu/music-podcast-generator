"""Live crawl quality audit for every user-facing retrieval mode.

This script intentionally runs the real network crawler instead of mocks. It is
stricter than the normal smoke matrix: it reports field gaps, citation quality,
query mismatch, and generated-brief defects for each retrieval strategy.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import parse_qs, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.generator.podcast_ready import podcast_brief_defects, podcast_missing_fields
from src.generator.script_builder import validate_script_against_album
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import ElitePodcastScriptGenerator
from src.scrapers.service import (
    album_completeness_score,
    album_search_relevance,
    complete_album_research_sources,
    fetch_album_research,
    normalize_query_text,
)


CASES: list[dict[str, Any]] = [
    {
        "id": "exact_midnight_boom_complete",
        "mode": "搜索专辑",
        "search": "The Kills - Midnight Boom",
        "genre": "",
        "limit": 5,
        "sort_by": "搜索匹配度",
        "completion_profile": "complete",
        "expected_title": "midnight boom",
        "expected_artist": "kills",
        "require_full_oral": True,
        "require_background_layer": True,
    },
    {
        "id": "exact_burial_complete",
        "mode": "搜索专辑",
        "search": "Burial - Untrue",
        "genre": "",
        "limit": 4,
        "sort_by": "搜索匹配度",
        "completion_profile": "complete",
        "expected_title": "untrue",
        "expected_artist": "burial",
        "require_full_oral": True,
    },
    {
        "id": "exact_brat_recent",
        "mode": "搜索专辑",
        "search": "Charli xcx - Brat",
        "genre": "",
        "limit": 5,
        "sort_by": "搜索匹配度",
        "completion_profile": "complete",
        "expected_title": "brat",
        "expected_artist": "charli",
        "require_full_oral": True,
    },
    {
        "id": "exact_tpab_canon",
        "mode": "搜索专辑",
        "search": "Kendrick Lamar - To Pimp a Butterfly",
        "genre": "",
        "limit": 5,
        "sort_by": "搜索匹配度",
        "completion_profile": "complete",
        "expected_title": "to pimp a butterfly",
        "expected_artist": "kendrick",
        "require_full_oral": True,
        "require_background_layer": True,
    },
    {
        "id": "genre_ambient_completeness",
        "mode": "按流派搜索",
        "search": "",
        "genre": "ambient",
        "limit": 4,
        "sort_by": "资料完整度",
        "completion_profile": "complete",
        "require_full_oral": False,
    },
    {
        "id": "genre_shoegaze_score",
        "mode": "按流派搜索",
        "search": "",
        "genre": "shoegaze",
        "limit": 4,
        "sort_by": "评分可信度",
        "completion_profile": "complete",
        "require_full_oral": False,
    },
    {
        "id": "trend_market_small",
        "mode": "高分榜单",
        "search": "",
        "genre": "",
        "limit": 3,
        "sort_by": "市场趋势",
        "completion_profile": "complete",
        "require_full_oral": False,
    },
    {
        "id": "recent_latest_small",
        "mode": "高分榜单",
        "search": "",
        "genre": "",
        "limit": 3,
        "sort_by": "发行时间（最新优先）",
        "completion_profile": "balanced",
        "require_full_oral": False,
    },
]


FIELD_LABELS = {
    "release_date": "发行日期",
    "format_types": "发行格式",
    "label": "厂牌",
    "genres": "风格",
    "duration": "时长",
    "tracks": "曲目",
    "scores": "评分参考",
    "source_evidence": "来源证据",
}


def _norm(value: str) -> str:
    return normalize_query_text(value or "")


def _looks_like_search_url(url: str) -> bool:
    parsed = urlparse(url or "")
    path = (parsed.path or "").lower()
    if "/search" in path or path.rstrip("/") in {"", "/search"}:
        query_keys = set(parse_qs(parsed.query).keys())
        return bool(query_keys & {"q", "query", "s", "search", "searchterm", "term"})
    return False


def _score_platforms(album: AlbumMetadata) -> list[str]:
    return sorted(
        platform
        for platform, payload in (album.scores or {}).items()
        if str(platform).lower() != "metacritic" and payload.get("score") not in {"", None, 0}
    )


def _field_gaps(album: AlbumMetadata) -> list[str]:
    gaps: list[str] = []
    if not album.release_date:
        gaps.append(FIELD_LABELS["release_date"])
    if not album.format_types:
        gaps.append(FIELD_LABELS["format_types"])
    if not album.label:
        gaps.append(FIELD_LABELS["label"])
    if not (album.genres or album.styles):
        gaps.append(FIELD_LABELS["genres"])
    if not album.duration:
        gaps.append(FIELD_LABELS["duration"])
    if not (album.track_count and album.tracks):
        gaps.append(FIELD_LABELS["tracks"])
    if len(_score_platforms(album)) < 2:
        gaps.append(FIELD_LABELS["scores"])
    if not album.source_evidence:
        gaps.append(FIELD_LABELS["source_evidence"])
    return gaps


def _identity_mismatch(album: AlbumMetadata, case: dict[str, Any]) -> list[str]:
    mismatches: list[str] = []
    title_expected = _norm(case.get("expected_title", ""))
    artist_expected = _norm(case.get("expected_artist", ""))
    title = _norm(album.title)
    artist = _norm(album.artist)
    if title_expected and title_expected not in title:
        mismatches.append(f"title:{album.title}")
    if artist_expected and artist_expected not in artist:
        mismatches.append(f"artist:{album.artist}")
    return mismatches


def _reference_gaps(album: AlbumMetadata, brief: str) -> dict[str, Any]:
    evidence_search_urls = [
        item.get("url", "")
        for item in album.source_evidence or []
        if _looks_like_search_url(item.get("url", ""))
    ]
    brief_search_refs = [
        line for line in brief.splitlines()
        if line.startswith("参考链接 ") and _looks_like_search_url(line)
    ]
    return {
        "evidence_search_url_count": len(evidence_search_urls),
        "brief_search_reference_lines": brief_search_refs,
        "has_centralized_references": "参考链接 1:" in brief,
    }


def _album_report(album: AlbumMetadata, case: dict[str, Any], index: int) -> dict[str, Any]:
    generator = ElitePodcastScriptGenerator()
    brief = generator.generate_professional_album_brief(album)
    validation = validate_script_against_album(brief, album)
    reference = _reference_gaps(album, brief)
    defects = podcast_brief_defects(brief)
    oral_missing = podcast_missing_fields(album)
    field_gaps = _field_gaps(album)
    relevance = album_search_relevance(album, search=case.get("search", ""), genre=case.get("genre", ""))
    completeness = album_completeness_score(album)
    source_labels = sorted({item.get("source", "") for item in album.source_evidence if item.get("source")})
    issues: list[str] = []

    if index == 0:
        issues.extend(f"identity_mismatch:{item}" for item in _identity_mismatch(album, case))
        if case.get("expected_title") and relevance < 85:
            issues.append(f"low_relevance:{relevance}")

    if case.get("require_full_oral"):
        issues.extend(f"field_gap:{gap}" for gap in field_gaps)
        issues.extend(f"oral_missing:{gap}" for gap in oral_missing)
    else:
        if index == 0 and completeness < 85:
            issues.append(f"top_low_completeness:{completeness}")
        if index == 0 and not _score_platforms(album):
            issues.append("top_no_score")
        if index == 0 and not album.tracks:
            issues.append("top_no_tracks")

    if case.get("require_background_layer"):
        if not album.background:
            issues.append("background_missing")
        if not album.personnel:
            issues.append("personnel_missing")
        if not album.reviews:
            issues.append("reviews_missing")

    if defects:
        issues.extend(f"brief_defect:{item}" for item in defects)
    if validation.get("status") != "pass":
        issues.append(f"brief_validation:{validation.get('status')}")
    if reference["brief_search_reference_lines"]:
        issues.append("brief_has_search_reference")
    if not reference["has_centralized_references"]:
        issues.append("brief_missing_references")

    return {
        "rank": index + 1,
        "identity": f"{album.artist} - {album.title}",
        "source": album.source,
        "release_date": album.release_date,
        "formats": album.format_types[:8],
        "label": album.label,
        "track_count": album.track_count or len(album.tracks),
        "duration": album.duration,
        "scores": {platform: album.scores[platform] for platform in _score_platforms(album)},
        "chart_count": len(album.chart_positions or []),
        "has_background": bool(album.background),
        "personnel_groups": sorted(album.personnel.keys()),
        "review_count": len(album.reviews or []),
        "evidence_count": len(album.source_evidence or []),
        "evidence_sources": source_labels,
        "relevance": relevance,
        "completeness": completeness,
        "trend_score": (album.popularity or {}).get("trend_score", 0),
        "score_confidence": (album.popularity or {}).get("score_profile", {}).get("confidence", 0),
        "field_gaps": field_gaps,
        "oral_missing": oral_missing,
        "brief_defects": defects,
        "reference_quality": reference,
        "brief_validation": validation,
        "issues": issues,
    }


async def _run_case(case: dict[str, Any], timeout: float) -> dict[str, Any]:
    result = await asyncio.wait_for(
        fetch_album_research(
            sources=[],
            mode=case["mode"],
            genre=case.get("genre", ""),
            search=case.get("search", ""),
            limit=int(case["limit"]),
            engine="auto",
            resolve_details=False,
            complete_dossier=True,
            sort_by=case["sort_by"],
            completion_profile=case.get("completion_profile", "complete"),
        ),
        timeout=timeout,
    )

    albums = result.albums or []
    album_reports = [_album_report(album, case, index) for index, album in enumerate(albums)]
    failed_issues = [
        f"rank{album_report['rank']}:{issue}"
        for album_report in album_reports
        for issue in album_report["issues"]
    ]
    if not albums:
        failed_issues.append("no_albums")

    requested_sources = result.summary.get("requested_sources") or []
    expected_sources = complete_album_research_sources([])
    if set(requested_sources) != set(expected_sources):
        failed_issues.append("source_plan_incomplete")

    return {
        "case": case,
        "status": "fail" if failed_issues else "pass",
        "failed_issues": failed_issues,
        "summary": result.summary,
        "errors": result.errors,
        "albums": album_reports,
    }


async def run_audit(timeout: float, case_filter: str = "") -> dict[str, Any]:
    cases = [case for case in CASES if not case_filter or case_filter in case["id"]]
    reports = []
    for case in cases:
        reports.append(await _run_case(case, timeout))
    return {
        "status": "fail" if any(report["status"] == "fail" for report in reports) else "pass",
        "case_count": len(reports),
        "cases": reports,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run live crawl quality audit.")
    parser.add_argument("--timeout", type=float, default=300.0, help="Timeout per case.")
    parser.add_argument("--case", default="", help="Substring filter for case id.")
    parser.add_argument("--output", default="", help="Optional JSON output path.")
    args = parser.parse_args()

    report = asyncio.run(run_audit(timeout=args.timeout, case_filter=args.case))
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(payload, encoding="utf-8")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
