import unittest
from unittest.mock import patch

from src.scrapers.advanced_base import AlbumMetadata
from src.scrapers.elite_scraper import ElitePodcastScriptGenerator
from src.generator.podcast_ready import (
    podcast_brief_defects,
    podcast_missing_fields,
    podcast_ready_report,
    prepare_album_for_podcast_generation,
)
from src.generator.script_builder import generate_topic_script, validate_script_against_album


class EliteScriptGenerationTests(unittest.TestCase):
    def test_unbound_discogs_score_does_not_satisfy_podcast_readiness(self):
        album = AlbumMetadata(
            title="Example",
            artist="Artist",
            scores={
                "discogs": {"score": 4.45, "max": 5.0, "count": 159},
                "pitchfork": {"score": 7.2, "max": 10.0},
            },
        )

        self.assertIn("评分参考", podcast_missing_fields(album))
        self.assertEqual(podcast_ready_report(album)["score_platforms"], ["pitchfork"])

        invalid = AlbumMetadata(
            title="Example",
            artist="Artist",
            scores={
                "rym": {"score": "N/A", "max": 5},
                "aoty": {"score": "unknown", "max": 100},
            },
        )
        self.assertIn("评分参考", podcast_missing_fields(invalid))
        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(invalid)
        self.assertNotIn("N/A", brief)
        self.assertNotIn("unknown", brief)

    def test_script_generates_deep_thinking_without_placeholders(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            album_type="Studio Album",
            release_date="2008-03-10",
            release_region="英国",
            label="Domino Recording Company",
            genres=["独立摇滚", "Garage Rock", "Dance-Punk"],
            duration="33:57",
            track_count=12,
            tracks=[
                {"title": "U.R.A Fever", "duration": "2:16", "note": "鼓机先定下短促拍点。"},
                {"title": "Cheap and Cheerful", "duration": "2:26", "note": "副歌用重复句收紧钩子。"},
                {"title": "Sour Cherry", "duration": "3:07", "note": "人声停顿改变段落弹性。"},
                {"title": "Black Balloon", "duration": "3:47"},
            ],
            scores={
                "rym": {"score": 3.44, "count": 2344, "max": 5.0},
                "discogs": {"score": 4.04, "count": 176, "max": 5.0},
                "pitchfork": {"score": 6.8, "max": 10.0},
            },
            chart_positions=[
                {"chart": "Billboard 200", "position": "133"},
                {"chart": "UK Albums Chart", "position": "47"},
            ],
            background="标题取自乐队午夜到凌晨六点的创作高峰。该作标志着乐队从早期极简噪音蓝调转向更具节奏感与舞曲元素的声音实验。",
            personnel={
                "production": ["The Kills", "XXXChange"],
                "engineering": ["Tom Elmhirst", "Jason Lader"],
            },
            reviews=[
                {"source": "AllMusic", "quote": "最一致、最具创造力的作品。"},
                {"source": "Pitchfork", "quote": "强调其冰冷的时尚感。"},
            ],
        )

        script = ElitePodcastScriptGenerator().generate_script_format(album)

        blocked_fragments = [
            "[focus on",
            "待补充",
            "在此添加",
            "你的个人感受",
            "开场白：",
            "总结本期内容",
        ]
        for fragment in blocked_fragments:
            self.assertNotIn(fragment, script)

        self.assertIn("声音组织", script)
        self.assertIn("曲目推进", script)
        self.assertIn("Cheap and Cheerful", script)
        self.assertIn("午夜到凌晨六点", script)
        self.assertIn("The Kills 与 XXXChange", script)
        self.assertIn("Billboard 200 第133位", script)

    def test_notes_highlight_uses_generated_commentary_when_background_missing(self):
        album = AlbumMetadata(
            title="Untrue",
            artist="Burial",
            genres=["Electronic", "Future Garage"],
            tracks=[{"title": "Archangel"}, {"title": "Near Dark"}],
            scores={"pitchfork": {"score": 9.0, "max": 10.0}},
        )

        notes = ElitePodcastScriptGenerator().generate_complete(album)

        self.assertNotIn("在此添加", notes)
        self.assertIn("播客口播亮点", notes)
        self.assertIn("Archangel", notes)

    def test_professional_album_brief_matches_shownotes_template_without_markdown_noise(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            album_type="Album",
            release_date="2008-03-10",
            release_region="英国",
            recording_year="2007",
            format_types=["CD", "黑胶", "数字"],
            label="Domino Recording Company",
            genres=["独立摇滚 / Indie Rock", "车库摇滚 / Garage Rock", "舞曲朋克 / Dance-Punk"],
            language="英语",
            duration="33:57",
            track_count=12,
            tracks=[
                {"title": "U.R.A Fever", "duration": "2:16"},
                {"title": "Cheap and Cheerful", "duration": "2:26", "note": "可作为舞曲朋克能量的入口"},
                {"title": "Sour Cherry", "duration": "3:07", "single": True, "note": "凭借影视剧使用扩大了流行文化可见度"},
            ],
            scores={
                "aoty": {"score": 75, "max": 100, "count": 20, "kind": "Critic Score"},
                "rym": {"score": 3.44, "max": 5.0, "count": 2344},
                "discogs": {
                    "score": 4.04,
                    "max": 5.0,
                    "count": 176,
                    "scope": "release",
                    "release_id": 1308403,
                    "source_url": "https://www.discogs.com/release/1308403",
                },
                "pitchfork": {"score": 6.8, "max": 10.0},
            },
            chart_positions=[
                {"chart": "Billboard 200", "position": "133"},
                {"chart": "UK Albums Chart", "position": "47"},
                {"chart": "Heatseekers Albums", "position": "1"},
            ],
            background="标题取自乐队午夜到凌晨六点的创作高峰，声音从极简噪音蓝调转向更强节奏感与舞曲元素。",
            personnel={
                "production": ["The Kills", "XXXChange"],
                "engineering": ["Tom Elmhirst", "Jason Lader"],
            },
            reviews=[
                {"source": "Pitchfork", "quote": "强调其冰冷的时尚感。", "url": "https://pitchfork.com/reviews/albums/example/"},
                {"source": "AllMusic", "quote": "认为它是乐队更完整、更具创造力的一张作品。", "url": "https://www.allmusic.com/album/example"},
            ],
            source_evidence=[
                {"field": "rating", "source": "AOTY", "url": "https://www.albumoftheyear.org/search/?q=Midnight%20Boom", "location": "评分参考"},
                {"field": "catalog", "source": "Discogs", "url": "https://www.discogs.com/search/?q=Midnight%20Boom&type=all", "location": "发行格式、厂牌与曲目"},
                {"field": "review", "source": "Pitchfork", "url": "https://pitchfork.com/search/?query=Midnight%20Boom", "location": "媒体评价"},
            ],
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)

        required_fields = [
            "类型：Album",
            "发行日期：2008年03月10日（英国）",
            "录制时间：2007",
            "发行格式：CD / 黑胶 / 数字",
            "厂牌：Domino Recording Company",
            "风格：独立摇滚 / Indie Rock，车库摇滚 / Garage Rock，舞曲朋克 / Dance-Punk",
            "语言：英语",
            "时长：约33分57秒",
            "评分参考：AOTY：75 / 100（Critic Score，20篇评论）；RYM：3.44 / 5.0（2344条评分）；Discogs（发行版本 #1308403）：4.04 / 5.0（176条评分）；Pitchfork：6.8 / 10",
            "曲目：共12首",
            "成绩：Billboard 200 第133位；Heatseekers Albums 第1位；UK Albums Chart 第47位",
            "发行背景：标题取自乐队午夜到凌晨六点的创作高峰",
            "制作人员 / 媒体评价：制作：The Kills、XXXChange；工程：Tom Elmhirst、Jason Lader；Pitchfork指出",
            "核心单曲讲解：",
            "参考链接 1: https://pitchfork.com/reviews/albums/example/（Pitchfork）",
            "参考链接 2: https://www.allmusic.com/album/example（AllMusic）",
        ]
        for field in required_fields:
            self.assertIn(field, brief)

        reference_start = brief.index("参考链接 1:")
        body = brief[:reference_start]
        for noisy_token in ["**", "•", "---", "[", "]"]:
            self.assertNotIn(noisy_token, body)
        self.assertNotRegex(brief, r"\n{3,}")

        report = validate_script_against_album(brief, album)
        self.assertEqual(report["status"], "pass")
        self.assertTrue(report["source_bound"])

    def test_professional_album_brief_filters_empty_reference_channels_and_expands_tracks(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            release_date="2008-03-10",
            format_types=["CD"],
            label="Domino",
            tracks=[
                {"title": "U.R.A. Fever"},
                {"title": "Cheap and Cheerful"},
                {"title": "Tape Song"},
                {"title": "Getting Down"},
                {"title": "U.R.A. Fever"},
            ],
            track_count=4,
            scores={
                "aoty": {"score": 74, "max": 100, "count": 21, "kind": "Critic Score"},
                "discogs": {
                    "score": 4.04,
                    "max": 5.0,
                    "count": 180,
                    "scope": "release",
                    "release_id": 1308403,
                    "source_url": "https://www.discogs.com/release/1308403",
                },
            },
            source_evidence=[
                {"field": "editorial", "source": "Stereogum", "note": "external-reference", "url": "https://www.stereogum.com/search/midnight-boom/", "location": "音乐杂志乐评"},
                {"field": "platform", "source": "Spotify", "note": "oauth-required", "url": "https://open.spotify.com/search/midnight-boom", "location": "平台曲目与流行度"},
                {"field": "rating", "source": "AOTY", "note": "public reader fallback", "url": "https://www.albumoftheyear.org/album/648-the-kills-midnight-boom.php", "location": "评分参考"},
                {"field": "release_detail", "source": "Discogs", "note": "release API detail", "url": "https://www.discogs.com/release/1308403", "location": "发行格式、厂牌与曲目"},
            ],
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)

        self.assertIn("曲目：共4首，曲目包括U.R.A. Fever、Cheap and Cheerful、Tape Song、Getting Down。", brief)
        self.assertNotIn("Getting Down、U.R.A. Fever", brief)
        self.assertIn("核心单曲讲解：当前曲目表没有逐曲证据", brief)
        self.assertNotIn("U.R.A. Fever 是开场入口", brief)
        self.assertIn("https://www.albumoftheyear.org/album/648-the-kills-midnight-boom.php", brief)
        self.assertIn("https://www.discogs.com/release/1308403", brief)
        self.assertNotIn("https://www.stereogum.com/search/midnight-boom/", brief)
        self.assertNotIn("https://open.spotify.com/search/midnight-boom", brief)

    def test_midnight_boom_brief_uses_only_sourced_comparison_and_no_case_template(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            release_date="2008-03-10",
            recording_year="2007",
            format_types=["CD", "Vinyl LP"],
            label="Domino",
            styles=["Garage Rock", "Indie Rock", "Alternative Rock"],
            duration="33:56",
            tracks=[
                {"title": "U.R.A. Fever"},
                {"title": "Cheap And Cheerful"},
                {"title": "Tape Song"},
                {"title": "Sour Cherry"},
            ],
            track_count=12,
            scores={
                "discogs": {
                    "score": 4.45,
                    "max": 5.0,
                    "count": 159,
                    "scope": "release",
                    "release_id": 1308403,
                    "source_url": "https://www.discogs.com/release/1308403",
                },
                "pitchfork": {"score": 6.8, "max": 10.0},
            },
            chart_positions=[{"chart": "US Billboard 200", "position": "133"}],
            background="录制发生在2007年，标题指向午夜到早上六点的写作时段。",
            personnel={"production": ["The Kills", "XXXChange"]},
            reviews=[{
                "source": "Pitchfork / Jason Crock",
                "quote": "On Keep on Your Mean Side and No Wow, the Kills managed to take a classic rock template and turn it into something more modern and audibly dangerous; here, the band pushes those edges even further.",
                "url": "https://pitchfork.com/reviews/albums/11302-midnight-boom/",
            }],
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)

        self.assertIn("Discogs（发行版本 #1308403）", brief)
        self.assertIn("Pitchfork 把前两张专辑视作参照", brief)
        self.assertIn("当前曲目表没有逐曲证据", brief)
        for unsourced_fragment in ["The White Stripes", "Elephant", "压缩后的车库摇滚", "U.R.A. Fever 是开场入口"]:
            self.assertNotIn(unsourced_fragment, brief)

    def test_generic_generator_does_not_infer_sound_from_genre_labels(self):
        album = AlbumMetadata(
            title="Imaginary Airports",
            artist="Test Artist",
            album_type="Studio Album",
            release_date="2024-01-12",
            format_types=["Digital"],
            label="Test Label",
            genres=["Ambient", "Electronic"],
            duration="42:00",
            track_count=3,
            tracks=[
                {"title": "Long Room"},
                {"title": "Low Signal"},
                {"title": "Return Path"},
            ],
            scores={
                "discogs": {"score": 4.1, "max": 5.0, "count": 20},
                "pitchfork": {"score": 7.4, "max": 10.0},
            },
            reviews=[{"source": "Pitchfork", "quote": "A carefully paced ambient record."}],
            source_evidence=[{
                "source": "Discogs",
                "field": "release_detail",
                "note": "release API detail",
                "url": "https://www.discogs.com/release/1",
            }],
        )

        script = ElitePodcastScriptGenerator().generate_script_format(album)

        self.assertNotIn("持续音拉长时间", script)
        self.assertNotIn("鼓组划分速度", script)
        self.assertNotIn("声音组织", script)
        self.assertNotIn("不是", script)
        self.assertNotIn("曲目推进", script)
        self.assertNotIn("Midnight Boom", script)

    def test_track_overview_does_not_list_more_titles_than_declared_count(self):
        album = AlbumMetadata(
            title="Untrue",
            artist="Burial",
            track_count=2,
            tracks=[
                {"title": "Archangel"},
                {"title": "Near Dark"},
                {"title": "Homeless"},
            ],
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)

        self.assertIn("曲目：共2首，曲目包括Archangel、Near Dark。", brief)
        self.assertNotIn("Homeless", brief.split("曲目：", 1)[1].split("成绩：", 1)[0])

    def test_professional_album_brief_lists_all_standard_album_tracks(self):
        tracks = [{"title": f"Track {index:02d}"} for index in range(1, 19)]
        album = AlbumMetadata(
            title="Long Album",
            artist="Test Artist",
            album_type="Studio Album",
            track_count=18,
            tracks=tracks,
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)
        track_section = brief.split("曲目：", 1)[1].split("成绩：", 1)[0]

        self.assertIn("共18首", track_section)
        for index in range(1, 19):
            self.assertIn(f"Track {index:02d}", track_section)
        self.assertNotIn("前半段", track_section)

    def test_podcast_brief_defects_detects_fallbacks_and_empty_reference_channels(self):
        text = "\n".join([
            "发行格式：数据源未提供",
            "曲目：数据源未提供曲目总数。",
            "核心单曲讲解：数据源未提供核心单曲信息，节目可从整体声音结构切入。",
            "播客口播亮点：如果没有完整曲目资料，建议把口播重点放在整体声音。",
            "参考链接 1: https://open.spotify.com/search/midnight-boom（平台曲目与流行度）",
        ])

        defects = podcast_brief_defects(text)

        self.assertIn("曲目", defects)
        self.assertIn("发行格式", defects)
        self.assertIn("核心单曲讲解", defects)
        self.assertIn("空引用通道", defects)

    def test_professional_album_brief_for_compilation_summarizes_strategy_without_full_tracklist(self):
        album = AlbumMetadata(
            title="Echoes",
            artist="Pink Floyd",
            album_type="Compilation",
            release_date="2001-11-05",
            format_types=["CD"],
            label="EMI",
            genres=["前卫摇滚 / Progressive Rock"],
            duration="155:00",
            track_count=26,
            tracks=[{"title": "Shine On You Crazy Diamond"}, {"title": "Another Brick in the Wall"}],
            background="这是一张跨时期精选集，用来重新组织乐队经典曲目的市场入口。",
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)

        self.assertIn("类型：Compilation", brief)
        self.assertIn("曲目：共26首；作为精选或合辑，本稿不展开完整曲目", brief)
        self.assertIn("发行背景：这是一张跨时期精选集", brief)
        self.assertNotIn("Shine On You Crazy Diamond：", brief)

    def test_professional_album_brief_does_not_claim_missing_score_references(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            scores={
                "discogs": {"score": 4.45, "max": 5.0, "count": 159},
                "pitchfork": {"score": 6.8, "max": 10.0},
            },
        )

        brief = ElitePodcastScriptGenerator().generate_professional_album_brief(album)

        self.assertNotIn("AOTY：已加入参考链接", brief)
        self.assertNotIn("RYM：已加入参考链接", brief)
        self.assertIn("Discogs：版本未绑定，暂不采用", brief)
        self.assertNotIn("4.45", brief)
        self.assertIn("Pitchfork：6.8 / 10", brief)

    def test_generation_stage_auto_completion_merges_missing_oral_fields(self):
        import asyncio
        from src.scrapers.service import ScrapeResult

        stale = AlbumMetadata(title="Midnight Boom", artist="The Kills")
        enriched = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            format_types=["CD (Album)"],
            label="Domino",
            duration="33:56",
            tracks=[
                {"title": "U.R.A. Fever"},
                {"title": "Cheap and Cheerful"},
                {"title": "U.R.A. Fever"},
            ],
            track_count=2,
            scores={
                "aoty": {"score": 74, "max": 100, "count": 21},
                "discogs": {
                    "score": 4.04,
                    "max": 5.0,
                    "count": 180,
                    "scope": "release",
                    "release_id": 1308403,
                    "source_url": "https://www.discogs.com/release/1308403",
                },
            },
            background="Verified background.",
        )

        async def fake_fetcher(**kwargs):
            self.assertTrue(kwargs["complete_dossier"])
            self.assertEqual(kwargs["search"], "The Kills - Midnight Boom")
            self.assertEqual(kwargs["completion_profile"], "balanced")
            return ScrapeResult(albums=[enriched], summary={"requested_source_count": 24})

        completed, report = asyncio.run(
            prepare_album_for_podcast_generation(stale, fetcher=fake_fetcher)
        )

        self.assertEqual(podcast_missing_fields(completed), [])
        self.assertEqual(report["missing_before"], ["曲目", "发行格式", "评分参考", "时长", "厂牌", "口播亮点", "核心单曲讲解"])
        self.assertEqual(report["missing_after"], [])
        self.assertEqual(completed.format_types, ["CD (Album)"])
        self.assertEqual(completed.track_count, 2)
        self.assertEqual([track["title"] for track in completed.tracks], ["U.R.A. Fever", "Cheap and Cheerful"])

    def test_generation_stage_marks_partial_tracklists_as_missing(self):
        partial = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            track_count=12,
            tracks=[
                {"title": "U.R.A. Fever"},
                {"title": "Cheap and Cheerful"},
                {"title": "Tape Song"},
            ],
            format_types=["CD"],
            label="Domino",
            duration="33:56",
            scores={
                "aoty": {"score": 74, "max": 100},
                "discogs": {"score": 4.04, "max": 5.0},
            },
            background="Verified background.",
        )

        self.assertIn("曲目", podcast_missing_fields(partial))

    def test_deep_scrape_entry_uses_unified_dossier_service(self):
        import asyncio
        from src.scrapers.elite_scraper import scrape_and_generate_script
        from src.scrapers.service import ScrapeResult

        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            recording_year="2007",
            format_types=["Vinyl (LP, Album)", "CD (Album, Stereo)"],
            chart_positions=[{"chart": "Billboard 200", "position": "133"}],
            background="Wikipedia verified background.",
            personnel={"production": ["The Kills"]},
            reviews=[{"source": "Pitchfork", "quote": "review"}],
            source="discogs+pitchfork+musicbrainz",
        )
        calls = {}

        async def fake_fetch_album_research(**kwargs):
            calls.update(kwargs)
            return ScrapeResult(albums=[album])

        with patch("src.scrapers.service.fetch_album_research", side_effect=fake_fetch_album_research):
            collected, notes, script = asyncio.run(scrape_and_generate_script("Midnight Boom", "The Kills"))

        self.assertIs(collected, album)
        self.assertEqual(calls["sources"], [])
        self.assertTrue(calls["complete_dossier"])
        self.assertEqual(calls["sort_by"], "搜索匹配度")
        self.assertIn("录制时间：2007", notes)
        self.assertIn("CD (Album, Stereo)", notes)
        self.assertIn("Billboard 200 第133位", notes)
        self.assertIn("制作分工", script)
        self.assertNotIn("资料依据", script)

    def test_direct_oral_script_removes_advice_language_and_float_noise(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            album_type="Studio Album",
            release_date="2008-03-10",
            label="Domino",
            genres=["Rock", "Alternative Rock", "Dance-Punk"],
            duration="33:57",
            track_count=12,
            tracks=[
                {"title": "U.R.A. Fever", "note": "鼓机先定下短促拍点。"},
                {"title": "Cheap And Cheerful", "note": "副歌收紧重复句。"},
                {"title": "Tape Song", "note": "段落增减乐器。"},
            ],
            scores={
                "discogs": {"score": 4.04, "max": 5.0, "count": 180},
                "pitchfork": {"score": 6.8, "max": 10.0},
                "aoty": {"score": 74.0, "max": 100.0, "count": 21},
            },
            background=(
                "Midnight Boom is the third studio album by indie rock band The Kills, "
                "released on March 10, 2008, through Domino Records."
            ),
            personnel={
                "production": ["XXXChange", "Alison Mosshart", "Jamie Hince"],
                "engineering": ["Tom Elmhirst", "Jason Lader", "Jessica Ruffins"],
            },
        )

        script = ElitePodcastScriptGenerator().generate_script_format(album)

        for fragment in [
            "如果节奏",
            "如果吉他",
            "如果人声",
            "如果没有完整曲目资料",
            "制作上可以",
            "可以作为",
            "节目里建议",
            "此为AI生成的初稿",
            "用来说明专辑里的节奏、音色或情绪转折",
            "75.0/100.0",
            "6.8 / 10.0",
            "74.0/100.0",
        ]:
            self.assertNotIn(fragment, script)

        self.assertIn("# 播客口播终稿", script)
        self.assertNotIn("声音组织", script)
        self.assertIn("Tom Elmhirst、Jason Lader处理录音工程", script)
        self.assertIn("先听《U.R.A. Fever》", script)
        self.assertIn("先听《Cheap And Cheerful》", script)
        self.assertIn("先听《Tape Song》", script)
        self.assertNotIn("Metacritic", script)
        self.assertIn("AOTY：74 / 100", script)
        self.assertIn("Pitchfork：6.8 / 10", script)

    def test_topic_generator_uses_selected_album_for_deep_thinking(self):
        album = AlbumMetadata(
            title="Midnight Boom",
            artist="The Kills",
            genres=["独立摇滚", "Dance-Punk"],
            tracks=[
                {"title": "U.R.A Fever", "note": "鼓机把拍点推到前景。"},
                {"title": "Cheap and Cheerful", "note": "副歌让重复句更紧。"},
            ],
            background="标题取自乐队午夜到凌晨六点的创作高峰。",
            personnel={"production": ["The Kills", "XXXChange"]},
        )

        script = generate_topic_script(
            topic="深度分析The Kills的专辑《Midnight Boom》",
            style="深度分析",
            instructions="重点讲音乐结构的小巧思",
            profile={"tone_style": "专业严谨", "analysis_depth": "技术细节"},
            selected_album=album,
        )

        self.assertNotIn("声音组织", script)
        self.assertIn("曲目推进", script)
        self.assertIn("Cheap and Cheerful", script)
        self.assertIn("午夜到凌晨六点", script)
        self.assertNotIn("主播长期品味约束", script)
        self.assertNotIn("专业严谨", script)
        self.assertNotIn("技术细节", script)
        self.assertNotIn("[在此处", script)
        self.assertNotIn("待补充", script)

    def test_selected_album_script_applies_taste_profile_without_repeating_episode_settings(self):
        album = AlbumMetadata(
            title="Untrue",
            artist="Burial",
            genres=["Electronic", "Future Garage"],
            tracks=[{"title": "Archangel"}, {"title": "Near Dark"}],
            source="musicbrainz+pitchfork",
        )

        script = generate_topic_script(
            topic="深度分析Burial的《Untrue》",
            style="深度分析",
            instructions="本期只讲空间感和人声切片。",
            profile={
                "tone_style": "犀利直接",
                "analysis_depth": "技术细节",
                "music_keywords": "空间感, 人声切片, 鼓组残影",
                "favorite_genres": "UK Garage, Ambient",
                "custom_tags": "结构控",
            },
            selected_album=album,
        )

        self.assertNotIn("主播长期品味约束", script)
        self.assertNotIn("主播补充指令", script)
        self.assertIn("这次先听空间感和人声切片", script)
        self.assertNotIn("UK Garage, Ambient", script)
        self.assertNotIn("结构控", script)

    def test_selected_album_script_declares_source_boundary_and_avoids_unknown_tokens(self):
        album = AlbumMetadata(
            title="Untrue",
            artist="Burial",
            genres=["Electronic", "Future Garage"],
            tracks=[{"title": "Archangel"}, {"title": "Near Dark"}],
            scores={"pitchfork": {"score": 9.0, "max": 10.0}},
            source="musicbrainz+pitchfork",
        )

        script = generate_topic_script(
            topic="深度分析Burial的《Untrue》",
            style="深度分析",
            instructions="只按已有资料写，不要补编事实。",
            profile={"tone_style": "专业严谨", "analysis_depth": "技术细节"},
            selected_album=album,
        )
        report = validate_script_against_album(script, album)

        self.assertNotIn("资料依据", script)
        self.assertNotIn("信息源边界", script)
        self.assertNotIn("只按已有资料写", script)
        self.assertEqual(report["status"], "review")
        self.assertIn("charts_unverified", report["review_warnings"])
        self.assertEqual(report["placeholder_count"], 0)
        for fragment in ["Unknown", "待查", "[focus on", "[在此处"]:
            self.assertNotIn(fragment, script)

    def test_topic_generator_without_album_still_has_no_placeholders(self):
        script = generate_topic_script(
            topic="聊一张独立摇滚专辑的结构推进",
            style="深度分析",
            instructions="",
            profile={"tone_style": "专业严谨", "analysis_depth": "中等深度"},
        )

        self.assertIn("声音结构", script)
        self.assertIn("细节巧思", script)
        self.assertNotIn("[播客名称]", script)
        self.assertNotIn("[在此处", script)
        self.assertNotIn("待补充", script)


if __name__ == "__main__":
    unittest.main()
