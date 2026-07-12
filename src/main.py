"""音乐播客生成器 v7.0 - 完整工作流 + 增强采集"""
from __future__ import annotations

import asyncio
import html
import hmac
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
from loguru import logger

from src.config import settings
from src.scrapers.advanced_base import (
    AlbumMetadata, DataExporter
)
from src.scrapers.service import (
    build_collection_summary,
    compact_query_text,
    complete_album_research_sources,
    fetch_albums,
    fetch_album_research,
    normalize_query_text,
    parse_album_query,
)
from src.scrapers.source_catalog import SOURCE_CATALOG, source_options_by_group
from src.scrapers.elite_scraper import (
    EliteAlbumScraper, ElitePodcastScriptGenerator,
    scrape_elite_album, scrape_and_generate_script
)
from src.generator.podcast_ready import (
    podcast_brief_defects,
    podcast_ready_report,
    prepare_album_for_podcast_generation,
)
from src.generator.script_builder import generate_topic_script, validate_script_against_album
from src.utils.score_format import score_payload_is_usable
from src.storage.file_manager import file_manager
from src.ui.state_history import (
    DEFAULT_STATE_KEYS,
    file_undo_available,
    last_file_undo_label,
    last_undo_label,
    pop_file_undo,
    push_undo_state,
    record_created_path,
    record_replaced_file,
    undo_available,
    undo_last_state,
)
from src.ui.research_cache import search_cache_identity
from src.ui.theme import (
    apply_theme, title, card, metric_card, divider, status_badge,
    album_card, progress_bar, score_compare, track_list, tag_cloud,
    podcast_highlight_card, score_display_platform, album_info_grid,
    track_list_enhanced, chart_positions_display, personnel_display,
    review_quotes_display, podcast_script_editor, collection_progress,
    scrape_summary_panel, source_health_panel, quality_vector_panel,
    sidebar_brand, workflow_rail, section_header, bound_album_panel,
    fact_check_panel
)

# 页面配置 - 隐藏原生元素
st.set_page_config(
    page_title="音乐播客生成器",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={
        'Get Help': None,
        'Report a Bug': None,
        'About': None,
    }
)

apply_theme()

# 初始化状态
if "scraped_data" not in st.session_state:
    st.session_state.scraped_data = []
if "scraped_metadata" not in st.session_state:
    st.session_state.scraped_metadata = []  # 新增：完整的AlbumMetadata
if "generated_script" not in st.session_state:
    st.session_state.generated_script = ""
if "generated_script_original" not in st.session_state:
    st.session_state.generated_script_original = st.session_state.generated_script
if "generated_script_editor" not in st.session_state:
    st.session_state.generated_script_editor = st.session_state.generated_script
if "generated_script_album_key" not in st.session_state:
    st.session_state.generated_script_album_key = ""
if "generated_script_unbound" not in st.session_state:
    st.session_state.generated_script_unbound = False
if "current_topic" not in st.session_state:
    st.session_state.current_topic = ""
if "current_page" not in st.session_state:
    st.session_state.current_page = "📊 数据看板"
if "generated_notes" not in st.session_state:
    st.session_state.generated_notes = ""  # 深度采集生成的播客口播文档
if "scrape_summary" not in st.session_state:
    st.session_state.scrape_summary = {}
if "scrape_errors" not in st.session_state:
    st.session_state.scrape_errors = []
if "selected_album" not in st.session_state:
    st.session_state.selected_album = None
if "selected_album_index" not in st.session_state:
    st.session_state.selected_album_index = None
if "script_fact_check" not in st.session_state:
    st.session_state.script_fact_check = {}
if "generation_completion_report" not in st.session_state:
    st.session_state.generation_completion_report = {}
if "research_cache" not in st.session_state:
    st.session_state.research_cache = {}


LOCAL_ACCESS_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_IMPORT_ROWS = 500


def _request_host() -> str:
    """Best-effort Host header extraction for public-tunnel protection."""
    try:
        return str(st.context.headers.get("host", "") or "")
    except Exception:
        return ""


def _host_name(host_header: str) -> str:
    host = (host_header or "").split(",", 1)[0].strip().lower()
    if not host:
        return ""
    if host.startswith("[") and "]" in host:
        return host[1:host.index("]")]
    return host.rsplit(":", 1)[0]


def _is_local_host(host_header: str) -> bool:
    host = _host_name(host_header)
    return not host or host in LOCAL_ACCESS_HOSTS or host.endswith(".localhost")


def require_app_access():
    """Require a token for non-local hosts, and optionally for all hosts."""
    token = settings.app_access_token.strip()
    host = _request_host()
    public_request = not _is_local_host(host)
    gate_required = bool(token) or public_request
    if not gate_required:
        return

    if not token:
        st.error("公网访问已被拦截：请在 .env 中设置 APP_ACCESS_TOKEN 后重启应用。")
        st.caption("localhost 本机访问不受影响；localtunnel、Cloudflare Tunnel 等公网 Host 必须配置访问口令。")
        st.stop()

    if st.session_state.get("_app_authenticated"):
        return

    st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
    title("访问验证", "ACCESS GATE")
    st.caption("检测到公开访问或已配置访问口令。请输入 APP_ACCESS_TOKEN 才能进入本地资料库。")
    with st.form("access_gate"):
        candidate = st.text_input("访问口令", type="password")
        submitted = st.form_submit_button("进入")
        if submitted:
            if hmac.compare_digest(candidate.strip(), token):
                st.session_state["_app_authenticated"] = True
                st.rerun()
            st.error("访问口令不正确")
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()


def read_only_mode() -> bool:
    return bool(settings.demo_readonly)


def guard_mutation(action: str) -> bool:
    """Block local writes and network-producing actions in demo read-only mode."""
    if not read_only_mode():
        return True
    st.warning(f"当前为只读演示模式，已阻止：{action}。如需执行，请设置 DEMO_READONLY=False 后重启。")
    return False


def render_security_banner():
    if read_only_mode():
        st.info("只读演示模式：采集、导入、保存、导出和撤回删除已禁用。")


def push_ui_undo(action_label: str):
    """Record a user-facing state snapshot before a workflow action."""
    push_undo_state(
        st.session_state,
        action_label,
        keys=[
            *DEFAULT_STATE_KEYS,
            "generated_script_original",
            "generated_script_editor",
            "generated_script_album_key",
            "generated_script_unbound",
        ],
    )


def record_file_undo(path: str | Path, action_label: str, operation: str = "delete_path"):
    """Record a recent file action that can be reverted from the global undo bar."""
    if operation == "restore_file":
        record_replaced_file(st.session_state, path, action_label)
    else:
        record_created_path(st.session_state, path, action_label)


def apply_file_undo(item: dict | None) -> str:
    if not item:
        return "没有可撤回的保存记录"
    if item.get("operation") == "restore_file":
        restored = file_manager.restore_managed_text_file(
            item.get("path", ""),
            item.get("previous_text"),
            bool(item.get("existed")),
        )
        return f"已恢复：{Path(item.get('path', '')).name}" if restored else "保存前没有旧文件，已清理当前文件"
    deleted = file_manager.delete_managed_path(item.get("path", ""))
    return f"已删除最近保存：{Path(item.get('path', '')).name}" if deleted else "最近保存的文件已经不存在"


def select_album(album: AlbumMetadata, index=None, page: str = "", record_undo: bool = True):
    """Persist the album currently driving generation."""
    if record_undo:
        push_ui_undo(f"选择专辑：{album.artist} - {album.title}")
    st.session_state.selected_album = album
    st.session_state.selected_album_index = index
    st.session_state.generated_script_unbound = False
    st.session_state.current_topic = f"深度分析{album.artist}的专辑《{album.title}》"
    if page:
        st.session_state.current_page = page


def get_selected_album():
    if st.session_state.get("generated_script_unbound") and st.session_state.get("generated_script"):
        return None
    selected = st.session_state.get("selected_album")
    if isinstance(selected, AlbumMetadata):
        return selected

    if isinstance(selected, dict):
        try:
            return AlbumMetadata.from_json(selected)
        except TypeError:
            return None

    index = st.session_state.get("selected_album_index")
    albums = st.session_state.get("scraped_metadata", [])
    if isinstance(index, int) and 0 <= index < len(albums):
        return albums[index]
    if len(albums) == 1:
        return albums[0]
    return None


def update_selected_album(album: AlbumMetadata):
    """Replace the bound album after generation-stage auto completion."""
    st.session_state.selected_album = album
    index = st.session_state.get("selected_album_index")
    albums = st.session_state.get("scraped_metadata", [])
    if isinstance(index, int) and 0 <= index < len(albums):
        albums[index] = album
        st.session_state.scraped_metadata = albums
    elif len(albums) == 1:
        albums[0] = album
        st.session_state.scraped_metadata = albums


def album_binding_key(album: Optional[AlbumMetadata]) -> str:
    if not isinstance(album, AlbumMetadata):
        return ""
    return f"{compact_query_text(album.artist)}::{compact_query_text(album.title)}"


def generation_profile() -> dict:
    """Combine taste settings with recent private, approved revisions."""
    profile = dict(file_manager.load_taste_profile() or {})
    profile["approved_style_revisions"] = file_manager.load_style_revisions()
    return profile


def stage_generated_script(script: str, album: Optional[AlbumMetadata] = None):
    """Start an editable manuscript while preserving its generated baseline."""
    value = script or ""
    st.session_state.generated_script_original = value
    st.session_state.generated_script = value
    st.session_state.generated_script_editor = value
    st.session_state.generated_script_album_key = album_binding_key(album)
    st.session_state.generated_script_unbound = album is None


def stage_archived_script_for_editing(script: str):
    """Open an archived draft without letting stale shownotes mask the editor."""
    st.session_state.generated_notes = ""
    st.session_state.script_fact_check = {}
    st.session_state.generation_completion_report = {}
    stage_generated_script(script)


def sync_generated_script_editor() -> str:
    """Make the editor buffer authoritative for validation and file actions."""
    edited = st.session_state.get("generated_script_editor")
    if edited is None:
        edited = st.session_state.get("generated_script", "")
        st.session_state.generated_script_editor = edited
    st.session_state.generated_script = edited
    return edited


async def complete_album_by_generation_strategy(album: AlbumMetadata, strategy: str):
    """Apply the generation-page completion strategy before writing output."""
    if strategy == "current":
        report = podcast_ready_report(album)
        missing = report.get("missing", [])
        return album, {
            "ready": not missing,
            "missing_before": missing,
            "missing_after": missing,
            "rounds": [],
            "strategy": "current",
        }
    if strategy == "force":
        return await prepare_album_for_podcast_generation(
            album,
            force_refresh=True,
            completion_profile="complete",
        )
    return await prepare_album_for_podcast_generation(
        album,
        completion_profile="balanced",
    )


async def generate_podcast_notes_with_completion(album: AlbumMetadata, profile: dict, strategy: str = "smart"):
    """Complete album data, generate oral notes, then retry if fallback text remains."""
    completed_album, report = await complete_album_by_generation_strategy(album, strategy)
    generator = ElitePodcastScriptGenerator(profile=profile)
    notes = generator.generate_professional_album_brief(completed_album)
    defects = podcast_brief_defects(notes)
    report["brief_defects_before_retry"] = defects

    if defects and strategy != "current":
        retried_album, retry_report = await prepare_album_for_podcast_generation(
            completed_album,
            max_rounds=1,
            completion_profile="complete",
        )
        completed_album = retried_album
        notes = generator.generate_professional_album_brief(completed_album)
        report["rounds"].extend(retry_report.get("rounds") or [])
        report["missing_after"] = retry_report.get("missing_after", report.get("missing_after", []))

    report["brief_defects_after_retry"] = podcast_brief_defects(notes)
    return completed_album, notes, report


def command_nav():
    """主内容区常驻导航，避免侧边栏收起时流程断开。"""
    nav_cols = st.columns(len(pages))
    current = st.session_state.current_page
    for idx, page_name in enumerate(pages):
        label = f"● {page_name}" if page_name == current else page_name
        if nav_cols[idx].button(label, key=f"top_nav_{page_name}", use_container_width=True):
            st.session_state.current_page = page_name
            st.rerun()


def render_undo_panel():
    """Visible, compact rollback controls for user confidence."""
    has_state_undo = undo_available(st.session_state)
    has_file_undo = file_undo_available(st.session_state)
    state_label = html.escape(last_undo_label(st.session_state) if has_state_undo else "当前没有可撤回操作")
    file_label = html.escape(last_file_undo_label(st.session_state) if has_file_undo else "当前没有最近保存")

    st.markdown(
        f"""
        <div class="ak-terminal-console">
            <div class="ak-terminal-line">UNDO::{"READY" if (has_state_undo or has_file_undo) else "STANDBY"}</div>
            <div class="ak-terminal-line">页面状态：{state_label}；最近保存：{file_label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    undo_cols = st.columns(2)
    if undo_cols[0].button("撤回上一步", disabled=not has_state_undo, use_container_width=True):
        snapshot = undo_last_state(st.session_state)
        st.toast(f"已撤回：{snapshot.get('action_label', '')}" if snapshot else "没有可撤回状态")
        st.rerun()
    if undo_cols[1].button("撤回最近保存", disabled=(not has_file_undo or read_only_mode()), use_container_width=True):
        if not guard_mutation("撤回最近保存"):
            st.stop()
        try:
            message = apply_file_undo(pop_file_undo(st.session_state))
            st.toast(message)
        except Exception as exc:
            st.error(f"撤回保存失败：{exc}")
        st.rerun()


def source_multiselect_options():
    """返回 UI 展示标签与 source key 的映射。"""
    options = []
    label_to_key = {}
    for group, profiles in source_options_by_group().items():
        for profile in profiles:
            label = f"{profile.label}｜{group}｜{profile.route_status}"
            options.append(label)
            label_to_key[label] = profile.key
    return options, label_to_key


SOURCE_PRESETS = {
    "标准资料包": ["musicbrainz", "discogs", "pitchfork"],
    "媒体补强": [
        "musicbrainz",
        "discogs",
        "pitchfork",
        "aoty",
        "resident_advisor",
        "the_quietus",
        "bandcamp_daily",
        "nme",
        "the_guardian_music",
        "npr_music",
        "the_fader",
        "the_line_of_best_fit",
        "clash",
        "allmusic",
    ],
    "平台/社媒观察": [
        "musicbrainz",
        "discogs",
        "pitchfork",
        "aoty",
        "spotify",
        "apple_music",
        "lastfm",
        "critic_social",
    ],
    "自定义": [],
}

SOURCE_PRESET_GUIDE = {
    "标准资料包": {
        "推荐": "默认推荐",
        "适合场景": "已经知道目标专辑，需要先拿到可靠的专辑事实、曲目、厂牌和核心乐评。",
        "产出差异": "优先合并 MusicBrainz、Discogs、Pitchfork，并自动补 RYM / AOTY / Wikipedia 证据入口。",
        "耗时": "中等",
        "可撤回": "资料包构建完成后，可用“撤回上一步”恢复到构建前。",
    },
    "媒体补强": {
        "推荐": "深度稿推荐",
        "适合场景": "要写播客正文，需要把专业乐评、音乐杂志、采访和补充评论一起纳入证据池。",
        "产出差异": "在标准资料包上增加 RA、The Quietus、Bandcamp Daily、NME、Guardian、NPR、The Fader、AllMusic 等媒体通道。",
        "耗时": "较慢",
        "可撤回": "资料包构建和后续生成都可用“撤回上一步”回退。",
    },
    "平台/社媒观察": {
        "推荐": "趋势观察",
        "适合场景": "想判断专辑是否符合市场热度，或比较平台收藏、播放、社群讨论和乐评人动态。",
        "产出差异": "增加 Spotify、Apple Music、Last.fm 和乐评人社媒证据通道；没有授权的渠道只保留参考入口，不编造平台数据。",
        "耗时": "中等到较慢",
        "可撤回": "候选列表和绑定专辑可撤回；外部下载文件由浏览器管理，应用内不能撤回。",
    },
    "自定义": {
        "推荐": "高级调试",
        "适合场景": "只想验证某几个来源，或需要绕开暂时失败的网站。",
        "产出差异": "完全按你勾选的来源组合执行；适合排查，但不建议作为普通用户默认路径。",
        "耗时": "取决于来源数量",
        "可撤回": "导入、采集和选专辑均可撤回；自定义勾选本身不写入文件。",
    },
}

MODE_GUIDE = {
    "搜索专辑": {
        "适合场景": "你知道艺术家和专辑名，想得到最准确的单张专辑资料包。",
        "产出差异": "按名称匹配优先，适合进入播客生成。",
        "可撤回": "构建完成后可撤回到上一次资料包。",
    },
    "按流派搜索": {
        "适合场景": "找选题灵感，比如 ambient、dance-punk、jazz。",
        "产出差异": "返回候选专辑池，需要再手动选目标专辑。",
        "可撤回": "候选列表可撤回。",
    },
    "近期/新发行": {
        "适合场景": "关注最近发行和可做热点的选题。",
        "产出差异": "先抓榜单/候选，再按发行日期或趋势排序。",
        "可撤回": "候选列表可撤回。",
    },
    "趋势/高关注": {
        "适合场景": "想找市场关注度更高、更像当期话题的专辑。",
        "产出差异": "优先参考热度、来源覆盖和评分可信度。",
        "可撤回": "候选列表可撤回。",
    },
    "⭐深度采集（半自动质量）": {
        "适合场景": "目标专辑已经确定，需要直接输出完整口播简介和脚本草稿。",
        "产出差异": "跳过候选池，直接采集、合并、生成专业简介和初稿。",
        "可撤回": "生成后的资料包、简介和脚本可撤回。",
    },
}

SORT_GUIDE = {
    "综合推荐": "默认平衡匹配、趋势、完整度和评分可信度。",
    "搜索匹配度": "目标明确时使用，优先名字和艺术家最接近的结果。",
    "发行时间（最新优先）": "找新专辑和近期话题时使用。",
    "发行时间（最早优先）": "梳理历史脉络或早期作品时使用。",
    "市场趋势": "优先热度和平台/媒体关注。",
    "资料完整度": "优先字段更全、更适合直接生成口播的结果。",
    "评分可信度": "优先评分来源更多、样本更可靠的结果。",
    "来源覆盖": "优先跨来源证据更多的结果。",
}

DETAIL_GUIDE = {
    "自动完整资料包（推荐）": "搜索目标专辑时仍会自动补核心详情；这个模式控制候选列表保持轻量，适合日常使用。",
    "扩展候选详情（更慢）": "会额外访问前几条候选详情页，适合比较多个相近版本或排查资料缺口。",
}

DOSSIER_PROFILE_LABELS = {
    "平衡资料包（推荐）": "balanced",
    "全量审校资料包（最慢）": "complete",
}

DOSSIER_PROFILE_GUIDE = {
    "平衡资料包（推荐）": {
        "适合场景": "日常采集和现场展示，仍跑全网站来源索引，但只深挖最相关候选。",
        "产出差异": "结构化来源全覆盖；详情页和补充源优先处理第一目标，通常能明显缩短等待。",
        "耗时": "快于全量审校",
        "可撤回": "资料包写入候选列表后，可用“撤回上一步”恢复。",
    },
    "全量审校资料包（最慢）": {
        "适合场景": "最终发布前复核，或同名版本很多、字段冲突较多时使用。",
        "产出差异": "深挖更多候选详情和补充页面，耗时更长但更适合做外部事实验证。",
        "耗时": "最慢",
        "可撤回": "采集结果可撤回；网络请求本身无法撤回。",
    },
}

GENERATION_STRATEGY_LABELS = {
    "智能补缺（推荐）": "smart",
    "只用当前资料（最快）": "current",
    "强制全源重抓（最慢）": "force",
}

GENERATION_STRATEGY_GUIDE = {
    "智能补缺（推荐）": {
        "适合场景": "已采集过资料包，但生成前仍想自动补曲目、格式、评分、时长、厂牌。",
        "产出差异": "只在字段不足时触发平衡补全，避免每次生成都全量重爬。",
        "可撤回": "生成前会记录状态，可用“撤回上一步”恢复。",
    },
    "只用当前资料（最快）": {
        "适合场景": "现场展示或已经确认资料完整，只需要立刻生成文稿。",
        "产出差异": "不再联网补全；缺失字段会在自检里标出，不编造事实。",
        "可撤回": "生成前会记录状态，可用“撤回上一步”恢复。",
    },
    "强制全源重抓（最慢）": {
        "适合场景": "评分、曲目、发行格式或背景仍有明显错误，需要发布前重新审校。",
        "产出差异": "即使当前资料看似完整，也重新跑完整资料包并交叉补全。",
        "可撤回": "生成结果可撤回；外部网站请求无法撤回。",
    },
}

ENGINE_GUIDE = {
    "auto": "推荐。自动优先使用当前最稳的请求方式，失败时按来源降级。",
    "curl_cffi": "适合遇到 TLS/反爬拦截的网站，比普通请求更像真实浏览器。",
    "httpx": "适合开放 API 或调试网络错误，速度快但对反爬网站不稳定。",
    "scrapling": "Scrapling 静态 Fetcher：适合公开静态网页，带浏览器指纹和 adaptive selector 容错。",
    "scrapling_dynamic": "Scrapling DynamicFetcher：适合 JavaScript 渲染、滚动加载、需要等待 selector 的页面。",
    "scrapling_stealth": "Scrapling StealthyFetcher：适合公开但受 Cloudflare/Turnstile 等保护的页面，耗时最长。",
}


def source_selection_text(source_keys, limit: int = 6) -> str:
    """把来源 key 压成一行可扫读摘要。"""
    profiles = [SOURCE_CATALOG[key] for key in source_keys if key in SOURCE_CATALOG]
    if not profiles:
        return "未选择结构化来源"
    labels = [f"{profile.label}({profile.route_status})" for profile in profiles[:limit]]
    if len(profiles) > limit:
        labels.append(f"+{len(profiles) - limit}")
    return " / ".join(labels)


def source_index_rows(source_keys) -> list[dict]:
    """Build a compact source index for the unified crawler plan."""
    rows = []
    for key in source_keys:
        profile = SOURCE_CATALOG.get(key)
        if not profile:
            continue
        if profile.can_scrape:
            route = "结构化抓取"
        elif profile.requires_auth:
            route = "授权/证据入口"
        else:
            route = "证据入口"
        rows.append({
            "网站/来源": profile.label,
            "分组": profile.group,
            "检索方式": route,
            "负责信息": profile.reference_location or profile.description,
            "状态": profile.route_status,
        })
    return rows


def render_full_source_index(source_keys):
    """Show every site used by the all-source album dossier workflow."""
    with st.expander("全网站检索索引（每次都会使用）", expanded=False):
        st.caption("每次构建完整资料包都会自动跑完整来源计划；结构化来源写入字段，受登录/API/付费墙限制的来源写入证据入口和参考链接。")
        st.caption("完整来源清单：" + " / ".join(
            SOURCE_CATALOG[key].label
            for key in source_keys
            if key in SOURCE_CATALOG
        ))
        import pandas as pd

        st.dataframe(
            pd.DataFrame(source_index_rows(source_keys)),
            use_container_width=True,
            hide_index=True,
        )
        st.caption("字段合并遵循交叉验证：优先保留可追溯来源，冲突信息不直接覆盖，缺失字段只在来源明确给出时补写。")


def render_choice_guide(title_text: str, guide: dict | str):
    """Render a compact explainer so strategy choices are not opaque."""
    if isinstance(guide, str):
        body = f"<div class=\"ak-terminal-line\">{guide}</div>"
    else:
        body = "".join(
            f"<div class=\"ak-terminal-line\">{key}：{value}</div>"
            for key, value in guide.items()
            if value
        )
    st.markdown(
        f"""
        <div class="ak-terminal-console">
            <div class="ak-terminal-line">GUIDE::{title_text}</div>
            {body}
        </div>
        """,
        unsafe_allow_html=True,
    )


def research_cache_key(
    *,
    sources,
    mode: str,
    genre: str,
    search: str,
    limit: int,
    engine: str,
    resolve_details: bool,
    max_details: int,
    sort_by: str,
    completion_profile: str,
) -> tuple:
    """Build a stable per-parameter cache key for live demo speed."""
    search_identity, exact_identity = search_cache_identity(mode, search)
    return (
        "album_research",
        tuple(sources or []),
        mode,
        normalize_query_text(genre or ""),
        search_identity,
        "exact-identity" if exact_identity else int(limit),
        engine,
        bool(resolve_details),
        int(max_details),
        sort_by,
        completion_profile,
    )


def remember_research_result(key: tuple, result):
    cache = st.session_state.research_cache
    cache[key] = result
    while len(cache) > 8:
        oldest_key = next(iter(cache))
        cache.pop(oldest_key, None)
    st.session_state.research_cache = cache


def album_result_rows(albums):
    """把采集结果转换为高密度表格。"""
    rows = []
    for album in albums:
        popularity = album.popularity or {}
        score_profile = popularity.get("score_profile", {}) or {}
        rows.append({
            "专辑": album.title,
            "艺术家": album.artist,
            "发行时间": album.release_date or "数据源未提供",
            "发行商/厂牌": album.label or "数据源未提供",
            "来源": album.source or "unknown",
            "趋势": popularity.get("trend_score", 0),
            "匹配": popularity.get("relevance_score", 0),
            "完整度": popularity.get("completeness_score", 0),
            "评分可信度": score_profile.get("confidence", 0),
            "评分画像": score_profile.get("description", "no-score-data"),
            "曲目": album.track_count or len(album.tracks),
            "外部证据": len(album.source_evidence or []),
        })
    return rows


# ============================================================
# 侧边栏导航
# ============================================================
require_app_access()

with st.sidebar:
    sidebar_brand()

    st.markdown('<div class="ak-divider"></div>', unsafe_allow_html=True)

    # 工作流程状态指示
    section_header("工作流状态", "FLOW-OPS")

    episodes = file_manager.list_episodes()
    scraped_count = len(st.session_state.scraped_data)
    metadata_count = len(st.session_state.scraped_metadata)

    workflow_rail([
        {
            "label": "DATA",
            "state": f"{metadata_count or scraped_count} READY" if (metadata_count or scraped_count) else "STANDBY",
            "tone": "success" if (metadata_count or scraped_count) else "warning",
        },
        {
            "label": "SCRIPT",
            "state": "READY" if st.session_state.generated_script else "WAIT",
            "tone": "success" if st.session_state.generated_script else "warning",
        },
        {
            "label": "ARCHIVE",
            "state": f"{len(episodes)} EP" if episodes else "EMPTY",
            "tone": "info" if episodes else "warning",
        },
    ])

    st.markdown('<div class="ak-divider"></div>', unsafe_allow_html=True)

    # 导航按钮 - 使用按钮实现跳转
    pages = ["📊 数据看板", "🕷️ 数据采集", "✨ 播客生成", "📁 归档管理", "🔧 品味设置"]
    page = st.session_state.current_page

    for p in pages:
        nav_label = f"▸ {p}" if p == page else f"  {p}"
        if st.button(nav_label, use_container_width=True, key=f"nav_{p}"):
            st.session_state.current_page = p
            st.rerun()

    st.markdown('<div class="ak-divider"></div>', unsafe_allow_html=True)

    st.markdown("""
    <div class="ak-terminal-console">
        <div class="ak-terminal-line">BUILD::PRTS_UI_V8</div>
        <div class="ak-terminal-line">Structured data + editorial + platform + critic-social channels monitored</div>
        <div class="ak-terminal-line">Local archive, package export and fact-bound generation online</div>
    </div>
    """, unsafe_allow_html=True)


# ============================================================
# 页面1：数据看板
# ============================================================
def page_dashboard():
    title("数据看板", "DATABASE OVERVIEW")

    # 统计卡片
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        metric_card("已采集专辑", len(st.session_state.scraped_metadata) or len(st.session_state.scraped_data))
    with col2:
        metric_card("播客期数", len(episodes))
    with col3:
        metric_card("已完成定稿", sum(1 for e in episodes if e.get("has_final")))
    with col4:
        draft_count = sum(1 for e in episodes if e.get("has_ai_draft") and not e.get("has_final"))
        metric_card("草稿中", draft_count)

    divider()

    if st.session_state.scrape_summary:
        section_header("最近一次采集状态", "DASH-SCAN", "最近采集任务的完成度、来源路径和评分覆盖。")
        scrape_summary_panel(st.session_state.scrape_summary, st.session_state.scrape_errors)
        quality_vector_panel(st.session_state.scrape_summary)
        divider()

    # 近期采集专辑（使用新UI组件）
    st.markdown('<div class="ak-card">', unsafe_allow_html=True)
    section_header("近期采集专辑", "DASH-ALB")

    if st.session_state.scraped_metadata:
        # 使用增强UI展示
        for i, album in enumerate(st.session_state.scraped_metadata[:6]):
            with st.expander(f"📀 {album.title[:40]} — {album.artist[:20]}"):
                album_info_grid(album)

                if album.scores:
                    st.markdown("**📊 评分数据**")
                    for platform, data in album.scores.items():
                        if str(platform).lower() == "metacritic":
                            continue
                        score = data.get("score", 0)
                        count = data.get("count", 0)
                        max_score = data.get("max", 10)
                        score_display_platform(platform, score, max_score, count, payload=data)

                if album.tracks:
                    st.markdown("**🎵 曲目预览**")
                    track_list_enhanced(album.tracks[:5], highlight_indices=[0, 1])

                col_select, col_delete = st.columns(2)
                if col_select.button("📋 使用此专辑", key=f"use_dash_{i}", use_container_width=True):
                    select_album(album, i, page="✨ 播客生成")
                    st.rerun()

        st.markdown("")
        col_btn1, col_btn2 = st.columns(2)
        if col_btn1.button("📝 前往生成播客", use_container_width=True):
            st.session_state.current_page = "✨ 播客生成"
            st.rerun()
        if col_btn2.button("🔄 刷新数据", use_container_width=True):
            st.rerun()
    elif st.session_state.scraped_data:
        import pandas as pd
        df = pd.DataFrame([{
            "标题": a.title[:35] + "..." if len(a.title) > 35 else a.title,
            "艺术家": a.artist[:20] + "..." if len(a.artist) > 20 else a.artist,
            "年份": a.year,
            "流派": ", ".join(a.genre[:2]) if a.genre else "-",
            "来源": a.source.upper(),
        } for a in st.session_state.scraped_data[:15]])
        st.data_editor(df, hide_index=True, disabled=True, use_container_width=True)

        # 快捷按钮
        st.markdown("")
        col_btn1, col_btn2 = st.columns(2)
        if col_btn1.button("📝 前往生成播客", use_container_width=True):
            st.session_state.current_page = "✨ 播客生成"
            st.rerun()
        if col_btn2.button("🔄 刷新数据", use_container_width=True):
            st.rerun()
    else:
        st.info("暂无数据，请到「数据采集」页面获取数据")
        if st.button("📢 前往采集", type="primary", use_container_width=True):
            st.session_state.current_page = "🕷️ 数据采集"
            st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)

    divider()

    # 最新播客
    st.markdown('<div class="ak-card">', unsafe_allow_html=True)
    section_header("最新播客", "DASH-EP")

    recent = sorted(file_manager.list_episodes(), key=lambda x: x["number"], reverse=True)[:5]
    if recent:
        for ep in recent:
            cols = st.columns([1, 3, 1, 1, 1])
            cols[0].write(f"**ep{ep['number']:03d}**")
            cols[1].write(ep.get("title", "未命名")[:25])
            cols[2].write("📝" if ep.get("has_ai_draft") else "❌")
            cols[3].write("✅" if ep.get("has_final") else "📄")
            cols[4].write("📁" if ep.get("has_final") else "")
    else:
        st.info("暂无播客记录")

    st.markdown('</div>', unsafe_allow_html=True)


# ============================================================
# 页面2：数据采集（增强版）
# ============================================================
def page_scraper():
    title("数据采集", "DATA COLLECTION")

    with st.expander("数据源覆盖与权限状态", expanded=False):
        source_health_panel()

    col1, col2 = st.columns([1, 2])

    with col1:
        st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
        section_header("资料包设置", "SCR-CFG", "多源检索、合并、排序，只在来源给出证据时补写字段。")

        selected_sources = complete_album_research_sources([])
        render_choice_guide("统一全源交叉验证", {
            "默认策略": "一次检索自动使用全部可用信息源，不再让用户手动选择网站组合。",
            "结构化抓取": "MusicBrainz、Discogs、Pitchfork 负责身份、发行、曲目、评分和专业乐评。",
            "事实补缺": "Wikipedia 负责录制时间、榜单成绩、背景和人员；AOTY 负责专业/用户评分聚合。",
            "证据通道": "RYM、AOTY、AllMusic、音乐杂志、平台和乐评人社媒进入来源索引；只有实际抓到内容的来源才进入正文参考链接。",
            "事实边界": "登录、付费或授权来源不能结构化时，只保留证据入口，不编造字段。",
        })
        st.caption("后台覆盖：" + source_selection_text(selected_sources, limit=8))
        render_full_source_index(selected_sources)

        # 采集模式
        mode = st.selectbox(
            "检索模式",
            ["搜索专辑", "按流派搜索", "近期/新发行", "趋势/高关注", "⭐深度采集（半自动质量）"],
        )
        render_choice_guide("检索模式", MODE_GUIDE[mode])

        genre_input = ""
        search_input = ""
        service_mode = mode
        if mode == "搜索专辑":
            search_input = st.text_input("目标专辑 / 艺术家", placeholder="建议格式：The Kills - Midnight Boom")
        elif mode == "按流派搜索":
            genre_input = st.text_input("输入音乐流派", placeholder="例如：ambient, jazz, dance-punk")
        elif mode in {"近期/新发行", "趋势/高关注"}:
            service_mode = "高分榜单"
            st.caption("会按所选来源返回候选，再根据排序方式重排。")
        elif mode == "⭐深度采集（半自动质量）":
            st.info("💡 输入专辑名和艺术家，使用增强采集获取完整数据")

        # 深度采集专用输入
        deep_album_name = ""
        deep_artist_name = ""
        if mode == "⭐深度采集（半自动质量）":
            st.markdown("**📋 专辑信息**")
            deep_album_name = st.text_input("专辑名称", placeholder="例如: Midnight Boom")
            deep_artist_name = st.text_input("艺术家名称", placeholder="例如: The Kills")

        parsed_search = parse_album_query(search_input) if mode == "搜索专辑" else {}
        precise_identity = bool(parsed_search.get("artist") and parsed_search.get("title"))
        if precise_identity:
            limit = 1
            st.caption("已识别精确专辑身份：后台固定召回最多 50 个候选，只深挖并返回命中专辑；不再用“采集数量”改变搜索语义。")
        else:
            limit = st.slider("采集数量", 5, 50, 20)
        sort_by = st.selectbox(
            "结果排序",
            ["综合推荐", "搜索匹配度", "发行时间（最新优先）", "发行时间（最早优先）", "市场趋势", "资料完整度", "评分可信度", "来源覆盖"],
            index=1 if mode == "搜索专辑" else 0,
            help="综合推荐会优先匹配度、趋势和资料完整度；时间排序按发行日期重排。",
        )
        render_choice_guide("结果排序", {
            "适合场景": SORT_GUIDE[sort_by],
            "可撤回": "排序结果写入候选列表后，可用“撤回上一步”恢复。"
        })

        # 引擎选择
        st.markdown("---")
        st.markdown("**🔧 请求引擎**")
        engine = st.radio(
            "引擎",
            ["auto", "curl_cffi", "httpx", "scrapling", "scrapling_dynamic", "scrapling_stealth"],
            format_func=lambda x: {
                "auto": "自动(推荐)",
                "curl_cffi": "curl_cffi",
                "httpx": "httpx",
                "scrapling": "Scrapling 静态",
                "scrapling_dynamic": "Scrapling 动态",
                "scrapling_stealth": "Scrapling 隐身",
            }[x],
            horizontal=True,
        )
        render_choice_guide("请求引擎", {
            "适合场景": ENGINE_GUIDE[engine],
            "建议": "普通用户保持自动即可；只有排查某个网站失败时再手动切换。"
        })

        resolve_details = False
        max_details = 0
        dossier_profile = "balanced"
        if mode != "⭐深度采集（半自动质量）":
            st.markdown("**📡 采集深度**")
            detail_mode = st.selectbox(
                "采集深度",
                ["自动完整资料包（推荐）", "扩展候选详情（更慢）"],
                help="完整资料包会自动补目标专辑核心字段；扩展候选详情会继续访问前几条候选详情页。",
            )
            render_choice_guide("采集深度", {
                "产出差异": DETAIL_GUIDE[detail_mode],
                "可撤回": "采集结果可用“撤回上一步”恢复到上一次列表。"
            })
            resolve_details = detail_mode.startswith("扩展候选")
            if resolve_details:
                max_details = st.slider(
                    "详情页数量",
                    1,
                    min(limit, 10),
                    min(3, limit),
                    help="建议先抓3条验证质量，避免对目标站点造成过高频率。",
                )
            dossier_profile_label = st.radio(
                "资料包策略",
                list(DOSSIER_PROFILE_LABELS.keys()),
                horizontal=True,
                help="两档都会使用全网站来源索引；差别在详情页和补充页的深挖数量。",
            )
            dossier_profile = DOSSIER_PROFILE_LABELS[dossier_profile_label]
            render_choice_guide("资料包策略", DOSSIER_PROFILE_GUIDE[dossier_profile_label])

        st.markdown("---")
        if selected_sources:
            st.caption("已选：" + source_selection_text(selected_sources))

        # 深度采集按钮
        if mode == "⭐深度采集（半自动质量）":
            if st.button("🎯 开始深度采集", type="primary", use_container_width=True, disabled=read_only_mode()):
                if not guard_mutation("开始深度采集"):
                    st.stop()
                if not deep_album_name or not deep_artist_name:
                    st.warning("请输入专辑名称和艺术家名称")
                else:
                    push_ui_undo(f"深度采集前：{deep_artist_name} - {deep_album_name}")
                    with st.spinner(f"🔍 正在从多个来源采集《{deep_album_name}》的完整数据..."):
                        album, notes, script = asyncio.run(
                            scrape_and_generate_script(deep_album_name, deep_artist_name)
                        )
                        st.session_state.scraped_metadata = [album]
                        select_album(album, 0, record_undo=False)
                        st.session_state.generated_notes = notes
                        stage_generated_script(script, album)
                        st.session_state.script_fact_check = validate_script_against_album(script, album)
                        st.session_state.scrape_summary = build_collection_summary(
                            [album],
                            detail_enriched=1,
                            normalized_engine="elite",
                        )
                        st.session_state.scrape_errors = []

                    st.success(f"✅ 深度采集完成！")
                    st.info(f"📀 {album.title} - {album.artist}")
                    scrape_summary_panel(st.session_state.scrape_summary)

                    # 显示采集结果概览
                    col_result1, col_result2, col_result3 = st.columns(3)
                    with col_result1:
                        metric_card("评分平台", len([
                            platform for platform, payload in album.scores.items()
                            if score_payload_is_usable(platform, payload)
                        ]))
                    with col_result2:
                        metric_card("曲目数", album.track_count)
                    with col_result3:
                        metric_card("时长", album.duration or "数据源未提供")

                    # 显示多平台评分
                    if album.scores:
                        st.markdown("**📊 多平台评分**")
                        for platform, data in album.scores.items():
                            if str(platform).lower() == "metacritic":
                                continue
                            score = data.get("score", 0)
                            count = data.get("count", 0)
                            max_score = data.get("max", 10)
                            score_display_platform(platform, score, max_score, count, payload=data)

            if st.session_state.get("generated_notes"):
                st.markdown("---")
                section_header("生成的播客口播文档", "SCR-NOTE")

                # 使用新的标签页展示
                tab1, tab2, tab3 = st.tabs(["📋 完整口播文档", "📝 脚本草稿", "📊 专辑数据"])

                with tab1:
                    st.text_area(
                        "口播文档",
                        value=st.session_state.generated_notes,
                        height=450,
                        label_visibility="collapsed",
                    )

                with tab2:
                    edited_deep_script = st.text_area(
                        "播客脚本",
                        key="generated_script_editor",
                        height=450,
                        label_visibility="collapsed",
                    )
                    st.session_state.generated_script = edited_deep_script
                    st.session_state.script_fact_check = validate_script_against_album(
                        edited_deep_script,
                        st.session_state.scraped_metadata[0],
                    )
                    if st.session_state.get("script_fact_check"):
                        fact_check_panel(st.session_state.script_fact_check)

                with tab3:
                    # 显示专辑详情
                    album = st.session_state.scraped_metadata[0]
                    album_info_grid(album)

                    if album.tracks:
                        st.markdown("**🎵 曲目列表**")
                        track_list_enhanced(album.tracks, highlight_indices=[0, 1, 2])

                    if album.chart_positions:
                        st.markdown("**🏆 榜单成绩**")
                        chart_positions_display(album.chart_positions)

                    if album.personnel:
                        personnel_display(album.personnel)

                    if album.reviews:
                        review_quotes_display(album.reviews)

                st.markdown("")
                col_btn1, col_btn2, col_btn3 = st.columns(3)
                if col_btn1.button("💾 保存口播文档", type="primary", use_container_width=True, disabled=read_only_mode()):
                    if not guard_mutation("保存口播文档"):
                        st.stop()
                    album = st.session_state.scraped_metadata[0]
                    ep_dir = file_manager.create_episode(title=f"{album.artist} - {album.title}")
                    file_manager.save_ai_draft(ep_dir, st.session_state.generated_notes)
                    file_manager.update_meta(ep_dir, status="draft")
                    record_file_undo(ep_dir, "保存口播文档")
                    st.success(f"✅ 已保存到 {ep_dir.name}")

                if col_btn2.button("📥 下载MD文件", use_container_width=True):
                    album = st.session_state.scraped_metadata[0]
                    st.download_button(
                        "📥 下载口播文档",
                        st.session_state.generated_notes,
                        file_name=f"{album.title}_podcast_notes.md",
                        mime="text/markdown",
                    )

                if col_btn3.button("📝 下载脚本", use_container_width=True):
                    album = st.session_state.scraped_metadata[0]
                    st.download_button(
                        "📝 下载脚本",
                        st.session_state.generated_script,
                        file_name=f"{album.title}_script.md",
                        mime="text/markdown",
                    )
        elif st.button("🚀 构建资料包", type="primary", use_container_width=True, disabled=read_only_mode()):
            if not guard_mutation("构建资料包"):
                st.stop()
            if mode == "搜索专辑" and not search_input.strip():
                st.warning("请输入目标专辑或艺术家，建议使用 Artist - Album 格式")
                st.stop()
            push_ui_undo(f"构建资料包前：{search_input or genre_input or mode}")
            with st.spinner("采集中，请稍候..."):
                cache_key = research_cache_key(
                    sources=selected_sources,
                    mode=service_mode,
                    genre=genre_input or "",
                    search=search_input or "",
                    limit=limit,
                    engine=engine,
                    resolve_details=resolve_details,
                    max_details=max_details,
                    sort_by=sort_by,
                    completion_profile=dossier_profile,
                )
                cached_result = st.session_state.research_cache.get(cache_key)
                if cached_result:
                    scrape_result = cached_result
                    st.info("已复用相同参数下的资料包缓存。")
                else:
                    scrape_result = asyncio.run(fetch_album_research(
                        sources=selected_sources,
                        mode=service_mode,
                        genre=genre_input or "",
                        search=search_input or "",
                        limit=limit,
                        engine=engine,
                        resolve_details=resolve_details,
                        max_details=max_details,
                        sort_by=sort_by,
                        complete_dossier=True,
                        completion_profile=dossier_profile,
                    ))
                    remember_research_result(cache_key, scrape_result)
                results = scrape_result.albums
                st.session_state.scraped_metadata = results
                st.session_state.scrape_summary = scrape_result.summary
                st.session_state.scrape_errors = scrape_result.errors
                st.session_state.selected_sources = selected_sources
                if results:
                    select_album(results[0], 0, record_undo=False)

            if results:
                st.success(f"✅ 资料包构建完成！共得到 {len(results)} 条去重专辑结果")
                scrape_summary_panel(st.session_state.scrape_summary, st.session_state.scrape_errors)
                quality_vector_panel(st.session_state.scrape_summary)
                st.info("💡 结果已按你选择的排序方式排列，可直接选择目标专辑进入生成。")
            else:
                st.warning("⚠️ 未能获取数据，请检查网络或稍后重试")
                if st.session_state.scrape_errors:
                    scrape_summary_panel(st.session_state.scrape_summary, st.session_state.scrape_errors)

        st.markdown('</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
        section_header("采集结果", "SCR-OUT")

        if st.session_state.scraped_metadata:
            if st.session_state.scrape_summary:
                scrape_summary_panel(st.session_state.scrape_summary, st.session_state.scrape_errors)
                quality_vector_panel(st.session_state.scrape_summary)

            import pandas as pd
            result_rows = album_result_rows(st.session_state.scraped_metadata)
            if result_rows:
                st.dataframe(pd.DataFrame(result_rows), hide_index=True, use_container_width=True)

            # 细节抽屉
            for i, album in enumerate(st.session_state.scraped_metadata[:10]):
                with st.expander(f"📀 {album.title[:40]} — {album.artist[:20]}"):
                    col_s1, col_s2 = st.columns([1, 2])

                    with col_s1:
                        st.markdown("**基本信息**")
                        st.write(f"类型: {album.album_type or '数据源未提供'}")
                        st.write(f"发行: {album.release_date or '数据源未提供'}")
                        st.write(f"厂牌: {album.label or '数据源未提供'}")
                        if getattr(album, "popularity", None):
                            st.write(f"趋势: {album.popularity.get('trend_score', 0)}")
                            st.write(f"匹配: {album.popularity.get('relevance_score', 0)}")
                            st.write(f"评分可信度: {album.popularity.get('score_profile', {}).get('confidence', 0)}")
                        if album.genres:
                            tag_cloud(album.genres[:4], tag_type="genre")
                        if album.source_evidence:
                            st.markdown("**外部证据通道**")
                            for evidence in album.source_evidence[:5]:
                                note = evidence.get("note", "")
                                url = evidence.get("url", "")
                                st.write(f"{evidence.get('source', '')}: {note}")
                                if url:
                                    st.caption(url)

                    with col_s2:
                        if album.scores:
                            st.markdown("**评分对比**")
                            score_compare(album.scores)
                        if album.tracks:
                            st.markdown("**曲目预览**")
                            preview_tracks = album.tracks[:5]
                            if preview_tracks:
                                track_list(preview_tracks)

                    if st.button("📋 使用此专辑", key=f"use_{i}", use_container_width=True):
                        select_album(album, i, page="✨ 播客生成")
                        st.success(f"已选择: {album.title}")
                        st.rerun()

            st.markdown("")
            col_nav1, col_nav2 = st.columns(2)
            if col_nav1.button("📝 前往生成播客", type="primary", use_container_width=True):
                st.session_state.current_page = "✨ 播客生成"
                st.rerun()
            if col_nav2.button("📦 打包导出数据", use_container_width=True):
                st.session_state.current_page = "🕷️ 数据采集"
                st.rerun()
        else:
            st.info("点击「构建资料包」获取数据")

        st.markdown('</div>', unsafe_allow_html=True)

    # 打包导出功能
    st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
    section_header("打包导出", "EXP-PKG")

    col_exp1, col_exp2 = st.columns([1, 1])

    with col_exp1:
        export_name = st.text_input("数据包名称", value="albums_batch")

    with col_exp2:
        export_format = st.selectbox(
            "导出格式",
            ["完整打包", "仅JSON", "仅Markdown", "播客口播"],
        )

    if st.button("💾 打包导出数据", use_container_width=True, disabled=read_only_mode()):
        if not guard_mutation("打包导出数据"):
            st.stop()
        if st.session_state.scraped_metadata:
            exporter = DataExporter(output_dir="data/raw")

            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_name = f"{export_name}_{timestamp}"

            try:
                if export_format == "完整打包":
                    output_path = exporter.create_package(st.session_state.scraped_metadata, safe_name)
                elif export_format == "仅JSON":
                    output_path = exporter.export_json(st.session_state.scraped_metadata, safe_name)
                elif export_format == "仅Markdown":
                    # 导出第一个专辑的Markdown
                    if st.session_state.scraped_metadata:
                        output_path = exporter.export_markdown(st.session_state.scraped_metadata[0], safe_name)
                    else:
                        output_path = None
                else:  # 播客口播
                    if st.session_state.scraped_metadata:
                        output_path = exporter.export_podcast_notes(st.session_state.scraped_metadata[0], safe_name)
                    else:
                        output_path = None

                if output_path:
                    record_file_undo(output_path, f"导出数据包：{export_format}")
                    st.success(f"✅ 已导出到: {output_path}")
                    st.caption("最近保存可撤回：可用页面顶部“撤回最近保存”删除刚导出的文件或数据包。")
                    # 读取文件供下载
                    if output_path.is_file():
                        with open(output_path, "r", encoding="utf-8") as f:
                            content = f.read()
                        st.download_button(
                            "📥 下载文件",
                            content,
                            file_name=output_path.name,
                        )
                else:
                    st.warning("导出失败")
            except Exception as e:
                st.error(f"导出错误: {e}")
        else:
            st.warning("请先采集数据")

    st.markdown('</div>', unsafe_allow_html=True)

    # 手动导入
    st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
    section_header("手动导入数据", "IMP-DATA", "上传 JSON 或 CSV，立即进入同一套采集摘要与生成链路。")

    uploaded_file = None
    if read_only_mode():
        st.info("只读演示模式已禁用手动导入。")
    else:
        uploaded_file = st.file_uploader(
            "选择文件",
            type=["json", "csv"],
            help=f"JSON: [{{title, artist, year}}...] | CSV: title,artist,year；最多 {MAX_IMPORT_ROWS} 行 / {MAX_IMPORT_BYTES // 1024 // 1024}MB",
        )

    if uploaded_file:
        try:
            import pandas as pd
            import json as json_module
            if getattr(uploaded_file, "size", 0) and uploaded_file.size > MAX_IMPORT_BYTES:
                st.error(f"文件过大：最多允许 {MAX_IMPORT_BYTES // 1024 // 1024}MB。")
                st.stop()

            if uploaded_file.name.lower().endswith(".json"):
                data = json_module.load(uploaded_file)
                if not isinstance(data, list):
                    raise ValueError("JSON 顶层必须是专辑对象数组")
                if len(data) > MAX_IMPORT_ROWS:
                    raise ValueError(f"导入行数超过上限 {MAX_IMPORT_ROWS}")
            else:
                df = pd.read_csv(uploaded_file, nrows=MAX_IMPORT_ROWS + 1)
                if len(df) > MAX_IMPORT_ROWS:
                    raise ValueError(f"导入行数超过上限 {MAX_IMPORT_ROWS}")
                data = df.to_dict("records")

            albums = []
            for item in data:
                if isinstance(item, dict):
                    album = AlbumMetadata(
                        title=item.get("title", "未命名专辑"),
                        artist=item.get("artist", "未知艺术家"),
                        release_date=str(item.get("year", 2024)),
                        genres=item.get("genre", []),
                        source="imported",
                        scraped_at=__import__('datetime').datetime.now().isoformat(),
                    )
                    albums.append(album)

            if albums:
                import_signature = f"{uploaded_file.name}:{getattr(uploaded_file, 'size', 0)}"
                if st.session_state.get("_last_import_signature") == import_signature:
                    st.info("这个文件已经导入过，本次页面刷新不会重复追加。")
                else:
                    if not guard_mutation("手动导入数据"):
                        st.stop()
                    push_ui_undo(f"手动导入前：{uploaded_file.name}")
                    st.session_state._last_import_signature = import_signature
                    start_index = len(st.session_state.scraped_metadata)
                    st.session_state.scraped_metadata.extend(albums)
                    select_album(albums[0], start_index, record_undo=False)
                    st.session_state.scrape_summary = build_collection_summary(
                        st.session_state.scraped_metadata,
                        normalized_engine="manual",
                    )
                    st.session_state.scrape_errors = []
                    st.success(f"✅ 成功导入 {len(albums)} 张专辑")
                    scrape_summary_panel(st.session_state.scrape_summary)
        except Exception as e:
            st.error(f"导入失败: {e}")

    st.markdown('</div>', unsafe_allow_html=True)


async def scrape_data(source: str, mode: str, genre: str, search: str, limit: int, engine: str):
    """兼容旧调用方的薄封装；新页面逻辑直接使用 fetch_albums。"""
    scrape_result = await fetch_albums(
        source=source,
        mode=mode,
        genre=genre or "",
        search=search or "",
        limit=limit,
        engine=engine,
    )
    return scrape_result.albums


# ============================================================
# 页面3：播客生成（核心联动）
# ============================================================
def page_generator():
    title("播客生成", "PODCAST GENERATOR")
    sync_generated_script_editor()

    # 从采集数据快速选择
    if st.session_state.scraped_metadata:
        st.markdown('<div class="ak-card">', unsafe_allow_html=True)
        section_header("快速选择专辑", "GEN-PICK", "选择一张专辑会同步绑定主题、深度思考和归档草稿。")

        # 使用专辑卡片展示
        cols = st.columns(3)
        for i, album in enumerate(st.session_state.scraped_metadata[:6]):
            with cols[i % 3]:
                album_card({
                    "title": album.title,
                    "artist": album.artist,
                    "score": album.scores.get("rym", {}).get("score", 0) or 0,
                    "genres": album.genres[:2],
                    "trend_score": (album.popularity or {}).get("trend_score", 0),
                    "relevance_score": (album.popularity or {}).get("relevance_score", 0),
                    "completeness_score": (album.popularity or {}).get("completeness_score", 0),
                }, index=i + 1)

                if st.button("📋 选择", key=f"select_{i}", use_container_width=True):
                    select_album(album, i)
                    st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)
        divider()
    elif st.session_state.scraped_data:
        st.markdown('<div class="ak-card">', unsafe_allow_html=True)
        section_header("快速选择专辑", "GEN-PICK")

        import pandas as pd
        df = pd.DataFrame([{
            "选择": False,
            "标题": a.title[:40],
            "艺术家": a.artist[:20],
            "年份": a.year,
        } for a in st.session_state.scraped_data[:10]])

        if st.button("📋 使用选中专辑作为主题", use_container_width=True):
            if len(st.session_state.scraped_data) > 0:
                album = st.session_state.scraped_data[0]
                push_ui_undo(f"选择旧版数据专辑：{album.artist} - {album.title}")
                st.session_state.selected_album = None
                st.session_state.selected_album_index = None
                st.session_state.current_topic = f"分析{album.artist}的专辑《{album.title}》"
                st.success(f"已选择: {album.artist} - {album.title}")
                st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)
        divider()

    # 显示专业口播简介 / shownotes
    if st.session_state.get("generated_notes"):
        st.markdown('<div class="ak-card">', unsafe_allow_html=True)
        section_header("专业口播简介 / shownotes", "GEN-NOTE", "字段完整、链接集中在末尾，可直接用于口播速览和后期编辑。")

        # 允许编辑
        edited_notes = st.text_area(
            "编辑口播文档",
            value=st.session_state.generated_notes,
            height=500,
            label_visibility="collapsed",
        )
        st.session_state.generated_notes = edited_notes
        if st.session_state.get("script_fact_check"):
            fact_check_panel(st.session_state.script_fact_check)
        if st.session_state.get("generation_completion_report"):
            report = st.session_state.generation_completion_report
            before = "、".join(report.get("missing_before") or []) or "无"
            after = "、".join(report.get("missing_after") or []) or "无"
            rounds = len(report.get("rounds") or [])
            defects = "、".join(report.get("brief_defects_after_retry") or []) or "无"
            st.caption(f"自动补全：{rounds}轮；补全前缺失：{before}；补全后缺失：{after}；口播缺陷扫描：{defects}")

        col_btns = st.columns(3)
        note_album = get_selected_album()
        if col_btns[0].button("💾 保存口播文档", type="primary", use_container_width=True, disabled=read_only_mode()):
            if not guard_mutation("保存口播文档"):
                st.stop()
            if note_album:
                ep_dir = file_manager.create_episode(title=f"{note_album.artist} - {note_album.title}")
                file_manager.save_ai_draft(ep_dir, edited_notes)
                file_manager.update_meta(ep_dir, status="draft")
                record_file_undo(ep_dir, "保存口播文档")
                st.success(f"✅ 已保存到 {ep_dir.name}")

        if col_btns[1].button("📥 下载MD文件", use_container_width=True):
            st.download_button(
                "📥 下载",
                edited_notes,
                file_name=f"{note_album.title if note_album else 'podcast'}_podcast.md",
                mime="text/markdown",
            )

        if col_btns[2].button("🔄 重新采集", use_container_width=True, disabled=read_only_mode()):
            if not guard_mutation("重新采集"):
                st.stop()
            push_ui_undo("跳转重新采集前")
            st.session_state.current_page = "🕷️ 数据采集"
            st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)
        return  # 深度采集模式不需要显示其他内容

    col1, col2 = st.columns([1, 2])

    with col1:
        st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
        section_header("本期制作设置", "GEN-CFG", "长期语气和分析深度在品味设置里维护；这里只控制本期内容。")

        selected_album = get_selected_album()
        bound_album_panel(selected_album)

        topic = st.text_area(
            "🎯 本期主题",
            value=st.session_state.current_topic,
            placeholder="描述你想做的播客内容...\n例如：深度分析Radiohead《In Rainbows》的音乐结构创新",
            height=100,
        )

        episode_angle = st.text_area(
            "🎛️ 本期切入角度",
            placeholder="例如：只讲节奏与人声距离；或对比早期作品里的编曲变化",
            height=78,
        )

        fact_limits = st.text_area(
            "🧾 事实边界 / 禁用内容",
            placeholder="例如：没有来源的人员、榜单、社媒观点不要写；所有缺失字段保留“数据源未提供”",
            height=70,
        )
        instructions = "\n".join([part for part in [
            f"本期切入角度：{episode_angle.strip()}" if episode_angle.strip() else "",
            f"事实边界：{fact_limits.strip()}" if fact_limits.strip() else "",
        ] if part])

        manuscript_mode = st.radio(
            "生成终端",
            ["直接口播终稿（推荐）", "资料型 shownotes"],
            horizontal=True,
            help="口播终稿会把建议改成确定文稿；shownotes 保留字段结构和集中参考链接。",
        )
        completion_strategy_label = st.selectbox(
            "生成补全策略",
            list(GENERATION_STRATEGY_LABELS.keys()),
            help="控制生成前是否联网补齐缺失字段。现场展示建议用“智能补缺”或“只用当前资料”。",
        )
        completion_strategy = GENERATION_STRATEGY_LABELS[completion_strategy_label]
        render_choice_guide("生成补全策略", GENERATION_STRATEGY_GUIDE[completion_strategy_label])

        st.markdown("---")

        cols = st.columns(3)
        notes_button_label = "📋 生成资料型 shownotes" if manuscript_mode == "资料型 shownotes" else "📋 生成口播资料卡"
        if cols[0].button(notes_button_label, type="primary", use_container_width=True):
            if not selected_album:
                st.warning("请先在数据采集或快速选择里绑定一张专辑")
            elif read_only_mode() and completion_strategy != "current":
                st.warning("只读演示模式仅允许使用当前资料生成；请把“生成补全策略”切换为“只用当前资料”。")
            else:
                push_ui_undo(f"生成专业简介前：{selected_album.artist} - {selected_album.title}")
                with st.spinner("正在自检并自动补齐曲目、格式、评分和核心单曲信息..."):
                    selected_album, notes, completion_report = asyncio.run(
                        generate_podcast_notes_with_completion(
                            selected_album,
                            generation_profile(),
                            completion_strategy,
                        )
                    )
                    update_selected_album(selected_album)
                    st.session_state.generation_completion_report = completion_report
                st.session_state.generated_notes = notes
                st.session_state.script_fact_check = validate_script_against_album(
                    st.session_state.generated_notes,
                    selected_album,
                )
                st.rerun()

        final_button_label = "🎙️ 生成可照读终稿" if manuscript_mode == "直接口播终稿（推荐）" else "🧾 生成资料型文稿"
        if cols[1].button(final_button_label, use_container_width=True):
            if not topic:
                st.warning("请输入播客主题")
            elif read_only_mode() and completion_strategy != "current":
                st.warning("只读演示模式仅允许使用当前资料生成；请把“生成补全策略”切换为“只用当前资料”。")
            else:
                push_ui_undo(f"生成脚本前：{topic[:30]}")
                with st.spinner("🔮 正在按所选策略补全资料并生成最终文稿..."):
                    if selected_album:
                        selected_album, completion_report = asyncio.run(
                            complete_album_by_generation_strategy(selected_album, completion_strategy)
                        )
                        update_selected_album(selected_album)
                        st.session_state.generation_completion_report = completion_report
                    if selected_album and manuscript_mode == "资料型 shownotes":
                        script = ElitePodcastScriptGenerator(
                            profile=generation_profile()
                        ).generate_professional_album_brief(selected_album)
                    else:
                        script = generate_script(topic, "深度分析", instructions, selected_album=selected_album)
                    stage_generated_script(script, selected_album)
                    st.session_state.current_topic = topic
                    st.session_state.script_fact_check = validate_script_against_album(script, selected_album)

        draft_binding_mismatch = bool(
            st.session_state.get("generated_script")
            and album_binding_key(selected_album)
            and st.session_state.get("generated_script_album_key") != album_binding_key(selected_album)
        )
        if cols[2].button(
            "💾 保存草稿",
            use_container_width=True,
            disabled=read_only_mode() or draft_binding_mismatch,
        ):
            if not guard_mutation("保存草稿"):
                st.stop()
            if st.session_state.generated_script:
                ep_dir = file_manager.create_episode(title=topic or st.session_state.current_topic or "新一期")
                file_manager.save_ai_draft(ep_dir, st.session_state.generated_script)
                file_manager.update_meta(ep_dir, status="draft")
                record_file_undo(ep_dir, "保存草稿")
                st.success(f"✅ 已保存到 {ep_dir.name}")

                # 提示可以前往归档
                st.info("📁 可以前往「归档管理」查看")

        st.markdown('</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
        section_header("生成的脚本", "GEN-OUT")

        if st.session_state.generated_script:
            edited_script = st.text_area(
                "脚本内容",
                key="generated_script_editor",
                height=400,
                label_visibility="collapsed",
            )
            st.session_state.generated_script = edited_script
            st.session_state.script_fact_check = validate_script_against_album(
                edited_script,
                get_selected_album(),
            )
            current_album = get_selected_album()
            current_album_key = album_binding_key(current_album)
            script_album_key = str(st.session_state.get("generated_script_album_key") or "")
            binding_mismatch = bool(current_album_key and script_album_key != current_album_key)
            if binding_mismatch:
                st.warning("当前文稿与新选专辑不匹配；请重新生成后再保存或学习表达。")
            if st.session_state.get("script_fact_check"):
                fact_check_panel(st.session_state.script_fact_check)
            if st.session_state.get("generation_completion_report"):
                report = st.session_state.generation_completion_report
                before = "、".join(report.get("missing_before") or []) or "无"
                after = "、".join(report.get("missing_after") or []) or "无"
                rounds = len(report.get("rounds") or [])
                defects = "、".join(report.get("brief_defects_after_retry") or []) or "无"
                st.caption(f"自动补全：{rounds}轮；补全前缺失：{before}；补全后缺失：{after}；口播缺陷扫描：{defects}")

            cols = st.columns(3)
            cols[0].download_button(
                "📥 下载脚本",
                edited_script,
                file_name="podcast_script.md",
                mime="text/markdown",
            )

            if cols[1].button(
                "📁 保存并归档",
                use_container_width=True,
                disabled=read_only_mode() or binding_mismatch,
            ):
                if not guard_mutation("保存并归档"):
                    st.stop()
                topic_name = topic or st.session_state.current_topic or "新一期"
                ep_dir = file_manager.create_episode(title=topic_name)
                file_manager.save_ai_draft(ep_dir, edited_script)
                file_manager.update_meta(ep_dir, status="draft")
                record_file_undo(ep_dir, "保存并归档")
                st.success(f"✅ 已保存并归档到 {ep_dir.name}")

            learning_disabled = bool(
                read_only_mode()
                or binding_mismatch
                or st.session_state.get("script_fact_check", {}).get("status") == "fail"
            )
            if cols[2].button(
                "✅ 保存定稿并学习表达",
                use_container_width=True,
                disabled=learning_disabled,
            ):
                if not guard_mutation("保存定稿并学习表达"):
                    st.stop()
                topic_name = topic or st.session_state.current_topic or "新一期"
                original_script = st.session_state.get("generated_script_original", "")
                ep_dir = file_manager.create_episode(title=topic_name)
                file_manager.save_ai_draft(ep_dir, original_script or edited_script)
                file_manager.save_final_draft(ep_dir, edited_script)
                learned = file_manager.append_style_revisions(
                    original_script,
                    edited_script,
                    context={
                        "topic": topic_name,
                        "album": (
                            f"{selected_album.artist} - {selected_album.title}"
                            if selected_album else ""
                        ),
                        "source": "user_approved_final",
                    },
                )
                record_file_undo(ep_dir, "保存定稿并学习表达")
                if learned:
                    st.success(f"✅ 已保存定稿，并积累 {learned} 条私有表达修订")
                else:
                    st.success("✅ 已保存定稿；内容与生成原稿一致，本次未追加语料")
        else:
            st.info("💡 输入主题后点击「生成脚本」开始创作")

        st.markdown('</div>', unsafe_allow_html=True)


def generate_script(topic: str, style: str, instructions: str, selected_album=None) -> str:
    """生成播客脚本"""
    profile = generation_profile()
    return generate_topic_script(topic, style, instructions, profile, selected_album)


# ============================================================
# 页面4：归档管理
# ============================================================
def page_archive():
    title("归档管理", "ARCHIVE MANAGEMENT")

    episodes = file_manager.list_episodes()

    if not episodes:
        st.info("🎙️ 暂无播客记录，快去生成一期吧！")
        col_btn1, col_btn2 = st.columns(2)
        if col_btn1.button("📝 前往生成"):
            st.session_state.current_page = "✨ 播客生成"
            st.rerun()
        if col_btn2.button("🕷️ 前往采集"):
            st.session_state.current_page = "🕷️ 数据采集"
            st.rerun()
        return

    # 统计
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("总计", len(episodes))
    col2.metric("草稿", sum(1 for e in episodes if e.get("has_ai_draft") and not e.get("has_final")))
    col3.metric("定稿", sum(1 for e in episodes if e.get("has_final")))
    col4.metric("归档", len(episodes))

    divider()

    section_header("播客列表", "ARC-LIST")

    sorted_episodes = sorted(episodes, key=lambda x: x["number"], reverse=True)

    for ep in sorted_episodes:
        status_emoji = "✅" if ep.get("has_final") else "📝" if ep.get("has_ai_draft") else "🆕"
        status_text = "已完成" if ep.get("has_final") else "草稿" if ep.get("has_ai_draft") else "新建"

        with st.expander(f"{status_emoji} **ep{ep['number']:03d}** — {ep.get('title', '未命名')} ({status_text})"):
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"**创建时间**: {ep.get('created_at', '未知')[:10]}")
                st.markdown(f"**状态**: {status_text}")
                st.markdown("**文件列表**:")
                for f in ep.get("files", []):
                    st.markdown(f"  - `{f}`")

                content = file_manager.get_episode_content(ep["path"], "ai_draft.md")
                if not content:
                    content = file_manager.get_episode_content(ep["path"], "final_draft.md")

                if content:
                    with st.expander("📖 预览内容"):
                        st.text(content[:800] + "..." if len(content) > 800 else content)

            with col2:
                st.markdown("**操作**")

                if st.button("✨ 继续编辑", key=f"edit_{ep['number']}", use_container_width=True):
                    push_ui_undo(f"归档继续编辑前：ep{ep['number']:03d}")
                    stage_archived_script_for_editing(content)
                    st.session_state.current_topic = ep.get("title", "")
                    st.session_state.current_page = "✨ 播客生成"
                    st.rerun()

                if content:
                    st.download_button(
                        "📥 导出",
                        content,
                        file_name=f"ep{ep['number']:03d}_{ep.get('title', 'draft')}.md",
                        mime="text/markdown",
                        key=f"dl_{ep['number']}",
                    )

    divider()

    # 工作流提示
    section_header("工作流提示", "ARC-FLOW")
    st.markdown("""
    <div style="color:#6b7280;font-size:0.85rem;">
        <p>📊 数据采集 → ✨ 播客生成 → 💾 保存草稿 → 📁 归档管理</p>
        <p>完整流程: 每一步的数据都会自动同步到下一步</p>
    </div>
    """, unsafe_allow_html=True)


# ============================================================
# 页面5：品味设置
# ============================================================
def page_taste_settings():
    title("个人品味设置", "TASTE PROFILE")

    st.markdown('<div class="ak-terminal-console"><div class="ak-terminal-line">这里只维护长期默认偏好；本期主题、角度和事实限制请在「播客生成」页填写。</div></div>', unsafe_allow_html=True)

    profile = file_manager.load_taste_profile()

    col1, col2 = st.columns(2)

    with col1:
        st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
        section_header("长期音乐偏好", "TST-MUS")

        favorite_genres = st.text_input(
            "🎸 喜欢的音乐流派",
            value=profile.get("favorite_genres", ""),
            placeholder="例如: Jazz, Electronic, Ambient, Post-Rock...",
        )

        music_keywords = st.text_input(
            "🔍 常关注的音乐元素",
            value=profile.get("music_keywords", ""),
            placeholder="例如: 和声进行, 编曲层次, 鼓点节奏...",
        )

        expertise_level = st.selectbox(
            "📊 音乐专业知识",
            ["入门爱好者", "中级乐迷", "专业音乐人", "资深发烧友"],
            index=["入门爱好者", "中级乐迷", "专业音乐人", "资深发烧友"].index(profile.get("expertise_level", "中级乐迷"))
            if profile.get("expertise_level", "中级乐迷") in ["入门爱好者", "中级乐迷", "专业音乐人", "资深发烧友"]
            else 1,
        )

        st.markdown('</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="ak-card mount-scan">', unsafe_allow_html=True)
        section_header("长期表达默认值", "TST-VOICE")

        analysis_depth = st.selectbox(
            "📐 默认分析深度",
            ["技术细节", "中等深度", "通俗易懂"],
            index=["技术细节", "中等深度", "通俗易懂"].index(profile.get("analysis_depth", "中等深度"))
            if profile.get("analysis_depth", "中等深度") in ["技术细节", "中等深度", "通俗易懂"]
            else 1,
        )

        tone_style = st.selectbox(
            "🎤 默认播客语调",
            ["专业严谨", "轻松幽默", "温暖治愈", "犀利直接", "文艺腔调"],
            index=["专业严谨", "轻松幽默", "温暖治愈", "犀利直接", "文艺腔调"].index(profile.get("tone_style", "轻松幽默"))
            if profile.get("tone_style", "轻松幽默") in ["专业严谨", "轻松幽默", "温暖治愈", "犀利直接", "文艺腔调"]
            else 1,
        )

        custom_tags = st.text_input(
            "🏷️ 自定义标签",
            value=profile.get("custom_tags", ""),
            placeholder="例如: 结构控, 氛围大师, 细节怪...",
        )

        st.markdown('</div>', unsafe_allow_html=True)

    divider()

    if st.button("💾 保存品味档案", type="primary", use_container_width=True, disabled=read_only_mode()):
        if not guard_mutation("保存品味档案"):
            st.stop()
        new_profile = {
            "favorite_genres": favorite_genres,
            "music_keywords": music_keywords,
            "expertise_level": expertise_level,
            "analysis_depth": analysis_depth,
            "tone_style": tone_style,
            "custom_tags": custom_tags,
        }
        record_file_undo(settings.taste_dir / "profile.json", "保存品味档案", operation="restore_file")
        file_manager.save_taste_profile(new_profile)
        st.success("✅ 品味档案已保存！生成脚本时会应用你的偏好设置。")

    divider()

    st.markdown("### 📋 当前品味档案预览")

    if profile:
        st.json(profile)
    else:
        st.info("暂无品味档案，请先保存")


# ============================================================
# 主函数
# ============================================================
def main():
    command_nav()
    render_security_banner()
    render_undo_panel()
    if page == "📊 数据看板":
        page_dashboard()
    elif page == "🕷️ 数据采集":
        page_scraper()
    elif page == "✨ 播客生成":
        page_generator()
    elif page == "📁 归档管理":
        page_archive()
    elif page == "🔧 品味设置":
        page_taste_settings()


if __name__ == "__main__":
    main()
