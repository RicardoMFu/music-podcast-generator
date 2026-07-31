import unittest


class ImportOrderRegressionTests(unittest.TestCase):
    def test_evidence_generator_imports_before_scraper_package(self):
        import subprocess
        import sys

        completed = subprocess.run(
            [sys.executable, "-c", "from src.generator.evidence_script import EvidenceBoundPodcastScriptGenerator"],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)

from src.generator.script_quality import assess_script_quality
from src.generator.script_builder import validate_script_against_album
from src.generator.style_corpus import rewrite_ai_phrases
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import ElitePodcastScriptGenerator
from src.utils.score_format import (
    discogs_score_is_release_bound,
    platform_score_text,
    score_payload_is_usable,
)


class ChineseStyleCorpusTests(unittest.TestCase):
    def test_rewrite_corpus_turns_nominal_and_binary_ai_phrases_into_actions(self):
        original = (
            "这首歌把专辑从好看的姿态推进到可分析的编曲策略。"
            "真正厉害的地方，是把风格标签压成动作。"
            "重点不是标签，而是鼓点怎样推动人声。"
        )

        rewritten = rewrite_ai_phrases(original)

        for fragment in ["好看的姿态", "可分析的编曲策略", "真正厉害的地方"]:
            self.assertNotIn(fragment, rewritten)
        self.assertIn("编曲推动段落", rewritten)
        self.assertIn("鼓点怎样推动人声", rewritten)
        self.assertIn("不是标签，而是", rewritten)
        self.assertIn("not_x_but_y", assess_script_quality(rewritten)["banned_pattern_hits"])

    def test_style_rewriter_does_not_destroy_sourced_corrections(self):
        sentence = "这张唱片不是2008年发行，而是2009年发行。"
        self.assertEqual(rewrite_ai_phrases(sentence), sentence)


class ScriptQualityGateTests(unittest.TestCase):
    def _album(self) -> AlbumMetadata:
        return AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            album_type="Studio Album",
            release_date="2008-03-10",
            recording_year="2007",
            label="Domino",
            genres=["Garage Rock", "Indie Rock", "Dance-Punk"],
            duration="33:57",
            track_count=3,
            tracks=[
                {"title": "U.R.A. Fever", "note": "鼓机先定下短促拍点，人声随后贴近节奏。"},
                {"title": "Cheap and Cheerful", "note": "副歌收紧重复句，让钩子更快进入。"},
                {"title": "Tape Song", "note": "段落增减乐器，改变歌曲的推进速度。"},
            ],
            scores={
                "discogs": {
                    "score": 4.45,
                    "max": 5.0,
                    "count": 159,
                    "scope": "release",
                    "release_id": 1308403,
                    "master_id": 65346,
                    "source_url": "https://www.discogs.com/release/1308403",
                },
                "pitchfork": {"score": 6.8, "max": 10.0},
            },
            chart_positions=[
                {"chart": "Billboard 200", "position": "133"},
                {"chart": "UK Albums Chart", "position": "47"},
            ],
            personnel={
                "production": ["The Kills", "XXXChange"],
                "engineering": ["Bill Skibbe", "Andy Taub"],
            },
            source="discogs+pitchfork+musicbrainz+wikipedia",
            source_evidence=[
                {
                    "field": "release_detail",
                    "source": "Discogs",
                    "note": "release API detail",
                    "url": "https://www.discogs.com/release/1308403",
                },
                {
                    "field": "rating",
                    "source": "RateYourMusic",
                    "note": "canonical release reference",
                    "url": "https://rateyourmusic.com/release/album/the-kills/midnight-boom/",
                },
            ],
            popularity={
                "source_status": {
                    "rym": {
                        "status": "unavailable",
                        "reason": "automated access blocked",
                    }
                }
            },
        )

    def test_final_spoken_script_passes_deduplication_style_and_density_gates(self):
        script = ElitePodcastScriptGenerator(
            profile={"episode_focus": "节奏、人声距离和曲目推进"}
        ).generate_script_format(self._album(), "深度分析《Midnight Boom》")
        report = assess_script_quality(script)

        self.assertEqual(report["status"], "pass", report)
        self.assertEqual(report["duplicate_sentences"], [])
        self.assertEqual(report["near_duplicate_pairs"], [])
        self.assertEqual(report["banned_pattern_hits"], [])
        self.assertEqual(report["meta_heading_hits"], [])
        self.assertLessEqual(report["max_section_similarity"], 0.55)
        self.assertLessEqual(report["sentence_length_p95"], 70)
        self.assertLessEqual(report["max_sentence_length"], 90)
        for heading in ["自检结果", "资料依据与信息源边界", "主播长期品味约束", "主播补充指令", "主播判断", "个人见解"]:
            self.assertNotIn(heading, script)

    def test_non_benchmark_album_uses_same_quality_gate_without_case_specific_copy(self):
        album = AlbumMetadata(
            title="Imaginary Airports",
            artist="Test Artist",
            genres=["Ambient", "Electronic"],
            tracks=[{"title": "Long Room", "note": "持续音缓慢移动，残响拉长段落边界。"}],
            source="manual",
        )

        script = ElitePodcastScriptGenerator().generate_script_format(album)
        report = assess_script_quality(script)

        self.assertEqual(report["status"], "pass", report)
        self.assertNotIn("Midnight Boom", script)
        self.assertNotIn("Elephant", script)

    def test_brief_labels_discogs_release_scope_and_explains_unavailable_rym(self):
        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(self._album())

        self.assertIn("Discogs（发行版本 #1308403）", brief)
        self.assertIn("RYM：当前未获取结构化评分", brief)
        self.assertIn("rateyourmusic.com/release/album/the-kills/midnight-boom", brief)

    def test_score_formatter_never_presents_release_score_as_album_wide_discogs_score(self):
        text = platform_score_text(
            "discogs",
            {
                "score": 4.45,
                "max": 5.0,
                "count": 159,
                "scope": "release",
                "release_id": 1308403,
                "source_url": "https://www.discogs.com/release/1308403",
            },
        )

        self.assertEqual(text, "Discogs（发行版本 #1308403）：4.45 / 5.0（159条评分）")

    def test_unbound_discogs_score_is_hidden_and_requires_review(self):
        album = self._album()
        album.scores["discogs"] = {"score": 4.45, "max": 5.0, "count": 159}

        script = ElitePodcastScriptGenerator().generate_script_format(album)
        report = validate_script_against_album(script, album)

        self.assertNotIn("Discogs", script)
        self.assertNotIn("4.45", script)
        self.assertIn("Pitchfork", script)
        self.assertIn("discogs_score_unbound", report["review_warnings"])

    def test_discogs_binding_rejects_lookalike_hosts(self):
        base = {"scope": "release", "release_id": 123}

        self.assertFalse(discogs_score_is_release_bound({
            **base,
            "source_url": "https://discogs.com.evil.example/release/123",
        }))
        self.assertFalse(discogs_score_is_release_bound({
            **base,
            "source_url": "https://evil-discogs.com/release/123",
        }))
        self.assertTrue(discogs_score_is_release_bound({
            **base,
            "source_url": "https://api.discogs.com/releases/123",
        }))

    def test_score_payload_rejects_invalid_numbers_and_accepts_numeric_strings(self):
        for value in ["N/A", "unknown", "0.0", -1, 101, float("nan"), float("inf"), True]:
            with self.subTest(value=value):
                self.assertFalse(score_payload_is_usable("aoty", {"score": value, "max": 100}))
        self.assertFalse(score_payload_is_usable("rym", {"score": 6, "max": 5}))
        self.assertTrue(score_payload_is_usable("pitchfork", {"score": "7.2", "max": "10"}))
        self.assertNotIn("N/A", platform_score_text("rym", {"score": "N/A", "max": 5}))


if __name__ == "__main__":
    unittest.main()
