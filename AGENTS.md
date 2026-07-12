# 音乐播客生成器 (Music Podcast Generator)

## 0. Repository operating contract

This section is the execution contract for Codex and other engineering agents. The product notes below remain useful context but may describe older implementation stages.

### Read before editing

1. Read README.md and SOURCE_OF_TRUTH.md.
2. Read .ai-bridge/PROJECT_STATE.md and .ai-bridge/HANDOFF.md.
3. Read the three most recent files in .ai-bridge/sessions/.
4. Read materials/manifest.csv and media/manifest.csv.
5. Check git status --short --branch, git lfs status, and active locks.

### Repository boundary

- Commit first-party source, tests, configuration templates, documentation, and portable handoff state.
- Never commit .env, credentials, personal taste data, crawler caches, episode drafts, raw media, virtual environments, or machine-local agent settings.
- The local D4Vinci/Scrapling checkout is an upstream reference. Do not stage it as a nested repository, gitlink, or vendored tree.
- codex.md is a local historical work log. Current portable facts belong in .ai-bridge/.
- New data fixtures or binary assets require origin, rights, privacy, hash, and storage entries in a manifest.

### Environment and commands

Use Python 3.12 in .venv. Do not reuse venv/ or .scrapling-venv/ copied from another operating system.

Windows setup:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt

Run the application:

    .\start.ps1

Fast verification:

    python -m unittest discover -s tests
    python scripts/verify_podcast_workflow.py

Public-repository gate:

    powershell -ExecutionPolicy Bypass -File scripts/windows/check_public_repo.ps1 -RunTests

Live crawler audits are separate, network-dependent checks. Record the exact command and date. Never manufacture missing source facts when a site is unavailable.

### Collaboration rules

- Start work only from a clean, synchronized branch.
- Use focused feature or fix branches and pull requests.
- Do not force-push main.
- Preserve unrelated user changes.
- For a conflict, stop automated pull/push, create a safety branch, and arbitrate using SOURCE_OF_TRUTH.md and recent session evidence.
- At the end of meaningful work, update PROJECT_STATE.md, HANDOFF.md, the device note, and a session summary before pushing.

---

## 项目定位

**个人本地工作流工具**：运行在本地，数据存储在本地，通过Web界面可视化管理播客制作全流程。

不是SaaS，是你的个人AI播客助理 + 知识管理系统。

---

## 核心愿景

你的播客风格是**深度音乐分析**（音乐结构的小巧思），所以需要一个"个人品味蒸馏"系统：

> 训练一个懂你品味的AI分身，学习你喜欢的音乐、分析视角、表达方式，然后帮你生成播客初稿，你再润色修正。

---

## 三大核心模块

### 1. 数据采集层 (Scrapers)

爬取外部音乐数据，作为播客素材来源：

| 平台 | 数据类型 | 用途 | 爬虫方案 |
|------|---------|------|----------|
| RateYourMusic (RYM) | 高分专辑、用户评分、评论 | 深度内容素材 | curl_cffi / Playwright |
| Pitchfork | 乐评、榜单、Best New Music | 行业观点 | curl_cffi / Playwright |
| Discogs | 专辑信息、版本数据、曲目 | 资料补充 | curl_cffi / API |
| Apple Music / Spotify | 播放列表、收藏 | 你的品味数据来源 | OAuth API |
| MusicBrainz | 开放音乐数据库 | 免费数据源 | httpx API (已验证) |

### 2. 个人品味蒸馏层 (Distiller) ⭐核心模块

```
┌──────────────────────────────────────────────────────┐
│                   个人品味蒸馏系统                     │
├──────────────────────────────────────────────────────┤
│  ① 品味档案 (Taste Profile)                         │
│     - 你的收藏专辑列表                                 │
│     - 你的评分习惯（喜欢的流派、评分偏好）               │
│     - 你的关注艺术家                                   │
│                                                      │
│  ② 风格指纹 (Style Fingerprint)                      │
│     - 分析视角（结构分析？文化背景？技术细节？）         │
│     - 表达方式（专业术语？通俗易懂？情怀向？）           │
│     - 播客调性（幽默？深度？闲聊？）                    │
│                                                      │
│  ③ 知识图谱 (Knowledge Graph)                        │
│     - 你了解的音乐领域                                │
│     - 你偏好的分析深度                                │
│     - 你常提及的音乐巧思/术语                          │
└──────────────────────────────────────────────────────┘
```

**输入**：你的RYM收藏、Spotify播放列表、历年博客文本
**输出**：个性化Prompt模板 + 品味向量

### 3. 内容生成层 (Generator)

```
输入数据 + 品味蒸馏结果 ──▶ AI生成初稿 ──▶ 你修正润色 ──▶ 最终发布
```

生成内容：
- 播客脚本（Markdown格式，含音乐分析视角）
- 配套文案（微博/公众号草稿）
- 内容规划（选题推荐、热搜对比）

---

## 工作流程（本地运行）

```
┌────────────────────────────────────────────────────────────────────┐
│                         Web界面 (Streamlit)                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │ 数据看板 │  │ 选题工具  │  │ 生成器   │  │ 归档管理 │          │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘          │
└────────────────────────────┬─────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   数据采集      │  │   品味蒸馏      │  │   内容生成      │
│   (Scrapers)    │  │   (Distiller)   │  │   (Generator)   │
└────────┬────────┘  └────────┬────────┘  └────────┬────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────────────────────────────────────────────────┐
│                     本地数据存储                              │
│  data/                                                        │
│  ├── raw/          # 原始爬取数据 (JSON/Markdown)            │
│  ├── taste/         # 品味档案、个人数据                      │
│  ├── episodes/      # 每期博客归档                            │
│  │   ├── ep001_2024-01/                                      │
│  │   │   ├── input.json      # 本期输入数据                  │
│  │   │   ├── draft_v1.md     # AI初稿                        │
│  │   │   ├── draft_v2.md     # 你修正版                      │
│  │   │   ├── final.md        # 最终定稿                      │
│  │   │   └── social_post.md  # 配套文案                      │
│  │   └── ep002_2024-02/                                      │
│  └── exports/       # 导出目录                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 每期博客归档结构

每期播客对应一个文件夹，统一命名格式：

```
episodes/
└── {期号}_{年月}/
    ├── _meta.yaml           # 元信息（主题、来源、生成时间）
    ├── raw_data.json        # 本期使用的原始数据
    ├── ai_draft.md          # AI生成的初稿
    ├── final_draft.md       # 你润色后的版本
    ├── social_card.md       # 社交媒体文案
    └── assets/              # 配图、视频等资源
        └── cover_idea.md    # 封面创意说明
```

---

## 项目结构

```
音乐播客/
├── AGENTS.md                 # 本文件
├── README.md                 # 项目说明
├── requirements.txt          # 依赖
├── .env                      # 本地环境变量（API密钥）
│
├── src/
│   ├── main.py               # Streamlit应用入口 (v6.0)
│   ├── config.py             # 配置
│   │
│   ├── scrapers/             # 数据采集
│   │   ├── __init__.py
│   │   ├── base.py           # 基础爬虫基类
│   │   ├── musicbrainz.py    # MusicBrainz (已验证)
│   │   ├── rym.py            # RYM基础版
│   │   ├── pitchfork.py      # Pitchfork基础版
│   │   ├── discogs.py        # Discogs基础版
│   │   ├── playwright_scraper.py  # Playwright爬虫
│   │   │
│   │   ├── advanced_base.py      # ⭐高级爬虫基类 (curl_cffi)
│   │   ├── advanced_rym.py       # RYM高级版
│   │   ├── advanced_discogs.py   # Discogs高级版
│   │   └── advanced_pitchfork.py # Pitchfork高级版
│   │
│   ├── distiller/            # ⭐个人品味蒸馏（核心）
│   │   ├── __init__.py
│   │   ├── profile.py        # 品味档案构建
│   │   ├── fingerprint.py   # 风格指纹提取
│   │   ├── knowledge.py     # 知识图谱
│   │   └── prompt_builder.py # 个性化Prompt生成
│   │
│   ├── generator/            # 内容生成
│   │   ├── __init__.py
│   │   ├── script.py         # 播客脚本
│   │   ├── social.py         # 社交文案
│   │   └── planner.py        # 选题规划
│   │
│   ├── storage/              # 本地存储
│   │   ├── __init__.py
│   │   ├── file_manager.py   # 文件归档管理
│   │   └── db.py             # SQLite（可选）
│   │
│   └── ui/                   # 界面组件
│       ├── __init__.py
│       ├── theme.py          # PRTS战术终端主题 (v7.0)
│       ├── dashboard.py
│       ├── generator_ui.py
│       └── archive_ui.py
│
├── data/                      # 本地数据目录
│   ├── raw/                   # 爬取原始数据
│   ├── taste/                 # 品味蒸馏结果
│   │   ├── profile.json       # 你的品味档案
│   │   ├── fingerprint.json   # 风格指纹
│   │   └── knowledge.yaml     # 知识图谱
│   ├── episodes/              # 每期博客归档
│   └── cache/                 # 临时缓存
│
├── notebooks/                  # 分析笔记本
└── scripts/                   # 辅助脚本
```

---

## Web界面功能

| 页面 | 功能 |
|------|------|
| **数据看板** | 显示爬取的数据统计、热门专辑、热度对比 |
| **数据采集** | 选择平台→采集模式→引擎→获取完整专辑数据→打包导出 |
| **选题中心** | AI推荐选题、热度趋势、你的品味匹配度 |
| **生成器** | 选择数据源 → 生成播客初稿 → 编辑润色 |
| **归档管理** | 浏览每期博客、查看修改历史、导出 |

---

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 爬虫 | `curl_cffi` + `httpx` | 模拟浏览器TLS指纹，绕过反爬 |
| 爬虫备选 | `Playwright` + `undetected-chromedriver` | 浏览器自动化，绕过Cloudflare |
| AI调用 | Codex API / GPT | 脚本生成 |
| Web框架 | **Streamlit** | 本地Web界面 |
| 数据存储 | JSON + YAML + 文件夹 | 简单直接 |
| 环境管理 | `python-dotenv` | 本地API密钥 |
| 日志 | `loguru` | 调试追踪 |

---

## UI设计规范（明日方舟风格 PRTS v7.0）

### 核心原则

1. **CSS变量色彩系统** - 消光工业灰 + 高对比亮灰
2. **clip-path多边形切割** - 45度切角，calc()自适应
3. **data属性伪元素装饰** - 序列号精密感
4. **cubic-bezier机械动效** - 干脆顿挫感
5. **颜色反转+频闪** - 高对比交互反馈
6. **HUD进度条动画** - 脉冲发光效果
7. **专辑卡片展示** - 评分对比可视化

### 新增UI组件

```python
from src.ui.theme import (
    album_card,      # 专辑卡片（评分+标签）
    progress_bar,    # HUD风格进度条
    score_compare,    # 多平台评分对比条
    track_list,       # 曲目列表
    tag_cloud,        # 标签云
    pulse_indicator,  # 脉冲状态指示器
)
```

### CSS变量定义

```css
:root {
    /* 背景 - 消光工业灰 */
    --bg-base: #1a1b1f;
    --bg-secondary: #14151a;
    --bg-elevated: #1f2025;

    /* 文字 - 高对比亮灰 */
    --text-main: #e5e5e5;
    --text-muted: #6b7280;

    /* 强调色 */
    --accent-warn: #f5d000;  /* 警告黄 */
    --accent-med: #00c3ff;  /* 临床蓝 */
    --accent-success: #00ff88;
    --accent-danger: #ff4757;

    /* 切角常量 */
    --cut-xs: 4px;
    --cut-sm: 6px;
    --cut-md: 10px;
    --cut-lg: 15px;

    /* 硬阴影 - 无模糊 */
    --shadow-hard: 4px 4px 0 0 rgba(0,0,0,0.5);
}
```

---

## 开发状态

| 模块 | 状态 | 优先级 |
|------|------|--------|
| AGENTS.md | ✅ 完成 v6.0 | - |
| 项目结构 | ✅ 完成 | P0 |
| 爬虫框架基础 | ✅ MusicBrainz可用 | P1 |
| 高级爬虫 (curl_cffi) | ✅ advanced_* 完成 | P1 |
| Playwright爬虫 | ✅ 已安装 | P1 |
| Web界面 Streamlit | ✅ v6.0完成 | P1 |
| 文件归档 Storage | ✅ 完成 | P1 |
| 功能联动 | ✅ 采集→看板→生成→归档 | P1 |
| UI增强组件 | ✅ v7.0 theme完成 | P1 |
| 数据打包导出 | ✅ DataExporter完成 | P1 |
| 品味蒸馏 Distiller | 🔲 待开发 | P2 |
| 内容生成 Generator | 🔲 待开发（接入Codex） | P2 |

---

## 爬虫技术状态

| 平台 | 状态 | 方案 |
|------|------|------|
| **MusicBrainz** | ✅ 可用 | httpx API |
| **RateYourMusic** | ✅ 高级版完成 | curl_cffi / Playwright |
| **Pitchfork** | ✅ 高级版完成 | curl_cffi / Playwright |
| **Discogs** | ✅ 高级版完成 | curl_cffi / API |

### 爬虫引擎选择

```python
from src.scrapers import create_scraper

# 自动选择最佳引擎
scraper = create_scraper("rym", engine="auto")

# 强制使用特定引擎
scraper = create_scraper("discogs", engine="curl_cffi")
```

### curl_cffi 优势

- 模拟真实Chrome浏览器的TLS指纹
- 比Playwright更快、更轻量
- 成功率高于普通httpx请求
- 支持 `impersonate="chrome"` 模式

### DataExporter 数据导出

```python
from src.scrapers import DataExporter, AlbumMetadata

exporter = DataExporter(output_dir="data/raw")

# 导出为JSON
exporter.export_json(albums, "batch_2024")

# 导出为Markdown（阅读格式）
exporter.export_markdown(album, "midnight_boom")

# 导出为播客口播格式
exporter.export_podcast_notes(album, "midnight_boom")

# 创建完整数据包
exporter.create_package(albums, "my_collection")
```

---

## 专辑数据结构 (AlbumMetadata)

按照半自动参考格式设计：

```python
@dataclass
class AlbumMetadata:
    # 基础信息
    title: str
    artist: str
    album_type: str  # Studio Album / Live Album
    release_date: str  # YYYY-MM-DD
    release_region: str

    # 格式与发行
    format_types: List[str]  # CD, LP, Digital
    label: str
    catalog_number: str

    # 风格与语言
    genres: List[str]
    styles: List[str]
    language: str

    # 时长与曲目
    duration: str
    track_count: int
    tracks: List[Dict]  # [{title, duration, position...}]

    # 评分数据
    scores: Dict[str, Dict]  # {rym: {score, count}, pitchfork: {score}...}

    # 榜单成绩
    chart_positions: List[Dict]

    # 背景故事
    background: str

    # 制作团队
    personnel: Dict[str, List[str]]

    # 媒体评价
    reviews: List[Dict]  # [{source, quote}]

    def to_podcast_format(self) -> str:
        """转换为播客口播格式"""
```

---

## 个人品味蒸馏 - 设计思路

### 阶段1：收集你的数据

1. **导出RYM收藏** → 解析你的高评分专辑列表
2. **Spotify/Apple Music** → 播放习惯、常听艺人
3. **历史博客文本** → 学习你的写作风格

### 阶段2：提取品味特征

```
品味档案输入 ──▶ 分析器 ──▶ 品味向量
                          │
                          ├── 流派偏好 [Jazz:0.8, Electronic:0.7, ...]
                          ├── 评分偏好 [均值偏高/低？跨度大/小？]
                          ├── 分析视角 [结构:0.9, 情感:0.6, 技术:0.8]
                          └── 表达风格 [专业度:0.8, 口语化:0.4, ...]
```

### 阶段3：生成个性化Prompt

用品味向量构建Prompt模板：

```
"你是一个深度音乐播客主播，擅长分析{你最擅长的视角}。
你说话风格{你的风格}，喜欢用{你的口头禅/术语}。
以下是一张专辑，请用你的风格生成播客脚本..."
```

---

## 关键决策

### 2026-06-03 项目升级
- **高级爬虫** - 新增curl_cffi支持，支持更多平台
- **数据结构增强** - AlbumMetadata支持完整元数据
- **数据导出** - DataExporter支持JSON/Markdown/播客格式打包
- **UI组件增强** - 新增专辑卡片、评分对比、曲目列表等组件

### 架构原则
1. 数据本地化 → 隐私优先，方便半自动化干预
2. 文件归档制 → 从手工到自动的过渡
3. 品味蒸馏 → 生成内容有个性，不是千篇一律
4. Web可视化 → 降低操作门槛，流程一目了然

---

## 参考

- 本地研究资料不进入公共仓库，索引与哈希见 materials/manifest.csv。
- Scrapling 上游版本见 .ai-bridge/vendor-repos.md。
- 当前实现以 README、SOURCE_OF_TRUTH 和 .ai-bridge 中的已验证状态为准。
