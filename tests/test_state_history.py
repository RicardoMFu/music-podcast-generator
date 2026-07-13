import tempfile
import unittest
from pathlib import Path


class StateHistoryTests(unittest.TestCase):
    def test_push_and_undo_restores_session_keys(self):
        from src.scrapers.advanced_base import AlbumMetadata
        from src.ui.state_history import push_undo_state, undo_last_state

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        state = {
            "generated_script": "old script",
            "generated_notes": "old notes",
            "current_topic": "old topic",
            "scraped_metadata": [album],
            "selected_album_index": 0,
        }

        push_undo_state(state, "生成脚本前")
        state["generated_script"] = "new script"
        state["generated_notes"] = "new notes"
        state["scraped_metadata"].append(AlbumMetadata(title="No Wow", artist="The Kills"))

        restored = undo_last_state(state)

        self.assertEqual(restored["action_label"], "生成脚本前")
        self.assertEqual(state["generated_script"], "old script")
        self.assertEqual(state["generated_notes"], "old notes")
        self.assertEqual(state["current_topic"], "old topic")
        self.assertEqual(len(state["scraped_metadata"]), 1)

    def test_undo_stack_is_bounded_and_deep_copied(self):
        from src.ui.state_history import push_undo_state, undo_last_state

        state = {"generated_script": "v0", "scraped_metadata": [{"title": "A"}]}
        for index in range(4):
            state["generated_script"] = f"v{index}"
            push_undo_state(state, f"step-{index}", max_depth=2)
            state["scraped_metadata"][0]["title"] = f"mutated-{index}"

        self.assertEqual(len(state["_undo_stack"]), 2)

        restored = undo_last_state(state)

        self.assertEqual(restored["action_label"], "step-3")
        self.assertEqual(state["generated_script"], "v3")
        self.assertEqual(state["scraped_metadata"][0]["title"], "mutated-2")

    def test_file_undo_records_created_paths(self):
        from src.ui.state_history import (
            pop_file_undo,
            record_created_path,
            record_replaced_file,
        )

        state = {}
        with tempfile.TemporaryDirectory() as tmp:
            created = Path(tmp) / "package"
            created.mkdir()
            profile = Path(tmp) / "profile.json"
            profile.write_text('{"old": true}', encoding="utf-8")

            record_created_path(state, created, "导出数据包")
            record_replaced_file(state, profile, "保存品味档案")

            replaced = pop_file_undo(state)
            created_item = pop_file_undo(state)

        self.assertEqual(replaced["operation"], "restore_file")
        self.assertEqual(replaced["previous_text"], '{"old": true}')
        self.assertEqual(created_item["operation"], "delete_path")
        self.assertEqual(created_item["path"], str(created))


class FileManagerUndoTests(unittest.TestCase):
    def test_delete_managed_path_only_removes_allowed_data_paths(self):
        from src.storage.file_manager import FileManager

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            managed = tmp_path / "data" / "raw" / "export"
            managed.mkdir(parents=True)
            (managed / "data.json").write_text("{}", encoding="utf-8")

            outside = tmp_path / "outside.txt"
            outside.write_text("keep", encoding="utf-8")

            manager = FileManager()
            manager.raw_dir = tmp_path / "data" / "raw"
            manager.episodes_dir = tmp_path / "data" / "episodes"
            manager.taste_dir = tmp_path / "data" / "taste"
            manager.cache_dir = tmp_path / "data" / "cache"

            self.assertTrue(manager.delete_managed_path(managed))
            self.assertFalse(managed.exists())

            with self.assertRaises(ValueError):
                manager.delete_managed_path(outside)
            self.assertTrue(outside.exists())


if __name__ == "__main__":
    unittest.main()
