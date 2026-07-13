"""Podcast script generation shared by Streamlit UI and tests."""
from typing import Any, Dict, List, Optional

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
    profile = profile or {}

    if selected_album:
        script = ElitePodcastScriptGenerator(profile=profile).generate_script_format(selected_album, topic)
        if instructions.strip():
            supplement = f"""## 🧭 主播补充指令

{instructions.strip()}

---

"""
            script = script.replace("## 🎤 结尾", supplement + "## 🎤 结尾", 1)
        return script

    return _generic_deep_section(topic, style, instructions, profile)


def validate_script_against_album(script: str, album: Optional[AlbumMetadata] = None) -> Dict[str, Any]:
    """检查生成稿是否存在占位符，以及是否保留资料边界。"""
    script = script or ""
    blocked_hits: List[str] = [fragment for fragment in BLOCKED_SCRIPT_FRAGMENTS if fragment in script]
    missing_required: List[str] = []

    if album:
        if album.title and album.title not in script:
            missing_required.append("album_title")
        if album.artist and album.artist not in script:
            missing_required.append("album_artist")
        has_script_source_boundary = "资料依据" in script and "信息源边界" in script
        has_shownotes_references = "参考链接" in script and "评分参考" in script
        if not (has_script_source_boundary or has_shownotes_references):
            missing_required.append("source_evidence")
        if not (has_script_source_boundary or has_shownotes_references):
            missing_required.append("source_boundary")

    status = "pass" if not blocked_hits and not missing_required else "fail"
    return {
        "status": status,
        "placeholder_count": len(blocked_hits),
        "blocked_fragments": blocked_hits,
        "missing_required": missing_required,
        "source_bound": ("资料依据" in script and "信息源边界" in script) or ("参考链接" in script and "评分参考" in script),
        "character_count": len(script),
    }
