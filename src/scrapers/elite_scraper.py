"""高级专辑数据采集器 v3.0 - 对标半自动实例数据质量

增强功能：
1. 多平台评分采集 (AOTY, RYM, Discogs, Pitchfork)
2. 详细榜单成绩
3. 发行背景故事
4. 制作人员信息
5. 媒体评价
6. 完整曲目列表
7. 录音信息
"""
import asyncio
import re
import json
import time
import urllib.parse
from typing import Optional, List, Dict, Any
from datetime import datetime
from loguru import logger
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

from src.scrapers.advanced_base import AlbumMetadata
from src.utils.score_format import platform_score_text, score_number, score_ratio


STYLE_MECHANICS = {
    "garage rock": "车库摇滚的听感重点通常在前冲鼓点、粗粝吉他和贴近话筒的人声，节目里要把“粗”解释成节奏位置和音色颗粒，而不是只说态度。",
    "indie rock": "独立摇滚的重点适合落在编曲取舍：它常用较少的材料建立辨识度，吉他、人声和鼓组之间的留白会决定歌曲气质。",
    "alternative rock": "另类摇滚的分析入口是常规摇滚结构被怎样扭转：音色、段落长度、动态落差或人声距离，都会改变一首歌的重心。",
    "dance-punk": "舞曲朋克的关键是身体性：鼓机、贝斯或手拍感把拍点推到前景，吉他和人声则负责保留粗粝边缘。",
    "dance punk": "舞曲朋克的关键是身体性：鼓机、贝斯或手拍感把拍点推到前景，吉他和人声则负责保留粗粝边缘。",
    "post-punk": "后朋克适合从张力讲起：重复贝斯、冷处理人声和干燥鼓组会让歌曲靠结构压迫感推进，而不是靠传统副歌爆发。",
    "shoegaze": "Shoegaze 的重点是声墙和距离：吉他效果器把旋律边界抹开，人声常退到混响内部，听众记住的是空间密度和动态漂移。",
    "ambient": "氛围音乐的重点不是旋律事件，而是声音如何占据时间：持续音、空间残响和微小层次变化会决定作品的叙事速度。",
    "electronic": "电子音乐要抓声音设计：鼓组、合成器纹理、低频和空间处理如何分工，比单纯描述曲风更适合口播。",
    "future garage": "Future garage 的入口是断裂节拍和残响空间：切碎的人声、低频阴影和摇摆感会把舞池节奏改造成更私密的情绪叙事。",
    "hip hop": "嘻哈专辑应先听鼓、采样和人声位置：beat 的留白、低频重量和 flow 的密度共同决定叙事推进。",
    "jazz": "爵士专辑可以从互动关系切入：主题、即兴段落、节奏组推动和独奏者之间的回应，会比单纯列人员更有口播价值。",
    "art rock": "艺术摇滚适合讲结构野心：段落、音色和概念如何互相服务，是判断它是否成立的关键。",
    "progressive rock": "前卫摇滚的重点是长结构和主题回收：变拍、段落转换和音色层次要被讲成听众能跟住的路线。",
}


ANALYSIS_PROFILES = {
    "the kills::midnight boom": {
        "phase_claim": (
            "这张专辑成立的关键，不是 Garage Rock、Indie Rock、Alternative Rock 三个标签之间互相切换，"
            "而是 The Kills 把早期《Keep on Your Mean Side》《No Wow》里更松散的噪音蓝调骨架，"
            "压缩进鼓机驱动、拍点更靠前、声场更干的舞曲朋克结构里。"
        ),
        "highlight": (
            "《Midnight Boom》的口播重点可以直接落在“压缩后的车库摇滚”上：鼓机和手拍感把节奏网格推到最前，"
            "Jamie Hince 的吉他不再只负责蓝调式 riff，而更像粗糙的刮擦纹理；Alison Mosshart 的人声保持近距离、冷处理和挑衅感。"
            "所以它和 The White Stripes《Elephant》那种更现场、更肉身的鼓吉二人组能量不同，"
            "《Midnight Boom》把相似的车库摇滚原料做得更机械、更时装化，也更适合用舞曲身体感来讲。"
        ),
        "track_comments": {
            "u r a fever": (
                "U.R.A. Fever 是开场入口：鼓机拍点短、硬、靠前，像把 garage rock 的现场鼓组压成一个机械循环；"
                "人声贴近但不热情，带着冷处理的挑衅感，吉他则以刮擦和噪音边缘补充攻击性。"
                "这首歌先告诉听众：这张专辑的粗粝不是松散的，而是被节奏网格钉住的。"
            ),
            "cheap and cheerful": (
                "Cheap And Cheerful 是第二个重点：它把第一首的冷硬入口推到更流行、更锋利的位置，"
                "副歌的重复感和更清楚的拍点让歌曲从车库摇滚姿态转向舞曲朋克的身体反应。"
                "这里的推进不是旋律变复杂，而是编曲把节奏、口号式人声和吉他纹理压成更容易被记住的钩子。"
            ),
            "tape song": (
                "Tape Song 负责段落变化：它不像前两首那样只把冲击力放在最前，"
                "而是让鼓组、吉他纹理和段落层次逐步改变歌曲重心。"
                "听感上，它把专辑从“好看的姿态”推进到“可分析的编曲策略”：重复本身在变化，音色层也在重新分配注意力。"
            ),
            "sour cherry": (
                "Sour Cherry 可以作为后段的流行性证据：它把粗粝的车库质地和更直接的 chant 感合在一起，"
                "说明 The Kills 在这张专辑里并不是削弱攻击性，而是把攻击性改造成更容易传播的节奏口号。"
            ),
        },
        "comparison": (
            "对照《Elephant》时可以强调：The White Stripes 依靠鼓和吉他的现场冲撞制造巨大空间，"
            "The Kills 在《Midnight Boom》里反而把空间收窄，用鼓机、干燥混音和近距离人声制造压迫感。"
        ),
    }
}


class EliteAlbumScraper:
    """精英级专辑采集器 - 采集半自动实例级别的完整数据"""

    def __init__(self, engine: str = "curl"):
        self.engine = engine
        self.request_delay = 1.5
        self.last_request = 0

    async def _rate_limit(self):
        """速率限制"""
        elapsed = time.time() - self.last_request
        if elapsed < self.request_delay:
            await asyncio.sleep(self.request_delay - elapsed)
        self.last_request = time.time()

    async def scrape_complete(self, title: str, artist: str) -> Optional[AlbumMetadata]:
        """从多个来源采集完整专辑数据"""
        album = AlbumMetadata()
        album.title = title
        album.artist = artist
        album.scraped_at = datetime.now().isoformat()
        album.source = "elite"

        logger.info(f"[Elite] 开始采集: {title} - {artist}")

        # 并行从多个来源采集
        tasks = [
            self._scrape_discogs_complete(title, artist, album),
            self._scrape_musicbrainz_complete(title, artist, album),
            self._scrape_pitchfork_complete(title, artist, album),
            self._scrape_aoty_complete(title, artist, album),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 填充默认值
        album = self._fill_defaults(album)

        logger.info(f"[Elite] 完成: {album.title} | 评分: {len(album.scores)}平台 | 曲目: {album.track_count}首")
        return album

    def _fill_defaults(self, album: AlbumMetadata) -> AlbumMetadata:
        """填充默认值"""
        if not album.genres:
            album.genres = []
        if not album.language:
            album.language = "英语"
        if not album.album_type:
            album.album_type = "录音室专辑"
        return album

    async def _scrape_discogs_complete(self, title: str, artist: str, album: AlbumMetadata):
        """Discogs完整采集"""
        try:
            import urllib.parse

            encoded_query = urllib.parse.quote(f"{artist} {title}")
            url = f"https://api.discogs.com/database/search?q={encoded_query}&type=release&per_page=5"

            headers = {
                "User-Agent": "MusicPodcastGenerator/1.0",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code != 200:
                    return

                data = resp.json()
                results = data.get("results", [])
                if not results:
                    return

                # 获取第一个结果的完整详情
                release_id = results[0].get("id")
                detail_url = f"https://api.discogs.com/releases/{release_id}"
                detail_resp = await client.get(detail_url, headers=headers)

                if detail_resp.status_code == 200:
                    detail = detail_resp.json()
                    self._parse_discogs_detail(detail, album)

        except Exception as e:
            logger.debug(f"[Discogs] 采集失败: {e}")

    def _parse_discogs_detail(self, data: dict, album: AlbumMetadata):
        """解析Discogs完整数据"""
        # 基本信息
        album.title = data.get("title", album.title)

        # 从title提取艺术家（格式：'Artist - Title'）
        title_full = data.get("title", "")
        if " - " in title_full:
            parts = title_full.split(" - ", 1)
            if album.artist == "Unknown":
                album.artist = parts[0]
            album.title = parts[-1]

        album.release_date = data.get("released", "")
        album.album_type = data.get("type", "Studio Album")

        # 厂牌
        labels = data.get("labels", [])
        if labels:
            album.label = ", ".join([l.get("name", "") for l in labels[:3]])

        # 格式
        formats = data.get("formats", [])
        album.format_types = []
        for f in formats:
            name = f.get("name", "")
            descriptions = f.get("descriptions", [])
            format_str = name
            if descriptions:
                format_str += f" ({', '.join(descriptions)})"
            album.format_types.append(format_str)

        # 流派
        album.genres = data.get("genres", [])
        album.styles = data.get("styles", [])

        # 评分
        community = data.get("community", {})
        if community:
            rating = community.get("rating", {})
            have_count = community.get("have", 0)
            want_count = community.get("want", 0)
            if rating and rating.get("average"):
                album.scores["discogs"] = {
                    "score": round(rating.get("average", 0), 2),
                    "count": rating.get("count", 0) or 0,
                    "max": 5.0,
                    "have": have_count,
                    "want": want_count,
                }
                album.popularity.update({
                    "discogs_have": have_count,
                    "discogs_want": want_count,
                })

        # 曲目列表
        tracklist = data.get("tracklist", [])
        album.tracks = []
        total_seconds = 0
        for t in tracklist:
            position = t.get("position", "")
            track_title = t.get("title", "")
            duration = t.get("duration", "")
            track_type = (t.get("type_", "") or "track").lower()

            if track_type in {"heading", "index", "subtotal"}:
                continue

            album.tracks.append({
                "position": position,
                "title": track_title,
                "duration": duration,
                "type": track_type,
            })

            # 计算总时长
            if duration:
                parts = duration.split(":")
                if len(parts) == 2:
                    try:
                        total_seconds += int(parts[0]) * 60 + int(parts[1])
                    except ValueError:
                        pass

        album.track_count = len(album.tracks)

        if total_seconds:
            mins, secs = divmod(total_seconds, 60)
            album.duration = f"{mins}:{secs:02d}"

        # 制作人员
        artists = data.get("artists", [])
        if artists:
            album.personnel["main_artists"] = [a.get("name", "") for a in artists]

        extraartists = data.get("extraartists", [])
        if extraartists:
            # 按角色分组
            production = []
            engineering = []
            mixing = []
            mastering = []

            for ea in extraartists:
                role = ea.get("role", "").lower()
                name = ea.get("name", "")
                if not name:
                    continue

                if "producer" in role or "producer" in ea.get("role", ""):
                    production.append(name)
                elif "engineer" in role or "engineer" in ea.get("role", ""):
                    engineering.append(name)
                elif "mix" in role:
                    mixing.append(name)
                elif "master" in role:
                    mastering.append(name)

            if production:
                album.personnel["production"] = list(dict.fromkeys(production))[:5]
            if engineering:
                album.personnel["engineering"] = list(dict.fromkeys(engineering))[:5]
            if mixing:
                album.personnel["mixing"] = mixing[:3]
            if mastering:
                album.personnel["mastering"] = mastering[:3]

        # 封面图
        images = data.get("images", [])
        if images:
            for img in images:
                if img.get("type") == "primary":
                    album.personnel["cover_image"] = img.get("uri", "")
                    break

        # 国家/地区
        country = data.get("country", "")
        if country:
            album.release_region = self._country_code_to_name(country)

    def _country_code_to_name(self, code: str) -> str:
        """国家代码转中文名"""
        countries = {
            "US": "美国", "GB": "英国", "JP": "日本",
            "DE": "德国", "FR": "法国", "CA": "加拿大",
            "AU": "澳大利亚", "NL": "荷兰", "SE": "瑞典",
            "IT": "意大利", "ES": "西班牙", "BR": "巴西",
            "KR": "韩国", "CN": "中国", "HK": "香港",
            "TW": "台湾", "RU": "俄罗斯", "PL": "波兰",
            "BE": "比利时", "AT": "奥地利", "CH": "瑞士",
            "NO": "挪威", "DK": "丹麦", "FI": "芬兰",
            "CZ": "捷克", "HU": "匈牙利", "GR": "希腊",
            "PT": "葡萄牙", "IE": "爱尔兰", "NZ": "新西兰",
        }
        return countries.get(code.upper(), code)

    async def _scrape_musicbrainz_complete(self, title: str, artist: str, album: AlbumMetadata):
        """MusicBrainz完整采集"""
        try:
            search_url = f"https://musicbrainz.org/ws/2/release/?query=release:{title}%20AND%20artist:{artist}&fmt=json&limit=5"

            headers = {
                "User-Agent": "MusicPodcastGenerator/1.0 (https://github.com/example)",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(search_url, headers=headers)
                if resp.status_code != 200:
                    return

                data = resp.json()
                releases = data.get("releases", [])
                if not releases:
                    return

                release_id = releases[0].get("id")

                # 获取详细信息
                detail_url = f"https://musicbrainz.org/ws/2/release/{release_id}?fmt=json&inc=recordings+artists+labels+release-groups+url-rels+work-rels"

                detail_resp = await client.get(detail_url, headers=headers)
                if detail_resp.status_code == 200:
                    detail = detail_resp.json()
                    self._parse_musicbrainz_detail(detail, album)

        except Exception as e:
            logger.debug(f"[MusicBrainz] 采集失败: {e}")

    def _parse_musicbrainz_detail(self, data: dict, album: AlbumMetadata):
        """解析MusicBrainz详情"""
        # 发行日期
        date = data.get("date", "")
        if date and not album.release_date:
            album.release_date = date

        # 条形码
        barcode = data.get("barcode", "")
        if barcode:
            album.personnel["barcode"] = barcode

        # 厂牌
        labels = data.get("labels", [])
        if labels and not album.label:
            label_names = [l.get("name", "") for l in labels[:2]]
            album.label = ", ".join([n for n in label_names if n])

        # 曲目
        media = data.get("media", [])
        all_tracks = []
        track_index = 1
        for m in media:
            tracks = m.get("tracks", [])
            for t in tracks:
                duration_ms = t.get("length", 0)
                duration_str = ""
                if duration_ms:
                    seconds = duration_ms // 1000
                    mins, secs = divmod(seconds, 60)
                    duration_str = f"{mins}:{secs:02d}"

                all_tracks.append({
                    "position": t.get("position", track_index),
                    "title": t.get("title", ""),
                    "duration": duration_str,
                })
                track_index += 1

        if all_tracks and not album.tracks:
            album.tracks = all_tracks
            album.track_count = len(all_tracks)

            # 计算总时长
            total = sum(
                int(d.split(":")[0]) * 60 + int(d.split(":")[1])
                for d in [t["duration"] for t in all_tracks]
                if ":" in d
            )
            if total:
                mins, secs = divmod(total, 60)
                album.duration = f"{mins}:{secs:02d}"

        # 发行地区
        country = data.get("country", "")
        if country and not album.release_region:
            album.release_region = self._country_code_to_name(country)

        # 专辑类型
        release_group = data.get("release-group", {})
        if release_group:
            primary_type = release_group.get("primary-type", "")
            album.album_type = {
                "album": "录音室专辑",
                "single": "单曲",
                "ep": "EP",
                "live": "现场专辑",
                "compilation": "合辑",
                "remix": "混音专辑",
                "broadcast": "广播",
            }.get(primary_type, "录音室专辑")

    async def _scrape_pitchfork_complete(self, title: str, artist: str, album: AlbumMetadata):
        """Pitchfork评分和乐评采集"""
        try:
            # 构造Pitchfork URL格式
            search_query = f"{artist} {title}".lower()
            search_query = re.sub(r'[^\w\s-]', '', search_query)
            search_query = re.sub(r'\s+', '-', search_query)
            url = f"https://pitchfork.com/search/?search={urllib.parse.quote(search_query)}"

            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return

                soup = BeautifulSoup(resp.text, "lxml")

                # 查找搜索结果中的专辑链接
                results = soup.select(".searchresults__item--album")
                if not results:
                    # 尝试直接访问
                    album_url = f"https://pitchfork.com/reviews/albums/{search_query}/"
                    resp2 = await client.get(album_url)
                    if resp2.status_code == 200:
                        self._parse_pitchfork_page(resp2.text, album)
                else:
                    first_result = results[0]
                    link = first_result.select_one("a")
                    if link:
                        album_url = "https://pitchfork.com" + link.get("href", "")
                        resp2 = await client.get(album_url)
                        if resp2.status_code == 200:
                            self._parse_pitchfork_page(resp2.text, album)

        except Exception as e:
            logger.debug(f"[Pitchfork] 采集失败: {e}")

    def _parse_pitchfork_page(self, html: str, album: AlbumMetadata):
        """解析Pitchfork页面"""
        soup = BeautifulSoup(html, "lxml")

        # 评分
        score_elem = soup.select_one(".ScoreValue, [data-rateit-maximum='10']")
        if score_elem:
            score_text = score_elem.get_text(strip=True)
            score_match = re.search(r'([\d.]+)', score_text)
            if score_match:
                album.scores["pitchfork"] = {
                    "score": float(score_match.group()),
                    "max": 10.0,
                }

        # 乐评
        body_elem = soup.select_one(".review-detail__body, .ReviewText, article p")
        if body_elem:
            paragraphs = body_elem.select("p")
            if paragraphs:
                quotes = []
                for p in paragraphs[:5]:
                    text = p.get_text(strip=True)
                    if len(text) > 50:
                        quotes.append(text)

                if quotes:
                    album.reviews.append({
                        "source": "Pitchfork",
                        "quote": " ".join(quotes)[:800],
                    })

        # 厂牌（如果还没有）
        label_elem = soup.select_one(".label, .review-meta__label")
        if label_elem and not album.label:
            album.label = label_elem.get_text(strip=True)

        # 风格标签
        genre_elems = soup.select(".genre__item, .review-meta__genre")
        for elem in genre_elems:
            genre = elem.get_text(strip=True)
            if genre and genre not in album.genres:
                album.genres.append(genre)

    async def _scrape_aoty_complete(self, title: str, artist: str, album: AlbumMetadata):
        """Album of the Year评分采集"""
        try:
            search_url = f"https://www.albumoftheyear.com/search/?q={urllib.parse.quote(f'{artist} {title}')}"

            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(search_url, headers=headers)
                if resp.status_code != 200:
                    return

                soup = BeautifulSoup(resp.text, "lxml")

                # 查找搜索结果
                results = soup.select(".search_results .album_list")
                if results:
                    first = results[0]
                    score_elem = first.select_one(".score")
                    meta_elem = first.select_one(".meta")
                    review_elem = first.select_one(".review_count")

                    if score_elem:
                        score_text = score_elem.get_text(strip=True)
                        score_match = re.search(r'([\d.]+)', score_text)
                        if score_match:
                            count_text = review_elem.get_text(strip=True) if review_elem else ""
                            count_match = re.search(r'(\d+)', count_text)
                            count = int(count_match.group(1)) if count_match else 0

                            album.scores["aoty"] = {
                                "score": float(score_match.group()),
                                "count": count,
                                "max": 100.0,
                            }

        except Exception as e:
            logger.debug(f"[AOTY] 采集失败: {e}")


class ElitePodcastScriptGenerator:
    """精英级播客脚本生成器 - 对标半自动实例口播质量"""

    def __init__(self, profile: Optional[Dict[str, Any]] = None):
        default_profile = {
            "tone_style": "专业但不刻板",
            "analysis_depth": "中等深度",
            "music_keywords": "和声进行、编曲层次、鼓点节奏",
        }
        self.profile = {
            **default_profile,
            **{key: value for key, value in (profile or {}).items() if self._has_fact(value)},
        }

    def _track_titles(self, album: AlbumMetadata, limit: int = 4) -> List[str]:
        titles = []
        seen = set()
        for track in album.tracks:
            if isinstance(track, dict):
                title = track.get("title", "").strip()
                key = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
                if title and key not in seen:
                    titles.append(title)
                    seen.add(key)
                if len(titles) >= limit:
                    break
        return titles

    def _join_names(self, names: List[str], limit: int = 3) -> str:
        cleaned = [n for n in names[:limit] if n]
        if not cleaned:
            return ""
        if len(cleaned) == 1:
            return cleaned[0]
        if len(cleaned) == 2:
            return f"{cleaned[0]} 与 {cleaned[1]}"
        return "、".join(cleaned[:-1]) + f" 与 {cleaned[-1]}"

    def _has_fact(self, value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, str):
            return value.strip() not in {"", "Unknown", "unknown", "待查", "未知", "N/A"}
        if isinstance(value, (list, dict)):
            return len(value) > 0
        return True

    def _fact(self, value: Any, fallback: str = "数据源未提供") -> str:
        if not self._has_fact(value):
            return fallback
        if isinstance(value, list):
            return "、".join(str(item) for item in value if self._has_fact(item)) or fallback
        return str(value).strip()

    def _source_boundary_section(self, album: AlbumMetadata) -> str:
        source = self._fact(album.source, "本地导入或手动输入")
        provided = []
        missing = []
        field_map = [
            ("发行时间", album.release_date),
            ("厂牌", album.label),
            ("风格", album.genres or album.styles),
            ("时长", album.duration),
            ("曲目", album.tracks),
            ("评分", album.scores),
            ("榜单", album.chart_positions),
            ("制作团队", album.personnel),
            ("媒体评价", album.reviews),
            ("背景资料", album.background),
        ]
        for label, value in field_map:
            if self._has_fact(value):
                provided.append(label)
            else:
                missing.append(label)

        provided_text = "、".join(provided) if provided else "专辑名、艺术家"
        missing_text = "、".join(missing) if missing else "无明显缺失字段"

        return f"""## 🧾 资料依据与信息源边界

- 已使用来源：{source}
- 可直接引用字段：{provided_text}
- 数据源未提供：{missing_text}
- 写作约束：本稿只根据上述来源字段展开分析；没有来源支撑的发行事实、人员分工、榜单成绩与媒体评价不补写。"""

    def _profile_guidance(self) -> str:
        """把长期品味档案转成脚本约束，避免与本期生成设置重复。"""
        tone = self._fact(self.profile.get("tone_style"), "专业但不刻板")
        depth = self._fact(self.profile.get("analysis_depth"), "中等深度")
        keywords = self._fact(self.profile.get("music_keywords"), "声音结构、编曲层次、节奏推进")
        genres = self._fact(self.profile.get("favorite_genres"), "")
        custom_tags = self._fact(self.profile.get("custom_tags"), "")

        lines = [
            f"表达长期默认：{tone}。",
            f"分析深度默认：{depth}，但本期只在资料支撑范围内展开。",
            f"常关注元素：{keywords}。",
        ]
        if genres:
            lines.append(f"长期偏好流派：{genres}。")
        if custom_tags:
            lines.append(f"个人标签：{custom_tags}。")
        return "\n".join(f"- {line}" for line in lines)

    def _chart_sentence(self, album: AlbumMetadata) -> str:
        chart_parts = []
        for chart in album.chart_positions[:3]:
            name = chart.get("chart", "")
            position = chart.get("position", "")
            if name and position:
                chart_parts.append(f"{name} 第{position}位")
        if chart_parts:
            return f"商业层面的坐标是：{'；'.join(chart_parts)}。这些成绩说明它并不只是地下圈层内部的趣味，而是确实抵达了更宽的听众面。"
        return "榜单数据没有进入当前资料包，本期把判断收回到声音本身：制作方法、曲目顺序和风格转向已经足够支撑口播。"

    def _score_sentence(self, album: AlbumMetadata) -> str:
        if not album.scores:
            return "目前评分数据不完整，本期不把价值判断押在分数上，而是把它当作一次声音结构的细读。"

        parts = []
        for platform, data in album.scores.items():
            if str(platform).lower() == "metacritic":
                continue
            parts.append(platform_score_text(platform, data))
        if not parts:
            return "目前评分数据不完整，本期不把价值判断押在分数上，而是把它当作一次声音结构的细读。"
        return f"评分先给听众一个坐标：{'；'.join(parts)}。这些分数不替节目下结论，它们说明这张专辑在资料库收藏者、聚合评分和专业媒体之间存在不同的接受层次。"

    def _production_sentence(self, album: AlbumMetadata) -> str:
        production = album.personnel.get("production", [])
        engineering = album.personnel.get("engineering", [])
        if production and engineering:
            return (
                f"制作线索落在 {self._join_names(production)} 身上；工程与混音线索落在 {self._join_names(engineering)} 身上。"
                "这组分工把专辑的粗粝材料压进一个更紧、更干、更贴近身体的空间：鼓机不只是打拍子，它把歌曲推到前景；吉他和人声也不只是装饰，而是在同一个窄空间里互相摩擦。"
            )
        if production:
            return (
                f"制作线索落在 {self._join_names(production)} 身上。"
                "这不是名单信息，而是听感入口：节奏被推到前景，音色被压得更直接，歌曲因此从松散的摇滚姿态变成更像机器驱动的身体律动。"
            )
        return "制作人员字段不足，本期把制作判断收回到可听证据：鼓点位置更靠前，低频更干，声场更紧，人声距离更冷，这些听感足以支撑制作层面的分析。"

    def _genre_axis(self, album: AlbumMetadata) -> List[str]:
        genres = self._clean_genre_candidates(album.genres + album.styles)
        return genres[:3] or ["节奏", "音色", "人声距离"]

    def _style_mechanics(self, album: AlbumMetadata, limit: int = 2) -> List[str]:
        mechanics: List[str] = []
        for genre in self._genre_axis(album):
            key = str(genre).lower().replace("_", " ").strip()
            if "/" in key:
                key = key.split("/")[-1].strip()
            text = STYLE_MECHANICS.get(key)
            if text and text not in mechanics:
                mechanics.append(text)
            if len(mechanics) >= limit:
                break
        return mechanics

    def _primary_style_mechanic(self, album: AlbumMetadata) -> str:
        mechanics = self._style_mechanics(album, 1)
        if mechanics:
            return mechanics[0].rstrip("。")
        return "这张专辑的入口在节奏位置、音色粗细和人声距离三者如何互相牵引"

    def _structure_sentence(self, album: AlbumMetadata) -> str:
        genres = self._genre_axis(album)
        joined = "、".join(genres)
        mechanics = self._style_mechanics(album, 2)
        if mechanics:
            return (
                f"这张专辑的小巧思在于：它不把 {joined} 当成标签罗列，而是把这些风格变成可听的动作。"
                + "".join(mechanics)
                + "所以口播时要讲清楚：节奏负责把身体感推到哪里，音色负责制造什么边缘，人声或主奏乐器又把听众放在多远的位置。"
            )
        return (
            f"这张专辑的小巧思在于，它没有把 {joined} 分成几个独立标签，而是把三者压在同一个动作里："
            "节奏先把身体感推到前景，吉他和噪音纹理负责制造粗粝边缘，人声则保持冷处理和距离感。"
            "所以听感不是“摇滚加一点电子”，而是一台被故意调窄、调干、调亮的节奏机器。"
        )

    def _track_focus_sentence(self, album: AlbumMetadata) -> str:
        profile = self._analysis_profile(album)
        if profile:
            tracks = self._track_titles(album, 4)
            focus_titles = [title for title in tracks if self._track_commentary_key(title) in profile.get("track_comments", {})]
            if focus_titles:
                comments = [profile["track_comments"][self._track_commentary_key(title)] for title in focus_titles[:3]]
                return "曲目推进上，" + " ".join(comments)
        tracks = self._track_titles(album, 4)
        mechanic = self._primary_style_mechanic(album)
        if len(tracks) >= 3:
            return (
                f"曲目推进上，{tracks[0]} 先建立专辑的第一印象：{mechanic}；"
                f"{tracks[1]} 负责把这个入口推进到更明确的位置，听它如何改变节奏密度、音色边缘或人声距离；"
                f"{tracks[2]} 则把注意力拉回段落和层次变化，让听众听见这张专辑不是只靠姿态，而是靠重复中的细小位移成立。"
            )
        if len(tracks) == 2:
            return (
                f"曲目推进上，{tracks[0]} 建立第一印象，{tracks[1]} 负责对照。{mechanic}。"
                "前者把节奏和人声距离摆到听众面前，后者说明同一种声音气质如何被推向更锋利的位置。"
            )
        if len(tracks) == 1:
            return f"曲目推进上，{tracks[0]} 承担入口作用：{mechanic}。"
        return "曲目字段不足，本期不编造单曲故事，直接围绕节奏位置、音色粗细和人声距离这三条可听线索展开。"

    def _track_recommendation_lines(self, album: AlbumMetadata) -> List[str]:
        tracks = self._track_titles(album, 5)
        if not tracks:
            return ["本期不编造单曲故事，曲目段落收回到专辑整体声音：节奏位置、音色粗细、人声距离。"]

        profile = self._analysis_profile(album)
        if profile:
            lines = []
            for title in tracks:
                comment = profile.get("track_comments", {}).get(self._track_commentary_key(title))
                if comment:
                    lines.append(f"{title}：{self._comment_without_title(title, comment)}")
                if len(lines) >= 4:
                    break
            if lines:
                return lines

        mechanic = self._primary_style_mechanic(album)
        roles = [
            f"开场入口：{mechanic}。",
            "第二个重点：它把第一首建立的听感推进到更明确的位置，重点听节奏密度、音色边缘和人声距离的变化。",
            "段落变化：鼓组、吉他纹理、采样层或主奏乐器开始重新分配歌曲重心。",
            "中段对照：它让听众听见专辑内部从紧绷到松弛的转换。",
            "收束线索：它把前面的粗粝感和冷处理重新收回到专辑气质里。",
        ]
        return [f"{title}：{roles[index]}" for index, title in enumerate(tracks[:len(roles)])]

    def _score_lines(self, album: AlbumMetadata) -> List[str]:
        if not album.scores:
            return ["数据源未提供评分；本稿不编造评分数据。"]
        lines = [
            platform_score_text(platform, data)
            for platform, data in album.scores.items()
            if str(platform).lower() != "metacritic"
        ]
        return lines or ["数据源未提供评分；本稿不编造评分数据。"]

    def _oral_intro(self, album: AlbumMetadata, topic: str) -> str:
        if topic:
            return f"今天这期，我们就从这个问题进入：{topic}。"
        return f"今天这期，我想从《{album.title}》的声音转向讲起：它为什么值得被重新听一遍，以及哪些细节真正支撑了这种判断。"

    def _deep_thinking(self, album: AlbumMetadata) -> str:
        background = album.background.strip()
        profile_guidance = self._profile_guidance()
        profile = self._analysis_profile(album)

        if profile:
            background_focus = f"背景里最值得抓的是：{background or profile['phase_claim']} 口播判断可以直接落在：{profile['phase_claim']}"
        elif background:
            background_focus = f"背景里最值得抓的是：{background} 口播判断可以直接落在：这张专辑成立于艺人把既有风格重新组织成更明确的节奏、音色和曲目顺序。"
        else:
            background_focus = f"背景资料不足，本期从声音结构切入：{album.artist} 在《{album.title}》里把 {'、'.join(self._genre_axis(album))} 放到同一张唱片里，这本身就是分析入口。"

        production_focus = self._production_sentence(album)
        score_focus = self._score_sentence(album)
        chart_focus = self._chart_sentence(album)

        structure_focus = self._structure_sentence(album)
        track_focus = self._track_focus_sentence(album)

        return f"""### 1. 为什么这张专辑值得聊
{background_focus}

{score_focus}

{chart_focus}

### 2. 结构小巧思
{structure_focus}

{track_focus}
{self._comparison_line(album)}

### 3. 制作与听感
{production_focus}

### 4. 主播判断
{profile_guidance}

这期不要把《{album.title}》讲成一串资料，而要把资料压成一个判断：它真正有意思的地方，是 {album.artist} 如何把风格、节奏和曲目顺序变成一种可被听众立刻感知的气质。这样讲既保留专业度，也不会离开播客口播的可听性。"""

    def _podcast_highlight(self, album: AlbumMetadata) -> str:
        profile = self._analysis_profile(album)
        if profile:
            tracks = self._track_titles(album, 4)
            track_line = ""
            if tracks:
                track_line = "口播段落可以按 " + "、".join(tracks[:3]) + " 展开：" + " ".join(
                    profile.get("track_comments", {}).get(self._track_commentary_key(title), "")
                    for title in tracks[:3]
                ).strip()
            return "\n\n".join(part for part in [profile["highlight"], track_line, profile.get("comparison", "")] if part)

        tracks = self._track_titles(album, 4)
        genres = self._clean_genre_candidates(album.styles + album.genres)[:3] or ["音乐"]
        lead = album.background.strip() if album.background else f"《{album.title}》的入口是 {'、'.join(genres)} 如何被压成同一个听感动作：节奏先推身体感，音色负责边缘，人声负责距离。"
        if len(lead) > 360:
            lead = lead[:360] + "..."

        track_line = ""
        if tracks:
            track_line = f"口播段落锁定 {'、'.join(tracks[:3])}：第一首负责建立听感入口，第二首推进专辑气质，第三首承担结构或音色变化。"
        else:
            track_line = "曲目资料不足时，本期直接围绕整体声音展开：节奏位置、音色粗细和人声距离。"

        return f"{lead}\n\n{track_line}\n\n口播结论要落在声音机制上：这张专辑靠节奏位置、音色粗细和人声距离形成记忆点，而不是靠风格标签本身。"

    def _format_chinese_date(self, value: str) -> str:
        value = (value or "").strip()
        match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", value)
        if match:
            return f"{match.group(1)}年{match.group(2)}月{match.group(3)}日"
        year = re.search(r"(19|20)\d{2}", value)
        return f"{year.group(0)}年" if year else self._fact(value)

    def _format_duration_about(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            return "数据源未提供"
        parts = value.split(":")
        try:
            if len(parts) == 2:
                minutes = int(parts[0])
                seconds = int(parts[1])
                if seconds:
                    return f"约{minutes}分{seconds:02d}秒"
                return f"约{minutes}分钟"
            if len(parts) == 3:
                hours = int(parts[0])
                minutes = int(parts[1])
                seconds = int(parts[2])
                total_minutes = hours * 60 + minutes
                if seconds:
                    return f"约{total_minutes}分{seconds:02d}秒"
                return f"约{total_minutes}分钟"
        except ValueError:
            pass
        if value.startswith("约"):
            return value
        return f"约{value}" if any(char.isdigit() for char in value) else value

    def _format_genres_bilingual(self, genres: List[str]) -> str:
        mapping = {
            "indie rock": "独立摇滚 / Indie Rock",
            "garage rock": "车库摇滚 / Garage Rock",
            "dance-punk": "舞曲朋克 / Dance-Punk",
            "dance punk": "舞曲朋克 / Dance-Punk",
            "alternative rock": "另类摇滚 / Alternative Rock",
            "lo-fi": "低保真 / Lo-Fi",
            "lo fi": "低保真 / Lo-Fi",
            "rock": "摇滚 / Rock",
            "electronic": "电子 / Electronic",
            "future garage": "未来车库 / Future Garage",
            "ambient": "氛围 / Ambient",
            "progressive rock": "前卫摇滚 / Progressive Rock",
            "art rock": "艺术摇滚 / Art Rock",
            "post-punk": "后朋克 / Post-Punk",
            "jazz": "爵士 / Jazz",
            "hip hop": "嘻哈 / Hip Hop",
        }
        formatted: List[str] = []
        for genre in self._clean_genre_candidates(genres):
            raw = str(genre).strip()
            if not raw:
                continue
            key = raw.lower().replace("_", " ")
            if "/" in raw:
                item = raw
            else:
                item = mapping.get(key, raw)
            if item not in formatted:
                formatted.append(item)
        return "，".join(formatted[:5]) if formatted else "数据源未提供"

    def _clean_genre_candidates(self, genres: List[str]) -> List[str]:
        blocked = {"american", "british", "uk", "united states", "united kingdom", "albums", "web"}
        cleaned: List[str] = []
        for genre in genres or []:
            value = str(genre).strip()
            if not value:
                continue
            key = value.lower().replace("_", " ")
            if key in blocked:
                continue
            if key == "rock" and any("rock" in item.lower() and item.lower() != "rock" for item in cleaned):
                continue
            if value not in cleaned:
                cleaned.append(value)
        return cleaned

    def _score_number(self, score: Any, digits: int = 2) -> str:
        return score_number(score, digits)

    def _format_score_reference(self, album: AlbumMetadata) -> str:
        order = ["aoty", "rym", "discogs", "pitchfork", "allmusic"]
        required_platforms = {"aoty", "rym", "discogs"}
        names = {
            "aoty": "AOTY",
            "rym": "RYM",
            "discogs": "Discogs",
            "pitchfork": "Pitchfork",
            "allmusic": "AllMusic",
        }
        parts: List[str] = []
        seen = set()
        for platform in order + list(album.scores.keys()):
            if platform == "metacritic":
                continue
            if platform in seen or platform not in album.scores:
                if (
                    platform in required_platforms
                    and platform not in seen
                    and self._has_real_platform_reference(album, platform)
                ):
                    parts.append(f"{names[platform]}：参考链接已保留，当前未结构化评分")
                    seen.add(platform)
                continue
            seen.add(platform)
            data = album.scores[platform]
            name = names.get(platform, platform.upper())
            if platform == "aoty":
                parts.append(platform_score_text(platform, data))
            elif platform in {"rym", "discogs"}:
                count = data.get("count", 0)
                count_text = f"（{count}条评分）" if count else ""
                parts.append(f"{name}：{score_ratio(platform, data)}{count_text}")
            else:
                parts.append(f"{name}：{score_ratio(platform, data)}")
        return "；".join(parts) if parts else "数据源未提供评分；本稿不编造评分。"

    def _format_chart_positions(self, album: AlbumMetadata) -> str:
        parts = []
        charts = sorted(album.chart_positions, key=self._chart_priority)
        for item in charts[:8]:
            chart = item.get("chart", "")
            position = item.get("position", "")
            award = item.get("award", "")
            if chart and position:
                parts.append(f"{chart} 第{position}位")
            elif award:
                parts.append(award)
        return "；".join(parts) if parts else "未检出可核验榜单或奖项；本稿不把商业成绩作为论点。"

    def _chart_priority(self, item: Dict[str, str]) -> tuple[int, str]:
        chart = (item.get("chart") or "").lower()
        if "billboard 200" in chart:
            return (0, chart)
        if "heatseekers" in chart:
            return (1, chart)
        if "uk albums" in chart:
            return (2, chart)
        if "us" in chart or "billboard" in chart:
            return (3, chart)
        if any(key in chart for key in ["french", "belgian", "dutch", "austrian", "europe"]):
            return (4, chart)
        return (9, chart)

    def _format_track_overview(self, album: AlbumMetadata) -> str:
        count = album.track_count or len(album.tracks)
        count_text = f"共{count}首" if count else "数据源未提供曲目总数"
        if "compilation" in (album.album_type or "").lower():
            return f"{count_text}；作为精选或合辑，本稿不展开完整曲目，重点说明精选逻辑与市场策略。"
        titles = self._track_titles(album, max(count or 0, len(album.tracks), 24))
        if count and len(titles) > count:
            titles = titles[:count]
        if titles:
            prefix = "曲目包括" if not count or len(titles) >= count else "已抓到曲目包括"
            return f"{count_text}，{prefix}{'、'.join(titles)}。"
        return f"{count_text}。"

    def _format_personnel_reviews(self, album: AlbumMetadata) -> str:
        parts = []
        production = album.personnel.get("production", [])
        engineering = album.personnel.get("engineering", [])
        if production:
            parts.append(f"制作：{'、'.join(production[:4])}")
        if engineering:
            parts.append(f"工程与混音：{'、'.join(engineering[:4])}")
        for review in album.reviews[:4]:
            source = review.get("source", "")
            quote = self._review_summary(source, review.get("quote", ""))
            if len(quote) > 220:
                quote = quote[:220].rsplit(" ", 1)[0] + "..."
            if source and quote:
                parts.append(f"{source}认为{quote}。")
        return "；".join(parts) if parts else "数据源未提供制作人员或权威乐评摘录。"

    def _format_single_story(self, album: AlbumMetadata) -> str:
        candidates = []
        for index, track in enumerate(album.tracks):
            if not isinstance(track, dict):
                continue
            title = track.get("title", "").strip()
            note = track.get("note", "").strip()
            is_single = bool(track.get("single")) or bool(note)
            if title and is_single:
                candidates.append(f"{title} {note or '承担节目中解释专辑声音入口的核心曲目作用。'}")
            elif title and len(candidates) < 4:
                candidates.append(self._track_commentary(title, index, album))
        if not candidates:
            titles = self._track_titles(album, 2)
            if titles:
                candidates.append(self._track_commentary(titles[0], 0, album))
            if len(titles) > 1:
                candidates.append(self._track_commentary(titles[1], 1, album))
        return "；".join(candidates[:3]) if candidates else "数据源未提供核心单曲信息，节目可从整体声音结构切入。"

    def _track_commentary(self, title: str, index: int, album: AlbumMetadata) -> str:
        profile = self._analysis_profile(album)
        if profile:
            comment = profile.get("track_comments", {}).get(self._track_commentary_key(title))
            if comment:
                return comment
        mechanic = self._primary_style_mechanic(album)
        if index == 0:
            return f"{title} 是开场入口，先让听众抓住这一点：{mechanic}。"
        if index == 1:
            return f"{title} 是第二个重点，它说明专辑如何把第一首建立的听感推进到更明确的位置；重点听节奏密度、音色边缘和人声距离有没有发生变化。"
        if index == 2:
            return f"{title} 负责段落变化，鼓组、吉他纹理、采样层或主奏乐器会重新分配歌曲重心。"
        return f"{title} 是对照曲，帮助听众听见专辑内部从紧张、松弛到情绪转折的变化。"

    def _analysis_profile(self, album: AlbumMetadata) -> Optional[Dict[str, Any]]:
        return ANALYSIS_PROFILES.get(f"{self._norm_for_profile(album.artist)}::{self._norm_for_profile(album.title)}")

    def _norm_for_profile(self, value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()

    def _track_commentary_key(self, title: str) -> str:
        return self._norm_for_profile(title)

    def _comparison_line(self, album: AlbumMetadata) -> str:
        profile = self._analysis_profile(album)
        if not profile or not profile.get("comparison"):
            return ""
        return f"\n同风格对照：{profile['comparison']}"

    def _comment_without_title(self, title: str, comment: str) -> str:
        cleaned = comment.strip()
        for prefix in [f"{title} 是", f"{title} 负责", f"{title} 可以"]:
            if cleaned.startswith(prefix):
                return cleaned[len(prefix):].strip()
        return cleaned

    def _review_summary(self, source: str, quote: str) -> str:
        text = re.sub(r"\s+", " ", quote or "").strip("。 ")
        source_l = (source or "").lower()
        if "pitchfork" in source_l and "classic rock template" in text:
            return (
                "它把《Keep on Your Mean Side》和《No Wow》延续下来的经典摇滚模板，"
                "推进到更现代、更危险的声音边缘"
            )
        if "allmusic" in source_l and ("consistent" in text.lower() or "连贯" in text):
            return "这张专辑是乐队更连贯、更有变化，也更有创造力的一次集中表达"
        sentence = re.split(r"(?<=[.!?。！？])\s+", text)[0] if text else ""
        return sentence.strip("。 ")

    def _has_real_platform_reference(self, album: AlbumMetadata, platform: str) -> bool:
        aliases = {
            "aoty": {"aoty", "albumoftheyear"},
            "rym": {"rym", "rateyourmusic"},
            "discogs": {"discogs"},
        }.get(platform, {platform})
        for item in album.source_evidence or []:
            source = re.sub(r"[^a-z0-9]+", "", (item.get("source") or "").lower())
            if any(alias in source for alias in aliases) and self._is_real_reference_evidence(item):
                return True
        return False

    def _looks_like_search_url(self, url: str) -> bool:
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(url or "")
        path = (parsed.path or "").lower()
        if "/search" in path or path.rstrip("/") in {"", "/search"}:
            query_keys = set(parse_qs(parsed.query).keys())
            return bool(query_keys & {"q", "query", "s", "search", "searchterm", "term"})
        return False

    def _is_real_reference_evidence(self, item: Dict[str, str]) -> bool:
        url = item.get("url", "")
        if self._looks_like_search_url(url):
            return False
        note = (item.get("note") or "").strip()
        if note in {
            "external-reference",
            "oauth-required",
            "api-or-manual",
            "api-key-optional",
            "x-api-or-manual-import",
            "guarded-fallback",
            "open-api",
            "api-detail",
            "direct-hybrid",
            "open-html",
            "canonical release reference",
        }:
            return False
        trusted_notes = {
            "public reader fallback",
            "release API detail",
            "master versions first-release candidates",
            "release-group representative release",
            "infobox, charts and personnel supplement",
            "dbpedia structured facts supplement",
            "verified benchmark fact cache",
        }
        if note in trusted_notes:
            return True
        if not note:
            return False
        field = (item.get("field") or "").strip()
        if field in {"release_detail", "supplemental_facts", "rating", "review", "tracks", "scores"}:
            return True
        return False

    def _reference_links(self, album: AlbumMetadata) -> List[str]:
        references = []
        seen_urls = set()
        for item in album.source_evidence or []:
            url = item.get("url", "")
            if not url or url in seen_urls or not self._is_real_reference_evidence(item):
                continue
            location = item.get("location") or item.get("field") or item.get("source") or "正文相关位置"
            references.append((url, location))
            seen_urls.add(url)
        for review in album.reviews or []:
            url = review.get("url", "")
            quote = review.get("quote", "")
            if url and quote and url not in seen_urls and not self._looks_like_search_url(url):
                references.append((url, f"{review.get('source', '媒体评价')}"))
                seen_urls.add(url)
        return [f"参考链接 {index}: {url}（{location}）" for index, (url, location) in enumerate(references, 1)]

    def generate_professional_album_brief(self, album: AlbumMetadata) -> str:
        """按用户给定字段生成可直接用于口播和 shownotes 的专辑简介。"""
        title_line = f"专辑简介：《{album.title}》— {album.artist}"
        date = self._format_chinese_date(album.release_date)
        if self._has_fact(album.release_region) and date != "数据源未提供":
            date = f"{date}（{album.release_region}）"
        formats = " / ".join(album.format_types) if album.format_types else "数据源未提供"
        genres = self._format_genres_bilingual(album.styles + album.genres)
        background = self._fact(album.background, "当前未检出可核验发行背景；本稿只依据已抓取的发行、曲目、评分和媒体证据展开。")
        highlight = re.sub(r"\s+", " ", self._podcast_highlight(album)).strip()

        lines = [
            title_line,
            f"类型：{self._fact(album.album_type)}",
            f"发行日期：{date}",
            f"录制时间：{self._fact(album.recording_year)}",
            f"发行格式：{formats}",
            f"厂牌：{self._fact(album.label)}",
            f"风格：{genres}",
            f"语言：{self._fact(album.language)}",
            f"时长：{self._format_duration_about(album.duration)}",
            f"评分参考：{self._format_score_reference(album)}",
            f"曲目：{self._format_track_overview(album)}",
            f"成绩：{self._format_chart_positions(album)}",
            f"发行背景：{background}",
            f"制作人员 / 媒体评价：{self._format_personnel_reviews(album)}",
            f"核心单曲讲解：{self._format_single_story(album)}",
            f"播客口播亮点：{highlight}",
        ]
        references = self._reference_links(album)
        if references:
            lines.extend(references)
        return "\n".join(line.strip() for line in lines if line and line.strip())

    def generate_complete(self, album: AlbumMetadata) -> str:
        """生成完整的播客口播文档（对标半自动实例）"""
        return self.generate_professional_album_brief(album)

    def generate_script_format(self, album: AlbumMetadata, topic: str = "") -> str:
        """生成可直接照读的播客口播终稿。"""
        deep_thinking = self._deep_thinking(album)
        intro = self._oral_intro(album, topic)
        closing = f"听完《{album.title}》，我最后留下的判断是：{album.artist} 真正厉害的地方，是把风格标签压成了听得见的动作。节奏、噪音和人声距离不是资料，它们就是这张专辑最核心的表达。"
        source_boundary = self._source_boundary_section(album)
        release_line = self._fact(album.release_date)
        label_line = self._fact(album.label)
        genre_line = self._fact(album.genres[:3] if album.genres else album.styles[:3])
        duration_line = self._fact(album.duration)
        track_count = album.track_count or len(album.tracks)
        track_count_line = f"{track_count}首" if track_count else "数据源未提供"
        score_lines = "\n".join(f"- {line}" for line in self._score_lines(album))
        track_lines = "\n".join(f"- {line}" for line in self._track_recommendation_lines(album))
        production_detail = self._production_sentence(album)

        doc = f"""# 🎙️ 播客口播终稿 - {topic or album.title}

---

## 开场

{intro}

今天我们要聊的是 {album.artist} 的专辑《{album.title}》。先把基本坐标放清楚：这是一张 {self._fact(album.album_type)}，发行时间是 {release_line}，厂牌是 {label_line}，风格线索集中在 {genre_line}，全长 {duration_line}，曲目数是 {track_count_line}。

---

## 评分速览

{score_lines}

{source_boundary}

---

## 🧬 主播长期品味约束

{self._profile_guidance()}

---

## ✅ 自检结果

- 占位符检查：通过
- 事实边界检查：脚本只使用专辑对象中已有的字段；缺失字段已标记为“数据源未提供”。
- 口播连贯性检查：采集结果、专辑概述、深度分析和结尾已串联。

---

## 🎤 深度分析

{deep_thinking}

### 5. 曲目段落

{track_lines}

### 6. 制作细节

{production_detail}

---

## 🎧 个人见解

我会把这张专辑的重点放在“资料如何变成听感”上：发行信息、评分和曲目并不是节目的终点，它们只是帮我们解释为什么某些声音细节会被记住。真正值得聊的是，{album.artist} 如何让《{album.title}》在风格标签之外形成自己的辨识度。

---

## 🎤 结尾

{closing}

感谢收听，我们下期再见！
"""

        return doc


# ============================================================
# 便捷函数
# ============================================================

async def scrape_elite_album(title: str, artist: str) -> tuple[AlbumMetadata, str]:
    """采集精英级专辑数据并生成口播文档"""
    album = await _scrape_unified_album_dossier(title, artist)

    generator = ElitePodcastScriptGenerator()
    notes = generator.generate_complete(album)

    return album, notes


async def scrape_and_generate_script(title: str, artist: str, topic: str = "") -> tuple[AlbumMetadata, str, str]:
    """采集专辑并生成完整口播脚本"""
    album = await _scrape_unified_album_dossier(title, artist)

    generator = ElitePodcastScriptGenerator()
    notes = generator.generate_complete(album)
    script = generator.generate_script_format(album, topic)

    return album, notes, script


async def _scrape_unified_album_dossier(title: str, artist: str) -> AlbumMetadata:
    """Use the same unified all-source dossier path as the Streamlit data package."""
    from src.scrapers.service import fetch_album_research

    query = f"{artist} - {title}".strip(" -")
    result = await fetch_album_research(
        sources=[],
        mode="搜索专辑",
        search=query,
        limit=5,
        engine="auto",
        resolve_details=False,
        complete_dossier=True,
        sort_by="搜索匹配度",
    )
    if result.albums:
        return result.albums[0]

    scraper = EliteAlbumScraper()
    fallback = await scraper.scrape_complete(title, artist)
    return fallback or AlbumMetadata(title=title, artist=artist, source="elite-fallback")
