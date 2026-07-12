"""Cross-source album research validation.

This script exercises the real service-layer crawler workflow across multiple
queries, strategies, styles, and result limits. It is intentionally stricter for
the known reference case and more tolerant for broad discovery cases, where live
external sites may legitimately return partial evidence.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.generator.script_builder import validate_script_against_album
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import ElitePodcastScriptGenerator
from src.scrapers.service import (
    album_completeness_score,
    complete_album_research_sources,
    fetch_album_research,
)
from src.scrapers.source_catalog import SOURCE_CATALOG


CASES = [
    {
        "id": "exact_midnight_boom_full",
        "description": "目标专辑强校验：dance-punk / indie rock 样本",
        "mode": "搜索专辑",
        "search": "The Kills - Midnight Boom",
        "genre": "",
        "limit": 5,
        "sort_by": "搜索匹配度",
        "strict": True,
    },
    {
        "id": "exact_burial_untrue_short",
        "description": "目标专辑短列表：electronic / future garage 样本",
        "mode": "搜索专辑",
        "search": "Burial - Untrue",
        "genre": "",
        "limit": 3,
        "sort_by": "搜索匹配度",
        "strict": False,
    },
    {
        "id": "genre_ambient_medium",
        "description": "流派检索：ambient 中等数量样本",
        "mode": "按流派搜索",
        "search": "",
        "genre": "ambient",
        "limit": 4,
        "sort_by": "资料完整度",
        "strict": False,
    },
    {
        "id": "trend_high_score_small",
        "description": "趋势/高关注入口：小数量样本",
        "mode": "高分榜单",
        "search": "",
        "genre": "",
        "limit": 2,
        "sort_by": "市场趋势",
        "strict": False,
    },
]


def _album_identity(album: AlbumMetadata) -> str:
    artist = album.artist or "Unknown Artist"
    title = album.title or "Unknown Album"
    return f"{artist} - {title}"


def _brief_checks(brief: str, album: AlbumMetadata) -> dict[str, Any]:
    fields = ["类型：", "发行日期：", "发行格式：", "厂牌：", "风格：", "评分参考：", "曲目：", "发行背景："]
    body = brief.split("参考链接 1:")[0]
    markdown_noise = [token for token in ["**", "•", "---", "[", "]"] if token in body]
    missing_fields = [field for field in fields if field not in brief]
    boundary_markers = brief.count("数据源未提供") + brief.count("未提供")
    reference_lines = [line for line in brief.splitlines() if line.startswith("参考链接 ")]
    empty_reference_markers = [
        "stereogum.com/search",
        "open.spotify.com/search",
        "music.apple.com/search",
        "x.com/search",
        "nme.com/search",
        "theguardian.com/music/search",
        "npr.org/search",
        "thefader.com/search",
    ]
    empty_reference_lines = [
        line for line in reference_lines
        if any(marker in line for marker in empty_reference_markers)
    ]
    return {
        "has_identity": bool(album.title and album.title in brief and album.artist and album.artist in brief),
        "missing_fields": missing_fields,
        "markdown_noise": markdown_noise,
        "centralized_reference_links": "参考链接 1:" in brief,
        "boundary_marker_count": boundary_markers,
        "core_single_missing": "数据源未提供核心单曲信息" in brief,
        "track_count_missing": "数据源未提供曲目总数" in brief,
        "partial_tracklist": "已抓到曲目包括" in brief,
        "generic_no_track_highlight": "如果没有完整曲目资料" in brief,
        "empty_reference_lines": empty_reference_lines,
    }


def _script_checks(album: AlbumMetadata) -> dict[str, Any]:
    script = ElitePodcastScriptGenerator().generate_professional_album_brief(album)
    report = validate_script_against_album(script, album)
    brief = _brief_checks(script, album)
    return {
        "validation_status": report.get("status"),
        "validation": report,
        "brief": brief,
        "preview": script[:700],
    }


def _source_plan_checks(result_summary: dict[str, Any], expected_sources: list[str], album: AlbumMetadata) -> dict[str, Any]:
    requested_sources = result_summary.get("requested_sources") or []
    evidence_sources = sorted({str(item.get("source", "")) for item in album.source_evidence if item.get("source")})
    expected_labels = {SOURCE_CATALOG[key].label for key in expected_sources if key in SOURCE_CATALOG}
    critical_labels = {
        "MusicBrainz",
        "Discogs",
        "Pitchfork",
        "Wikipedia",
        "RateYourMusic",
        "AOTY",
        "Stereogum",
        "乐评人社媒观察",
    }
    return {
        "expected_source_count": len(expected_sources),
        "requested_source_count": result_summary.get("requested_source_count"),
        "requested_matches_catalog": set(requested_sources) == set(expected_sources),
        "requested_missing": sorted(set(expected_sources) - set(requested_sources)),
        "catalog_sources_not_in_plan": sorted(set(SOURCE_CATALOG) - set(expected_sources)),
        "evidence_count": len(album.source_evidence),
        "evidence_labels_present": sorted(expected_labels.intersection(evidence_sources)),
        "missing_critical_evidence_labels": sorted(critical_labels - set(evidence_sources)),
    }


def _strict_reference_checks(album: AlbumMetadata) -> dict[str, Any]:
    discogs_score = album.scores.get("discogs", {})
    discogs_count = discogs_score.get("count")
    discogs_have = discogs_score.get("have")
    format_text = " / ".join(album.format_types).lower()
    expected_scores = {"aoty", "discogs", "pitchfork"}
    return {
        "identity_is_midnight_boom": "midnight boom" in (album.title or "").lower() and "kills" in (album.artist or "").lower(),
        "release_date_2008": bool(album.release_date and "2008" in album.release_date),
        "recording_year": bool(album.recording_year),
        "format_includes_cd": "cd" in format_text,
        "label": bool(album.label),
        "genres_or_styles": bool(album.genres or album.styles),
        "duration": bool(album.duration),
        "scores_aoty_discogs_pitchfork": expected_scores.issubset(set(album.scores)),
        "rym_reference": any(item.get("source") == "RateYourMusic" for item in album.source_evidence),
        "discogs_rating_count_not_have_count": bool(discogs_count and discogs_have and discogs_count != discogs_have),
        "tracks": bool(album.track_count and album.tracks),
        "charts": bool(album.chart_positions),
        "background": bool(album.background),
        "personnel": bool(album.personnel),
        "reviews": bool(album.reviews),
    }


async def _run_case(case: dict[str, Any], expected_sources: list[str], timeout: float) -> dict[str, Any]:
    result = await asyncio.wait_for(
        fetch_album_research(
            sources=[],
            mode=case["mode"],
            genre=case["genre"],
            search=case["search"],
            limit=case["limit"],
            engine="auto",
            resolve_details=False,
            complete_dossier=True,
            sort_by=case["sort_by"],
        ),
        timeout=timeout,
    )

    failed: list[str] = []
    warnings: list[str] = []
    if not result.albums:
        return {
            "case": case,
            "status": "fail",
            "failed": ["no_albums_returned"],
            "warnings": result.errors,
            "summary": result.summary,
        }

    album = result.albums[0]
    source_plan = _source_plan_checks(result.summary, expected_sources, album)
    if not source_plan["requested_matches_catalog"]:
        failed.append("full_source_plan_does_not_match_catalog")
    if source_plan["missing_critical_evidence_labels"]:
        failed.append("critical_source_evidence_missing")
    if source_plan["evidence_count"] < len(expected_sources):
        warnings.append("top_album_evidence_count_below_full_source_count")

    script = _script_checks(album)
    if script["validation_status"] != "pass":
        failed.append("generated_brief_validation_failed")
    if script["brief"]["missing_fields"]:
        failed.append("generated_brief_missing_required_fields")
    if script["brief"]["markdown_noise"]:
        failed.append("generated_brief_contains_markdown_noise")
    if not script["brief"]["centralized_reference_links"]:
        failed.append("generated_brief_missing_centralized_reference_links")
    if script["brief"]["core_single_missing"]:
        failed.append("generated_brief_missing_core_single_commentary")
    if script["brief"]["track_count_missing"]:
        failed.append("generated_brief_missing_track_count")
    if script["brief"]["partial_tracklist"]:
        failed.append("generated_brief_contains_partial_tracklist")
    if script["brief"]["generic_no_track_highlight"]:
        failed.append("generated_brief_contains_no_track_highlight_fallback")
    if script["brief"]["empty_reference_lines"]:
        failed.append("generated_brief_contains_empty_reference_channels")
    if script["brief"]["boundary_marker_count"] >= 4:
        warnings.append("generated_brief_has_many_missing-field_boundaries")

    generic_checks = {
        "album_count_positive": len(result.albums) > 0,
        "limit_respected": len(result.albums) <= case["limit"],
        "source_evidence": bool(album.source_evidence),
        "completeness": album_completeness_score(album),
        "scores_present": bool(album.scores),
        "trend_score_present": "trend_score" in album.popularity,
    }
    for name, passed in generic_checks.items():
        if isinstance(passed, bool) and not passed:
            failed.append(name)

    strict_checks = {}
    if case.get("strict"):
        strict_checks = _strict_reference_checks(album)
        for name, passed in strict_checks.items():
            if not passed:
                failed.append(name)
        if script["brief"]["boundary_marker_count"] > 2:
            failed.append("strict_reference_brief_still_has_excess_missing_field_boundaries")

    return {
        "case": case,
        "status": "fail" if failed else "pass",
        "failed": failed,
        "warnings": warnings + result.errors,
        "top_album": _album_identity(album),
        "top_album_source": album.source,
        "summary": result.summary,
        "source_plan": source_plan,
        "generic_checks": generic_checks,
        "strict_checks": strict_checks,
        "top_album_fields": {
            "release_date": album.release_date,
            "recording_year": album.recording_year,
            "format_types": album.format_types[:8],
            "label": album.label,
            "track_count": album.track_count,
            "scores": album.scores,
            "charts": album.chart_positions[:5],
            "reviews": album.reviews[:3],
        },
        "script_checks": script,
    }


async def run_matrix(timeout: float) -> dict[str, Any]:
    expected_sources = complete_album_research_sources([])
    if set(expected_sources) != set(SOURCE_CATALOG):
        missing = sorted(set(SOURCE_CATALOG) - set(expected_sources))
        raise AssertionError(f"complete source plan does not include every catalog source: {missing}")

    results = []
    for case in CASES:
        results.append(await _run_case(case, expected_sources, timeout))

    failed_cases = [item for item in results if item["status"] != "pass"]
    return {
        "status": "fail" if failed_cases else "pass",
        "expected_source_count": len(expected_sources),
        "expected_sources": expected_sources,
        "source_index": [
            {
                "key": key,
                "label": SOURCE_CATALOG[key].label,
                "group": SOURCE_CATALOG[key].group,
                "route_status": SOURCE_CATALOG[key].route_status,
                "reference_location": SOURCE_CATALOG[key].reference_location,
            }
            for key in expected_sources
        ],
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify unified all-source album research across multiple strategies.")
    parser.add_argument("--timeout", type=float, default=240.0, help="Timeout per case in seconds.")
    args = parser.parse_args()

    report = asyncio.run(run_matrix(args.timeout))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
