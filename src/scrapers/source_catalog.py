"""数据源目录。

把可直接抓取的数据源、需 API/OAuth 的音乐平台、以及需要手工/授权导入的
乐评人社媒观察源拆开标记，避免 UI 把所有来源都伪装成同一种爬虫能力。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class SourceProfile:
    key: str
    label: str
    group: str
    source_type: str
    route_status: str
    description: str
    can_scrape: bool = False
    requires_auth: bool = False
    search_url: str = ""
    reference_location: str = ""


SOURCE_CATALOG: Dict[str, SourceProfile] = {
    "musicbrainz": SourceProfile(
        key="musicbrainz",
        label="MusicBrainz",
        group="结构化资料库",
        source_type="database",
        route_status="open-api",
        description="开放音乐数据库，适合校验专辑名、艺术家、发行年份和基础标签。",
        can_scrape=True,
        search_url="https://musicbrainz.org/search?type=release_group&query={query}",
        reference_location="类型、发行日期与基础资料",
    ),
    "discogs": SourceProfile(
        key="discogs",
        label="Discogs",
        group="结构化资料库",
        source_type="database",
        route_status="api-detail",
        description="发行版本、厂牌、格式、曲目和收藏/想要数，是发行资料补全核心源。",
        can_scrape=True,
        search_url="https://www.discogs.com/search/?q={query}&type=all",
        reference_location="发行格式、厂牌与曲目",
    ),
    "rym": SourceProfile(
        key="rym",
        label="RateYourMusic",
        group="评分/乐迷社区",
        source_type="community",
        route_status="guarded-fallback",
        description="乐迷评分与类型标签参考；当前环境默认走明确标记的备用候选。",
        can_scrape=True,
        search_url="https://rateyourmusic.com/search?searchterm={query}",
        reference_location="RYM评分与风格标签",
    ),
    "pitchfork": SourceProfile(
        key="pitchfork",
        label="Pitchfork",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="direct-hybrid",
        description="行业乐评观点与编辑评分，适合补充媒体语境。",
        can_scrape=True,
        search_url="https://pitchfork.com/search/?query={query}",
        reference_location="专业乐评",
    ),
    "aoty": SourceProfile(
        key="aoty",
        label="AOTY",
        group="评分聚合/高分乐评",
        source_type="aggregate",
        route_status="external-reference",
        description="Album of the Year 聚合乐评与年度榜单，适合补充 Critic Score 和高分乐评入口。",
        search_url="https://www.albumoftheyear.org/search/?q={query}",
        reference_location="评分参考",
    ),
    "wikipedia": SourceProfile(
        key="wikipedia",
        label="Wikipedia",
        group="事实补缺/百科资料",
        source_type="supplement",
        route_status="open-html",
        description="补充录制时间、榜单、制作人员和发行背景等百科事实字段。",
        search_url="https://en.wikipedia.org/wiki/Special:Search?search={query}",
        reference_location="录制时间、榜单与背景",
    ),
    "nme": SourceProfile(
        key="nme",
        label="NME",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="英国音乐杂志评论、新闻与艺人采访。",
        search_url="https://www.nme.com/search?search={query}",
        reference_location="音乐杂志乐评",
    ),
    "the_guardian_music": SourceProfile(
        key="the_guardian_music",
        label="The Guardian Music",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="英国主流报刊音乐评论、文化语境与艺人访谈。",
        search_url="https://www.theguardian.com/music/search?q={query}",
        reference_location="音乐杂志乐评",
    ),
    "npr_music": SourceProfile(
        key="npr_music",
        label="NPR Music",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="美国公共媒体音乐采访、专题和专辑语境。",
        search_url="https://www.npr.org/search?query={query}&page=1",
        reference_location="音乐杂志专访",
    ),
    "the_fader": SourceProfile(
        key="the_fader",
        label="The Fader",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="艺人专访、场景报道和流行文化语境。",
        search_url="https://www.thefader.com/search?query={query}",
        reference_location="音乐杂志专访",
    ),
    "the_line_of_best_fit": SourceProfile(
        key="the_line_of_best_fit",
        label="The Line of Best Fit",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="独立音乐专辑评论、首播和采访。",
        search_url="https://www.thelineofbestfit.com/search?q={query}",
        reference_location="音乐杂志乐评",
    ),
    "clash": SourceProfile(
        key="clash",
        label="Clash",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="英国音乐杂志评论、访谈与专题。",
        search_url="https://www.clashmusic.com/?s={query}",
        reference_location="音乐杂志专访",
    ),
    "resident_advisor": SourceProfile(
        key="resident_advisor",
        label="Resident Advisor",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="电子乐、俱乐部文化和舞曲场景语境。",
        search_url="https://ra.co/search?search={query}",
        reference_location="音乐场景语境",
    ),
    "the_quietus": SourceProfile(
        key="the_quietus",
        label="The Quietus",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="实验、后朋克、金属、电子和地下音乐长文语境。",
        search_url="https://thequietus.com/?s={query}",
        reference_location="音乐杂志乐评",
    ),
    "stereogum": SourceProfile(
        key="stereogum",
        label="Stereogum",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="独立音乐新闻、榜单和评论语境。",
        search_url="https://www.stereogum.com/search/{query}/",
        reference_location="音乐杂志乐评",
    ),
    "bandcamp_daily": SourceProfile(
        key="bandcamp_daily",
        label="Bandcamp Daily",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="独立发行、厂牌场景和艺术家访谈补充。",
        search_url="https://daily.bandcamp.com/search?q={query}",
        reference_location="独立发行与厂牌语境",
    ),
    "rolling_stone": SourceProfile(
        key="rolling_stone",
        label="Rolling Stone",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="主流音乐媒体评论与行业语境。",
        search_url="https://www.rollingstone.com/?s={query}",
        reference_location="音乐杂志乐评",
    ),
    "allmusic": SourceProfile(
        key="allmusic",
        label="AllMusic",
        group="媒体乐评/音乐杂志",
        source_type="editorial",
        route_status="external-reference",
        description="专辑介绍、风格标签和编辑评分参考。",
        search_url="https://www.allmusic.com/search/all/{query}",
        reference_location="媒体评价与风格标签",
    ),
    "spotify": SourceProfile(
        key="spotify",
        label="Spotify",
        group="音乐平台/软件信号",
        source_type="platform",
        route_status="oauth-required",
        description="流媒体平台曲目、艺人、播放列表和流行度，需要 OAuth/API 接入。",
        requires_auth=True,
        search_url="https://open.spotify.com/search/{query}",
        reference_location="平台曲目与流行度",
    ),
    "apple_music": SourceProfile(
        key="apple_music",
        label="Apple Music",
        group="音乐平台/软件信号",
        source_type="platform",
        route_status="api-or-manual",
        description="Apple Music 目录、编辑推荐和个人资料导入。",
        requires_auth=True,
        search_url="https://music.apple.com/search?term={query}",
        reference_location="平台曲目与编辑推荐",
    ),
    "lastfm": SourceProfile(
        key="lastfm",
        label="Last.fm",
        group="音乐平台/软件信号",
        source_type="platform",
        route_status="api-key-optional",
        description="听众 scrobble 与标签热度，可作为趋势辅助信号。",
        search_url="https://www.last.fm/search?q={query}",
        reference_location="平台听众热度",
    ),
    "youtube_music": SourceProfile(
        key="youtube_music",
        label="YouTube Music",
        group="音乐平台/软件信号",
        source_type="platform",
        route_status="external-reference",
        description="官方音源、现场版本和评论热度参考。",
        search_url="https://music.youtube.com/search?q={query}",
        reference_location="平台音源与现场版本",
    ),
    "critic_social": SourceProfile(
        key="critic_social",
        label="乐评人社媒观察",
        group="乐评人社媒观察",
        source_type="social",
        route_status="x-api-or-manual-import",
        description="顶级媒体乐评人推文/短评观察。默认只建立检索通道，不绕过 X/Twitter 授权。",
        requires_auth=True,
        search_url="https://x.com/search?q={query}%20album%20review&src=typed_query",
        reference_location="乐评人社媒观点",
    ),
}


SCRAPE_SOURCE_KEYS = {key for key, profile in SOURCE_CATALOG.items() if profile.can_scrape}


def source_options_by_group() -> Dict[str, List[SourceProfile]]:
    groups: Dict[str, List[SourceProfile]] = {}
    for profile in SOURCE_CATALOG.values():
        groups.setdefault(profile.group, []).append(profile)
    return groups


def source_label_to_key(label: str) -> str:
    value = (label or "").strip()
    for key, profile in SOURCE_CATALOG.items():
        if value == profile.label or value.startswith(profile.label):
            return key
    return value
