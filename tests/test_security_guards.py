import asyncio
import tempfile
import unittest
from pathlib import Path

from src.scrapers.advanced_base import AlbumMetadata, BaseAdvancedScraper, DataExporter
from src.scrapers.scrapling_adapter import ScraplingClient


class SecurityGuardTests(unittest.TestCase):
    def test_exporter_rejects_path_traversal_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            exporter = DataExporter(output_dir=str(Path(tmp) / "raw"))
            with self.assertRaises(ValueError):
                exporter.export_json([AlbumMetadata(title="X")], "../escape_test")
            self.assertFalse((Path(tmp) / "escape_test.json").exists())

    def test_exporter_writes_normal_names_inside_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "raw"
            exporter = DataExporter(output_dir=str(output_dir))
            path = exporter.export_json([AlbumMetadata(title="Midnight Boom")], "albums_batch")

            self.assertTrue(path.exists())
            self.assertIn(output_dir.resolve(), path.resolve().parents)

    def test_unbound_discogs_score_is_not_leaked_by_text_exports(self):
        album = AlbumMetadata(
            title="Example",
            artist="Artist",
            scores={"discogs": {"score": 4.45, "max": 5.0, "count": 159}},
        )

        self.assertNotIn("4.45", album.to_podcast_format())
        self.assertIn("版本未绑定，暂不采用", album.to_podcast_format())
        with tempfile.TemporaryDirectory() as tmp:
            exporter = DataExporter(output_dir=tmp)
            path = exporter.export_markdown(album, "example")
            exported = path.read_text(encoding="utf-8")

        self.assertNotIn("4.45", exported)
        self.assertIn("版本未绑定，暂不采用", exported)

    def test_base_scraper_rejects_private_network_url_before_fetch(self):
        class DummyScraper(BaseAdvancedScraper):
            base_url = "https://example.com"

            async def scrape_album(self, url_or_id):
                return None

            async def search(self, query, limit=10):
                return []

            async def _request_httpx(self, url, **kwargs):
                self.called = True
                return "<html>unsafe</html>"

        scraper = DummyScraper(engine="httpx")
        scraper.called = False

        html = asyncio.run(scraper.request("http://127.0.0.1:7860/"))

        self.assertIsNone(html)
        self.assertFalse(scraper.called)

    def test_scrapling_client_rejects_private_network_url(self):
        client = ScraplingClient(importer=lambda: None)

        result = asyncio.run(client.fetch("http://127.0.0.1:7860/", engine="scrapling"))

        self.assertEqual(result.status, 0)
        self.assertEqual(result.reason, "unsafe-url")


if __name__ == "__main__":
    unittest.main()
