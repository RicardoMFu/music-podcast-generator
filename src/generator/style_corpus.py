"""Editable Chinese style corpus used by deterministic script generation.

The public corpus contains generic rules only. User-approved before/after pairs
are stored locally under ``data/taste`` and never enter the public repository.
"""
from __future__ import annotations

import difflib
import re
from typing import Any, Dict, List


STYLE_CORPUS_VERSION = "2026-07-12.1"


PHRASE_REWRITES = {
    "好看的姿态": "摆出的姿态",
    "可分析的编曲策略": "编曲推动段落",
    "小巧思": "结构细节",
    "真正有意思的地方，是": "",
    "真正厉害的地方，是": "",
    "真正值得聊的是，": "",
    "最值得抓的是：": "",
    "资料如何变成听感": "资料怎样解释听感",
    "风格标签压成了听得见的动作": "乐手用节奏和音色划出轮廓",
    "风格标签压成听得见的动作": "乐手用节奏和音色划出轮廓",
}


BANNED_AI_PATTERNS: Dict[str, str] = {
    "true_x_is_y": r"真正[^。！？\n]{0,24}(?:的是|的地方[，,]?是)",
    "not_x_but_y": r"不是[^。！？\n]{1,60}[，,]\s*而是",
    "not_only_but": r"不只是[^。！？\n]{1,60}[，,]\s*而是",
    "meta_do_not_turn": r"这期不要把",
    "meta_i_will_focus": r"我会把这张专辑的重点放在",
    "nominal_pretty_pose": r"好看的姿态",
    "nominal_analysis_strategy": r"可分析的编曲策略",
    "generic_small_trick": r"小巧思",
}


META_HEADINGS = {
    "自检结果",
    "资料依据与信息源边界",
    "主播长期品味约束",
    "主播补充指令",
    "主播判断",
    "个人见解",
}


GENRE_ACTION_SENTENCES: Dict[str, List[str]] = {
    "garage rock": [
        "鼓点向前顶，吉他把音色磨出毛边，人声贴近节拍。",
        "乐手用停顿和短句保留现场摩擦，歌曲因此始终绷紧。",
    ],
    "indie rock": [
        "编曲删去多余声部，让吉他、人声与鼓组轮流接管注意力。",
        "留白改变乐器之间的距离，也让旋律显出棱角。",
    ],
    "alternative rock": [
        "乐队通过音色、段落长度和动态落差转动歌曲重心。",
        "主歌与副歌交换重量，熟悉的摇滚结构随之偏转。",
    ],
    "dance-punk": [
        "鼓机和贝斯把拍点推到前景，吉他沿着节奏切出粗粝边缘。",
        "重复句收紧身体律动，人声则用停顿制造弹性。",
    ],
    "dance punk": [
        "鼓机和贝斯把拍点推到前景，吉他沿着节奏切出粗粝边缘。",
        "重复句收紧身体律动，人声则用停顿制造弹性。",
    ],
    "post-punk": [
        "贝斯反复牵引段落，干鼓截断尾音，人声冷着距离。",
        "乐队靠持续张力推进歌曲，副歌无需突然抬高音量。",
    ],
    "shoegaze": [
        "效果器把吉他铺成声墙，人声退入残响，旋律边界逐渐化开。",
        "动态缓慢涨落，空间密度接替传统副歌推动情绪。",
    ],
    "ambient": [
        "持续音拉长时间，残响挪动空间，细微音色变化承担叙事。",
        "声部很少争抢前景，听者会先感到距离和温度的变化。",
    ],
    "electronic": [
        "鼓组划分速度，合成器铺开纹理，低频控制空间重量。",
        "制作人通过切片、滤波和声像移动组织段落。",
    ],
    "future garage": [
        "断裂节拍留下空隙，低频沉到下方，人声切片悬在残响里。",
        "摇摆节奏持续偏移，舞池速度因此染上私密情绪。",
    ],
    "hip hop": [
        "鼓点和采样先搭起叙事地面，flow 再决定句子的推进速度。",
        "低频重量与留白共同控制人声的压迫感。",
    ],
    "jazz": [
        "主题抛出方向，节奏组调整步幅，独奏者通过回应继续改写它。",
        "即兴段落的价值落在成员如何倾听与接招。",
    ],
    "art rock": [
        "段落、音色和概念互相牵引，长线结构由主题回收维持。",
        "每次转场都要改变前文含义，结构才有必要继续伸展。",
    ],
    "progressive rock": [
        "变拍改变行进方向，主题回收帮助听者辨认长结构。",
        "乐器在转场处交换职责，使篇幅服务于叙事。",
    ],
}


TRACK_ANALYSIS_AXES = [
    "开场速度与第一层音色",
    "钩子、人声停顿与重复方式",
    "段落增减、转场与动态",
    "中后段对照与情绪转向",
]


def rewrite_ai_phrases(text: str) -> str:
    """Apply conservative syntax rewrites before the quality gate runs."""
    rewritten = text or ""
    for before, after in PHRASE_REWRITES.items():
        rewritten = rewritten.replace(before, after)

    # Do not rewrite arbitrary “不是…而是…” sentences here. They may encode
    # a sourced correction (for example a release year). The quality gate flags
    # the pattern and asks for a deliberate human-safe rewrite instead.
    rewritten = re.sub(r"[，,]\s*[，,]", "，", rewritten)
    rewritten = re.sub(r" {2,}", " ", rewritten)
    rewritten = re.sub(r"\n{3,}", "\n\n", rewritten)
    return rewritten.strip()


def _split_revision_sentences(text: str) -> List[str]:
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[。！？!?])\s*|\n+", text or "")
        if sentence.strip() and not sentence.lstrip().startswith("#")
    ]


def build_revision_pairs(before: str, after: str) -> List[Dict[str, Any]]:
    """Create private before/after sentence pairs for future style learning."""
    before_sentences = _split_revision_sentences(before)
    after_sentences = _split_revision_sentences(after)
    matcher = difflib.SequenceMatcher(a=before_sentences, b=after_sentences, autojunk=False)
    pairs: List[Dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        old = "".join(before_sentences[i1:i2]).strip()
        new = "".join(after_sentences[j1:j2]).strip()
        if not old and not new:
            continue
        detected = [name for name, pattern in BANNED_AI_PATTERNS.items() if re.search(pattern, old)]
        pairs.append({
            "before": old,
            "after": new,
            "tags": detected or ["manual_revision"],
            "approved": True,
            "corpus_version": STYLE_CORPUS_VERSION,
        })
    return pairs


def apply_approved_revisions(text: str, revisions: List[Dict[str, Any]]) -> str:
    """Apply exact, user-approved private revisions to recurring generated copy.

    Exact matching is deliberately conservative: a correction only transfers
    when the generator repeats the same sentence, so an album-specific edit is
    never sprayed across unrelated facts merely because a few words overlap.
    """
    rewritten = text or ""
    replacements: Dict[str, str] = {}
    for record in list(revisions or [])[-200:]:
        if not isinstance(record, dict) or record.get("approved") is False:
            continue
        before = str(record.get("before") or "").strip()
        after = str(record.get("after") or "").strip()
        # A user-approved deletion is a meaningful revision: when the exact
        # generated sentence recurs, remove it again.  Insert-only records have
        # no safe anchor and therefore remain intentionally non-transferable.
        if not before or len(before) > 500 or len(after) > 500:
            continue
        replacements[before] = after
    for before, after in replacements.items():
        rewritten = rewritten.replace(before, after)
    return re.sub(r"\n{3,}", "\n\n", rewritten).strip()
