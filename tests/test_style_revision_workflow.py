import json
import tempfile
import unittest
from pathlib import Path

from src.generator.style_corpus import apply_approved_revisions
from src.storage.file_manager import FileManager
from src.generator.style_corpus import apply_approved_revisions


class StyleRevisionWorkflowTests(unittest.TestCase):
    def test_approved_sentence_deletion_is_reapplied_exactly(self):
        source = "保留这句。删去这句笑点解析。收束这句。"
        revisions = [
            {
                "before": "删去这句笑点解析。",
                "after": "",
                "approved": True,
            }
        ]

        self.assertEqual(
            apply_approved_revisions(source, revisions),
            "保留这句。收束这句。",
        )

    def test_private_revision_corpus_appends_changed_sentence_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = FileManager()
            manager.taste_dir = Path(tmp) / "taste"

            count = manager.append_style_revisions(
                "真正厉害的地方，是把风格标签压成听得见的动作。",
                "鼓机把拍点推到前面，吉他沿着节奏刮出毛边。",
                context={"topic": "测试主题", "source": "user_approved_final"},
            )

            corpus_path = manager.taste_dir / "style_revisions.jsonl"
            rows = [json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(count, 1)
            self.assertEqual(len(rows), 1)
            self.assertIn("真正厉害的地方", rows[0]["before"])
            self.assertIn("鼓机把拍点推到前面", rows[0]["after"])
            self.assertEqual(rows[0]["topic"], "测试主题")
            self.assertEqual(rows[0]["source"], "user_approved_final")
            self.assertTrue(rows[0]["approved"])
            self.assertTrue(rows[0]["approved_at"])
            loaded = manager.load_style_revisions()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(
                apply_approved_revisions(rows[0]["before"], loaded),
                rows[0]["after"],
            )

    def test_identical_manuscripts_do_not_create_or_append_corpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = FileManager()
            manager.taste_dir = Path(tmp) / "taste"
            manuscript = "鼓机把拍点推到前面。"

            count = manager.append_style_revisions(manuscript, manuscript)

            self.assertEqual(count, 0)
            self.assertFalse((manager.taste_dir / "style_revisions.jsonl").exists())

    def test_streamlit_editor_contract_preserves_original_and_uses_private_learning_action(self):
        source = Path("src/main.py").read_text(encoding="utf-8")

        self.assertIn("def stage_generated_script", source)
        self.assertIn("generated_script_original", source)
        self.assertIn('key="generated_script_editor"', source)
        self.assertIn('"generated_script_editor",', source)
        self.assertIn('"generated_script_album_key",', source)
        self.assertIn("st.session_state.generated_script = edited_script", source)
        self.assertIn("validate_script_against_album(\n                edited_script", source)
        self.assertIn("保存定稿并学习表达", source)
        self.assertIn("file_manager.save_final_draft(ep_dir, edited_script)", source)
        self.assertIn("file_manager.append_style_revisions(", source)
        self.assertIn("file_manager.load_style_revisions()", source)
        self.assertIn("binding_mismatch", source)


if __name__ == "__main__":
    unittest.main()
