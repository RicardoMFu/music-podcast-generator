import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class ConfigPathTests(unittest.TestCase):
    def test_relative_data_dir_is_resolved_from_project_root(self):
        from src.config import resolve_data_dir

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with patch.dict(os.environ, {"DATA_DIR": "private-data"}, clear=False):
                self.assertEqual(resolve_data_dir(root), (root / "private-data").resolve())

    def test_default_data_dir_stays_under_project_root(self):
        from src.config import resolve_data_dir

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("DATA_DIR", None)
                self.assertEqual(resolve_data_dir(root), root / "data")


if __name__ == "__main__":
    unittest.main()

