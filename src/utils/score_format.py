"""Score formatting helpers shared by UI and script generation."""
from __future__ import annotations

import re
import math
from typing import Any, Mapping
from urllib.parse import urlparse


PLATFORM_NAMES = {
    "aoty": "AOTY",
    "discogs": "Discogs",
    "pitchfork": "Pitchfork",
    "rym": "RYM",
    "allmusic": "AllMusic",
}


def discogs_score_is_release_bound(payload: Mapping[str, Any]) -> bool:
    """Return whether a Discogs score names one verifiable release version."""
    if str(payload.get("scope") or "").casefold() != "release":
        return False
    release_id = str(payload.get("release_id") or "").strip()
    source_url = str(payload.get("source_url") or "").strip()
    parsed = urlparse(source_url)
    hostname = (parsed.hostname or "").casefold()
    if (
        not release_id
        or parsed.scheme not in {"http", "https"}
        or not (hostname == "discogs.com" or hostname.endswith(".discogs.com"))
    ):
        return False
    match = re.search(r"/(?:release|releases)/(\d+)(?:[-/]|$)", parsed.path, flags=re.I)
    return bool(match and match.group(1) == release_id)


def score_payload_is_usable(platform: str, payload: Mapping[str, Any]) -> bool:
    """Gate every score consumer through the same provenance rule."""
    platform_key = str(platform or "").casefold()
    if platform_key == "metacritic" or not isinstance(payload, Mapping):
        return False
    score_raw = payload.get("score")
    max_raw = payload.get(
        "max",
        100 if platform_key == "aoty" else 5.0 if platform_key in {"rym", "discogs"} else 10.0,
    )
    if isinstance(score_raw, bool) or isinstance(max_raw, bool):
        return False
    try:
        score = float(score_raw)
        max_score = float(max_raw)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(score) or not math.isfinite(max_score):
        return False
    if score <= 0 or max_score <= 0 or score > max_score:
        return False
    if platform_key == "discogs":
        return discogs_score_is_release_bound(payload)
    return True


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def score_number(value: Any, digits: int = 2) -> str:
    """Format a score without visual noise like 75.0 when the value is whole."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:.{digits}f}".rstrip("0").rstrip(".")


def score_ratio(platform: str, payload: Mapping[str, Any]) -> str:
    platform_key = (platform or "").lower()
    score = payload.get("score", "")
    max_score = payload.get(
        "max",
        100 if platform_key == "aoty" else 5.0 if platform_key in {"rym", "discogs"} else 10,
    )
    max_value = _to_float(max_score, 0)

    if platform_key in {"rym", "discogs"} or max_value == 5:
        return f"{score_number(score, 2)} / {score_number(max_score, 1) if max_value != int(max_value) else f'{int(max_value)}.0'}"
    if platform_key == "pitchfork" or max_value == 10:
        return f"{score_number(score, 1)} / {score_number(max_score, 0)}"
    return f"{score_number(score, 0)} / {score_number(max_score, 0)}"


def score_count_suffix(platform: str, payload: Mapping[str, Any]) -> str:
    count = payload.get("count", 0)
    if not count:
        return ""
    platform_key = (platform or "").lower()
    if platform_key == "aoty" and payload.get("is_user_score"):
        label = "条用户评分"
    elif platform_key in {"aoty", "pitchfork", "allmusic"}:
        label = "篇评论"
    else:
        label = "条评分"
    return f"（{count}{label}）"


def platform_score_text(platform: str, payload: Mapping[str, Any], *, include_count: bool = True) -> str:
    name = PLATFORM_NAMES.get((platform or "").lower(), str(platform).upper())
    platform_key = (platform or "").lower()
    if platform_key == "discogs" and not discogs_score_is_release_bound(payload):
        return "Discogs：版本未绑定，暂不采用"
    if not score_payload_is_usable(platform, payload):
        return f"{name}：评分无效，暂不采用"
    if platform_key == "discogs":
        release_id = payload.get("release_id")
        name = f"Discogs（发行版本 #{release_id}）"
    if platform_key == "aoty":
        main_kind = str(payload.get("kind") or ("User Score" if payload.get("is_user_score") else "Critic Score"))
        count = payload.get("count", 0)
        if payload.get("is_user_score"):
            suffix = f"（User Score，{count}条用户评分）" if include_count and count else "（User Score）"
            return f"{name}：{score_ratio(platform, payload)}{suffix}"
        suffix = f"（{main_kind}，{count}篇评论）" if include_count and count else f"（{main_kind}）"
        user_score = payload.get("user_score")
        user_count = payload.get("user_count", 0)
        user_text = ""
        if user_score:
            count_text = f"，{user_count}条用户评分" if include_count and user_count else ""
            user_text = f"，用户评分 {score_number(user_score, 0)} / 100{count_text}"
        return f"{name}：{score_ratio(platform, payload)}{suffix}{user_text}"
    suffix = score_count_suffix(platform, payload) if include_count else ""
    return f"{name}：{score_ratio(platform, payload)}{suffix}"
