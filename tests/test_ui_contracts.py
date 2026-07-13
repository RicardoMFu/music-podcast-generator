import unittest
from pathlib import Path


class ScoreDisplayTests(unittest.TestCase):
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
