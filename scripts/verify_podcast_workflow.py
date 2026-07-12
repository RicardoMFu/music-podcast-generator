"""应用外播客工作流验证。

不依赖 Streamlit，直接验证：
1. 专辑数据可进入趋势排序
2. 生成脚本只使用来源字段
3. 输出没有占位符、Unknown、待查
4. 可选 live 模式通过 MusicBrainz 做外部来源交叉验证
5. 可选 dossier 模式跑完整专辑资料包并检查字段覆盖
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.generator.script_builder import generate_topic_script, validate_script_against_album
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import ElitePodcastScriptGenerator
from src.scrapers.service import album_completeness_score, apply_market_trend_signals, fetch_albums, fetch_album_research


def _sample_album() -> AlbumMetadata:
    return AlbumMetadata(
        title="Midnight Boom",
        artist="The Kills",
        album_type="Studio Album",
        release_date="2008-03-10",
        release_region="英国",
        recording_year="2007",
        format_types=["CD", "Vinyl", "Digital"],
        label="Domino",
        genres=["Indie Rock", "Dance-Punk", "Garage Rock"],
        duration="33:57",
        track_count=12,
        tracks=[
            {"position": "1", "title": "U.R.A Fever", "duration": "2:16", "note": "鼓机先定下短促拍点。"},
            {"position": "2", "title": "Cheap and Cheerful", "duration": "2:26", "note": "副歌用重复句收紧钩子。"},
            {"position": "3", "title": "Tape Song", "duration": "3:35", "note": "段落通过增减乐器改变重心。"},
            {"position": "4", "title": "Getting Down", "duration": "2:59"},
            {"position": "5", "title": "Last Day of Magic", "duration": "3:22"},
            {"position": "6", "title": "Hook and Line", "duration": "2:03"},
            {"position": "7", "title": "Black Balloon", "duration": "3:48"},
            {"position": "8", "title": "M.E.X.I.C.O.", "duration": "1:37"},
            {"position": "9", "title": "Sour Cherry", "duration": "3:07"},
            {"position": "10", "title": "Alphabet Pony", "duration": "1:45"},
            {"position": "11", "title": "What New York Used to Be", "duration": "3:15"},
            {"position": "12", "title": "Goodnight Bad Morning", "duration": "3:54"},
        ],
        scores={
            "aoty": {"score": 74, "count": 21, "max": 100.0, "kind": "Critic Score"},
            "discogs": {
                "score": 4.45,
                "count": 159,
                "max": 5.0,
                "have": 1234,
                "want": 321,
                "scope": "release",
                "release_id": 1308403,
                "master_id": 65346,
                "source_url": "https://www.discogs.com/release/1308403",
                "retrieved_at": "2026-07-12T23:03:09+08:00",
            },
            "pitchfork": {"score": 6.8, "max": 10.0},
        },
        chart_positions=[{"chart": "UK Albums Chart", "position": "47"}],
        background="标题取自乐队午夜到凌晨六点的创作高峰。",
        personnel={"production": ["The Kills", "XXXChange"]},
        reviews=[
            {
                "source": "Pitchfork / Jason Crock",
                "quote": "认为这张专辑进一步推进了乐队边缘化的声音姿态。",
                "url": "https://pitchfork.com/reviews/albums/11302-midnight-boom/",
            },
            {
                "source": "AllMusic",
                "quote": "认为这是乐队更一致、更有创造力的一张作品。",
                "url": "https://www.allmusic.com/album/midnight-boom-mw0000493797",
            },
        ],
        source_evidence=[
            {
                "field": "release_detail",
                "source": "Discogs",
                "note": "release API detail",
                "url": "https://www.discogs.com/release/1308403-The-Kills-Midnight-Boom",
                "location": "发行格式、厂牌与曲目",
            },
            {
                "field": "rating",
                "source": "AOTY",
                "note": "public reader fallback",
                "url": "https://www.albumoftheyear.org/album/648-the-kills-midnight-boom.php",
                "location": "评分参考",
            },
        ],
        source="discogs+pitchfork",
    )


def _assert_report(report: dict, script: str, album: AlbumMetadata) -> None:
    if report["status"] == "fail":
        raise AssertionError(f"script validation failed: {report}")
    for required in [album.title, album.artist]:
        if required and required not in script:
            raise AssertionError(f"missing required sourced fact: {required}")
    for meta_heading in ["资料依据", "信息源边界", "主播判断", "个人见解", "自检结果"]:
        if meta_heading in script:
            raise AssertionError(f"spoken manuscript leaked editor-only heading: {meta_heading}")
    if not report.get("source_bound"):
        raise AssertionError("script is not bound to a verifiable source")


def _assert_brief(brief: str, album: AlbumMetadata) -> None:
    for field in ["类型：", "发行日期：", "发行格式：", "厂牌：", "风格：", "评分参考：", "曲目：", "发行背景："]:
        if field not in brief:
            raise AssertionError(f"professional brief missing field: {field}")
    if album.title not in brief or album.artist not in brief:
        raise AssertionError("professional brief missing album identity")
    body = brief.split("参考链接 1:")[0]
    for token in ["**", "•", "---", "[", "]"]:
        if token in body:
            raise AssertionError(f"professional brief contains markdown noise: {token}")
    if "参考链接 1:" not in brief:
        raise AssertionError("professional brief missing centralized reference links")


def run_offline() -> dict:
    albums = apply_market_trend_signals([_sample_album()], search="The Kills - Midnight Boom", mode="搜索专辑")
    album = albums[0]
    script = generate_topic_script(
        topic="深度分析The Kills的专辑《Midnight Boom》",
        style="深度分析",
        instructions="只按已有来源写作，不要补写未采集事实。",
        profile={"tone_style": "专业严谨", "analysis_depth": "技术细节"},
        selected_album=album,
    )
    report = validate_script_against_album(script, album)
    _assert_report(report, script, album)
    brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)
    _assert_brief(brief, album)
    return {
        "mode": "offline",
        "album": f"{album.artist} - {album.title}",
        "trend_score": album.popularity.get("trend_score"),
        "relevance_score": album.popularity.get("relevance_score"),
        "validation": report,
        "brief_preview": brief[:500],
        "script_preview": script[:500],
    }


async def run_live(query: str) -> dict:
    result = await fetch_albums(
        source="musicbrainz",
        mode="搜索专辑",
        search=query,
        limit=5,
        engine="auto",
    )
    if not result.albums:
        raise AssertionError(f"MusicBrainz returned no albums for query: {query}")

    album = result.albums[0]
    script = generate_topic_script(
        topic=f"深度分析{album.artist}的专辑《{album.title}》",
        style="深度分析",
        instructions="只引用 MusicBrainz 返回的专辑名、艺术家、年份和标签字段。",
        profile={"tone_style": "专业严谨", "analysis_depth": "中等深度"},
        selected_album=album,
    )
    report = validate_script_against_album(script, album)
    _assert_report(report, script, album)
    return {
        "mode": "live_musicbrainz",
        "query": query,
        "album": f"{album.artist} - {album.title}",
        "source": album.source,
        "summary": result.summary,
        "validation": report,
        "script_preview": script[:500],
    }


async def run_live_dossier(query: str) -> dict:
    result = await fetch_album_research(
        sources=["musicbrainz", "discogs", "pitchfork"],
        mode="搜索专辑",
        search=query,
        limit=5,
        engine="auto",
        resolve_details=False,
        complete_dossier=True,
        sort_by="搜索匹配度",
    )
    if not result.albums:
        raise AssertionError(f"complete dossier returned no albums for query: {query}")

    album = result.albums[0]
    required_checks = {
        "release_date": bool(album.release_date and "-" in album.release_date),
        "recording_year": bool(album.recording_year),
        "format_types": bool(album.format_types),
        "label": bool(album.label),
        "genres_or_styles": bool(album.genres or album.styles),
        "duration": bool(album.duration),
        "scores": {"aoty", "discogs", "pitchfork"}.issubset(set(album.scores)),
        "tracks": bool(album.track_count and album.tracks),
        "charts": bool(album.chart_positions),
        "background": bool(album.background),
        "personnel": bool(album.personnel),
        "reviews": bool(album.reviews),
        "source_evidence": bool(album.source_evidence),
    }
    failed = [name for name, passed in required_checks.items() if not passed]
    if failed:
        raise AssertionError(f"complete dossier missing fields: {failed}")

    brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)
    _assert_brief(brief, album)
    return {
        "mode": "live_complete_dossier",
        "query": query,
        "album": f"{album.artist} - {album.title}",
        "source": album.source,
        "summary": result.summary,
        "completeness": album_completeness_score(album),
        "checks": required_checks,
        "brief_preview": brief[:900],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify podcast generation workflow outside Streamlit.")
    parser.add_argument("--live", action="store_true", help="Also verify against live MusicBrainz search.")
    parser.add_argument("--dossier", action="store_true", help="Also verify a live complete album dossier.")
    parser.add_argument("--query", default="The Kills Midnight Boom", help="Live MusicBrainz query.")
    args = parser.parse_args()

    results = [run_offline()]
    if args.live:
        results.append(asyncio.run(run_live(args.query)))
    if args.dossier:
        results.append(asyncio.run(run_live_dossier(args.query)))

    print(json.dumps({"status": "pass", "results": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
