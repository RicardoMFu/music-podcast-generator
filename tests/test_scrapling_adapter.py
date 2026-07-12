import asyncio
import unittest


class ScraplingAdapterTests(unittest.TestCase):
    def test_normalize_engine_accepts_scrapling_modes(self):
        from src.scrapers.service import normalize_engine

        self.assertEqual(normalize_engine("scrapling"), "scrapling")
        self.assertEqual(normalize_engine("scrapling_static"), "scrapling")
        self.assertEqual(normalize_engine("scrapling_dynamic"), "scrapling_dynamic")
        self.assertEqual(normalize_engine("scrapling_stealth"), "scrapling_stealth")
        self.assertEqual(normalize_engine("stealth"), "scrapling_stealth")

    def test_blocked_page_detection_catches_common_protection_markers(self):
        from src.scrapers.scrapling_adapter import ScraplingFetchResult

        self.assertTrue(ScraplingFetchResult(status=403, html="").is_blocked)
        self.assertTrue(ScraplingFetchResult(status=200, html="Just a moment... Cloudflare").is_blocked)
        self.assertTrue(ScraplingFetchResult(status=200, html="cf-turnstile challenge").is_blocked)
        self.assertFalse(ScraplingFetchResult(status=200, html="<main>album review</main>").is_blocked)

    def test_auto_fetch_escalates_static_dynamic_stealth_until_content_is_usable(self):
        from src.scrapers.scrapling_adapter import ScraplingClient, ScraplingFetchResult, ScraplingRequestProfile

        class FakeClient(ScraplingClient):
            def __init__(self):
                super().__init__(importer=lambda: None)
                self.calls = []

            def _fetch_static(self, url, profile):
                self.calls.append("static")
                return ScraplingFetchResult(status=403, html="Just a moment...")

            def _fetch_dynamic(self, url, profile):
                self.calls.append("dynamic")
                return ScraplingFetchResult(status=200, html="")

            def _fetch_stealth(self, url, profile):
                self.calls.append("stealth")
                return ScraplingFetchResult(status=200, html="<html><main>review</main></html>")

        client = FakeClient()
        result = asyncio.run(client.fetch_auto("https://example.test/review", ScraplingRequestProfile(wait_selector="main")))

        self.assertEqual(client.calls, ["static", "dynamic", "stealth"])
        self.assertEqual(result.mode, "stealth")
        self.assertIn("review", result.html)

    def test_explicit_scrapling_mode_does_not_silently_use_other_modes(self):
        from src.scrapers.scrapling_adapter import ScraplingClient, ScraplingFetchResult

        class FakeClient(ScraplingClient):
            def __init__(self):
                super().__init__(importer=lambda: None)
                self.calls = []

            def _fetch_static(self, url, profile):
                self.calls.append("static")
                return ScraplingFetchResult(status=200, html="<html>static</html>")

            def _fetch_dynamic(self, url, profile):
                self.calls.append("dynamic")
                return ScraplingFetchResult(status=200, html="<html>dynamic</html>")

            def _fetch_stealth(self, url, profile):
                self.calls.append("stealth")
                return ScraplingFetchResult(status=200, html="<html>stealth</html>")

        client = FakeClient()
        result = asyncio.run(client.fetch("https://example.test", engine="scrapling_dynamic"))

        self.assertEqual(client.calls, ["dynamic"])
        self.assertEqual(result.mode, "dynamic")
        self.assertIn("dynamic", result.html)

    def test_import_unavailable_returns_structured_failure(self):
        from src.scrapers.scrapling_adapter import ScraplingClient

        class NoSidecarClient(ScraplingClient):
            def _sidecar_python(self):
                return ""

        def importer():
            raise ModuleNotFoundError("No module named 'scrapling'")

        client = NoSidecarClient(importer=importer)
        result = asyncio.run(client.fetch("https://example.test", engine="scrapling"))

        self.assertEqual(result.status, 0)
        self.assertEqual(result.html, "")
        self.assertIn("unavailable", result.reason.lower())

    def test_sidecar_runtime_is_used_when_in_process_import_is_unavailable(self):
        from src.scrapers.scrapling_adapter import ScraplingClient, ScraplingFetchResult

        class SidecarClient(ScraplingClient):
            def _sidecar_python(self):
                return "/tmp/fake-python"

            def _run_sidecar(self, url, mode, profile):
                self.sidecar_call = (url, mode, profile.wait_selector)
                return ScraplingFetchResult(status=200, html="<html>sidecar</html>", mode=mode)

        def importer():
            raise ModuleNotFoundError("No module named 'scrapling'")

        client = SidecarClient(importer=importer)
        result = asyncio.run(client.fetch("https://example.test", engine="scrapling_stealth"))

        self.assertEqual(result.html, "<html>sidecar</html>")
        self.assertEqual(result.mode, "stealth")
        self.assertEqual(client.sidecar_call[1], "stealth")

    def test_base_scraper_explicit_scrapling_engine_uses_adapter(self):
        from src.scrapers.advanced_base import BaseAdvancedScraper

        class DummyScraper(BaseAdvancedScraper):
            async def scrape_album(self, url_or_id):
                return None

            async def search(self, query, limit=10):
                return []

            async def _request_scrapling(self, url, engine="scrapling", **kwargs):
                self.used = (url, engine, kwargs)
                return "<html>scrapling</html>"

        scraper = DummyScraper(engine="scrapling_dynamic")
        html = asyncio.run(scraper.request("https://example.test/page", wait_selector="main"))

        self.assertEqual(html, "<html>scrapling</html>")
        self.assertEqual(scraper.used[1], "scrapling_dynamic")
        self.assertEqual(scraper.used[2]["wait_selector"], "main")

    def test_base_scraper_auto_escalates_blocked_curl_response_to_scrapling(self):
        from src.scrapers.advanced_base import BaseAdvancedScraper

        class DummyScraper(BaseAdvancedScraper):
            async def scrape_album(self, url_or_id):
                return None

            async def search(self, query, limit=10):
                return []

            async def _request_curl(self, url, **kwargs):
                self.calls.append("curl")
                return "Just a moment... Cloudflare"

            async def _request_scrapling(self, url, engine="scrapling", **kwargs):
                self.calls.append(engine)
                return "<html>real page</html>"

            async def _request_httpx(self, url, **kwargs):
                self.calls.append("httpx")
                return "<html>httpx</html>"

        scraper = DummyScraper(engine="auto")
        scraper.calls = []
        html = asyncio.run(scraper.request("https://example.test/page"))

        self.assertEqual(html, "<html>real page</html>")
        self.assertEqual(scraper.calls, ["curl", "scrapling_auto"])


if __name__ == "__main__":
    unittest.main()
