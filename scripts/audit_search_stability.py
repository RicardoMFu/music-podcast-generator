"""Audit exact-album search stability across result limits.

The report intentionally contains only public album-search diagnostics. It does
not serialize tracks, reviews, generated scripts, episode drafts, or personal
taste data.
"""
from __future__ import annotations

import argparse
import asyncio
from collections.abc import Awaitable, Callable, Iterable
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, Optional


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.scrapers import service as scraper_service
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.service import ScrapeResult


DEFAULT_QUERY = "the kills-midnightboom"
DEFAULT_EXPECTED_ARTIST = "The Kills"
DEFAULT_EXPECTED_TITLE = "Midnight Boom"
DEFAULT_LIMITS = (5, 36)
SCHEMA_VERSION = "1.0"

ResearchFetcher = Callable[..., Awaitable[ScrapeResult]]


def parse_limits(values: Iterable[str | int]) -> list[int]:
    """Parse comma- or space-separated positive limits without duplicates."""
    parsed: list[int] = []
    for value in values:
        for token in str(value).split(","):
            token = token.strip()
            if not token:
                continue
            try:
                limit = int(token)
            except ValueError as exc:
                raise ValueError(f"invalid limit: {token}") from exc
            if limit <= 0:
                raise ValueError(f"limit must be positive: {limit}")
            if limit not in parsed:
                parsed.append(limit)
    if not parsed:
        raise ValueError("at least one limit is required")
    return parsed


def query_diagnostics(query: str, expected_artist: str, expected_title: str) -> dict[str, Any]:
    parsed = scraper_service.parse_album_query(query)
    compact_query = scraper_service.compact_query_text(query)
    compact_artist = scraper_service.compact_query_text(expected_artist)
    compact_title = scraper_service.compact_query_text(expected_title)
    return {
        "raw": query,
        "normalized": scraper_service.normalize_query_text(query),
        "compact": compact_query,
        "parsed_artist": parsed.get("artist", ""),
        "parsed_title": parsed.get("title", ""),
        "precise_artist_title": bool(parsed.get("artist") and parsed.get("title")),
        "expected_artist_compact": compact_artist,
        "expected_title_compact": compact_title,
        "expected_tokens_present_in_compact_query": bool(
            compact_artist
            and compact_title
            and compact_artist in compact_query
            and compact_title in compact_query
        ),
    }


def album_identity(album: AlbumMetadata) -> str:
    artist = str(album.artist or "Unknown Artist").strip()
    title = str(album.title or "Unknown Album").strip()
    return f"{artist} - {title}"


def album_identity_key(album: AlbumMetadata) -> str:
    return (
        f"{scraper_service.compact_query_text(album.artist)}::"
        f"{scraper_service.compact_query_text(album.title)}"
    )


def find_target_album(
    albums: Iterable[AlbumMetadata],
    expected_artist: str,
    expected_title: str,
) -> Optional[AlbumMetadata]:
    artist_key = scraper_service.compact_query_text(expected_artist)
    title_key = scraper_service.compact_query_text(expected_title)
    for album in albums:
        if (
            scraper_service.compact_query_text(album.artist) == artist_key
            and scraper_service.compact_query_text(album.title) == title_key
        ):
            return album
    return None


def _release_id_from_url(value: Any) -> str:
    match = re.search(r"/release/(\d+)", str(value or ""))
    return match.group(1) if match else ""


def discogs_provenance(album: Optional[AlbumMetadata]) -> dict[str, Any]:
    if album is None:
        return {
            "status": "target_missing",
            "release_id": "",
            "master_id": "",
            "release_key": "",
        }

    score = dict((album.scores or {}).get("discogs") or {})
    popularity = album.popularity or {}
    release_id = str(
        score.get("release_id")
        or popularity.get("discogs_primary_release_id")
        or ""
    )
    master_id = str(score.get("master_id") or popularity.get("discogs_master_id") or "")
    source_url = str(score.get("source_url") or "")
    album_url_release_id = _release_id_from_url(album.url)
    primary_release_id = str(popularity.get("discogs_primary_release_id") or "")

    discogs_evidence = [
        item
        for item in (album.source_evidence or [])
        if str(item.get("source", "")).casefold() == "discogs"
    ]
    if not release_id:
        for value in [source_url, album.url] + [item.get("url", "") for item in discogs_evidence]:
            release_id = _release_id_from_url(value)
            if release_id:
                break
    if not source_url:
        matching_urls = [
            str(item.get("url", ""))
            for item in discogs_evidence
            if not release_id or _release_id_from_url(item.get("url", "")) == release_id
        ]
        if matching_urls:
            source_url = matching_urls[0]
        elif "discogs.com/release/" in str(album.url or ""):
            source_url = str(album.url)

    source_url_release_id = _release_id_from_url(source_url)
    identity_ids = {
        value for value in [release_id, album_url_release_id, primary_release_id, source_url_release_id]
        if value
    }
    identity_consistent = len(identity_ids) <= 1
    has_score = score.get("score") not in {None, "", 0}
    if has_score and not identity_consistent:
        status = "release_identity_conflict"
    elif has_score and release_id and source_url_release_id == release_id:
        status = "release_bound"
    elif has_score:
        status = "score_without_complete_release_provenance"
    elif release_id:
        status = "release_without_score"
    else:
        status = "missing"

    release_key = f"{master_id or '?'}:{release_id}" if release_id else ""
    return {
        "status": status,
        "scope": score.get("scope") or ("release" if release_id else ""),
        "release_id": release_id,
        "master_id": master_id,
        "release_key": release_key,
        "album_url_release_id": album_url_release_id,
        "primary_release_id": primary_release_id,
        "source_url_release_id": source_url_release_id,
        "identity_consistent": identity_consistent,
        "source_url": source_url,
        "score": score.get("score"),
        "max": score.get("max"),
        "rating_count": score.get("count"),
        "have": score.get("have"),
        "want": score.get("want"),
        "retrieved_at": score.get("retrieved_at", ""),
    }


def rym_status(album: Optional[AlbumMetadata]) -> dict[str, Any]:
    if album is None:
        return {"status": "target_missing", "url": ""}

    score = dict((album.scores or {}).get("rym") or {})
    source_status = ((album.popularity or {}).get("source_status") or {}).get("rym") or {}
    evidence = next(
        (
            item
            for item in (album.source_evidence or [])
            if str(item.get("source", "")).casefold() in {"rym", "rateyourmusic"}
        ),
        None,
    )
    if score.get("score") not in {None, "", 0}:
        return {
            "status": "structured_score",
            "score": score.get("score"),
            "max": score.get("max"),
            "rating_count": score.get("count"),
            "url": score.get("source_url") or (evidence or {}).get("url", ""),
        }
    if source_status:
        return {
            "status": source_status.get("status") or "reference_only",
            "reason": source_status.get("reason", ""),
            "url": source_status.get("url") or (evidence or {}).get("url", ""),
        }
    if evidence:
        return {"status": "reference_only", "url": evidence.get("url", "")}
    return {"status": "missing", "url": ""}


def _argument(args: tuple[Any, ...], kwargs: dict[str, Any], name: str, position: int, default: Any) -> Any:
    if name in kwargs:
        return kwargs[name]
    if len(args) > position:
        return args[position]
    return default


def _aggregate_source_calls(calls: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    aggregate: dict[str, dict[str, Any]] = {}
    for call in calls:
        source = call.get("source") or "unknown"
        bucket = aggregate.setdefault(
            source,
            {
                "call_count": 0,
                "elapsed_seconds": 0.0,
                "albums_returned": 0,
                "errors_reported": 0,
            },
        )
        bucket["call_count"] += 1
        bucket["elapsed_seconds"] += float(call.get("elapsed_seconds", 0) or 0)
        bucket["albums_returned"] += int(call.get("album_count", 0) or 0)
        bucket["errors_reported"] += int(call.get("error_count", 0) or 0)
    for bucket in aggregate.values():
        bucket["elapsed_seconds"] = round(bucket["elapsed_seconds"], 3)
    return aggregate


def _public_service_diagnostics(summary: dict[str, Any]) -> list[dict[str, Any]]:
    allowed = {
        "source",
        "album_count",
        "detail_enriched",
        "error_count",
        "elapsed_seconds",
        "precise_search",
        "recall_limit",
        "primary_candidate_count",
        "recovery_used",
        "recovery_candidate_count",
        "target_found",
        "query_normalized",
        "query_compact",
    }
    return [
        {key: value for key, value in item.items() if key in allowed}
        for item in (summary.get("source_diagnostics") or [])
        if isinstance(item, dict)
    ]


async def audit_one_limit(
    *,
    query: str,
    limit: int,
    engine: str,
    strategy: str,
    expected_artist: str,
    expected_title: str,
    timeout: float,
    fetcher: Optional[ResearchFetcher] = None,
) -> dict[str, Any]:
    """Run one live/service audit while tracing every source fetch call."""
    research_fetcher = fetcher or scraper_service.fetch_album_research
    original_fetch_albums = scraper_service.fetch_albums
    source_calls: list[dict[str, Any]] = []

    async def timed_fetch_albums(*args: Any, **kwargs: Any) -> ScrapeResult:
        source = str(_argument(args, kwargs, "source", 0, ""))
        search = str(_argument(args, kwargs, "search", 3, ""))
        requested_limit = int(_argument(args, kwargs, "limit", 4, 0) or 0)
        call = {
            "index": len(source_calls) + 1,
            "source": source,
            "phase": "primary" if search == query and requested_limit == limit else "backfill_or_recovery",
            "search": search,
            "limit": requested_limit,
        }
        started = time.perf_counter()
        try:
            result = await original_fetch_albums(*args, **kwargs)
            call["album_count"] = len(result.albums)
            call["error_count"] = len(result.errors)
            return result
        except Exception as exc:
            call["exception_type"] = type(exc).__name__
            raise
        finally:
            call["elapsed_seconds"] = round(time.perf_counter() - started, 3)
            source_calls.append(call)

    scraper_service.fetch_albums = timed_fetch_albums
    started = time.perf_counter()
    result: Optional[ScrapeResult] = None
    fetch_status = "success"
    exception_type = ""
    try:
        result = await asyncio.wait_for(
            research_fetcher(
                sources=scraper_service.complete_album_research_sources([]),
                mode="搜索专辑",
                search=query,
                limit=limit,
                engine=engine,
                resolve_details=False,
                complete_dossier=True,
                sort_by="搜索匹配度",
                completion_profile=strategy,
            ),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        fetch_status = "timeout"
        exception_type = "TimeoutError"
    except Exception as exc:
        fetch_status = "error"
        exception_type = type(exc).__name__
    finally:
        scraper_service.fetch_albums = original_fetch_albums

    albums = result.albums if result else []
    target = find_target_album(albums, expected_artist, expected_title)
    discogs = discogs_provenance(target)
    run = {
        "limit": limit,
        "fetch_status": fetch_status,
        "exception_type": exception_type,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "result_count": len(albums),
        "reported_error_count": len(result.errors) if result else 0,
        "query": query_diagnostics(query, expected_artist, expected_title),
        "target_found": target is not None,
        "target_identity": album_identity(target) if target else "",
        "target_identity_key": album_identity_key(target) if target else "",
        "top_candidates": [album_identity(album) for album in albums[:3]],
        "discogs": discogs,
        "rym": rym_status(target),
        "chart_count": len(target.chart_positions or []) if target else 0,
        "source_timings": _aggregate_source_calls(source_calls),
        "source_calls": source_calls,
        "service_source_diagnostics": _public_service_diagnostics(result.summary if result else {}),
    }
    return run


def analyze_stability(runs: list[dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    failures: list[str] = []
    missing_limits = [run["limit"] for run in runs if not run.get("target_found")]
    for limit in missing_limits:
        failures.append(f"target_missing_at_limit:{limit}")

    found_runs = [run for run in runs if run.get("target_found")]
    identity_values = [str(run.get("target_identity_key") or "<missing>") for run in found_runs]
    identity_stable = len(set(identity_values)) <= 1 and not missing_limits
    if len(set(identity_values)) > 1:
        failures.append("target_identity_drift")

    release_values = [
        str((run.get("discogs") or {}).get("release_key") or "<missing>")
        for run in found_runs
    ]
    release_stable = len(set(release_values)) <= 1
    if len(set(release_values)) > 1:
        failures.append("discogs_release_drift")
    for run in found_runs:
        discogs = run.get("discogs") or {}
        if discogs.get("score") not in {None, "", 0} and discogs.get("status") != "release_bound":
            failures.append(f"discogs_score_unbound_at_limit:{run['limit']}")

    failed_fetch_limits = [run["limit"] for run in runs if run.get("fetch_status") != "success"]
    for limit in failed_fetch_limits:
        marker = f"fetch_failed_at_limit:{limit}"
        if marker not in failures:
            failures.append(marker)

    stability = {
        "target_present_all_limits": not missing_limits,
        "missing_target_limits": missing_limits,
        "identity_stable": identity_stable,
        "identity_keys": identity_values,
        "discogs_release_stable": release_stable,
        "discogs_release_keys": release_values,
        "discogs_release_available_all_found_runs": bool(found_runs)
        and all(value != "<missing>" for value in release_values),
    }
    return stability, failures


async def run_audit(
    *,
    query: str,
    limits: list[int],
    engine: str,
    strategy: str,
    expected_artist: str,
    expected_title: str,
    timeout: float,
    fetcher: Optional[ResearchFetcher] = None,
) -> dict[str, Any]:
    runs = []
    for limit in limits:
        runs.append(
            await audit_one_limit(
                query=query,
                limit=limit,
                engine=engine,
                strategy=strategy,
                expected_artist=expected_artist,
                expected_title=expected_title,
                timeout=timeout,
                fetcher=fetcher,
            )
        )
    stability, failures = analyze_stability(runs)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "privacy_scope": "public_album_search_diagnostics_only",
        "status": "fail" if failures else "pass",
        "failures": failures,
        "configuration": {
            "query": query,
            "limits": limits,
            "engine": engine,
            "strategy": strategy,
            "expected_artist": expected_artist,
            "expected_title": expected_title,
            "timeout_seconds_per_limit": timeout,
        },
        "stability": stability,
        "runs": runs,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Audit one album query across multiple result limits and fail when "
            "the target, identity, or Discogs release is unstable."
        )
    )
    parser.add_argument("--query", default=DEFAULT_QUERY, help="Album query to audit.")
    parser.add_argument(
        "--limits",
        nargs="+",
        default=[str(value) for value in DEFAULT_LIMITS],
        help="Positive limits separated by spaces or commas (default: 5 36).",
    )
    parser.add_argument(
        "--engine",
        default="auto",
        choices=[
            "auto",
            "curl_cffi",
            "httpx",
            "playwright",
            "scrapling",
            "scrapling_dynamic",
            "scrapling_stealth",
        ],
        help="Crawler engine passed to fetch_album_research.",
    )
    parser.add_argument(
        "--strategy",
        default="balanced",
        choices=["balanced", "complete"],
        help="Dossier completion strategy.",
    )
    parser.add_argument("--expected-artist", default=DEFAULT_EXPECTED_ARTIST)
    parser.add_argument("--expected-title", default=DEFAULT_EXPECTED_TITLE)
    parser.add_argument(
        "--timeout",
        type=float,
        default=360.0,
        help="Maximum seconds for each limit run (default: 360).",
    )
    parser.add_argument("--output", default="", help="Optional JSON report path; stdout is always emitted.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        limits = parse_limits(args.limits)
    except ValueError as exc:
        parser.error(str(exc))
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if not args.expected_artist.strip() or not args.expected_title.strip():
        parser.error("--expected-artist and --expected-title must be non-empty")

    report = asyncio.run(
        run_audit(
            query=args.query,
            limits=limits,
            engine=args.engine,
            strategy=args.strategy,
            expected_artist=args.expected_artist,
            expected_title=args.expected_title,
            timeout=args.timeout,
        )
    )
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print(payload)
    if args.output:
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(payload + "\n", encoding="utf-8")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
