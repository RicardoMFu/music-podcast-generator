import unittest
from pathlib import Path
from unittest.mock import patch


class ScoreDisplayTests(unittest.TestCase):
    def test_score_compare_hides_unbound_discogs_number(self):
        from unittest.mock import patch
        from src.ui.theme import score_compare

        with patch("src.ui.theme.st.markdown") as markdown:
            score_compare({"discogs": {"score": 4.45, "max": 5.0, "count": 159}})

        markup = markdown.call_args.args[0]
        self.assertIn("版本未绑定，暂不采用", markup)
        self.assertNotIn("4.45", markup)
        self.assertNotIn("89.0%", markup)

    def test_exact_cache_identity_preserves_artist_title_boundary(self):
        from src.ui.research_cache import search_cache_identity

        left, left_exact = search_cache_identity("搜索专辑", "AB-CD")
        right, right_exact = search_cache_identity("搜索专辑", "A-BCD")
        variant, variant_exact = search_cache_identity("搜索专辑", "ab - c d")

        self.assertTrue(left_exact and right_exact and variant_exact)
        self.assertNotEqual(left, right)
        self.assertEqual(left, variant)

    def test_score_percentage_uses_platform_max_and_clamps_width(self):
        from src.ui.theme import score_percentage

        self.assertEqual(score_percentage(4.0, 5.0), 80.0)
        self.assertEqual(score_percentage(8.0, 10.0), 80.0)
        self.assertEqual(score_percentage(92.0, 100.0), 92.0)
        self.assertEqual(score_percentage(12.0, 10.0), 100.0)
        self.assertEqual(score_percentage(-1.0, 10.0), 0.0)
        self.assertEqual(score_percentage(8.0, 0), 0.0)

    def test_main_imported_theme_helpers_exist(self):
        from src.ui import theme

        self.assertTrue(callable(theme.scrape_summary_panel))
        self.assertTrue(callable(theme.source_health_panel))
        self.assertTrue(callable(theme.quality_vector_panel))

    def test_prts_v8_design_system_contracts_exist(self):
        from src.ui import theme

        css = theme.THEME_CSS

        self.assertIn("--prts-motion-snap", css)
        self.assertIn("--prts-focus-ring", css)
        self.assertIn(".prts-workflow-rail", css)
        self.assertIn(".prts-bound-album", css)
        self.assertIn(".prts-section-title", css)
        self.assertIn("@media (max-width: 720px)", css)
        self.assertNotIn("radial-gradient", css)

    def test_font_and_button_fit_contracts_are_readable(self):
        from src.ui import theme

        css = theme.THEME_CSS

        self.assertIn("Barlow", css)
        self.assertIn("IBM Plex Mono", css)
        self.assertNotIn("Oswald", css)
        self.assertIn("white-space: normal", css)
        self.assertIn("overflow-wrap: anywhere", css)
        self.assertIn("touch-action: manipulation", css)
        self.assertIn(".stButton > button", css)

    def test_multisource_controls_are_dark_compact_and_wrapping(self):
        from src.ui import theme

        css = theme.THEME_CSS

        self.assertIn(".stMultiSelect [data-baseweb=\"select\"]", css)
        self.assertIn(".stMultiSelect [data-baseweb=\"tag\"]", css)
        self.assertIn("rgba(0, 195, 255, 0.13)", css)
        self.assertIn("overflow-wrap: anywhere", css)
        self.assertIn(".stMultiSelect label", css)
        self.assertIn(".ak-card:empty", css)
        self.assertIn(".mount-scan:empty", css)
        self.assertIn("[data-testid=\"stExpander\"] details summary", css)
        self.assertIn("[data-baseweb=\"popover\"]", css)
        self.assertIn("[data-baseweb=\"menu\"]", css)

    def test_touch_sliders_only_start_from_thumb_and_keep_vertical_scroll(self):
        from src.ui import theme

        css = theme.THEME_CSS

        self.assertIn("@media (hover: none) and (pointer: coarse)", css)
        self.assertIn('[data-testid="stSlider"]', css)
        self.assertIn('[data-orientation="horizontal"]', css)
        self.assertIn("pointer-events: none !important", css)
        self.assertIn("pointer-events: auto !important", css)
        self.assertIn("touch-action: pan-y !important", css)
        self.assertIn('input[type="range"]', css)
        self.assertIn("[data-baseweb=\"slider\"]", css)
        self.assertIn("outline-offset: 4px", css)

    def test_fact_check_panel_renders_review_quality_metrics_and_warnings(self):
        from src.ui import theme

        report = {
            "status": "review",
            "placeholder_count": 0,
            "source_bound": True,
            "character_count": 3061,
            "quality_score": 92,
            "duplicate_count": 2,
            "max_section_similarity": 0.43,
            "sentence_length_p95": 68,
            "review_warnings": ["charts_unverified", "rym_rating_unavailable"],
            "banned_pattern_hits": ["true_x_is_y"],
            "quality": {"status": "pass"},
        }

        with patch.object(theme.st, "markdown") as markdown:
            theme.fact_check_panel(report)

        markdown.assert_called_once()
        markup = markdown.call_args.args[0]
        self.assertTrue(markdown.call_args.kwargs["unsafe_allow_html"])
        self.assertIn('class="ak-fact-value review">REVIEW', markup)
        for label in ["QUALITY", "DUP", "SIM", "P95"]:
            self.assertIn(f'<div class="ak-fact-label">{label}</div>', markup)
        self.assertIn('class="ak-fact-value pass">92</div>', markup)
        self.assertIn('class="ak-fact-value fail">2</div>', markup)
        self.assertIn('class="ak-fact-value pass">43%</div>', markup)
        self.assertIn('class="ak-fact-value pass">68字</div>', markup)
        self.assertIn("榜单成绩尚未核验", markup)
        self.assertIn("charts_unverified", markup)
        self.assertIn("RYM 评分当前不可用", markup)
        self.assertIn("AI PATTERN", markup)
        self.assertIn("true_x_is_y", markup)

        css = theme.THEME_CSS
        self.assertIn(".ak-fact-value.review", css)
        self.assertIn(".ak-fact-alert.review", css)
        self.assertIn(".ak-fact-alert.fail", css)
        self.assertIn(".ak-fact-hint", css)
        self.assertIn(".ak-fact-alerts", css)

    def test_fact_check_panel_escapes_warning_and_pattern_codes(self):
        from src.ui import theme

        with patch.object(theme.st, "markdown") as markdown:
            theme.fact_check_panel({
                "status": "fail",
                "review_warnings": ["<script>alert(1)</script>"],
                "banned_pattern_hits": ['<img src=x onerror="alert(2)">'],
            })

        markup = markdown.call_args.args[0]
        self.assertNotIn("<script>alert(1)</script>", markup)
        self.assertNotIn('<img src=x onerror="alert(2)">', markup)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", markup)
        self.assertIn("&lt;img src=x onerror=&quot;alert(2)&quot;&gt;", markup)

    def test_scraper_page_uses_unified_all_source_dossier(self):
        main_source = Path("src/main.py").read_text(encoding="utf-8")

        self.assertIn("complete_album_research_sources([])", main_source)
        self.assertIn("统一全源交叉验证", main_source)
        self.assertIn("一次检索自动使用全部可用信息源", main_source)
        self.assertIn("后台覆盖", main_source)
        self.assertIn("全网站检索索引（每次都会使用）", main_source)
        self.assertIn("完整来源清单", main_source)
        self.assertIn("source_index_rows", main_source)
        self.assertIn("字段合并遵循交叉验证", main_source)
        self.assertIn("适合场景", main_source)
        self.assertIn("产出差异", main_source)
        self.assertIn("自动完整资料包（推荐）", main_source)
        self.assertIn("生成专业简介", main_source)
        self.assertIn("专业口播简介 / shownotes", main_source)
        self.assertIn('"exact-identity" if exact_identity else int(limit)', main_source)
        self.assertIn("search_identity, exact_identity = search_cache_identity(mode, search)", main_source)
        self.assertIn("if score_payload_is_usable(platform, payload)", main_source)
        self.assertIn("def stage_archived_script_for_editing", main_source)
        self.assertIn('st.session_state.generated_notes = ""', main_source)
        self.assertIn("stage_archived_script_for_editing(content)", main_source)
        self.assertIn("后台固定召回最多 50 个候选", main_source)

    def test_global_undo_controls_are_visible(self):
        main_source = Path("src/main.py").read_text(encoding="utf-8")

        self.assertIn("render_undo_panel", main_source)
        self.assertIn("撤回上一步", main_source)
        self.assertIn("撤回最近保存", main_source)
        self.assertIn("push_ui_undo", main_source)
        self.assertIn("record_file_undo", main_source)

    def test_new_layout_helpers_exist(self):
        from src.ui import theme

        self.assertTrue(callable(theme.sidebar_brand))
        self.assertTrue(callable(theme.workflow_rail))
        self.assertTrue(callable(theme.section_header))
        self.assertTrue(callable(theme.bound_album_panel))


if __name__ == "__main__":
    unittest.main()
