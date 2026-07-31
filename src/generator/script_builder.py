"""Podcast script generation shared by Streamlit UI and tests."""
from typing import Any, Dict, List, Optional

from src.generator.script_quality import assess_script_quality
from src.generator.style_corpus import rewrite_ai_phrases
from src.utils.score_format import discogs_score_is_release_bound
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import ElitePodcastScriptGenerator


BLOCKED_SCRIPT_FRAGMENTS = [
    "[focus on",
    "[在此处",
    "[播客名称]",
    "待补充",
    "在此添加",
    "你的个人感受",
    "Unknown",
    "待查",
]


def _depth_instruction(analysis_depth: str) -> str:
    mapping = {
        "技术细节": "会具体拆到节奏型、音色动机、和声走向与段落推进",
        "中等深度": "会兼顾整体结构、听感入口和几个能被听众抓住的音乐细节",
        "通俗易懂": "会先用直观感受建立入口，再逐步解释背后的音乐设计",
    }
    return mapping.get(analysis_depth, mapping["中等深度"])


def _generic_deep_section(topic: str, style: str, instructions: str, profile: Dict[str, Any]) -> str:
    tone_style = profile.get("tone_style", "专业但不端着")
    analysis_depth = profile.get("analysis_depth", "中等深度")
    music_keywords = profile.get("music_keywords", "")
    custom_focus = instructions.strip() or "把主题拆成声音结构、制作选择、曲目推进和情绪转向四个层面。"
    keyword_line = f"\n本期优先触碰你的关键词：{music_keywords}。" if music_keywords else ""

    return f"""# 播客口播终稿 - {topic}

## 🎙️ 开场

大家好，欢迎回到这档音乐播客。

今天这期聊：{topic}

这期采用「{style}」的口吻，整体表达保持{tone_style}；分析深度上，{_depth_instruction(analysis_depth)}。{keyword_line}

---

## 📖 主体内容

{custom_focus}

### 1. 听感入口

先不要急着评价好坏，先抓这张作品最外层的听感：它是靠旋律把人拉进来，靠节奏推进，还是靠音色和空间感制造记忆点。开场段直接给出具体的听觉观察：鼓组位置、人声距离、低频承担的叙事功能，三者先给听众一个可抓住的声音坐标。

### 2. 声音结构

把作品拆成几个可听见的层次：底层节奏如何循环，中层和声或吉他纹理如何制造方向感，顶层人声或主题动机如何完成辨识度。深度思考的重点不是罗列术语，而是解释这些层次为什么一起工作。

### 3. 细节巧思

挑两到三个细节讲透：一次突然抽空的编曲、一个重复但不断变形的节奏型、一段看似简单却改变重心的副歌进入方式。每个细节都要回答一个问题：它让听众的身体、情绪或注意力发生了什么变化。

### 4. 语境判断

最后把专辑放回它的语境里：它是在延续某种类型传统，还是把类型里的某个零件拆下来重新使用。这里连接厂牌、年代、场景和同时期作品，但所有资料都服务于你对声音的判断。

---

## 🎤 结尾

这期的核心判断是：一张值得深聊的专辑，往往不是因为它复杂，而是因为它让几个很小的音乐决定持续产生后果。我们下期继续沿着这种结构小巧思，去拆另一张表面简单但内部很精密的作品。
"""


def generate_topic_script(
    topic: str,
    style: str,
    instructions: str,
    profile: Optional[Dict[str, Any]] = None,
    selected_album: Optional[AlbumMetadata] = None,
) -> str:
    """Generate a podcast script without empty placeholder sections."""
    profile = dict(profile or {})

    if selected_album:
        episode_focus = ""
        fact_limits = ""
        for line in instructions.splitlines():
            value = line.strip()
            if value.startswith("本期切入角度："):
                episode_focus = value.split("：", 1)[1].strip()
            elif value.startswith("事实边界："):
                fact_limits = value.split("：", 1)[1].strip()
            elif value and any(token in value for token in ["不要", "禁用", "事实", "来源", "资料边界"]):
                fact_limits = value
            elif value and not episode_focus:
                episode_focus = value
        profile.update({
            "episode_style": style,
            "episode_focus": episode_focus,
            "fact_limits": fact_limits,
        })
        return ElitePodcastScriptGenerator(profile=profile).generate_script_format(selected_album, topic)

    return rewrite_ai_phrases(_generic_deep_section(topic, style, instructions, profile))


def validate_script_against_album(script: str, album: Optional[AlbumMetadata] = None) -> Dict[str, Any]:
    """检查占位符、来源状态、重复、长句与机械 AI 句式。"""
    script = script or ""
    blocked_hits: List[str] = [fragment for fragment in BLOCKED_SCRIPT_FRAGMENTS if fragment in script]
    missing_required: List[str] = []
    review_warnings: List[str] = []
    # The editor lets users rename or remove the heading. Treat every
    # album-bound artifact as spoken prose unless it is the structured brief.
    spoken_manuscript = bool(album) and not script.lstrip().startswith("专辑简介：")
    evidence_backed = bool(
        album
        and (
            album.source_evidence
            or (
                str(album.source or "").strip()
                and "fallback" not in str(album.source or "").casefold()
                and str(album.source or "").casefold() != "research-task"
            )
        )
    )

    if album:
        if album.title and album.title not in script:
            missing_required.append("album_title")
        if album.artist and album.artist not in script:
            missing_required.append("album_artist")
        source_status = (album.popularity or {}).get("source_status", {}) or {}
        if source_status.get("rym", {}).get("status") == "unavailable" and "rym" not in (album.scores or {}):
            review_warnings.append("rym_rating_unavailable")
        discogs_score = (album.scores or {}).get("discogs") or {}
        if discogs_score.get("score") not in {None, "", 0} and not discogs_score_is_release_bound(discogs_score):
            review_warnings.append("discogs_score_unbound")
        if not album.chart_positions:
            review_warnings.append("charts_unverified")
        track_notes_present = any(
            isinstance(track, dict) and str(track.get("note") or "").strip()
            for track in album.tracks
        )
        if spoken_manuscript and not track_notes_present:
            review_warnings.append("track_analysis_evidence_missing")
        if spoken_manuscript and not (album.background or album.reviews or track_notes_present):
            review_warnings.append("analysis_evidence_missing")
        if spoken_manuscript and not evidence_backed:
            review_warnings.append("source_evidence_missing")

    quality = assess_script_quality(script)
    hard_fail = bool(blocked_hits or missing_required or quality["status"] != "pass")
    status = "fail" if hard_fail else "review" if review_warnings else "pass"
    report = {
        "status": status,
        "placeholder_count": len(blocked_hits),
        "blocked_fragments": blocked_hits,
        "missing_required": missing_required,
        "review_warnings": review_warnings,
        "source_bound": evidence_backed or ("参考链接" in script and "评分参考" in script),
        "evidence_backed": evidence_backed,
        "character_count": len(script),
        "quality": quality,
    }
    report.update({
        "quality_score": quality["quality_score"],
        "duplicate_count": quality.get("duplicate_occurrence_count", len(quality["duplicate_sentences"])) + len(quality["near_duplicate_pairs"]),
        "banned_pattern_hits": quality["banned_pattern_hits"],
        "max_section_similarity": quality["max_section_similarity"],
        "sentence_length_p95": quality["sentence_length_p95"],
    })
    return report
