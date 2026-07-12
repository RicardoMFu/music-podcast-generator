"""Stable identities for the in-session research cache."""
from __future__ import annotations

from src.scrapers.service import compact_query_text, parse_album_query


def search_cache_identity(mode: str, search: str) -> tuple[str, bool]:
    """Keep an exact query's artist/title boundary while normalizing spelling."""
    parsed = parse_album_query(search or "")
    exact = bool(mode == "搜索专辑" and parsed["artist"] and parsed["title"])
    if not exact:
        return compact_query_text(search or ""), False
    artist = compact_query_text(parsed["artist"])
    title = compact_query_text(parsed["title"])
    return f"{artist}::{title}", True
