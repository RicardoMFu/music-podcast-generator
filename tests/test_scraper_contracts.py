import unittest

from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import EliteAlbumScraper


class EliteDiscogsParserTests(unittest.TestCase):
    def test_discogs_detail_parser_populates_release_metadata(self):
        scraper = EliteAlbumScraper()
        album = AlbumMetadata(title="Original", artist="Unknown")

        scraper._parse_discogs_detail(
            {
                "id": 1308403,
                "master_id": 65346,
                "title": "The Kills - Midnight Boom",
                "released": "2008-03-10",
                "country": "GB",
                "type": "Album",
                "labels": [{"name": "Domino"}],
                "formats": [{"name": "CD", "descriptions": ["Album"]}],
                "genres": ["Rock"],
                "styles": ["Indie Rock"],
                "community": {
                    "rating": {"average": 4.12},
                    "have": 1234,
                    "want": 321,
                },
                "tracklist": [
                    {"position": "A1", "title": "U.R.A Fever", "duration": "2:16", "type_": "track"},
                    {"position": "A2", "title": "Cheap and Cheerful", "duration": "2:26", "type_": "track"},
                    {"position": "", "title": "Subtotal", "duration": "", "type_": "heading"},
                ],
                "artists": [{"name": "The Kills"}],
                "extraartists": [
                    {"name": "Alex Epton", "role": "Producer"},
                    {"name": "John O'Mahony", "role": "Mix Engineer"},
                ],
            },
            album,
        )

        self.assertEqual(album.title, "Midnight Boom")
        self.assertEqual(album.artist, "The Kills")
        self.assertEqual(album.release_date, "2008-03-10")
        self.assertEqual(album.release_region, "英国")
        self.assertEqual(album.label, "Domino")
        self.assertEqual(album.genres, ["Rock"])
        self.assertEqual(album.styles, ["Indie Rock"])
        self.assertEqual(album.scores["discogs"]["score"], 4.12)
        self.assertEqual(album.scores["discogs"]["max"], 5.0)
        self.assertEqual(album.scores["discogs"]["count"], 0)
        self.assertEqual(album.scores["discogs"]["have"], 1234)
        self.assertEqual(album.scores["discogs"]["scope"], "release")
        self.assertEqual(album.scores["discogs"]["release_id"], 1308403)
        self.assertEqual(album.scores["discogs"]["source_url"], "https://www.discogs.com/release/1308403")
        self.assertEqual(album.track_count, 2)
        self.assertEqual([track["title"] for track in album.tracks], ["U.R.A Fever", "Cheap and Cheerful"])
        self.assertIn("Alex Epton", album.personnel["production"])
        self.assertIn("John O'Mahony", album.personnel["engineering"])


class ScraperServiceTests(unittest.IsolatedAsyncioTestCase):
    def test_unbound_discogs_score_does_not_influence_ranking_or_summary(self):
        from src.scrapers.service import (
            _score_platform_count,
            album_market_trend_score,
            album_score_profile,
            build_collection_summary,
        )

        payload = {
            "score": 4.45,
            "max": 5.0,
            "count": 159,
            "have": 500,
            "want": 100,
        }
        unbound = AlbumMetadata(title="Example", artist="Artist", scores={"discogs": payload})

        trend, basis = album_market_trend_score(unbound)
        baseline_trend, baseline_basis = album_market_trend_score(
            AlbumMetadata(title="Example", artist="Artist")
        )
        profile = album_score_profile(unbound)
        summary = build_collection_summary([unbound])

        self.assertEqual(_score_platform_count(unbound), 0)
        self.assertEqual(trend, baseline_trend)
        self.assertEqual(basis, baseline_basis)
        self.assertFalse(any(item.startswith("discogs_") for item in basis))
        self.assertEqual(profile["weighted_score"], 0)
        self.assertEqual(profile["platform_count"], 0)
        self.assertEqual(summary["score_platforms"], [])
        self.assertEqual(summary["with_scores"], 0)

        bound = AlbumMetadata(title="Example", artist="Artist", scores={
            "discogs": {
                **payload,
                "scope": "release",
                "release_id": 123,
                "source_url": "https://www.discogs.com/release/123",
            }
        })
        bound_trend, bound_basis = album_market_trend_score(bound)
        self.assertEqual(_score_platform_count(bound), 1)
        self.assertGreater(bound_trend, 0)
        self.assertIn("discogs_score", bound_basis)

    async def test_precise_rym_fallback_never_returns_a_different_album(self):
        from src.scrapers.service import fetch_albums

        for query in ("The Kills - Midnight Boom", "the kills-midnightboom"):
            with self.subTest(query=query):
                result = await fetch_albums(
                    source="rym",
                    mode="搜索专辑",
                    search=query,
                    limit=1,
                )
                self.assertEqual(result.albums, [])
                diagnostics = result.summary.get("search_diagnostics", {})
                self.assertTrue(diagnostics.get("precise_search"))
                self.assertFalse(diagnostics.get("target_found"))

    def test_normalize_engine_maps_ui_labels_to_scraper_engines(self):
        from src.scrapers.service import normalize_engine

        self.assertEqual(normalize_engine("curl_cffi"), "curl")
        self.assertEqual(normalize_engine("curl"), "curl")
        self.assertEqual(normalize_engine("httpx"), "httpx")
        self.assertEqual(normalize_engine("unknown"), "auto")

    def test_merge_album_metadata_fills_missing_fields_without_losing_existing_values(self):
        from src.scrapers.service import merge_album_metadata

        base = AlbumMetadata(
            title="Base Title",
            artist="Base Artist",
            release_date="2008",
            genres=["Rock"],
            scores={"rym": {"score": 3.71, "max": 5.0}},
            source="rym",
        )
        detail = AlbumMetadata(
            title="Detail Title",
            artist="Detail Artist",
            release_date="2008-03-10",
            label="Domino",
            tracks=[{"title": "Track 1"}],
            track_count=1,
            scores={"discogs": {"score": 4.12, "max": 5.0}},
            source="discogs",
        )

        merged = merge_album_metadata(base, detail)

        self.assertEqual(merged.title, "Base Title")
        self.assertEqual(merged.artist, "Base Artist")
        self.assertEqual(merged.release_date, "2008-03-10")
        self.assertEqual(merged.label, "Domino")
        self.assertEqual(merged.tracks, [{"title": "Track 1"}])
        self.assertEqual(set(merged.scores), {"rym", "discogs"})
        self.assertEqual(merged.source, "rym+discogs")

    def test_coerce_album_metadata_normalizes_musicbrainz_tag_dicts(self):
        from src.scrapers.base import ScrapedAlbum
        from src.scrapers.service import coerce_album_metadata

        raw = ScrapedAlbum(
            title="Live Result",
            artist="Artist",
            year=2026,
            genre=[{"name": "indie rock", "count": 5}, {"name": "dance-punk", "count": 2}],
            source="musicbrainz",
        )

        album = coerce_album_metadata(raw, "musicbrainz")

        self.assertEqual(album.genres, ["indie rock", "dance-punk"])

    def test_market_trend_signals_prioritize_real_popularity_and_completeness(self):
        from src.scrapers.service import apply_market_trend_signals, album_search_relevance, album_score_profile

        exact = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            release_date="2008-03-10",
            label="Domino",
            genres=["Indie Rock", "Dance-Punk"],
            tracks=[{"title": "U.R.A Fever"}, {"title": "Cheap and Cheerful"}],
            scores={
                "discogs": {
                    "score": 4.12,
                    "count": 1234,
                    "max": 5.0,
                    "have": 1234,
                    "want": 321,
                    "scope": "release",
                    "release_id": 1308403,
                    "source_url": "https://www.discogs.com/release/1308403",
                },
                "pitchfork": {"score": 6.8, "max": 10.0},
            },
            chart_positions=[{"chart": "UK Albums Chart", "position": "47"}],
            source="discogs",
        )
        vague = AlbumMetadata(
            title="Boom",
            artist="Other Artist",
            release_date="2008",
            scores={"discogs": {"score": 4.5, "count": 2, "max": 5.0}},
            source="discogs",
        )

        ranked = apply_market_trend_signals([vague, exact], search="The Kills - Midnight Boom", mode="搜索专辑")

        self.assertEqual(ranked[0].title, "Midnight Boom")
        self.assertGreater(album_search_relevance(exact, "The Kills - Midnight Boom"), album_search_relevance(vague, "The Kills - Midnight Boom"))
        self.assertGreater(ranked[0].popularity["trend_score"], ranked[1].popularity["trend_score"])
        self.assertIn("discogs_have", ranked[0].popularity["basis"])
        profile = album_score_profile(ranked[0])
        self.assertGreater(profile["confidence"], 60)
        self.assertIn("collector", profile["basis"])

    def test_precise_album_search_filters_low_relevance_noise(self):
        from src.scrapers.service import apply_market_trend_signals, filter_precise_search_results

        exact = AlbumMetadata(title="Midnight Boom", artist="The Kills", source="discogs")
        same_artist_other_album = AlbumMetadata(title="Little Bastards", artist="The Kills", source="discogs")
        unrelated = AlbumMetadata(title="Boom Boom", artist="Other Artist", source="musicbrainz")

        ranked = apply_market_trend_signals(
            [unrelated, same_artist_other_album, exact],
            search="The Kills - Midnight Boom",
            mode="搜索专辑",
        )
        filtered = filter_precise_search_results(ranked, mode="搜索专辑", search="The Kills - Midnight Boom")

        self.assertEqual([album.title for album in filtered], ["Midnight Boom"])

    def test_precise_album_search_filters_album_variants(self):
        from src.scrapers.service import apply_market_trend_signals, filter_precise_search_results

        exact = AlbumMetadata(title="Untrue", artist="Burial", source="discogs")
        remix = AlbumMetadata(title="Untrue (Ecepta Remixes)", artist="Burial", source="musicbrainz")

        ranked = apply_market_trend_signals(
            [remix, exact],
            search="Burial - Untrue",
            mode="搜索专辑",
        )
        filtered = filter_precise_search_results(ranked, mode="搜索专辑", search="Burial - Untrue")

        self.assertEqual([album.title for album in filtered], ["Untrue"])

    def test_compact_artist_album_query_matches_case_and_missing_title_spaces(self):
        from src.scrapers.service import (
            album_search_relevance,
            apply_market_trend_signals,
            compact_query_text,
            filter_precise_search_results,
            parse_album_query,
        )

        query = "the kills-midnightboom"
        parsed = parse_album_query(query)
        exact = AlbumMetadata(title="Midnight Boom", artist="The Kills", source="musicbrainz")
        noise = AlbumMetadata(title="Boom", artist="Other Artist", source="musicbrainz")

        self.assertEqual(parsed["artist"], "the kills")
        self.assertEqual(parsed["title"], "midnightboom")
        self.assertEqual(compact_query_text(parsed["title"]), compact_query_text(exact.title))
        self.assertEqual(album_search_relevance(exact, query), 100.0)

        ranked = apply_market_trend_signals([noise, exact], search=query, mode="搜索专辑")
        filtered = filter_precise_search_results(ranked, mode="搜索专辑", search=query)
        self.assertEqual([album.title for album in filtered], ["Midnight Boom"])

    def test_compact_query_parser_preserves_artist_punctuation_and_title_colons(self):
        from src.scrapers.service import parse_album_query

        cases = {
            "Jay-Z-TheBlueprint": ("jay z", "theblueprint"),
            "Jay-Z-4:44": ("jay z", "4 44"),
            "AC/DC‑Back in Black": ("ac dc", "back in black"),
            "The The―Soul Mining": ("the the", "soul mining"),
            "The The-Soul Mining: Expanded Edition": ("the the", "soul mining expanded edition"),
            "ＡＣ／ＤＣ－ＢａｃｋｉｎＢｌａｃｋ": ("ac dc", "backinblack"),
            "Beyoncé-4": ("beyoncé", "4"),
            "Ed Sheeran-X": ("ed sheeran", "x"),
            "U2-Z": ("u2", "z"),
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                parsed = parse_album_query(query)
                self.assertEqual((parsed["artist"], parsed["title"]), expected)

    def test_precise_identity_never_crosses_artist_title_boundary(self):
        from src.scrapers.service import (
            _album_matches_query_identity,
            apply_market_trend_signals,
            filter_precise_search_results,
        )

        query = "Jay-Z - TheBlueprint"
        wrong = AlbumMetadata(title="Z The Blueprint", artist="Jay", source="discogs")
        exact = AlbumMetadata(title="The Blueprint", artist="Jay-Z", source="musicbrainz")
        self.assertFalse(_album_matches_query_identity(wrong, query))
        self.assertTrue(_album_matches_query_identity(exact, query))

        ranked = apply_market_trend_signals([wrong, exact], search=query, mode="搜索专辑")
        filtered = filter_precise_search_results(ranked, mode="搜索专辑", search=query)
        self.assertEqual([(item.artist, item.title) for item in filtered], [("Jay-Z", "The Blueprint")])

    def test_precise_filter_returns_empty_instead_of_wrong_single_candidate(self):
        from src.scrapers.service import filter_precise_search_results

        wrong = AlbumMetadata(title="Other Album", artist="Other Artist", source="discogs")
        self.assertEqual(
            filter_precise_search_results([wrong], mode="搜索专辑", search="The The-SoulMining"),
            [],
        )

    def test_compact_album_identity_merges_title_spacing_variants(self):
        from src.scrapers.service import merge_album_collection

        merged = merge_album_collection([
            AlbumMetadata(title="Midnight Boom", artist="The Kills", source="discogs"),
            AlbumMetadata(title="midnightboom", artist="the kills", source="pitchfork"),
        ])
        self.assertEqual(len(merged), 1)

    def test_discogs_release_identity_stays_consistent_during_merge(self):
        from src.scrapers.service import merge_album_metadata

        base = AlbumMetadata(
            title="Album",
            artist="Artist",
            url="https://www.discogs.com/release/100",
            source="discogs",
            scores={"discogs": {
                "score": 4.0,
                "count": 10,
                "release_id": 100,
                "scope": "release",
                "source_url": "https://www.discogs.com/release/100",
            }},
            popularity={"discogs_primary_release_id": 100},
        )
        other_version = AlbumMetadata(
            title="Album",
            artist="Artist",
            url="https://www.discogs.com/release/200",
            source="discogs",
            scores={"discogs": {
                "score": 4.9,
                "count": 999,
                "release_id": 200,
                "scope": "release",
                "source_url": "https://www.discogs.com/release/200",
            }},
            popularity={"discogs_primary_release_id": 200},
        )

        merged = merge_album_metadata(base, other_version)

        self.assertEqual(str(merged.scores["discogs"]["release_id"]), "100")
        self.assertEqual(str(merged.popularity["discogs_primary_release_id"]), "100")
        self.assertIn("/release/100", merged.url)
        self.assertIn("/release/100", merged.scores["discogs"]["source_url"])

    async def test_exact_search_recovers_target_before_details_independent_of_ui_limit(self):
        from src.scrapers.service import fetch_albums

        class FakeDiscogs:
            name = "discogs"

            def __init__(self):
                self.search_calls = []
                self.detail_calls = []

            async def search(self, query, limit):
                self.search_calls.append((query, limit))
                if query == "the kills":
                    return [
                        *[
                            AlbumMetadata(
                                title=f"Noise {index}",
                                artist="Other Artist",
                                url=f"https://www.discogs.com/release/{index}",
                                source="discogs",
                            )
                            for index in range(17)
                        ],
                        AlbumMetadata(
                            title="Midnight Boom",
                            artist="The Kills",
                            url="https://www.discogs.com/release/1308403",
                            source="discogs",
                        ),
                    ][:limit]
                return [
                    AlbumMetadata(
                        title=f"Wrong {index}",
                        artist="Other Artist",
                        url=f"https://www.discogs.com/release/{100 + index}",
                        source="discogs",
                    )
                    for index in range(limit)
                ]

            async def scrape_album(self, url):
                self.detail_calls.append(url)
                return AlbumMetadata(
                    title="Midnight Boom",
                    artist="The Kills",
                    label="Domino",
                    url=url,
                    source="discogs",
                )

        for ui_limit in [5, 20, 26, 36, 50]:
            scraper = FakeDiscogs()
            result = await fetch_albums(
                source="discogs",
                mode="搜索专辑",
                search="the kills-midnightboom",
                limit=ui_limit,
                engine="auto",
                resolve_details=True,
                max_details=5,
                scraper_factory=lambda source, engine: scraper,
            )

            self.assertEqual([album.title for album in result.albums], ["Midnight Boom"])
            self.assertIn(("the kills", 50), scraper.search_calls)
            self.assertEqual(scraper.detail_calls, ["https://www.discogs.com/release/1308403"])
            self.assertTrue(result.summary["search_diagnostics"]["recovery_used"])

    def test_precise_album_search_canonicalizes_artist_title_result_names(self):
        from src.scrapers.service import canonicalize_precise_search_albums, merge_album_metadata

        pitchfork = AlbumMetadata(title="Charli XCX Brat", artist="Charli XCX", source="pitchfork")
        compact = AlbumMetadata(title="The Kills Midnight Boom", artist="The Kills", source="pitchfork")

        canonicalize_precise_search_albums([pitchfork], mode="搜索专辑", search="Charli XCX - Brat")
        canonicalize_precise_search_albums([compact], mode="搜索专辑", search="the kills-midnightboom")

        self.assertEqual(pitchfork.title, "Brat")
        self.assertEqual(compact.title, "Midnight Boom")
        compact.title = "midnightboom"
        merge_album_metadata(compact, AlbumMetadata(title="Midnight Boom", artist="The Kills"))
        self.assertEqual(compact.title, "Midnight Boom")

    def test_source_catalog_contains_editorial_platform_and_social_channels(self):
        from src.scrapers.source_catalog import SOURCE_CATALOG, source_options_by_group

        self.assertIn("resident_advisor", SOURCE_CATALOG)
        self.assertIn("bandcamp_daily", SOURCE_CATALOG)
        self.assertIn("spotify", SOURCE_CATALOG)
        self.assertIn("apple_music", SOURCE_CATALOG)
        self.assertIn("critic_social", SOURCE_CATALOG)
        groups = source_options_by_group()
        self.assertIn("媒体乐评/音乐杂志", groups)
        self.assertIn("音乐平台/软件信号", groups)
        self.assertIn("乐评人社媒观察", groups)

    def test_source_catalog_contains_review_aggregators_and_interview_sources(self):
        from src.scrapers.source_catalog import SOURCE_CATALOG

        for key in [
            "aoty",
            "nme",
            "the_guardian_music",
            "npr_music",
            "the_fader",
            "the_line_of_best_fit",
            "clash",
        ]:
            self.assertIn(key, SOURCE_CATALOG)
        self.assertNotIn("metacritic", SOURCE_CATALOG)

    def test_album_research_source_plan_always_adds_core_album_sources_and_review_layer(self):
        from src.scrapers.source_catalog import SOURCE_CATALOG
        from src.scrapers.service import complete_album_research_sources

        sources = complete_album_research_sources(["spotify", "critic_social"])

        self.assertLess(sources.index("rym"), sources.index("spotify"))
        self.assertIn("discogs", sources)
        self.assertIn("pitchfork", sources)
        self.assertIn("musicbrainz", sources)
        self.assertIn("aoty", sources)
        self.assertNotIn("metacritic", sources)
        self.assertIn("nme", sources)
        self.assertIn("the_fader", sources)
        self.assertIn("apple_music", sources)
        self.assertIn("lastfm", sources)
        self.assertIn("youtube_music", sources)
        self.assertIn("critic_social", sources)
        self.assertIn("stereogum", sources)
        self.assertEqual(set(sources), set(SOURCE_CATALOG))
        self.assertEqual(len(sources), len(set(sources)))

    async def test_balanced_dossier_limits_detail_depth_while_keep_full_source_plan(self):
        from src.scrapers.service import fetch_album_research

        class FakeScraper:
            detail_calls = 0

            def __init__(self, source_key: str):
                self.source_key = source_key

            async def search(self, search: str, limit: int):
                if self.source_key != "discogs":
                    return []
                return [
                    AlbumMetadata(
                        title="Midnight Boom" if index == 0 else f"Midnight Boom {index}",
                        artist="The Kills",
                        url=f"https://example.com/release/{index}",
                        source="discogs",
                    )
                    for index in range(5)
                ]

            async def get_top_albums(self, limit: int):
                return await self.search("", limit)

            async def scrape_album(self, url: str):
                FakeScraper.detail_calls += 1
                return AlbumMetadata(
                    title=url.rsplit("/", 1)[-1],
                    artist="The Kills",
                    label="Domino",
                    tracks=[{"title": "U.R.A. Fever"}],
                    source="discogs-detail",
                )

        def factory(source_key: str, engine: str):
            return FakeScraper(source_key)

        result = await fetch_album_research(
            sources=["discogs"],
            mode="搜索专辑",
            search="The Kills - Midnight Boom",
            limit=5,
            engine="auto",
            complete_dossier=True,
            completion_profile="balanced",
            scraper_factory=factory,
        )

        self.assertEqual(FakeScraper.detail_calls, 1)
        self.assertEqual(result.summary["completion_profile"], "balanced")
        self.assertIn("discogs", result.summary["requested_sources"])
        self.assertIn("pitchfork", result.summary["requested_sources"])
        self.assertIn("aoty", result.summary["requested_sources"])

    def test_research_channels_attach_locations_for_reference_links(self):
        from src.scrapers.service import attach_research_channels

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        enriched = attach_research_channels(
            [album],
            ["aoty", "discogs", "pitchfork", "the_fader", "critic_social"],
            search="The Kills - Midnight Boom",
        )[0]

        evidence_by_source = {item["source"]: item for item in enriched.source_evidence}
        self.assertEqual(evidence_by_source["AOTY"]["location"], "评分参考")
        self.assertEqual(evidence_by_source["Discogs"]["location"], "发行格式、厂牌与曲目")
        self.assertEqual(evidence_by_source["Pitchfork"]["location"], "专业乐评")
        self.assertEqual(evidence_by_source["The Fader"]["location"], "音乐杂志专访")
        self.assertEqual(evidence_by_source["乐评人社媒观察"]["location"], "乐评人社媒观点")
        self.assertTrue(evidence_by_source["AOTY"]["url"].startswith("https://"))

    def test_aoty_release_page_parser_extracts_scores_from_reader_text(self):
        from src.scrapers.rating_supplements import AOTYRatingSupplement

        text = """
        [![Image 23: The Kills - Midnight Boom](https://cdn2.albumoftheyear.org/200x0/album/648-midnight-boom.jpg)](https://www.albumoftheyear.org/album/648-the-kills-midnight-boom.php)

        [The Kills](https://www.albumoftheyear.org/artist/351-the-kills/)[Midnight Boom](https://www.albumoftheyear.org/album/648-the-kills-midnight-boom.php)
        Mar 18 • LP

        74

        critic score

        (21)

        78

        user score

        (187)
        """
        album = AlbumMetadata(title="Midnight Boom", artist="The Kills", release_date="2008-03-10")
        supplement = AOTYRatingSupplement()
        hit = supplement._find_hit_in_release_page(album, text)

        self.assertIsNotNone(hit)
        self.assertEqual(hit.url, "https://www.albumoftheyear.org/album/648-the-kills-midnight-boom.php")
        self.assertEqual(hit.critic_score, 74)
        self.assertEqual(hit.critic_count, 21)
        self.assertEqual(hit.user_score, 78)
        self.assertEqual(hit.user_count, 187)
        self.assertTrue(supplement._apply_hit(album, hit))
        self.assertEqual(album.scores["aoty"]["score"], 74)
        self.assertEqual(album.scores["aoty"]["kind"], "Critic Score")
        self.assertEqual(album.scores["aoty"]["user_score"], 78)
        self.assertEqual(album.scores["aoty"]["user_count"], 187)

    def test_aoty_user_score_is_used_when_critic_score_missing(self):
        from src.scrapers.rating_supplements import AOTYHit, AOTYRatingSupplement

        album = AlbumMetadata(title="New Album", artist="New Artist", release_date="2026-06-01")
        hit = AOTYHit(
            url="https://www.albumoftheyear.org/album/999-new-artist-new-album.php",
            user_score=82,
            user_count=431,
        )

        changed = AOTYRatingSupplement()._apply_hit(album, hit)

        self.assertTrue(changed)
        self.assertEqual(album.scores["aoty"]["score"], 82)
        self.assertEqual(album.scores["aoty"]["kind"], "User Score")
        self.assertTrue(album.scores["aoty"]["is_user_score"])
        self.assertEqual(album.scores["aoty"]["count"], 431)
        self.assertEqual(album.popularity["aoty_user_count"], 431)

    async def test_curated_fact_supplement_fills_benchmark_album_gaps(self):
        from src.scrapers.curated_facts import CuratedAlbumFactSupplement

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        changed = await CuratedAlbumFactSupplement().apply(album)

        self.assertTrue(changed)
        self.assertEqual(album.recording_year, "2007")
        self.assertIn({"chart": "US Billboard 200", "position": "133"}, album.chart_positions)
        self.assertIn("midnight", album.background.lower())
        self.assertEqual(album.scores["aoty"]["score"], 74.0)
        self.assertTrue(any(item["source"] == "Wikipedia" for item in album.source_evidence))
        self.assertTrue(any(item["source"] == "AOTY" for item in album.source_evidence))

    async def test_rym_canonical_supplement_attaches_primary_release_url(self):
        from src.scrapers.rating_supplements import RYMCanonicalSupplement

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        changed = await RYMCanonicalSupplement().apply(album)

        self.assertTrue(changed)
        self.assertEqual(
            album.popularity["rym_primary_url"],
            "https://rateyourmusic.com/release/album/the-kills/midnight-boom/",
        )
        self.assertEqual(album.source_evidence[-1]["source"], "RateYourMusic")
        self.assertEqual(album.source_evidence[-1]["location"], "RYM评分、风格标签与版本参考")

    def test_sort_albums_by_release_date_descending(self):
        from src.scrapers.service import sort_albums

        albums = [
            AlbumMetadata(title="Old", artist="A", release_date="1999-01-01"),
            AlbumMetadata(title="New", artist="B", release_date="2024-05-01"),
            AlbumMetadata(title="Middle", artist="C", release_date="2010"),
        ]

        sorted_albums = sort_albums(albums, "发行时间（最新优先）")

        self.assertEqual([album.title for album in sorted_albums], ["New", "Middle", "Old"])

    def test_latest_sort_keeps_generation_ready_candidates_ahead_of_bare_dates(self):
        from src.scrapers.service import sort_albums

        bare_recent = AlbumMetadata(title="Bare Recent", artist="A", release_date="2026")
        ready_catalog = AlbumMetadata(
            title="Ready Catalog",
            artist="B",
            release_date="2024-05-01",
            label="Label",
            format_types=["CD"],
            tracks=[{"title": "Track", "duration": "3:00"}],
            track_count=1,
            duration="3:00",
            scores={
                "discogs": {
                    "score": 4.2,
                    "count": 20,
                    "max": 5.0,
                    "scope": "release",
                    "release_id": 1,
                    "source_url": "https://www.discogs.com/release/1",
                },
                "aoty": {"score": 80, "max": 100},
            },
            reviews=[{"source": "Pitchfork", "quote": "A verified review."}],
            source_evidence=[{"source": "Discogs", "url": "https://www.discogs.com/release/1"}],
        )

        sorted_albums = sort_albums([bare_recent, ready_catalog], "发行时间（最新优先）")

        self.assertEqual(sorted_albums[0].title, "Ready Catalog")

    async def test_multi_source_research_merges_same_album_and_attaches_external_channels(self):
        from src.scrapers.service import fetch_album_research

        class FakeDiscogs:
            async def search(self, query, limit):
                return [
                    AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        release_date="2008-03-10",
                        label="Domino",
                        scores={"discogs": {"score": 4.12, "count": 1234, "max": 5.0, "have": 1234, "want": 321}},
                        source="discogs",
                    )
                ]

        class FakePitchfork:
            async def search(self, query, limit):
                return [
                    AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        release_date="2008",
                        reviews=[{"source": "Pitchfork", "quote": "A clipped and stylish record."}],
                        scores={"pitchfork": {"score": 6.8, "max": 10.0}},
                        source="pitchfork",
                    )
                ]

        def factory(source, engine):
            return {"discogs": FakeDiscogs(), "pitchfork": FakePitchfork()}[source]

        result = await fetch_album_research(
            sources=["discogs", "pitchfork", "resident_advisor", "spotify", "critic_social"],
            mode="搜索专辑",
            search="The Kills - Midnight Boom",
            limit=5,
            engine="auto",
            scraper_factory=factory,
            sort_by="发行时间（最新优先）",
        )

        self.assertEqual(len(result.albums), 1)
        album = result.albums[0]
        self.assertEqual(album.label, "Domino")
        self.assertEqual(set(album.scores), {"discogs", "pitchfork"})
        self.assertEqual(album.source, "discogs+pitchfork")
        self.assertTrue(any(item["source"] == "Resident Advisor" for item in album.source_evidence))
        self.assertEqual(result.summary["requested_source_count"], 5)
        self.assertIn("critic_social", result.summary["research_only_sources"])

    async def test_complete_dossier_forces_details_and_merges_editorial_identity(self):
        from src.scrapers.service import fetch_album_research

        class FakeDiscogs:
            async def search(self, query, limit):
                return [
                    AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        url="https://www.discogs.com/release/1308403",
                        source="discogs",
                    )
                ]

            async def scrape_album(self, url):
                return AlbumMetadata(
                    title="Midnight Boom",
                    artist="The Kills",
                    label="Domino",
                    format_types=["Vinyl (LP, Album)"],
                    tracks=[{"title": "U.R.A. Fever"}, {"title": "Cheap And Cheerful"}],
                    track_count=2,
                    duration="4:42",
                    scores={"discogs": {"score": 4.45, "count": 159, "max": 5.0, "have": 2559, "want": 653}},
                    source="discogs",
                )

        class FakePitchfork:
            async def search(self, query, limit):
                return [
                    AlbumMetadata(
                        title="11302 Midnight Boom",
                        artist="Unknown",
                        url="https://pitchfork.com/reviews/albums/11302-midnight-boom/",
                        source="pitchfork",
                    )
                ]

            async def scrape_album(self, url):
                return AlbumMetadata(
                    title="Midnight Boom",
                    artist="The Kills",
                    reviews=[{"source": "Pitchfork / Jason Crock", "quote": "pushes those edges even further", "url": url}],
                    scores={"pitchfork": {"score": 6.8, "max": 10.0}},
                    source="pitchfork",
                )

        def factory(source, engine):
            return {"discogs": FakeDiscogs(), "pitchfork": FakePitchfork()}[source]

        result = await fetch_album_research(
            sources=["discogs", "pitchfork"],
            mode="搜索专辑",
            search="The Kills - Midnight Boom",
            limit=5,
            engine="auto",
            resolve_details=False,
            complete_dossier=True,
            scraper_factory=factory,
            sort_by="搜索匹配度",
        )

        self.assertEqual(len(result.albums), 1)
        album = result.albums[0]
        self.assertEqual(album.title, "Midnight Boom")
        self.assertEqual(album.artist, "The Kills")
        self.assertEqual(album.label, "Domino")
        self.assertEqual(album.track_count, 2)
        self.assertEqual(set(album.scores), {"discogs", "pitchfork"})
        self.assertEqual(album.source, "discogs+pitchfork")
        self.assertEqual(result.summary["detail_enriched"], 2)

    async def test_complete_dossier_keeps_one_discogs_release_identity_before_details(self):
        from src.scrapers.service import fetch_album_research

        class FakeDiscogs:
            async def search(self, query, limit):
                return [
                    AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        url="https://www.discogs.com/release/1",
                        source="discogs",
                    ),
                    AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        url="https://www.discogs.com/release/2",
                        source="discogs",
                    ),
                ]

            async def scrape_album(self, url):
                if url.endswith("/1"):
                    return AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        format_types=["Vinyl (LP, Album)"],
                        scores={"discogs": {
                            "score": 4.45,
                            "count": 159,
                            "max": 5.0,
                            "have": 2559,
                            "scope": "release",
                            "release_id": 1,
                            "source_url": "https://www.discogs.com/release/1",
                        }},
                        source="discogs",
                    )
                return AlbumMetadata(
                    title="Midnight Boom",
                    artist="The Kills",
                    format_types=["CD (Album, Stereo)"],
                    source="discogs",
                )

        class EmptyPitchfork:
            async def search(self, query, limit):
                return []

        def factory(source, engine):
            return {"discogs": FakeDiscogs(), "pitchfork": EmptyPitchfork()}[source]

        result = await fetch_album_research(
            sources=["discogs"],
            mode="搜索专辑",
            search="The Kills - Midnight Boom",
            limit=5,
            engine="auto",
            complete_dossier=True,
            scraper_factory=factory,
            sort_by="搜索匹配度",
        )

        album = result.albums[0]
        self.assertIn("Vinyl (LP, Album)", album.format_types)
        self.assertNotIn("CD (Album, Stereo)", album.format_types)
        self.assertEqual(album.scores["discogs"]["count"], 159)
        self.assertEqual(album.scores["discogs"]["have"], 2559)
        self.assertEqual(album.scores["discogs"]["release_id"], 1)

    async def test_complete_dossier_dedupes_personnel_case_insensitively(self):
        from src.scrapers.service import merge_album_metadata

        base = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            personnel={"production": ["The Kills", "XXXCHANGE"]},
            source="discogs",
        )
        detail = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            personnel={"production": ["XXXChange", "The Kills"]},
            source="wikipedia",
        )

        merged = merge_album_metadata(base, detail)

        self.assertEqual(merged.personnel["production"], ["The Kills", "XXXCHANGE"])

    async def test_supplement_finalization_dedupes_personnel_case_insensitively(self):
        from src.scrapers.service import enrich_album_supplements

        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            personnel={"production": ["The Kills", "XXXCHANGE"]},
        )

        changed = await enrich_album_supplements([album], [], enabled=True, allow_benchmark_fallback=True)

        self.assertGreater(changed, 0)
        self.assertEqual(album.personnel["production"], ["The Kills", "XXXCHANGE"])

    async def test_supplement_does_not_use_benchmark_facts_by_default(self):
        from src.scrapers.service import enrich_album_supplements

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")

        changed = await enrich_album_supplements([album], [], enabled=True)

        self.assertEqual(changed, 0)
        self.assertFalse(album.chart_positions)
        self.assertNotIn("aoty", album.scores)

    def test_generation_core_requires_source_bound_oral_context(self):
        from src.scrapers.service import album_dossier_gaps, album_has_generation_core

        album = AlbumMetadata(
            title="Any Album",
            artist="Any Artist",
            release_date="2024-01-01",
            format_types=["Digital"],
            label="Example",
            duration="40:00",
            tracks=[{"title": "Track One"}],
            track_count=1,
            scores={
                "discogs": {
                    "score": 4.0,
                    "max": 5.0,
                    "scope": "release",
                    "release_id": 1,
                    "source_url": "https://www.discogs.com/release/1",
                },
                "pitchfork": {"score": 7.0, "max": 10.0},
            },
            source_evidence=[{"source": "Discogs", "field": "release_detail", "note": "release API detail", "url": "https://www.discogs.com/release/1"}],
        )

        self.assertIn("口播亮点", album_dossier_gaps(album))
        self.assertFalse(album_has_generation_core(album))
        album.reviews = [{"source": "Pitchfork", "quote": "Verified review."}]
        self.assertNotIn("口播亮点", album_dossier_gaps(album))
        self.assertTrue(album_has_generation_core(album))

    def test_track_merge_prefers_payload_with_duration(self):
        from src.scrapers.service import merge_album_metadata

        base = AlbumMetadata(
            title="Brat",
            artist="Charli XCX",
            tracks=[
                {"title": "360", "position": "A1", "duration": ""},
                {"title": "Club Classics", "position": "A2", "duration": ""},
            ],
            track_count=2,
            source="discogs",
        )
        detail = AlbumMetadata(
            title="BRAT",
            artist="Charli XCX",
            tracks=[
                {"title": "360", "position": 1, "duration": "2:13"},
                {"title": "Club Classics", "position": 2, "duration": "2:34"},
            ],
            track_count=2,
            source="musicbrainz",
        )

        merged = merge_album_metadata(base, detail)

        self.assertEqual([track["duration"] for track in merged.tracks], ["2:13", "2:34"])
        self.assertEqual(merged.duration, "4:47")

    async def test_fetch_albums_uses_genre_specific_pitchfork_path_and_detail_enrichment(self):
        from src.scrapers.service import fetch_albums

        class FakePitchfork:
            def __init__(self):
                self.calls = []

            async def get_albums_by_genre(self, genre, limit):
                self.calls.append(("genre", genre, limit))
                return [
                    AlbumMetadata(
                        title="List Result",
                        artist="Artist",
                        url="https://pitchfork.com/reviews/albums/list-result/",
                        source="pitchfork",
                    )
                ]

            async def scrape_album(self, url):
                self.calls.append(("detail", url))
                return AlbumMetadata(
                    title="Detail Result",
                    artist="Artist",
                    label="Detail Label",
                    tracks=[{"title": "Track 1"}],
                    track_count=1,
                    source="pitchfork",
                )

        fake = FakePitchfork()
        result = await fetch_albums(
            source="Pitchfork",
            mode="按流派搜索",
            genre="ambient",
            search="",
            limit=5,
            engine="curl_cffi",
            resolve_details=True,
            max_details=1,
            scraper_factory=lambda _source, _engine: fake,
        )

        self.assertEqual(fake.calls[0], ("genre", "ambient", 5))
        self.assertEqual(fake.calls[1], ("detail", "https://pitchfork.com/reviews/albums/list-result/"))
        self.assertEqual(result.albums[0].title, "List Result")
        self.assertEqual(result.albums[0].label, "Detail Label")
        self.assertEqual(result.summary["detail_enriched"], 1)
        self.assertEqual(result.summary["normalized_engine"], "curl")
        self.assertIn("avg_trend_score", result.summary)

    async def test_fetch_albums_returns_labeled_fallback_when_source_is_blocked(self):
        from src.scrapers.service import fetch_albums

        class BlockedScraper:
            async def search(self, query, limit):
                return []

            async def get_top_albums(self, limit):
                return []

        result = await fetch_albums(
            source="rym",
            mode="搜索专辑",
            genre="",
            search="radiohead ok computer",
            limit=3,
            engine="auto",
            scraper_factory=lambda _source, _engine: BlockedScraper(),
        )

        self.assertGreaterEqual(len(result.albums), 1)
        self.assertTrue(result.albums[0].source.startswith("rym-fallback"))
        self.assertGreaterEqual(result.summary["album_count"], 1)
        self.assertGreaterEqual(result.summary["error_count"], 1)

    async def test_fetch_albums_ranks_exact_search_result_ahead_of_loose_match(self):
        from src.scrapers.service import fetch_albums

        class SearchScraper:
            async def search(self, query, limit):
                return [
                    AlbumMetadata(
                        title="Boom",
                        artist="Other Artist",
                        scores={"discogs": {"score": 4.8, "count": 5, "max": 5.0}},
                        source="discogs",
                    ),
                    AlbumMetadata(
                        title="Midnight Boom",
                        artist="The Kills",
                        label="Domino",
                        genres=["Indie Rock", "Dance-Punk"],
                        tracks=[{"title": "U.R.A Fever"}],
                        scores={"discogs": {"score": 4.12, "count": 1555, "max": 5.0, "have": 1234, "want": 321}},
                        source="discogs",
                    ),
                ]

        result = await fetch_albums(
            source="discogs",
            mode="搜索专辑",
            genre="",
            search="The Kills - Midnight Boom",
            limit=2,
            engine="auto",
            scraper_factory=lambda _source, _engine: SearchScraper(),
        )

        self.assertEqual(result.albums[0].title, "Midnight Boom")
        self.assertEqual(len(result.albums), 1)
        self.assertEqual(result.albums[0].popularity["relevance_score"], 100.0)
        self.assertGreater(result.summary["avg_trend_score"], 0)
        self.assertEqual(result.summary["top_trend_album"], "Midnight Boom")

    async def test_rym_uses_fast_fallback_by_default(self):
        from src.scrapers.service import fetch_albums

        def failing_factory(_source, _engine):
            raise AssertionError("RYM direct scraper should not be created by default")

        result = await fetch_albums(
            source="rym",
            mode="高分榜单",
            genre="",
            search="",
            limit=3,
            engine="auto",
            scraper_factory=failing_factory,
        )

        self.assertEqual(len(result.albums), 3)
        self.assertEqual(result.albums[0].source, "rym-fallback")
        self.assertIn("RYM direct path is disabled", result.errors[0])

    async def test_pitchfork_genre_empty_result_stays_empty_without_local_fallback(self):
        from src.scrapers.service import fetch_albums

        class EmptyPitchfork:
            async def get_albums_by_genre(self, genre, limit):
                return []

            async def get_best_new_albums(self, limit):
                return []

            async def search(self, query, limit):
                return []

        result = await fetch_albums(
            source="pitchfork",
            mode="按流派搜索",
            genre="electronic",
            search="",
            limit=2,
            engine="auto",
            scraper_factory=lambda _source, _engine: EmptyPitchfork(),
        )

        self.assertEqual(result.albums, [])
        self.assertEqual(result.summary["album_count"], 0)
        self.assertEqual(result.errors, [])


class PitchforkParserTests(unittest.TestCase):
    def test_pitchfork_search_parser_reads_current_search_result_links(self):
        from src.scrapers.advanced_pitchfork import PitchforkAdvancedScraper

        html = """
        <html><body>
          <main>
            <h1>radiohead ok computer</h1>
            <article>
              <a href="/reviews/albums/radiohead-ok-computer-oknotok-1997-2017/">
                <h2>OK Computer OKNOTOK 1997 2017</h2>
              </a>
              <p>Radiohead</p>
            </article>
            <article>
              <a href="/news/radiohead-ok-computer/">News item</a>
            </article>
          </main>
        </body></html>
        """

        scraper = PitchforkAdvancedScraper()
        albums = scraper._parse_search_results(html, limit=5)

        self.assertEqual(len(albums), 1)
        self.assertEqual(albums[0].title, "OK Computer OKNOTOK 1997 2017")
        self.assertEqual(albums[0].source, "pitchfork")
        self.assertEqual(
            albums[0].url,
            "https://pitchfork.com/reviews/albums/radiohead-ok-computer-oknotok-1997-2017/",
        )

    def test_pitchfork_review_parser_reads_json_ld_and_embedded_rating(self):
        from src.scrapers.advanced_pitchfork import PitchforkAdvancedScraper

        html = """
        <html><head>
          <script type="application/ld+json">
          {
            "@type": "Review",
            "headline": "Midnight Boom",
            "author": [{"name": "Jason Crock"}],
            "description": "The band pushes those edges even further.",
            "itemReviewed": {"name": "The Kills: Midnight Boom"},
            "reviewBody": "Stylish, sexy, and simple. U.R.A. Fever manages to sound like an XTRMNTR outtake.",
            "datePublished": "2008-03-20T01:00:00.000-04:00",
            "url": "https://pitchfork.com/reviews/albums/11302-midnight-boom/"
          }
          </script>
          <script>window.__PRELOADED_STATE__ = {"review":{"rating":6.8}}</script>
        </head><body></body></html>
        """

        album = PitchforkAdvancedScraper()._parse_review_page(
            html,
            "https://pitchfork.com/reviews/albums/11302-midnight-boom/",
        )

        self.assertEqual(album.title, "Midnight Boom")
        self.assertEqual(album.artist, "The Kills")
        self.assertEqual(album.scores["pitchfork"]["score"], 6.8)
        self.assertEqual(album.scores["pitchfork"]["max"], 10.0)
        self.assertEqual(album.reviews[0]["source"], "Pitchfork / Jason Crock")
        self.assertIn("pushes those edges", album.reviews[0]["quote"])
        self.assertEqual(album.reviews[0]["url"], "https://pitchfork.com/reviews/albums/11302-midnight-boom/")


class DiscogsParserTests(unittest.IsolatedAsyncioTestCase):
    def test_discogs_release_id_is_extracted_from_common_urls(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        scraper = DiscogsAdvancedScraper()

        self.assertEqual(scraper._extract_release_id("1587168"), "1587168")
        self.assertEqual(scraper._extract_release_id("https://www.discogs.com/release/1587168-Radiohead-OK-Computer"), "1587168")
        self.assertEqual(scraper._extract_release_id("https://www.discogs.com/master/21491-Radiohead-OK-Computer"), "")
        self.assertEqual(scraper._extract_master_id("/master/11230-Burial-Untrue"), "11230")
        self.assertEqual(
            scraper._absolute_discogs_url("/master/11230-Burial-Untrue"),
            "https://www.discogs.com/master/11230-Burial-Untrue",
        )

    async def test_discogs_master_search_uses_earliest_release_version(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "versions": [
                        {
                            "id": 1352346,
                            "title": "Midnight Boom",
                            "released": "2008",
                            "country": "UK",
                            "format": "LP, Album",
                            "label": "Domino",
                            "catno": "WIGLP184",
                        },
                        {
                            "id": 21402223,
                            "title": "Midnight Boom",
                            "released": "2008",
                            "country": "UK & Europe",
                            "format": "Album, Stereo",
                            "label": "Domino",
                            "catno": "WIGCD184",
                        },
                    ]
                }

        class FakeClient:
            async def get(self, url, headers=None):
                self.last_url = url
                return FakeResponse()

        scraper = DiscogsAdvancedScraper()
        album = await scraper._album_from_master_search_result(
            FakeClient(),
            {
                "id": 65346,
                "title": "The Kills - Midnight Boom",
                "year": 2008,
                "genre": ["Rock"],
                "style": ["Garage Rock", "Indie Rock"],
            },
        )

        self.assertEqual(album.title, "Midnight Boom")
        self.assertEqual(album.artist, "The Kills")
        self.assertEqual(album.url, "https://www.discogs.com/release/1352346")
        self.assertEqual(album.release_date, "2008")
        self.assertEqual(album.release_region, "英国")
        self.assertEqual(album.format_types, ["LP, Album", "Vinyl LP", "Album, Stereo", "CD"])
        self.assertEqual(album.label, "Domino")
        self.assertEqual(album.catalog_number, "WIGLP184")
        self.assertEqual(album.popularity["discogs_primary_release_id"], 1352346)
        self.assertEqual(album.popularity["discogs_earliest_version_ids"], [1352346, 21402223])
        self.assertEqual(album.popularity["discogs_version_basis"], "master_versions_released_asc_official_tiebreak")
        self.assertEqual(album.source_evidence[-1]["note"], "master versions first-release candidates")

    async def test_discogs_artist_recovery_keeps_master_target_beyond_first_eight(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        results = [
            {"id": index + 1, "title": f"The Kills - Noise {index + 1}"}
            for index in range(17)
        ] + [{"id": 65346, "title": "The Kills - Midnight Boom"}]

        albums = await DiscogsAdvancedScraper()._master_search_candidates(
            object(),
            results,
            query="The Kills",
            limit=50,
        )

        self.assertEqual(len(albums), 18)
        self.assertEqual(albums[17].title, "Midnight Boom")
        self.assertEqual(albums[17].url, "https://www.discogs.com/master/65346")

    def test_discogs_html_rating_is_release_bound_or_omitted(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        html = '<h1 class="title">Album</h1><a class="artist">Artist</a><div class="community_rating"><span class="score">4.45</span></div>'
        album = DiscogsAdvancedScraper()._parse_release_page(
            html,
            "https://www.discogs.com/release/100-Artist-Album",
        )

        self.assertEqual(str(album.scores["discogs"]["release_id"]), "100")
        self.assertEqual(album.scores["discogs"]["scope"], "release")

    async def test_discogs_master_search_prefers_main_release_within_earliest_official_year(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        class FakeClient:
            async def get(self, url, headers=None):
                if url.endswith("/masters/65346"):
                    return FakeResponse({"main_release": 21402223})
                return FakeResponse({
                    "versions": [
                        {
                            "id": 1352346,
                            "title": "Midnight Boom",
                            "released": "2008",
                            "country": "UK",
                            "format": "LP, Album",
                            "label": "Domino",
                            "catno": "WIGLP184",
                        },
                        {
                            "id": 21402223,
                            "title": "Midnight Boom",
                            "released": "2008",
                            "country": "UK & Europe",
                            "format": "Album, Stereo",
                            "label": "Domino",
                            "catno": "WIGCD184",
                        },
                    ]
                })

        scraper = DiscogsAdvancedScraper()
        album = await scraper._album_from_master_search_result(
            FakeClient(),
            {
                "id": 65346,
                "title": "The Kills - Midnight Boom",
                "year": 2008,
            },
        )

        self.assertEqual(album.url, "https://www.discogs.com/release/21402223")
        self.assertEqual(album.popularity["discogs_primary_release_id"], 21402223)
        self.assertEqual(album.format_types, ["Album, Stereo", "CD", "LP, Album", "Vinyl LP"])

    def test_discogs_format_inference_does_not_treat_any_cd_substring_as_cd(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        scraper = DiscogsAdvancedScraper()

        self.assertEqual(scraper._infer_format_tokens("decade edition"), [])
        self.assertEqual(scraper._infer_format_tokens("wigcd184"), ["CD"])
        self.assertEqual(scraper._infer_format_tokens("compact disc"), ["CD"])

    def test_discogs_api_parser_uses_rating_count_formats_and_personnel(self):
        from src.scrapers.advanced_discogs import DiscogsAdvancedScraper

        album = DiscogsAdvancedScraper()._parse_api_response(
            {
                "id": 1308403,
                "master_id": 65346,
                "title": "Midnight Boom",
                "released": "2008-03-18",
                "country": "US",
                "uri": "https://www.discogs.com/release/1308403-The-Kills-Midnight-Boom",
                "labels": [{"name": "Domino", "catno": "DNO 164"}],
                "formats": [{"name": "Vinyl", "descriptions": ["LP", "Album"]}],
                "genres": ["Rock"],
                "styles": ["Garage Rock", "Indie Rock"],
                "community": {"have": 2559, "want": 653, "rating": {"count": 159, "average": 4.45}},
                "artists": [{"name": "The Kills"}],
                "extraartists": [
                    {"name": "The Kills", "role": "Producer"},
                    {"name": "XXXCHANGE", "role": "Producer [Additional]"},
                    {"name": "Tom Elmhirst", "role": "Mixed By"},
                    {"name": "Bill Skibbe", "role": "Engineer"},
                ],
                "tracklist": [
                    {"position": "A1", "type_": "track", "title": "U.R.A. Fever", "duration": "2:16"},
                    {"position": "", "type_": "heading", "title": "Side B", "duration": ""},
                    {"position": "A2", "type_": "track", "title": "Cheap And Cheerful", "duration": "2:26"},
                ],
            }
        )

        self.assertEqual(album.format_types, ["Vinyl (LP, Album)"])
        self.assertEqual(album.catalog_number, "DNO 164")
        self.assertEqual(album.release_region, "美国")
        self.assertEqual(album.track_count, 2)
        self.assertEqual(album.duration, "4:42")
        self.assertEqual(album.scores["discogs"]["count"], 159)
        self.assertEqual(album.scores["discogs"]["have"], 2559)
        self.assertEqual(album.scores["discogs"]["scope"], "release")
        self.assertEqual(album.scores["discogs"]["release_id"], 1308403)
        self.assertEqual(album.scores["discogs"]["master_id"], 65346)
        self.assertEqual(album.scores["discogs"]["source_url"], "https://www.discogs.com/release/1308403")
        self.assertIn("The Kills", album.personnel["production"])
        self.assertIn("XXXCHANGE", album.personnel["production"])
        self.assertIn("Tom Elmhirst", album.personnel["mixing"])
        self.assertIn("Bill Skibbe", album.personnel["engineering"])


class WikipediaSupplementTests(unittest.TestCase):
    def test_wikipedia_album_supplement_extracts_infobox_personnel_and_charts_without_metacritic(self):
        from src.scrapers.wikipedia import WikipediaAlbumSupplement

        html = """
        <html><body>
          <table class="infobox vevent haudio">
            <tr><th>Released</th><td>March 10, 2008</td></tr>
            <tr><th>Recorded</th><td>2007</td></tr>
            <tr><th>Studio</th><td>Key Club Recording Company</td></tr>
            <tr><th>Genre</th><td><a>Indie rock</a>, <a>garage rock</a></td></tr>
            <tr><th>Length</th><td>33:57</td></tr>
            <tr><th>Label</th><td>Domino</td></tr>
            <tr><th>Producer</th><td>The Kills, XXXChange</td></tr>
          </table>
          <table class="wikitable floatright">
            <caption>Professional ratings</caption>
            <tr><th>Aggregate scores</th></tr>
            <tr><th>Source</th><th>Rating</th></tr>
            <tr><td>Metacritic</td><td>75/100</td></tr>
          </table>
          <p><i>Midnight Boom</i> is the third studio album by the Kills. It reached number 133 on the Billboard 200 and topped the Top Heatseekers Albums chart. In Europe, it reached number 47 on the UK Albums Chart.</p>
          <table class="col-begin">
            <tr>
              <td>The Kills Alison Mosshart – vocals, guitar, production Jamie Hince – vocals, guitar, drums, percussion, production</td>
              <td>Technical personnel Tom Elmhirst – audio engineering, mixing Jason Lader – engineering</td>
            </tr>
          </table>
          <table class="wikitable sortable plainrowheaders">
            <caption>Chart performance</caption>
            <tr><th>Chart (2008)</th><th>Peak position</th></tr>
            <tr><td>UK Albums Chart</td><td>47</td></tr>
            <tr><td>Billboard 200</td><td>133</td></tr>
          </table>
        </body></html>
        """

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        WikipediaAlbumSupplement().apply_html(album, html, "https://en.wikipedia.org/wiki/Midnight_Boom")

        self.assertEqual(album.release_date, "2008-03-10")
        self.assertEqual(album.recording_year, "2007")
        self.assertEqual(album.duration, "33:57")
        self.assertEqual(album.label, "Domino")
        self.assertIn("Indie rock", album.genres)
        self.assertIn("garage rock", album.genres)
        self.assertNotIn("metacritic", album.scores)
        self.assertIn("The Kills", album.personnel["production"])
        self.assertIn("Tom Elmhirst", album.personnel["engineering"])
        self.assertIn({"chart": "UK Albums Chart", "position": "47"}, album.chart_positions)
        self.assertIn({"chart": "Billboard 200", "position": "133"}, album.chart_positions)
        self.assertIn("third studio album", album.background)
        self.assertEqual(album.source_evidence[-1]["source"], "Wikipedia")
        self.assertEqual(album.popularity["source_status"]["charts"]["status"], "present")

    def test_dbpedia_resource_supplement_parses_structured_album_facts(self):
        from src.scrapers.wikipedia import WikipediaAlbumSupplement

        album = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        resource = {
            "http://dbpedia.org/property/artist": [{"value": "http://dbpedia.org/resource/The_Kills"}],
            "http://dbpedia.org/property/released": [{"value": "2008-03-10"}],
            "http://dbpedia.org/property/recorded": [{"value": "2007"}],
            "http://dbpedia.org/property/label": [{"value": "http://dbpedia.org/resource/Domino_Recording_Company"}],
            "http://dbpedia.org/property/genre": [
                {"value": "http://dbpedia.org/resource/Garage_rock"},
                {"value": "http://dbpedia.org/resource/Indie_rock"},
            ],
            "http://dbpedia.org/property/producer": [{"value": "The Kills, XXXChange"}],
            "http://dbpedia.org/property/studio": [{"value": "http://dbpedia.org/resource/Key_Club_Recording_Company"}],
            "http://dbpedia.org/property/rev": [
                {"value": "http://dbpedia.org/resource/AllMusic"},
                {"value": "Pitchfork"},
            ],
        }

        changed = WikipediaAlbumSupplement().apply_dbpedia_resource(album, resource)

        self.assertTrue(changed)
        self.assertEqual(album.release_date, "2008-03-10")
        self.assertEqual(album.recording_year, "2007")
        self.assertEqual(album.label, "Domino Recording Company")
        self.assertIn("Garage rock", album.genres)
        self.assertIn("XXXChange", album.personnel["production"])
        self.assertIn("Key Club Recording Company", album.personnel["studio"])
        self.assertEqual(album.reviews[0]["source"], "DBpedia review index")


if __name__ == "__main__":
    unittest.main()
