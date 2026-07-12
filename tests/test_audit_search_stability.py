import asyncio
import json
import unittest

from scripts.audit_search_stability import (
    audit_one_limit,
    analyze_stability,
    parse_limits,
    query_diagnostics,
    run_audit,
)
from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.service import ScrapeResult


def _target_album(release_id: str = "1308403") -> AlbumMetadata:
    return AlbumMetadata(
        title="Midnight Boom",
        artist="The Kills",
        chart_positions=[{"chart": "Billboard 200", "position": "133"}],
        scores={
            "discogs": {
                "score": 4.45,
                "max": 5.0,
                "count": 159,
                "scope": "release",
                "release_id": release_id,
                "master_id": "65346",
                "source_url": f"https://www.discogs.com/release/{release_id}",
            }
        },
        popularity={
            "source_status": {
                "rym": {
                    "status": "unavailable",
                    "reason": "automated access blocked",
                    "url": "https://rateyourmusic.com/release/album/the-kills/midnight-boom/",
                }
            }
        },
        source_evidence=[
            {
                "field": "release_detail",
                "source": "Discogs",
                "note": "release API detail",
                "url": f"https://www.discogs.com/release/{release_id}",
            }
        ],
        source="discogs",
    )


class SearchStabilityAuditTests(unittest.TestCase):
    def test_parse_limits_accepts_commas_spaces_and_dedupes(self):
        self.assertEqual(parse_limits(["5,36", "36", 20]), [5, 36, 20])
        with self.assertRaises(ValueError):
            parse_limits(["0"])

    def test_query_diagnostics_recognizes_compact_expected_identity(self):
        diagnostics = query_diagnostics(
            "the kills-midnightboom",
            "The Kills",
            "Midnight Boom",
        )
        self.assertTrue(diagnostics["precise_artist_title"])
        self.assertEqual(diagnostics["parsed_artist"], "the kills")
        self.assertEqual(diagnostics["parsed_title"], "midnightboom")
        self.assertTrue(diagnostics["expected_tokens_present_in_compact_query"])

    def test_offline_audit_passes_for_stable_identity_and_release(self):
        async def fake_fetcher(**kwargs):
            album = _target_album()
            return ScrapeResult(
                albums=[album],
                summary={"source_diagnostics": []},
                errors=[],
            )

        report = asyncio.run(
            run_audit(
                query="the kills-midnightboom",
                limits=[5, 36],
                engine="auto",
                strategy="balanced",
                expected_artist="The Kills",
                expected_title="Midnight Boom",
                timeout=2,
                fetcher=fake_fetcher,
            )
        )

        self.assertEqual(report["status"], "pass")
        self.assertTrue(report["stability"]["target_present_all_limits"])
        self.assertTrue(report["stability"]["discogs_release_stable"])
        self.assertEqual(report["runs"][0]["rym"]["status"], "unavailable")
        self.assertEqual(report["runs"][0]["chart_count"], 1)
        payload = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("tracks", payload)
        self.assertNotIn("reviews", payload)
        self.assertNotIn("generated_script", payload)
        self.assertNotIn("episode", payload)

    def test_release_drift_is_a_failure(self):
        runs = [
            {
                "limit": 5,
                "fetch_status": "success",
                "target_found": True,
                "target_identity_key": "thekills::midnightboom",
                "discogs": {"release_key": "65346:1308403"},
            },
            {
                "limit": 36,
                "fetch_status": "success",
                "target_found": True,
                "target_identity_key": "thekills::midnightboom",
                "discogs": {"release_key": "65346:9999999"},
            },
        ]

        stability, failures = analyze_stability(runs)

        self.assertFalse(stability["discogs_release_stable"])
        self.assertIn("discogs_release_drift", failures)

    def test_discogs_score_without_release_binding_is_a_failure(self):
        runs = [{
            "limit": 5,
            "fetch_status": "success",
            "target_found": True,
            "target_identity_key": "thekills::midnightboom",
            "discogs": {
                "status": "score_without_complete_release_provenance",
                "score": 4.45,
                "release_key": "",
            },
        }]

        _stability, failures = analyze_stability(runs)

        self.assertIn("discogs_score_unbound_at_limit:5", failures)

    def test_source_timing_wraps_existing_fetch_album_research(self):
        from src.scrapers import service as scraper_service

        class FakeDiscogs:
            async def search(self, query, limit):
                return [_target_album()]

        async def service_fetcher(**kwargs):
            return await scraper_service.fetch_album_research(
                sources=["discogs"],
                mode=kwargs["mode"],
                search=kwargs["search"],
                limit=kwargs["limit"],
                engine=kwargs["engine"],
                scraper_factory=lambda _source, _engine: FakeDiscogs(),
                sort_by="搜索匹配度",
            )

        run = asyncio.run(
            audit_one_limit(
                query="the kills-midnightboom",
                limit=5,
                engine="auto",
                strategy="balanced",
                expected_artist="The Kills",
                expected_title="Midnight Boom",
                timeout=2,
                fetcher=service_fetcher,
            )
        )

        self.assertTrue(run["target_found"])
        self.assertEqual(run["source_timings"]["discogs"]["call_count"], 1)
        self.assertGreaterEqual(run["source_timings"]["discogs"]["elapsed_seconds"], 0)
        self.assertEqual(run["service_source_diagnostics"][0]["source"], "discogs")

    def test_missing_target_is_a_failure(self):
        runs = [
            {
                "limit": 5,
                "fetch_status": "success",
                "target_found": True,
                "target_identity_key": "thekills::midnightboom",
                "discogs": {"release_key": "65346:1308403"},
            },
            {
                "limit": 36,
                "fetch_status": "success",
                "target_found": False,
                "target_identity_key": "",
                "discogs": {"release_key": ""},
            },
        ]

        stability, failures = analyze_stability(runs)

        self.assertFalse(stability["target_present_all_limits"])
        self.assertIn("target_missing_at_limit:36", failures)


if __name__ == "__main__":
    unittest.main()
