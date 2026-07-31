"""Deterministic quality gates for Chinese spoken manuscripts."""
from __future__ import annotations

from difflib import SequenceMatcher
import math
import re
from typing import Any, Dict, List, Tuple

from src.generator.style_corpus import BANNED_AI_PATTERNS, META_HEADINGS


def _plain_text(text: str) -> str:
    lines = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if (
            not stripped
            or stripped == "---"
            or stripped.startswith("#")
            or stripped.startswith("参考链接 ")
        ):
            continue
        lines.append(re.sub(r"^[-*]\s+", "", stripped))
    return "\n".join(lines)


def split_sentences(text: str) -> List[str]:
    body = _plain_text(text)
    return [
        sentence.strip(" \t\r\n-*")
        for sentence in re.split(r"(?<=[。！？!?；;])\s*|\n+", body)
        if len(sentence.strip(" \t\r\n-*")) >= 4
    ]


def normalize_sentence(text: str) -> str:
    return "".join(char for char in (text or "").casefold() if char.isalnum())


def sentence_similarity(left: str, right: str) -> float:
    a = normalize_sentence(left)
    b = normalize_sentence(right)
    if not a or not b:
        return 0.0
    return SequenceMatcher(a=a, b=b, autojunk=False).ratio()


def _sections(text: str) -> List[Tuple[str, str]]:
    sections: List[Tuple[str, List[str]]] = []
    current_heading = ""
    current_lines: List[str] = []
    for line in (text or "").splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line.strip())
        if match:
            if current_heading and current_lines:
                sections.append((current_heading, current_lines))
            current_heading = match.group(1).strip()
            current_lines = []
            continue
        if current_heading and line.strip() and line.strip() != "---":
            current_lines.append(line.strip())
    if current_heading and current_lines:
        sections.append((current_heading, current_lines))
    return [(heading, " ".join(lines)) for heading, lines in sections]


def _character_ngrams(text: str, size: int = 3) -> set[str]:
    normalized = normalize_sentence(text)
    if len(normalized) < size:
        return {normalized} if normalized else set()
    return {normalized[index:index + size] for index in range(len(normalized) - size + 1)}


def section_similarity(left: str, right: str) -> float:
    a = _character_ngrams(left)
    b = _character_ngrams(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _percentile(values: List[int], percentile: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1))
    return ordered[index]


def assess_script_quality(text: str) -> Dict[str, Any]:
    sentences = split_sentences(text)
    normalized = [normalize_sentence(sentence) for sentence in sentences]

    duplicate_sentences: List[str] = []
    occurrence_counts: Dict[str, int] = {}
    seen = set()
    for sentence, key in zip(sentences, normalized):
        if len(key) < 12:
            continue
        if key in seen and sentence not in duplicate_sentences:
            duplicate_sentences.append(sentence)
        seen.add(key)
        occurrence_counts[key] = occurrence_counts.get(key, 0) + 1
    duplicate_occurrence_count = sum(
        max(0, count - 1)
        for key, count in occurrence_counts.items()
        if len(key) >= 12
    )

    near_duplicate_pairs: List[Dict[str, Any]] = []
    for left_index, left in enumerate(sentences):
        if len(normalized[left_index]) < 18:
            continue
        for right_index in range(left_index + 1, len(sentences)):
            if normalized[left_index] == normalized[right_index] or len(normalized[right_index]) < 18:
                continue
            similarity = sentence_similarity(left, sentences[right_index])
            if similarity >= 0.84:
                near_duplicate_pairs.append({
                    "left": left,
                    "right": sentences[right_index],
                    "similarity": round(similarity, 3),
                })

    banned_pattern_hits = [
        name for name, pattern in BANNED_AI_PATTERNS.items()
        if re.search(pattern, text or "")
    ]
    headings = [heading for heading, _ in _sections(text)]
    meta_heading_hits = sorted({heading for heading in headings if heading in META_HEADINGS})

    section_pairs: List[Dict[str, Any]] = []
    sections = _sections(text)
    for left_index, (left_heading, left_body) in enumerate(sections):
        if len(normalize_sentence(left_body)) < 24:
            continue
        for right_heading, right_body in sections[left_index + 1:]:
            if len(normalize_sentence(right_body)) < 24:
                continue
            similarity = section_similarity(left_body, right_body)
            section_pairs.append({
                "left": left_heading,
                "right": right_heading,
                "similarity": round(similarity, 3),
            })
    max_section_similarity = max((pair["similarity"] for pair in section_pairs), default=0.0)

    lengths = [len(normalize_sentence(sentence)) for sentence in sentences]
    max_sentence_length = max(lengths, default=0)
    sentence_length_p95 = _percentile(lengths, 0.95)
    long_sentences = [sentence for sentence, length in zip(sentences, lengths) if length > 90]

    hard_fail = bool(
        duplicate_sentences
        or near_duplicate_pairs
        or banned_pattern_hits
        or meta_heading_hits
        or long_sentences
        or max_section_similarity > 0.55
        or sentence_length_p95 > 70
    )
    penalty = (
        duplicate_occurrence_count * 12
        + len(near_duplicate_pairs) * 8
        + len(banned_pattern_hits) * 8
        + len(meta_heading_hits) * 10
        + len(long_sentences) * 6
        + max(0, (sentence_length_p95 - 70) * 2)
        + max(0, int((max_section_similarity - 0.35) * 40))
    )
    quality_score = max(0, 100 - penalty)
    if hard_fail:
        quality_score = min(79, quality_score)
    return {
        "status": "fail" if hard_fail else "pass",
        "sentence_count": len(sentences),
        "duplicate_sentences": duplicate_sentences,
        "duplicate_occurrence_count": duplicate_occurrence_count,
        "near_duplicate_pairs": near_duplicate_pairs,
        "banned_pattern_hits": banned_pattern_hits,
        "meta_heading_hits": meta_heading_hits,
        "section_similarity": section_pairs,
        "max_section_similarity": round(max_section_similarity, 3),
        "sentence_length_p95": sentence_length_p95,
        "max_sentence_length": max_sentence_length,
        "long_sentences": long_sentences,
        "quality_score": quality_score,
    }
