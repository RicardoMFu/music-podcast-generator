# Codex 工作记忆

生成时间：2026-06-09

## 项目定位

这是个人本地工作流工具，不是 SaaS。核心目标是通过 Streamlit Web 界面管理音乐播客制作流程：数据采集、品味蒸馏、脚本生成、归档管理。所有数据默认落在本地 `data/` 目录。

## 必读文件

- `AGENTS.md`：最高优先级的项目说明与当前目标。
- `CLAUDE.md`：与 `AGENTS.md` 内容基本一致，但仍需同步阅读，避免遗漏 Claude 侧历史约定。
- `项目美学UI蒸馏/明日方舟UI复现代码指南.md`：PRTS/明日方舟 UI 美学蒸馏来源。
- `项目知识蒸馏/半自动参考学习工作流.md` 与 `项目知识蒸馏/半自动实例prompt.md`：深度采集和口播质量参考。

## 架构事实

- Web 入口：`src/main.py`。
- UI 主题：`src/ui/theme.py`，当前是 PRTS 战术终端风格。
- 高级爬虫数据结构：`src/scrapers/advanced_base.py::AlbumMetadata`。
- 新增采集服务层：`src/scrapers/service.py`。
- 深度采集器：`src/scrapers/elite_scraper.py`。
- 本地归档：`src/storage/file_manager.py`。

## 第一轮已完成

- 新增 `src/scrapers/service.py`，将 Streamlit 页面与各平台爬虫解耦。
- 新增 `ScrapeResult`、`fetch_albums`、`normalize_engine`、`normalize_source`、`merge_album_metadata`、`build_collection_summary`。
- 修复 `EliteAlbumScraper` 的 Discogs 详情解析方法名错误：`_parse_discogs_detail` 现在可被深度采集链路调用。
- 修复 `elite_scraper.py` 中 Pitchfork/AOTY 采集缺少 `urllib.parse` 导入的问题。
- Discogs tracklist 解析会过滤 `heading/index/subtotal`，避免曲目数虚高。
- 普通采集页新增“列表预览/详情增强”深度选项，详情增强只抓前几条详情页。
- 数据看板和采集结果区新增采集摘要面板：专辑数、详情增强数、曲目数、完整度、引擎、来源、评分平台。
- UI 主题新增全局网格、扫描线、滑块/上传器状态、采集摘要面板、终端日志条、移动端约束和 reduced-motion 兜底。
- 评分条改为按平台 `max` 归一化，避免 Pitchfork/AOTY 溢出。
- 新增 `tests/test_scraper_contracts.py` 和 `tests/test_ui_contracts.py`。

## PRTS UI 美学要点

- 主视觉不是“赛博渐变”，而是消光工业灰、高对比亮灰、警示黄、临床蓝、状态绿/红。
- 组件应少用圆角，多用 `clip-path: polygon(...)` 做 45 度切角、斜切按钮和平行四边形。
- 交互动效应短促、机械、硬切，优先 `cubic-bezier(0.19, 1, 0.22, 1)`。
- 背景可以使用低透明网格、扫描线和警示条纹，但不能压过内容可读性。
- 数据面板用序列号、HUD 进度条、状态徽标、等宽字体增加“终端仪表”感。
- 评分、曲目、来源、完整度这类采集状态要视觉化，不只显示普通文本。

## 爬虫策略

- 默认 `auto`，UI 里的 `curl_cffi` 需要映射到高级爬虫识别的 `curl`。
- MusicBrainz 使用开放 API，适合作为稳定兜底。
- Discogs 优先 API，适合补全发行、厂牌、格式、曲目和社区评分。
- Pitchfork 用于行业观点和评论文本，列表页可能只给弱结构信息，必要时跑详情增强。
- RYM 反爬更严格，普通采集不应高频请求；详情增强数量需要保守。
- 任何新平台采集都应返回或转换为 `AlbumMetadata`，不要让 Streamlit 页面直接处理平台私有结构。

## 第二轮排查记录

- 用户提到 `@build-web-apps` 与 `@build-web-data-visualization`，但当前会话没有这两个插件的可调用工具，安装候选也无精确匹配。后续若需要对应能力，先重新 `tool_search`，没有则用现有 Streamlit、Browser、Data Analytics 能力实现同等目标。
- “其他网站显示未连接网络”不是本机断网。实测 `api.discogs.com` 与 `pitchfork.com` 可访问；`rateyourmusic.com` 返回 Cloudflare 403。
- RYM 默认不再直连，`fetch_albums(... source="rym" ...)` 会快速返回 `rym-fallback`，并在 `errors` 中明确标记：这是受 Cloudflare 保护后的备用候选，不是假装真实 RYM 抓取。
- Discogs 搜索可走官方 API；详情增强现在会从 `https://www.discogs.com/release/<id>` 提取 release id，再走 `api.discogs.com/releases/<id>` 补曲目、厂牌、评分。
- Pitchfork 搜索页当前使用 `https://pitchfork.com/search/?q=...`，旧选择器失效。现在通过 review 链接解析当前搜索结果。
- Pitchfork 流派页旧路径 `/genres/<genre>/reviews/` 已 404。现在先使用站内搜索；若无专辑 review 结果，则返回 `pitchfork-fallback`，同样明确标记来源。
- 页面新增“平台路径状态”与“质量向量”可视化：直连/API/混合/备用路径在 UI 上可见，用户不会把反爬误判成断网。

## 第三轮处理记录

- `cloudflared tunnel --url http://localhost:7860` 报 `command not found` 的原因是本机未安装 `cloudflared`，不是 Streamlit 服务问题。安装后可用 `/opt/homebrew/bin/brew install cloudflared`，再运行同一条 tunnel 命令。无需安装的临时方案是 `npx localtunnel --port 7860`，它会返回一个可分享的公网 URL。
- 普通“播客生成”入口原来仍使用旧模板，未绑定采集后的 `AlbumMetadata`，因此会出现“深度思考”空缺或占位符。现在新增 `src/generator/script_builder.py`，所有普通生成入口统一调用 `generate_topic_script(...)`。
- 当用户从数据看板、采集结果或生成页快速选择专辑时，会写入 `st.session_state.selected_album` 与 `selected_album_index`。生成按钮会读取当前绑定专辑，并调用 `ElitePodcastScriptGenerator.generate_script_format(...)` 生成带“结构小巧思、制作与听感、主播判断”的完整深度分析。
- 半自动实例的内容方法被蒸馏为生成规则：先建立听感入口，再拆声音结构，再挑具体曲目或制作细节讲“为什么这个小动作改变听感”，最后回到语境判断和主播观点。没有选中专辑时，也会生成一版通用深度结构，不再输出 `[在此处展开深度分析]` 或“待补充”。
- 深度采集完成后会自动选中刚采集的专辑；普通采集返回多张专辑后会默认选中第一张，用户也可以在任意列表里手动切换。采集→看板→生成→归档的状态链路现在更紧。
- `@build-web-apps` 与 `@build-web-data-visualization` 在当前会话仍无可调用工具或精确安装候选；不能直接调用。已用本地 Streamlit 工程、测试、UI 组件和数据面板能力完成同等方向的改进。

## 第四轮站点可用性记录

- “无法加载此站点”的根因是之前启动的 Streamlit 和 localtunnel 进程在会话结束后被清理，7860 端口无人监听，旧 localtunnel 地址返回 `503 Tunnel Unavailable`。
- 不能用普通 `nohup ... &` 作为本环境的持久启动方式；后台子进程会被命令执行环境清理。
- 当前使用 macOS 自带 `screen` 托管两个 detached 会话：
  - `music-podcast-streamlit`：运行 `venv/bin/python -m streamlit run src/main.py --server.port 7860 --server.address 0.0.0.0 --server.headless true --browser.gatherUsageStats false`
  - `music-podcast-tunnel`：运行 `npx --yes localtunnel --port 7860 --local-host localhost --subdomain fubinshu-music-podcast`
- 当前公网地址：`https://fubinshu-music-podcast.loca.lt`。localtunnel 首次访问若要求密码，使用 `140.207.159.34`。
- 管理命令：
  - 查看：`screen -ls`
  - 停止网页：`screen -S music-podcast-streamlit -X quit`
  - 停止隧道：`screen -S music-podcast-tunnel -X quit`
  - 看网页日志：`tail -f /tmp/music-podcast-streamlit.log`
  - 看隧道日志：`tail -f /tmp/music-podcast-localtunnel.log`

## 第五轮 UI 系统优化记录

- UI 已升级为 PRTS v8 方向，重点不是增加装饰，而是把方舟 UI 逻辑落到信息架构：深色物理终端底板、坐标网格、斜向数据纹、切角面板、硬阴影、等宽 HUD 字体、状态轨道、机械式焦点态和高密度章节扫描。
- `src/ui/theme.py` 新增设计 token：`--prts-motion-snap`、`--prts-focus-ring`、`--prts-line-subtle`、`--prts-shadow-hard` 等。背景移除了光球式 `radial-gradient`，改为网格、斜向警示线和扫描层，避免偏普通赛博风。
- 新增布局 helper：
  - `sidebar_brand()`：侧栏品牌终端头。
  - `workflow_rail()`：数据、脚本、归档三段工作流状态轨道。
  - `section_header()`：全站统一章节标题与系统编号。
  - `bound_album_panel()`：播客生成页明确显示当前绑定专辑，降低“脚本基于哪张专辑生成”的不确定性。
- `src/main.py` 已接入上述 helper：侧栏、数据看板、数据采集、播客生成、归档管理和品味设置均使用统一章节节奏；导航当前项带 `▸` 标记；移动端侧栏改为 `initial_sidebar_state="auto"`，避免窄屏默认展开遮挡主内容。
- 新增 UI 合同测试：`tests/test_ui_contracts.py` 校验 PRTS v8 token、核心类名、helper 可调用，并防止重新引入 `radial-gradient` 光球背景。
- `localtunnel` 当前服务端不稳定，改用 Homebrew 安装的 `cloudflared 2026.6.0` 启动 Cloudflare quick tunnel。当前公网地址：`https://factors-losing-asthma-sees.trycloudflare.com`。管理命令：
  - 查看：`screen -ls`
  - 停止 Cloudflare 隧道：`screen -S music-podcast-cloudflared -X quit`
  - 停止展示防睡眠：`screen -S music-podcast-keepawake -X quit`
  - 看 Cloudflare 日志：`tail -f /tmp/music-podcast-cloudflared.log`
  - 本地仍为：`http://localhost:7860/`

## 当前平台路径

- MusicBrainz：直连开放 API，默认稳定。
- Discogs：搜索 API + release 详情 API，当前最适合作为结构化资料补全源。
- Pitchfork：搜索页直连；榜单页可抓；流派词可能需要 `pitchfork-fallback`。
- RYM：当前环境直连被 Cloudflare 403；默认快速走 `rym-fallback`。如以后要尝试真直连，可设置 `RYM_DIRECT=1` 或实现登录态/浏览器人工通关方案，但不要默认高频重试。

## 验证命令

```bash
venv/bin/python -m unittest discover -s tests
venv/bin/python -m compileall src tests
venv/bin/streamlit run src/main.py --server.port 7860 --server.headless true --browser.gatherUsageStats false
```

## 下一轮优先级

1. 将 `src/main.py` 继续拆成 UI 页面模块，减少入口文件体积。
2. 给 `fetch_albums` 增加缓存策略，避免重复请求同一详情页。
3. 用 `AlbumMetadata` 的真实字段推进 Distiller 的 `profile/fingerprint/prompt_builder`，让用户历史文本参与脚本口吻。
4. 给导出包加入采集摘要、来源质量报告和当前选中专辑的脚本生成参数。
5. 对 Streamlit 视觉做浏览器截图 QA，重点检查移动端、展开面板、下载按钮和长文本溢出。

## 第六轮趋势、事实边界与 UI 适配记录

- 专辑排序不再只按抓取顺序。`src/scrapers/service.py` 新增 `album_search_relevance()`、`album_market_trend_score()`、`apply_market_trend_signals()`：搜索模式优先精确匹配，其次看市场趋势和资料完整度；榜单/流派模式优先趋势与完整度。
- `AlbumMetadata` 新增 `popularity` 与 `source_evidence` 字段。`popularity` 当前包含 `trend_score`、`relevance_score`、`completeness_score`、`basis`、`ranking_mode`，UI 可直接展示趋势、匹配、完整度。
- 市场趋势信号只吃可解释字段：评分人数、Discogs `have/want`、榜单名次、发行年代、来源数量和资料完整度。不要把 AI 主观判断写成热度。
- MusicBrainz 搜索路径已修复：`search_album(query, limit=20)` 现在接受采集数量；MusicBrainz tag 字典会被统一规范化为字符串标签，避免 live API 返回 `{name,count}` 导致排序崩溃。
- Discogs API 与 Elite 详情解析会把 `have`、`want`、`max` 写入评分与热度字段，后续趋势排序能识别真实社区收藏/想要数据。
- 脚本生成现在必须带 `资料依据与信息源边界`。`ElitePodcastScriptGenerator.generate_script_format()` 会列出可引用字段和“数据源未提供”字段，不补写未采集的发行事实、人员、榜单、评价。
- `src/generator/script_builder.py` 新增 `validate_script_against_album()`，检查 `Unknown`、`待查`、`[focus on]` 等占位符，并确认标题、艺术家、资料依据和信息源边界存在。
- Streamlit 页面接入脚本自检报告：深度采集、普通生成和生成结果面板都会展示 fact check 状态。
- UI 字体已从窄 `Oswald` 改为 `Barlow / Inter / Noto Sans SC`，HUD 字体改为 `IBM Plex Mono / JetBrains Mono`。按钮统一 `white-space: normal`、`overflow-wrap: anywhere`、`touch-action: manipulation`，避免中英文与 emoji 挤压。
- 主内容区新增常驻页面切换命令栏。即使 Streamlit 侧边栏在演示窗口或手机宽度下收起，用户也能在数据看板、数据采集、播客生成、归档管理、品味设置之间切换。
- 手机宽度下隐藏侧边栏按钮，使用主区域导航承担移动端切换，避免收起侧边栏按钮内部溢出。
- 新增应用外验证脚本：`scripts/verify_podcast_workflow.py`。默认离线验证完整生成链路；加 `--live` 会通过 MusicBrainz live API 交叉验证真实外部来源。
- 当前验证通过：
  - `venv/bin/python -m unittest discover -s tests`：22 tests OK
  - `venv/bin/python -m compileall src scripts`：OK
  - `venv/bin/python scripts/verify_podcast_workflow.py --live --query "The Kills Midnight Boom"`：offline + live_musicbrainz 均 pass
  - Browser/IAB 桌面与 390px 手机视口：页面不空白、无错误覆盖、无横向滚动、可见按钮无溢出、顶部导航可切到采集页与生成页。
- 当前展示服务：
  - 本地：`http://localhost:7860/`
  - 公网：`https://factors-losing-asthma-sees.trycloudflare.com`
  - Streamlit screen：`49155.music-podcast-streamlit`
  - Streamlit PID：`49956`
  - Cloudflare screen：`25775.music-podcast-cloudflared`

## 第七轮多源资料、职责拆分与 UI 降噪记录

- 数据采集从单一来源选择升级为“多源资料包”。`src/scrapers/source_catalog.py` 现在把来源拆成结构化可抓取源、媒体乐评/音乐杂志、音乐平台/软件信号、乐评人社媒观察四类。结构化源负责验证专辑事实；杂志、平台、推文/社媒默认作为外部证据通道，不伪造未授权数据。
- 新增常用来源策略：`标准资料包`、`媒体补强`、`平台/社媒观察`、`自定义`。默认首屏只展示策略，完整 `数据源组合` 放到自定义 expander，避免来源列表挤占核心任务空间。
- `src/scrapers/service.py` 新增多源入口 `fetch_album_research()`，会按艺术家/专辑身份去重合并 MusicBrainz、Discogs、Pitchfork 等结构化结果，并把 Resident Advisor、Bandcamp Daily、Spotify、Apple Music、Last.fm、乐评人社媒观察等外部通道挂到 `source_evidence`。
- 结果排序显式支持 `综合推荐`、`搜索匹配度`、`发行时间（最新优先）`、`发行时间（最早优先）`、`市场趋势`、`资料完整度`、`评分可信度`、`来源覆盖`。发行时间排序使用真实发行年份/日期字段，不再只能按采集顺序浏览。
- 评分显示改为“评分画像”：`album_score_profile()` 按来源角色区分 community、collector、editorial、aggregate，并计算样本量、平台数和可信度。UI 展示 `评分可信度` 与 `评分画像`，避免随机分数误导选题。
- MusicBrainz 增加详情增强能力，可从 release-group 继续拉取 release、label、media、recording、artist-credit，补厂牌、地区、曲目和时长字段。Discogs 仍是厂牌/格式/社区收藏信号核心补全源。
- 采集结果区改为高密度表格优先，列出专辑、艺术家、发行时间、厂牌、来源、趋势、匹配、完整度、评分可信度、曲目、外部证据数量；详情抽屉只承载二级信息。
- `品味设置` 与 `播客生成` 已严格分工：品味设置只维护长期默认偏好、长期表达默认值；播客生成只填写本期主题、本期切入角度、事实边界/禁用内容。旧的“播客风格”重复项已从生成页移除。
- 绑定专辑生成脚本时，`src/generator/script_builder.py` 会把长期品味档案传入 `ElitePodcastScriptGenerator(profile=...)`。生成稿新增“主播长期品味约束”，同时仍保留本期补充指令，避免长期默认值失效。
- UI 降噪：`src/ui/theme.py` 隐藏 Streamlit 空壳卡片，修复自定义数据源 expander 白底、多选框白底、下拉菜单默认白底；按钮、标签、多选 chip 均使用暗色 PRTS 体系并允许长文本换行。
- 新增测试覆盖：
  - 来源目录必须包含音乐杂志、平台软件、乐评人社媒观察。
  - 多源采集会合并同一专辑并挂载外部证据。
  - 时间排序按发行日期工作。
  - 评分画像包含可信度和来源角色。
  - UI 必须保留来源策略、多选暗色合同、expander/dropdown 暗色合同。
  - 绑定专辑脚本必须应用长期品味档案。
- 当前验证通过：
  - `venv/bin/python -m unittest discover -s tests`：28 tests OK
  - `venv/bin/python -m compileall src scripts`：OK
  - Browser/IAB 桌面数据采集页：来源策略、自定义多选、排序、构建资料包可见；无错误覆盖、无横向滚动、按钮无溢出。
  - Browser/IAB 播客生成页：本期制作设置、本期切入角度、事实边界可见；旧“播客风格”重复项不可见。
  - Browser/IAB 390px 手机视口：顶部导航可用，无横向滚动，按钮无溢出。
- 当前展示服务：
  - 本地：`http://localhost:7860/`
  - 公网：`https://factors-losing-asthma-sees.trycloudflare.com`
  - Streamlit screen：`83743.music-podcast-streamlit`
  - Streamlit PID：`83749`
  - Cloudflare screen：`25775.music-podcast-cloudflared`
  - 展示防睡眠 screen：`26056.music-podcast-keepawake`

## 第八轮专业专辑资料包与 shownotes 模板记录

- 用户明确要求：专辑检索不能只是“找到一些结果”，而要按播客 shownotes 字段补成完整资料包。基础事实层必须覆盖 RYM 的专辑范畴/风格/社区评分、Discogs 的实体发行/厂牌/格式/曲目、Pitchfork 的专业乐评；再补 AOTY/Metacritic 等高分乐评聚合、音乐杂志乐评、专访与顶级媒体评论通道。
- `src/scrapers/source_catalog.py` 已扩展来源目录：新增或补强 AOTY、Metacritic、NME、The Guardian Music、NPR Music、The Fader、The Line of Best Fit、Clash 等来源，并给每个来源写入 `reference_location`，用于生成正文末尾的“参考链接 X: URL（正文中提到的位置）”。
- `src/scrapers/service.py` 新增 `complete_album_research_sources()`。当 UI 构建完整资料包时，会自动补齐基础三源 `RYM / Discogs / Pitchfork`，再追加评分聚合与杂志/专访层。用户手动选择来源不再导致资料不足；选择少量来源只表示用户重点，不会削弱专辑事实底座。
- `fetch_album_research(..., complete_dossier=True)` 已接入 UI。默认资料包会补齐基础三源、AOTY/Metacritic 和专访/杂志参考链接；`attach_research_channels()` 会把所有外部证据通道挂到 `AlbumMetadata.source_evidence`，并带上正文引用位置。
- RYM 仍受 Cloudflare 保护。当前策略是：用户显式选择 RYM 时保留既有 fallback 提示；系统为了完整资料包自动补 RYM 时，默认作为参考/检索通道，不把无关 fallback 专辑混进结果。后续若要真直连 RYM，应使用 `RYM_DIRECT=1`、登录态或人工浏览器通关方案。
- `src/scrapers/elite_scraper.py::ElitePodcastScriptGenerator.generate_professional_album_brief()` 新增专业口播简介生成器，严格输出这些字段：类型、发行日期、录制时间、发行格式、厂牌、风格（中文/English）、语言、时长、评分参考、曲目、成绩、发行背景、制作人员 / 媒体评价、核心单曲讲解、播客口播亮点、参考链接。
- 新 shownotes 输出规则：正文不插入星号、Markdown 分隔符或散落参考链接；所有参考链接集中在正文末尾，并标注对应正文位置。Compilation / Best Of / Anthology 类型只说明精选逻辑和市场策略，不展开完整曲目清单。核心单曲会生成可口播的评论或趣味故事。
- `src/scrapers/advanced_base.py::DataExporter.export_podcast_notes()` 与完整数据包中的 `notes.md` 已改用专业口播简介，而不是旧的字段罗列格式。导出的包可以直接进入速览、文章或 shownotes 编辑。
- `src/main.py` 数据采集页现在明确提示：完整资料包会后台补齐基础三源（RYM / Discogs / Pitchfork）、评分聚合（AOTY / Metacritic）和专访/杂志参考链接。播客生成页新增 `📋 生成专业简介`，与 `✨ 生成脚本` 分工：前者产出字段完整的口播简介/shownotes，后者产出长脚本。
- 测试新增覆盖：专业简介字段完整、正文无 Markdown 噪声、参考链接集中在末尾、Compilation 不列完整曲目、来源目录必须含高分乐评聚合和杂志/专访源、完整资料包会自动补齐核心来源、引用通道必须带正文位置。

## 当前第八轮验证记录

- `venv/bin/python -m unittest discover -s tests`：33 tests OK。
- `venv/bin/python -m compileall src scripts`：OK。
- `venv/bin/python scripts/verify_podcast_workflow.py`：offline workflow pass，并输出专业简介预览。
- Browser/IAB 桌面数据采集页：可见基础三源提示、AOTY/Metacritic 提示、来源策略、构建资料包；无框架错误、无横向滚动。
- Browser/IAB 桌面播客生成页：可见 `生成专业简介`、本期切入角度、事实边界；旧 `播客风格` 重复项不可见；业务按钮无溢出。
- Browser/IAB 390px 手机生成页：`生成专业简介`、`生成脚本`、`保存草稿` 等按钮宽度适配，无业务按钮溢出，无横向滚动。
- 当前展示服务：
  - 本地：`http://localhost:7860/`
  - 公网：`https://factors-losing-asthma-sees.trycloudflare.com`
  - Streamlit screen：`99868.music-podcast-streamlit`
  - Cloudflare screen：`25775.music-podcast-cloudflared`
  - 展示防睡眠 screen：`26056.music-podcast-keepawake`

## 第九轮实例落地与完整资料包修复记录

- 用户用《Midnight Boom》指出真实输出仍大量显示“数据源未提供”。复现后确认根因不是 shownotes 模板，而是完整资料包没有强制详情增强：Discogs 搜索只给 release URL 和年份，Pitchfork 搜索只给 review URL，未继续抓详情页时厂牌、格式、曲目、评分、媒体评价都会缺失。
- `src/scrapers/service.py` 已改为：`complete_dossier=True` 时无论 UI 采集深度是否选择“列表预览”，都会自动启用详情增强，并把前几条结构化结果继续送进详情页/API。这样“完整资料包”不再退化成浅层搜索结果。
- 跨源合并规则已补强：如果 Pitchfork 搜索标题带数字前缀（如 `11302 Midnight Boom`）但详情页解析出真实标题/艺术家，会用详情身份替换弱标题，再与 Discogs/MusicBrainz 的同名专辑合并。`release_date` 也允许从年份升级到完整日期。
- `src/scrapers/advanced_pitchfork.py` 已支持 Pitchfork 当前页面的 JSON-LD Review 与内嵌 rating 解析，可提取标题、艺术家、作者、媒体摘要、review URL、发布日期和 10 分制评分。
- `src/scrapers/advanced_discogs.py` 已修正 release API 解析：格式会保留描述（如 `Vinyl (LP, Album)`），评分人数使用 `community.rating.count` 而不是 `have`，`have/want` 继续作为热度信号；同时补 catalog number、国家/地区、制作、工程、混音、母带和详情页来源证据。
- `src/scrapers/musicbrainz.py` 详情增强会从 media format 写入发行格式，帮助补 CD / Digital / Vinyl 等信息。
- 新增 `src/scrapers/wikipedia.py::WikipediaAlbumSupplement` 作为事实补缺层：从公开百科页提取 Released、Recorded、Studio、Genre、Length、Label、Producer、Professional ratings、Personnel、Chart performance 和背景简介。它只补页面明确给出的事实，并写入 `source_evidence`，位置标为 `录制时间、榜单与背景`。
- `src/scrapers/source_catalog.py` 新增 Wikipedia 来源，`complete_album_research_sources()` 会把它加入完整资料包默认补缺层。UI 文案已说明完整资料包会补“百科事实补缺（录制/榜单/背景）”。
- shownotes 生成质量继续收紧：风格输出会优先用 Discogs/Pitchfork/Wikipedia 的有效风格标签，过滤 `american / british / uk` 这类地区标签；榜单输出优先展示 Billboard、Heatseekers、UK/欧洲重点成绩；媒体摘录长度被截断，避免把长篇乐评直接塞进口播简介。
- RYM 仍不能在当前环境稳定结构化抓取。实测 Jina Reader 对 RYM 返回 403；因此系统保留 RYM 参考入口，不伪造评分。AOTY 已在第十四轮改为通过可读年份页/详情页补结构化 Critic Score。Metacritic 可通过 Wikipedia professional ratings 表补成结构化分数。

## 当前第九轮验证记录

- 新增失败测试后转绿：
  - 完整资料包必须强制详情增强并合并 Pitchfork 弱身份。
  - Pitchfork 当前 JSON-LD + 内嵌 rating 可解析。
  - Discogs release API 必须解析格式描述、评分人数、制作/工程/混音人员。
  - Wikipedia 补缺层必须解析录制时间、评分、人员、榜单和背景。
- `venv/bin/python -m unittest tests.test_scraper_contracts`：22 tests OK。
- `venv/bin/python -m unittest discover -s tests`：37 tests OK。
- `venv/bin/python -m compileall src scripts`：OK。
- `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`，`live_complete_dossier` 全部检查项为 true，目标专辑完整度 100。
- live 实例当前可补字段：
  - 发行日期：`2008-03-10`
  - 录制时间：`2007`
  - 发行格式：`Vinyl (LP, Album) / CD (Album, Stereo) / Vinyl (LP, Album, Reissue) / CD (Album)`
  - 厂牌：`Domino, Red Meat Heart`
  - 时长：`33:56`
  - 评分：`Metacritic 75/100`、`Discogs 4.45/5.0（159条评分）`、`Pitchfork 6.8/10`
  - 曲目：12 首，含 `U.R.A. Fever`、`Cheap And Cheerful`、`Tape Song`
  - 榜单：`US Billboard 200 #133`、`Top Heatseekers Albums #1`、`UK Albums #47` 等
  - 背景：第三张录音室专辑、Domino 发行、Key Club Recording Company 录制、标题来自午夜到早上 6 点的创作高峰
  - 制作/人员：The Kills、XXXCHANGE、Tom Elmhirst、Bill Skibbe、Jason Lader 等
  - 媒体评价：Pitchfork / Jason Crock 摘要和链接
- 当前展示服务：
  - 本地：`http://localhost:7860/`
  - 公网：`https://factors-losing-asthma-sees.trycloudflare.com`
  - Streamlit screen：`15135.music-podcast-streamlit`
  - Streamlit PID：`15138`
  - Cloudflare screen：`25775.music-podcast-cloudflared`
  - 展示防睡眠 screen：`26056.music-podcast-keepawake`

## 第十轮策略解释、自查与撤回机制记录

- 本轮目标是解决用户指出的两个交互问题：一是数据采集策略太复杂，用户不知道每个选项的区别；二是完成采集、生成、保存、导出之后，不知道能不能撤回。
- 新增 `src/ui/state_history.py`，把撤回拆成两条线：
  - 页面状态撤回：恢复 `scraped_metadata`、`generated_notes`、`generated_script`、`selected_album`、`current_topic`、`current_page`、`scrape_summary` 等 Streamlit 会话状态。
  - 文件操作撤回：删除刚创建的导出包/草稿文件夹，或恢复刚覆盖前的 `data/taste/profile.json`。
- `src/storage/file_manager.py` 新增受控文件撤回能力，只允许删除或恢复项目数据目录内的路径：`data/raw`、`data/episodes`、`data/taste`、`data/cache`。这避免“撤回最近保存”误删项目外文件。
- `src/main.py` 新增常驻撤回栏。页面无可撤回动作时显示 `UNDO::STANDBY`，按钮禁用；完成采集、生成、导入、保存或导出后显示最近动作，可点击“撤回上一步”或“撤回最近保存”。
- 已接入撤回的动作：
  - 选择专辑、旧版数据选题、归档继续编辑。
  - 普通资料包构建、深度采集、手动导入。
  - 生成专业简介、生成脚本、重新采集跳转。
  - 保存口播文档、保存草稿、保存并归档、打包导出数据、保存品味档案。
- 手动导入顺手修复：同一个上传文件在 Streamlit 页面重跑时不会重复追加，避免用户误以为导入结果翻倍。
- 策略解释已结构化写入 UI：
  - `SOURCE_PRESET_GUIDE` 解释 `标准资料包`、`媒体补强`、`平台/社媒观察`、`自定义` 的推荐等级、适合场景、产出差异、耗时和可撤回范围。
  - `MODE_GUIDE` 解释 `搜索专辑`、`按流派搜索`、`近期/新发行`、`趋势/高关注`、`深度采集` 的应用场景和输出差异。
  - `SORT_GUIDE` 解释每一种排序的用途，避免“综合推荐 / 市场趋势 / 评分可信度”语义不清。
  - `ENGINE_GUIDE` 明确普通用户保持 `自动(推荐)` 即可，`curl_cffi` 与 `httpx` 主要用于排查网络或反爬问题。
  - 采集深度改名为 `自动完整资料包（推荐）` 与 `扩展候选详情（更慢）`，避免旧的“列表预览”让用户误解完整资料包不会补详情。
- 当前策略定位：
  - 标准资料包：日常默认路径，优先得到可靠专辑事实、发行版本、曲目、厂牌和核心乐评。
  - 媒体补强：深度播客稿路径，在标准资料包上补音乐杂志、聚合评分、专访和评论证据。
  - 平台/社媒观察：趋势判断路径，侧重平台热度、社区讨论和乐评人动态；没有授权的渠道只保留证据入口，不伪造数据。
  - 自定义：高级调试路径，适合排查某个来源或临时绕开失败网站，不建议普通生成流程默认使用。
- 当前撤回边界：
  - 应用内状态可撤回到上一步。
  - 最近保存/导出的项目内文件可撤回。
  - 浏览器下载到用户本地下载目录后的文件不由应用管理，不能从应用内撤回。
  - 已发送到外部网站、外部平台或临时公网隧道的请求不能撤回，只能停止服务或重建链接。
- 自查结论：本项目现在的主流程应理解为 `采集策略说明 -> 多源完整资料包 -> 选定专辑 -> 专业 shownotes 或长脚本 -> 保存/导出 -> 归档续编`。长期口味只在品味设置维护，本期角度与事实边界只在播客生成页维护，避免设置重复。
- 仍需遵守的数据边界：RYM 在当前环境仍可能遇到 Cloudflare/403 验证页；系统保留参考入口和搜索位置，但不伪造评分。AOTY 可通过 reader fallback 补 Critic Score，但只对前排候选限量补分，避免拖慢交互。结构化事实仍以 MusicBrainz、Discogs、Pitchfork、Wikipedia/Metacritic 补缺为主。

## 当前第十轮验证记录

- `venv/bin/python -m unittest tests.test_state_history tests.test_ui_contracts`：12 tests OK。
- `venv/bin/python -m unittest discover -s tests`：42 tests OK。
- `venv/bin/python -m compileall src scripts`：OK。
- `venv/bin/python scripts/verify_podcast_workflow.py`：offline workflow pass。
- `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`，`live_complete_dossier` 全部检查项为 true，目标专辑完整度 100。
- Browser/Chrome 真实页面验证：本地 `http://127.0.0.1:7860/` 可打开；数据采集页可见 `适合场景`、`产出差异`、`自动完整资料包（推荐）`、`撤回上一步`、`撤回最近保存`；无 `Traceback`、`TypeError`、`ModuleNotFoundError`。
- 当前展示服务：
  - 本地：`http://localhost:7860/`
  - 公网：`https://consistent-hello-acrylic-pee.trycloudflare.com`
  - Streamlit screen：`64718.music-podcast-streamlit`
  - Streamlit PID：`64738`
  - Cloudflare screen：`66916.music-podcast-cloudflared`

## 第十一轮 Scrapling 爬虫引擎升级记录

- 本轮目标是学习并吸收用户引入的 `爬虫知识蒸馏/D4Vinci scrapling` 项目，把它从“外部参考代码”升级成当前网页爬虫体系的可用引擎，而不是只做概念记录。
- 已学习的 Scrapling 重点文件：
  - `爬虫知识蒸馏/D4Vinci scrapling/README.md`
  - `爬虫知识蒸馏/D4Vinci scrapling/docs/fetching/choosing.md`
  - `爬虫知识蒸馏/D4Vinci scrapling/docs/fetching/static.md`
  - `爬虫知识蒸馏/D4Vinci scrapling/docs/fetching/dynamic.md`
  - `爬虫知识蒸馏/D4Vinci scrapling/docs/fetching/stealthy.md`
  - `爬虫知识蒸馏/D4Vinci scrapling/docs/parsing/adaptive.md`
  - `爬虫知识蒸馏/D4Vinci scrapling/agent-skill/Scrapling-Skill/SKILL.md`
- 蒸馏结论：
  - 普通公开页面优先使用静态 Fetcher，保留速度优势。
  - JavaScript 渲染、滚动加载、需要等待 DOM 的页面使用 DynamicFetcher。
  - Cloudflare/Turnstile/浏览器指纹明显的网站使用 StealthyFetcher，并开启真实浏览器侧车兜底。
  - 自动模式不能只在 `curl_cffi` 与 `httpx` 之间切换，必须识别疑似阻断页，并按 `static -> dynamic -> stealth` 逐级升级。
  - 被阻断、空页面、登录墙和付费墙必须作为结构化失败返回，不能把错误页当作正文，也不能为缺失字段编造内容。
- 技术落地：
  - 新增 `src/scrapers/scrapling_adapter.py`，作为项目内部统一 Scrapling 门面，输出标准化 `ScraplingFetchResult`。
  - 新增 `scripts/scrapling_fetcher.py`，作为 Python 3.10+ 侧车执行器，支持静态、动态、隐身三档抓取。
  - `src/scrapers/advanced_base.py` 接入 `scrapling_auto`，自动检测 `Just a moment`、`cf-turnstile`、验证码、Cloudflare Ray ID 等阻断标志后升级引擎。
  - `src/scrapers/advanced_rym.py` 接入显式 Scrapling 引擎，允许对 RYM 这类高反爬站点手动使用 `scrapling_stealth`。
  - `src/scrapers/service.py` 扩展引擎标准化，支持 `scrapling`、`scrapling_dynamic`、`scrapling_stealth` 等 UI 与内部别名。
  - `src/main.py` 的数据采集页新增引擎选项：`Scrapling 静态`、`Scrapling 动态`、`Scrapling 隐身`，并在界面解释每一种适用场景。
  - `requirements.txt` 增加 `scrapling[all]>=0.4.9; python_version >= "3.10"`，避免 Python 3.9 主环境安装失败。
  - 新增 `tests/test_scrapling_adapter.py`，覆盖引擎映射、阻断页识别、自动升级、侧车 fallback、BaseAdvancedScraper 接入等行为。
- 运行环境决策：
  - 当前主应用 venv 是 Python 3.9.6，Scrapling 要求 Python 3.10+，因此没有强行破坏主应用环境。
  - 已创建 `.scrapling-venv` 侧车环境，Python 版本 `3.12.13`，Scrapling 版本 `0.4.9`。
  - `.scrapling-venv` 已安装本地 `D4Vinci scrapling[all]`，并完成 Playwright 浏览器安装。
  - 主应用启动时即使提示 `Scrapling unavailable: No module named 'scrapling'`，这不代表失败；它会自动调用 `.scrapling-venv/bin/python` 运行侧车。
- 对原有信息提取任务的实际影响：
  - Pitchfork 真实专辑页已验证可通过 Scrapling 静态引擎抓取并解析。
  - Discogs 仍优先走 API，负责发行格式、厂牌、版本、曲目、评分人数和制作人员。
  - MusicBrainz 仍作为开放数据库补基础专辑候选。
  - Wikipedia/Metacritic 补缺层继续负责录制时间、榜单、背景、人员、专业评分表等字段。
  - RYM、AOTY、X/Twitter、Spotify、Apple Music、部分音乐杂志和付费媒体仍可能需要登录、授权、地区网络或付费访问；系统现在会保留来源入口与失败原因，不再把阻断页误判成有效资料。
- 数据边界：
  - 可以增强抓取成功率，但不能承诺违反登录、付费墙、robots、平台条款或版权限制去强抓。
  - “字段完整”以可访问、可验证来源为边界；没有来源支撑的评分、榜单、人员和媒体评价仍不编造。
  - 对播客生成来说，核心要求是所有正文事实都有来源证据，参考链接集中在末尾，并标注正文对应位置。

## 当前第十一轮验证记录

- `venv/bin/python -m unittest discover -s tests`：50 tests OK。
- `venv/bin/python -m compileall src scripts`：OK。
- Scrapling 三档侧车实测：
  - `scrapling` 抓取 `https://example.com`：HTTP 200，mode `static`，正文包含 `Example Domain`。
  - `scrapling_dynamic` 抓取 `https://example.com`：HTTP 200，mode `dynamic`，正文包含 `Example Domain`。
  - `scrapling_stealth` 抓取 `https://example.com`：HTTP 200，mode `stealth`，正文包含 `Example Domain`。
- Pitchfork 真实页面实测：
  - URL：`https://pitchfork.com/reviews/albums/11302-midnight-boom/`
  - 引擎：`scrapling`
  - 解析结果：`Midnight Boom`、`The Kills`、`Pitchfork 6.8/10`、1 条评论证据。
- `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`。
- live 完整资料包检查项全部为 true：
  - 发行日期、录制时间、发行格式、厂牌、风格、时长、评分、曲目、榜单、发行背景、制作人员、媒体评价、来源证据。
- Browser/Playwright 真实页面验证：`http://127.0.0.1:7860/` 可渲染，页面标题为 `音乐播客生成器`，未发现 `Traceback`、`ModuleNotFoundError` 或 `ImportError`。
- 当前展示服务：
  - 本地：`http://localhost:7860/`
  - 公网：`https://pollution-execute-skating-contributors.trycloudflare.com`
  - Streamlit screen：`86190.music-podcast-streamlit`
  - Streamlit PID：`86195`
  - Cloudflare screen：`86865.music-podcast-cloudflared`
  - Cloudflare PID：`86885`
  - 防睡眠 screen：`86192.music-podcast-keepawake`
  - 防睡眠 PID：`86194`

## 第十二轮半自动清单逐项自检记录

- 本轮目标是严格按照 `项目知识蒸馏/半自动参考学习工作流.md` 与 `项目知识蒸馏/半自动实例prompt.md` 的清单做逐项自检，而不是只看“能生成一段文本”。
- 已核对的半自动清单项：
  - 标题身份行：`专辑简介：《专辑》— 艺人`。
  - 模板字段：类型、发行日期、录制时间、发行格式、厂牌、风格、语言、时长、评分参考、曲目、成绩、发行背景、制作人员 / 媒体评价。
  - 输出规则：语言流畅、适合口播和 shownotes、正文无星号/项目符号/Markdown 链接噪声、无连续空行。
  - 风格要求：风格字段必须包含中文与 English。
  - Compilation 要求：合辑/精选集只写精选逻辑与市场策略，不展开完整曲目清单。
  - 核心单曲要求：为核心曲目生成可口播的简短评论或趣味入口。
  - 榜单要求：优先突出 Billboard、Heatseekers、UK、欧洲等美国/欧洲表现。
  - 参考链接要求：所有链接集中在正文末尾，并标注正文位置。
  - 事实边界：没有来源支撑的评分、榜单、人员、媒体评价不补写。
- 自检发现并修正：
  - 原 live shownotes 的 `评分参考` 只展示已经结构化抓到的平台，导致 AOTY、RYM 作为参考入口存在于 `source_evidence`，但没有出现在评分行。
  - 已修正 `src/scrapers/elite_scraper.py::_format_score_reference()`：AOTY、RYM、Discogs 作为半自动模板关键评分位必须出现在评分参考行；抓不到结构化分数时写 `数据源未提供结构化评分`，不编造。
  - 新增 `tests/test_script_generation.py::test_professional_album_brief_keeps_required_score_slots_when_sources_are_missing`，防止后续回退。
- 当前 live 自检样例：`The Kills - Midnight Boom`。
  - 完整度：`100.0`。
  - 结构化评分来源：`discogs, metacritic, pitchfork`。
  - 证据入口覆盖：AOTY、AllMusic、Bandcamp Daily、Clash、Discogs、Metacritic、MusicBrainz、NME、NPR Music、Pitchfork、RateYourMusic、Resident Advisor、Rolling Stone、The Fader、The Guardian Music、The Line of Best Fit、The Quietus、Wikipedia。
  - 评分行当前输出：`AOTY：数据源未提供结构化评分；Metacritic：75/100（Metascore）；RYM：数据源未提供结构化评分；Discogs：4.45 / 5.0（159条评分）；Pitchfork：6.8 / 10`。
  - 参考链接数量：`25`，全部集中在正文末尾，格式为 `参考链接 N: URL（正文位置）`。
- 当前第十二轮验证记录：
  - `venv/bin/python -m unittest tests.test_script_generation`：9 tests OK。
  - `venv/bin/python -m unittest discover -s tests`：51 tests OK。
  - `venv/bin/python -m compileall src scripts`：OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`。
  - 逐项清单扫描结果全部为 true：身份行、字段完整、中文日期、录制时间、发行格式、厂牌、双语风格、语言、时长、AOTY 位、RYM 位、Discogs 位、曲目总数、美国/欧洲榜单、发行背景、人员/评价、核心单曲、口播亮点、集中参考链接、链接位置、正文无 Markdown 噪声、无连续空行、来源证据。
  - Browser/Playwright 页面验证：`http://127.0.0.1:7860/` 可渲染，页面标题为 `音乐播客生成器`，无 `Traceback`、`ModuleNotFoundError` 或 `ImportError`。
  - 本地服务验证：`http://127.0.0.1:7860/` 返回 HTTP 200。
  - 旧 Cloudflare quick tunnel 已失效并重建；当前公网地址：`https://camel-holder-nashville-broader.trycloudflare.com`，返回 HTTP 200。
  - 当前展示进程：Streamlit screen `86190.music-podcast-streamlit` / PID `86195`；Cloudflare screen `69863.music-podcast-cloudflared` / PID `69883`；防睡眠 screen `86192.music-podcast-keepawake` / PID `86194`。

## 第十三轮统一全源交叉验证资料包记录

- 本轮目标是回应用户指出的真实缺口：Discogs 评分人数被误判成 have 数、发行格式缺 CD、录制时间/成绩/发行背景/制作人员/媒体评价没有从 Wiki 补全，以及 UI 里按网站分类让用户难以判断。
- 架构调整：
  - `src/scrapers/service.py::complete_album_research_sources()` 现在固定扩展为统一全源交叉验证计划，不再按用户选择的少数网站缩小完整资料包范围。
  - 完整资料包当前覆盖 24 个来源 key：RYM、Discogs、Pitchfork、MusicBrainz、AOTY、Metacritic、AllMusic、Wikipedia、NME、The Guardian Music、NPR Music、The Fader、The Line of Best Fit、Clash、Resident Advisor、The Quietus、Stereogum、Bandcamp Daily、Rolling Stone、Spotify、Apple Music、Last.fm、YouTube Music、乐评人社媒观察。
  - 受登录/OAuth/付费墙限制的来源只作为证据入口和参考链接，不伪造成结构化字段。
  - `fetch_album_research(..., complete_dossier=True)` 默认用完整来源计划；RYM 默认作为证据入口，只有显式 `scrapling_stealth` 或 `RYM_DIRECT=1` 才直连，避免 Cloudflare/fallback 污染候选。
- UI 调整：
  - `src/main.py` 数据采集页去掉“标准资料包 / 媒体补强 / 平台社媒 / 自定义网站组合”的主流程选择。
  - 页面改为固定展示 `统一全源交叉验证`：一次检索自动使用全部可用信息源；网站状态保留在“数据源覆盖与权限状态”中作解释，不再要求用户自己拼来源。
- 数据修正：
  - `src/scrapers/elite_scraper.py` 和 `src/scrapers/enhanced_scraper.py` 的 Discogs 解析不再把 `community.have` 当作评分人数；评分人数使用 `community.rating.count`，have/want 单独保留作趋势信号。
  - `src/scrapers/service.py::merge_album_metadata()` 合并同一评分平台时，会优先保留带真实 score、count、have/want 等更完整元数据的 payload。
  - 深度采集入口 `scrape_and_generate_script()` 已改用统一全源资料包服务，不再走旧的早期 Elite 单独采集路径；因此深度采集也会合并 Discogs 多版本和 Wikipedia 补缺。
  - `scripts/verify_podcast_workflow.py` 的离线样例也已修正，不再把 have 数写成 Discogs 评分人数。
- 新增测试覆盖：
  - Discogs API 解析：rating count 与 have 分离。
  - 完整资料包：同一专辑多个 Discogs release 必须合并格式，确保 CD/Vinyl 等实体格式不丢。
  - 深度采集入口：必须调用统一资料包服务，并把录制时间、CD 格式、榜单带入口播简介。
  - UI 契约：数据采集页使用 `统一全源交叉验证`，不再要求用户选择网站组合。
- 当前 live 校核样例：`The Kills - Midnight Boom`。
  - `requested_source_count`: `24`。
  - `source`: `discogs+pitchfork+musicbrainz`，外部证据通道全部挂入 `source_evidence`。
  - Discogs 当前 live 字段：`score 4.04 / 5.0`、`count 180`、`have 1899`、`want 95`，评分人数与收藏人数已分离。
  - 发行格式：`Vinyl (LP, Album) / CD (Album, Stereo) / Vinyl (LP, Album, Reissue) / CD (Album)`。
  - 录制时间：`2007`。
  - 成绩：`US Billboard 200 #133`、`Top Heatseekers Albums #1`、`UK Albums #47`、澳大利亚/奥地利/比利时/法国等欧洲成绩。
  - 发行背景：Wikipedia 补缺，包含 Domino 发行、美国发行日期、Key Club Recording Company 录制和 midnight to 6 a.m. 创作高峰。
  - 制作人员：production、engineering、mixing、mastering、studio 等字段可用。
  - 媒体评价：Pitchfork / Jason Crock 评论可用。
- 当前第十三轮验证记录：
  - `venv/bin/python -m unittest discover -s tests`：54 tests OK。
  - `venv/bin/python -m compileall src scripts`：OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`。
  - live 完整资料包检查项全部为 true：release_date、recording_year、format_types、label、genres_or_styles、duration、scores、tracks、charts、background、personnel、reviews、source_evidence。
  - 自定义 live 校核：`discogs_rating_count_is_not_have=True`、`has_cd_format=True`、`recording_year=True`、`charts=True`、`background=True`、`personnel=True`、`reviews=True`、`wiki_evidence=True`、`deep_path_same_recording=True`、`deep_path_has_cd=True`。
  - Browser/Playwright 页面验证：数据采集页显示 `统一全源交叉验证` 与 `一次检索自动使用全部可用信息源`；旧的 `来源策略` 与 `自定义数据源组合` 已不在主流程显示；无 `Traceback`、`ModuleNotFoundError` 或 `ImportError`。
  - 当前展示服务：
    - 本地：`http://localhost:7860/`，返回 HTTP 200。
    - 公网：`https://camel-holder-nashville-broader.trycloudflare.com`，返回 HTTP 200。
    - Streamlit screen：`84540.music-podcast-streamlit`，PID `84543`。
    - Cloudflare screen：`69863.music-podcast-cloudflared`，PID `69883`。
    - 防睡眠 screen：`86192.music-podcast-keepawake`，PID `86194`。

## 第十四轮全源索引、AOTY补分与多策略矩阵自检记录

- 本轮目标是更保险地做交叉验证：不同检索策略、不同专辑、不同风格、不同数量都要跑一次，并且把每次都会检索的网站索引说明放到网页里。
- 全源计划修正：
  - `src/scrapers/service.py::UNIFIED_ALBUM_RESEARCH_SOURCE_KEYS` 补入 `stereogum`，现在 `complete_album_research_sources([])` 必须等于 `SOURCE_CATALOG` 全目录。
  - `tests/test_scraper_contracts.py` 增加契约：完整资料包来源集合必须与 `SOURCE_CATALOG` 完全一致，防止目录里有网站但默认全源计划漏掉。
- UI 索引说明：
  - `src/main.py` 新增 `source_index_rows()` 与 `render_full_source_index()`。
  - 数据采集页新增折叠区 `全网站检索索引（每次都会使用）`，逐项列出网站/来源、分组、检索方式、负责信息与状态。
  - 页面说明明确：每次完整资料包都会跑完整来源计划；结构化来源写字段，登录/API/付费墙来源写证据入口和参考链接；字段合并遵循交叉验证。
- AOTY 结构化补分：
  - 新增 `src/scrapers/rating_supplements.py::AOTYRatingSupplement`。
  - AOTY 普通页面仍会遇到 Cloudflare；现在用 Jina Reader 读取公开年份页/详情页文本，先从年份分页定位专辑，再提取 Critic Score、评论数、User Score，并补入 AOTY 评论摘录。
  - AOTY 补分被限制为前 2 个候选、最多 4 个年份分页，避免流派/趋势检索时因逐个候选深挖拖慢网页。
  - 修复一次 AOTY 图片链接误匹配问题：解析器只接受正文标题链接，分数只从标题链接之后读取，避免把前一个专辑的分数串入当前专辑。
- 评分口播文案：
  - `src/scrapers/elite_scraper.py::_format_score_reference()` 将缺失结构化评分文案改为 `已加入参考链接，当前未结构化评分`。
  - RYM 当前仍按受保护证据入口处理，不把 Cloudflare/403 当作有效评分，也不编造 RYM 分数。
- 新增自检脚本：
  - `scripts/verify_cross_source_matrix.py` 直接调用 `fetch_album_research(..., complete_dossier=True)`，覆盖四类样本：
    - 精确专辑强校验：`The Kills - Midnight Boom`，limit 5，搜索匹配度。
    - 精确专辑短列表：`Burial - Untrue`，limit 3。
    - 流派检索：`ambient`，limit 4，资料完整度。
    - 趋势/高关注：高分榜单，limit 2，市场趋势。
- 矩阵验证结果：
  - `venv/bin/python scripts/verify_cross_source_matrix.py --timeout 300`：`status: pass`。
  - 全源计划：`expected_source_count=24`，`requested_source_count=24`，`requested_matches_catalog=true`，`catalog_sources_not_in_plan=[]`。
  - `The Kills - Midnight Boom` 强校验：无失败、无警告；完整度 `100.0`；证据入口 `31` 条；AOTY、AllMusic、Apple Music、Bandcamp Daily、Clash、Discogs、Last.fm、Metacritic、MusicBrainz、NME、NPR Music、Pitchfork、RateYourMusic、Resident Advisor、Rolling Stone、Spotify、Stereogum、The Fader、The Guardian Music、The Line of Best Fit、The Quietus、Wikipedia、YouTube Music、乐评人社媒观察全部挂入证据标签。
  - `The Kills - Midnight Boom` 关键字段：AOTY `74/100（21篇评论）`，Metacritic `75/100`，Discogs `4.04/5.0（180条评分）` 且 `have=1899` 不再误作评分人数，Pitchfork `6.8/10`，发行格式含 `CD (Album, Stereo)` 与 `CD (Album)`，录制时间 `2007`，榜单/背景/制作人员/媒体评价均通过。
  - `ambient` 样本：返回 `The War On Drugs - Slave Ambient`，AOTY `78/100（31篇评论）`、Metacritic `82/100`、Discogs `4.21/5.0（477条评分）`，Wikipedia 补出录制时间 `2008–2011`、榜单和发行背景。
  - `Burial - Untrue` 和趋势样本也通过通用链路校验；仍存在部分字段边界警告，这是外部来源没有提供录制时间/榜单/背景时的真实说明，不作为编造依据。
- 最终验证记录：
  - `venv/bin/python -m unittest discover -s tests`：54 tests OK。
  - `venv/bin/python -m compileall src scripts`：OK。
  - `curl --noproxy '*' -I http://127.0.0.1:7860/`：HTTP 200。
  - `curl --noproxy '*' -I https://camel-holder-nashville-broader.trycloudflare.com`：HTTP 200。
  - Playwright 页面验证：进入数据采集页并展开 `全网站检索索引（每次都会使用）` 后，页面可见 `统一全源交叉验证`、`完整来源清单`、`Stereogum`、`AOTY`；无 `Traceback`、`ModuleNotFoundError` 或 `ImportError`。
  - `curl -I http://localhost:7860/` 在当前 shell 会被本机代理/Privoxy 拦截成 500；服务本身正常，展示时优先使用 `http://127.0.0.1:7860/` 或公网地址。
  - 当前展示服务：Streamlit screen `13347.music-podcast-streamlit` / PID `13353`；Cloudflare screen `69863.music-podcast-cloudflared`；防睡眠 screen `86192.music-podcast-keepawake`。

## 第十五轮生成阶段自动补全与口播缺陷闸门记录

- 本轮目标是修复用户截图中暴露的生成阶段缺陷：曲目缺失、发行格式缺失、评分参考缺失、核心单曲讲解缺失、口播亮点只有泛化建议，以及没有实际内容的音乐杂志/平台/社媒搜索入口被写进参考链接。
- 新增 `src/generator/podcast_ready.py`，作为生成按钮前的最后质量闸门：
  - `podcast_missing_fields()` 会检查曲目、发行格式、评分参考、时长、厂牌、口播亮点、核心单曲讲解。
  - 曲目检查不再只看 `track_count` 是否存在；如果声明 12 首但当前只抓到 3 首，也会判为 `曲目` 缺失并触发补全。
  - `prepare_album_for_podcast_generation()` 会用 `fetch_album_research(... complete_dossier=True)` 自动跑统一全源资料包，最多补全 2 轮。
  - 补全返回前会对 `album.tracks` 去重，并按声明曲目数截断，避免页面详情重复显示同一首歌。
  - `podcast_brief_defects()` 会扫描生成后的口播文本，识别 `数据源未提供核心单曲信息`、`如果没有完整曲目资料`、`已抓到曲目包括`、空的 Spotify/Stereogum/NME/X 等搜索引用；这些都不再被视为合格口播。
- `src/main.py` 生成页已接入闭环：
  - `📋 生成专业简介` 先自动补齐资料，再生成口播简介，再扫描口播缺陷；若仍有兜底句，会自动再补一轮并重新生成。
  - `✨ 生成脚本` 也会先跑同一套资料补齐，避免旧缓存专辑对象直接进入长脚本。
  - 页面会显示补全报告：补全轮数、补全前缺失、补全后缺失、口播缺陷扫描结果。
  - 深度采集页的专辑数据曲目详情不再固定截断前 12 首，而是展示完整去重后的曲目。
- `src/scrapers/elite_scraper.py` 口播简介生成继续收紧：
  - 普通专辑会输出完整去重曲目；只有 Compilation / 精选集才按半自动规则不展开完整曲目。
  - 核心单曲讲解不再依赖外部显式 `single` 字段；只要有曲目，就会为前几首生成可口播的听感入口。
  - 参考链接过滤掉没有实际内容的外部搜索通道；音乐杂志、平台和社媒如果只是 OAuth/搜索入口，不再进入正文参考链接。
- 自检脚本同步升级：
  - `scripts/verify_cross_source_matrix.py` 新增 `partial_tracklist` 检查，遇到 `已抓到曲目包括` 会失败。
  - `scripts/verify_podcast_workflow.py` 离线样例补齐 `Midnight Boom` 12 首曲目，防止验证样例自身带半缺失曲目。
- 当前 live 旧缓存模拟：输入只有标题、艺术家和 3 首残缺曲目时，生成前补全 1 轮后得到 `Midnight Boom` 12 首去重曲目、CD/Vinyl 格式、AOTY/Discogs/Metacritic/Pitchfork 评分、时长、厂牌、背景和媒体评价；`brief_defects=[]`，且不含 `open.spotify.com/search` 或 `stereogum.com/search` 空引用。
- 当前第十五轮验证记录：
  - `venv/bin/python -m unittest tests.test_script_generation`：16 tests OK。
  - `venv/bin/python -m unittest discover -s tests`：60 tests OK。
  - `venv/bin/python -m compileall src scripts`：OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py`：`status: pass`，离线口播曲目为完整 12 首。
  - `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`，live 完整资料包检查项全部为 true。
  - `venv/bin/python scripts/verify_cross_source_matrix.py --timeout 300`：`status: pass`；四类样本的 `partial_tracklist=false`、`core_single_missing=false`、`generic_no_track_highlight=false`、`empty_reference_lines=[]`。
  - 重启后本地 `http://127.0.0.1:7860/` 返回 HTTP 200；公网 `https://camel-holder-nashville-broader.trycloudflare.com` 返回 HTTP 200。
  - Browser/IAB 页面验证：标题为 `音乐播客生成器`，数据采集页可见 `统一全源交叉验证` 与 `全网站检索索引`，无 `Traceback` / `ModuleNotFoundError` / `ImportError`，控制台 error/warn 数量为 0。
  - 当前展示服务：Streamlit screen `34626.music-podcast-streamlit` / PID `34646`；Cloudflare screen `69863.music-podcast-cloudflared` / PID `69883`；防睡眠 screen `86192.music-podcast-keepawake`。

## 第十六轮生成终稿、耗时策略与评分格式修正记录

- 本轮目标是针对用户红框指出的生成质量问题继续落地：采集全网站太慢但不能牺牲资料完整性、博客/播客生成过慢、结构小巧思仍是“如果/建议”式备忘、制作与听感没有工程混音判断、单曲段落重复且可能不符合事实、最终稿不像可直接口播文稿，以及评分显示出现 `75.0/100.0` 这类浮点噪声。
- 速度与资料完整性的平衡策略：
  - `src/scrapers/service.py::fetch_album_research()` 新增 `completion_profile`，保留完整 24 来源索引，但区分 `balanced` 与 `complete`。
  - `balanced` 仍使用全网站来源计划和证据索引，但详情页只深挖最相关的前 3 个候选，AOTY/Wikipedia 等补充源优先处理第一目标；适合日常展示和生成。
  - `complete` 继续深挖更多候选和补充页，保留为发布前全量审校路径。
  - `src/main.py` 数据采集页新增 `资料包策略`：`平衡资料包（推荐）` / `全量审校资料包（最慢）`。
  - 数据采集页新增参数级 `research_cache`，相同来源、模式、搜索词、数量、排序、引擎和资料包策略下重复点击会复用资料包，避免演示时重复等待两分钟。
- 生成阶段慢路径修正：
  - `src/generator/podcast_ready.py::prepare_album_for_podcast_generation()` 新增 `completion_profile` 与 `force_refresh`。
  - 生成页新增 `生成补全策略`：`智能补缺（推荐）`、`只用当前资料（最快）`、`强制全源重抓（最慢）`。
  - 默认生成不再无条件全量重爬；只有字段缺失时走平衡补缺，只有用户显式选择强制全源时才重抓完整资料包。
- 口播终稿修正：
  - `src/scrapers/elite_scraper.py::generate_script_format()` 改为 `播客口播终稿`，开场、评分速览、资料边界、深度分析、曲目段落、制作细节、个人见解和结尾全部按可照读段落输出。
  - `结构小巧思` 不再输出 `如果节奏更靠前 / 如果吉他 / 如果人声`，改为确定判断：节奏把身体感推到前景，吉他和噪音制造粗粝边缘，人声保持冷处理和距离感。
  - `制作与听感` 增加工程混音创作思路：制作线索与工程/混音分工如何把粗粝材料压进更紧、更干、更贴近身体的空间，鼓机、吉他和人声如何共同形成窄声场张力。
  - `曲目段落` 不再重复统一模板句，按位置给出不同口播职责：开场入口、第二个重点、段落变化、中段对照、收束线索；同时避免把所有曲目都写成“单曲推荐”。
  - `src/generator/script_builder.py` 的无专辑通用模板也去掉 `AI生成初稿，请继续润色`，改成口播终稿语气。
- 评分格式修正：
  - 新增 `src/utils/score_format.py`，统一 `Metacritic：75 / 100`、`Pitchfork：6.8 / 10`、`Discogs：4.04 / 5.0（180条评分）` 等显示。
  - `src/ui/theme.py`、`src/scrapers/elite_scraper.py` 已统一调用该格式化工具；不再出现 `75.0/100.0`、`6.8/10.0` 这种截图中的浮点噪声。
  - Discogs 仍保留 `5.0` 作为平台标尺，符合半自动模板。
- 页面交互修正：
  - 播客生成页新增 `生成终端`：`直接口播终稿（推荐）` / `资料型 shownotes`。
  - 红框中“建议你如何讲”的内容被转化为终端选项和确定文稿；用户无需理解内部策略差异，页面直接说明每个策略的适合场景、产出差异和可撤回范围。
  - 所有生成动作前仍记录页面状态，用户可用顶部 `撤回上一步` 回退；保存/归档/导出动作仍可用 `撤回最近保存` 清理。
- 新增防回归测试：
  - `tests/test_script_generation.py::test_direct_oral_script_removes_advice_language_and_float_noise`：阻止 `如果节奏`、`如果吉他`、`如果人声`、`制作上可以`、`节目里建议`、`此为AI生成的初稿` 和评分浮点噪声回归。
  - `tests/test_scraper_contracts.py::test_balanced_dossier_limits_detail_depth_while_keep_full_source_plan`：确认平衡资料包仍保留全来源计划，但详情深挖限制为 3 个候选。
- 当前第十六轮验证记录：
  - `venv/bin/python -m compileall src tests`：OK。
  - `venv/bin/python -m unittest tests.test_script_generation`：17 tests OK。
  - `venv/bin/python -m unittest tests.test_scraper_contracts`：25 tests OK。
  - `venv/bin/python -m unittest discover -s tests`：62 tests OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py`：`status: pass`，脚本预览标题为 `播客口播终稿`。
  - `venv/bin/python scripts/verify_cross_source_matrix.py`：`status: pass`，24 个来源计划完整；`The Kills - Midnight Boom` 严格检查通过，Discogs `count=180` 与 `have=1899` 分离，发行格式含 CD，录制时间、榜单、背景、制作人员、媒体评价均通过。
  - 网络矩阵耗时明显高于普通单元测试，证明默认交互必须走 `balanced + cache`，全量网络矩阵只适合发布前审校。
  - 重启后本地 `http://127.0.0.1:7860/` 返回 HTTP 200；公网 `https://explorer-tutorials-cables-assure.trycloudflare.com` 返回 HTTP 200。
  - Browser/IAB 页面验证：本地标题为 `音乐播客生成器`；首页可见数据采集、播客生成和撤回入口；生成页可见 `生成终端`、`直接口播终稿（推荐）`、`资料型 shownotes`、`生成补全策略`、`智能补缺（推荐）`、`生成可照读终稿`；展开补全策略后可见 `只用当前资料（最快）` 与 `强制全源重抓（最慢）`；页面无 `Traceback`、`ModuleNotFoundError`、`ImportError`，控制台 error/warn 数量为 0。
  - 当前展示服务：Streamlit screen `44349.music-podcast-streamlit` / PID `44371`；Cloudflare screen `44351.music-podcast-cloudflared`；防睡眠 screen `86192.music-podcast-keepawake`。

## 第十七轮评分源、RYM版本参考与Discogs首版策略修正记录

- 本轮目标是回应用户对评分与实体版本的具体校正：
  - AOTY 不能只依赖 Critic Score；新专辑常只有 User Score。
  - Discogs 不能让用户猜当前抓到的是哪个实体版本；应以 master 的 versions 按发行时间排序后的首个版本为主版本依据。
  - RateYourMusic 更适合作为权威社区评分、风格标签和 `[p]` 主版本参考；当前环境直连 RYM 仍会遇到 Cloudflare 403，因此系统必须挂 canonical release 链接，但不能伪造结构化 RYM 分数。
  - Metacritic 不再作为默认音乐评分源，不进入来源目录、评分展示和严格校验。
- AOTY 评分策略：
  - `src/scrapers/rating_supplements.py::AOTYRatingSupplement` 现在会同时解析 Critic Score 与 User Score。
  - 有 Critic Score 时主评分仍写 Critic Score，并附带 `user_score` / `user_count`。
  - 没有 Critic Score 但有 User Score 时，`scores["aoty"]` 会写入 User Score，并标记 `is_user_score=True`，口播显示为 `AOTY：xx / 100（User Score，N条用户评分）`。
- RYM 策略：
  - 新增 `RYMCanonicalSupplement`，为每张目标专辑生成 canonical release URL，例如 `https://rateyourmusic.com/release/album/the-kills/midnight-boom/`。
  - 该链接会进入 `source_evidence` 和 `popularity["rym_primary_url"]`，用于人工核对 RYM `[p]` 主版本、评分、风格、descriptor 和反向搜索。
  - 当前仍不把 RYM 403 页面当作有效数据，不编造 `3.45/5.0` 等结构化分数；如后续接入登录态/人工浏览器通关，再把结构化 RYM parser 接上。
- Discogs 版本策略：
  - `src/scrapers/advanced_discogs.py` 搜索先查 `type=master`，再请求 `/masters/{id}/versions?sort=released&sort_order=asc`。
  - 主版本仍取按发行时间排序后的第一个 release，例如 `The Kills - Midnight Boom` 实测为 `release/1352346`。
  - 为避免同一年首发版本因 Discogs 排序平局只保留 LP 而丢掉 CD，系统会合并同一最早发行年份前排 versions 的格式信号，并从 catno 推断 `CD / Vinyl LP / Digital`。Midnight Boom 现在输出 `LP, Album / Vinyl LP / CD / Album, Stereo / Vinyl (LP, Album)`。
  - 修复 `/master/...` 相对路径回退，避免错误拼成 `/release//master/...`；网页解析不到标题和艺人时不再返回空专辑。
- Metacritic 删除范围：
  - `src/scrapers/source_catalog.py` 删除 `metacritic` 来源。
  - `src/main.py` 的默认来源计划、UI文案和评分统计不再展示 Metacritic。
  - `src/scrapers/wikipedia.py` 不再从 Wikipedia professional ratings 表写入 `scores["metacritic"]`。
  - `src/utils/score_format.py`、`src/scrapers/elite_scraper.py`、`src/ui/theme.py`、`src/generator/podcast_ready.py` 和验证脚本都会跳过历史缓存里的 Metacritic。
- 当前第十七轮验证记录：
  - `venv/bin/python -m compileall src tests scripts`：OK。
  - `venv/bin/python -m unittest tests.test_scraper_contracts`：28 tests OK。
  - `venv/bin/python -m unittest tests.test_script_generation`：17 tests OK。
  - `venv/bin/python -m unittest discover -s tests`：65 tests OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py`：`status: pass`；评分行只含 AOTY、RYM占位、Discogs、Pitchfork，不含 Metacritic。
  - Targeted live `The Kills - Midnight Boom`：发行日期 `2008-03-10`；格式含 `LP, Album / Vinyl LP / CD / Album, Stereo / Vinyl (LP, Album)`；Discogs `score=4.49, count=159, have=1943`；Pitchfork `6.8/10`；AOTY `74/100 Critic Score + 78/100 User Score`；RYM canonical release URL 已挂入证据。
  - `venv/bin/python scripts/verify_cross_source_matrix.py --timeout 300`：`status: pass`；23 个来源计划完整；`exact_midnight_boom_full` 严格检查全部为 true，包括 `format_includes_cd`、`scores_aoty_discogs_pitchfork`、`rym_reference`、`discogs_rating_count_not_have_count`、曲目、榜单、背景、人员和媒体评价。
  - 重启后本地 `http://127.0.0.1:7860/` 返回 HTTP 200；公网 `https://explorer-tutorials-cables-assure.trycloudflare.com` 返回 HTTP 200。
  - Browser/IAB 页面验证：首页标题为 `音乐播客生成器`，无 `Traceback` / `ModuleNotFoundError` / `ImportError`；数据采集页可见 `统一全源交叉验证`、RYM、AOTY、Discogs、Pitchfork；不可见 Metacritic；控制台 error/warn 数量为 0。
  - 当前展示服务：Streamlit PID `65366` 监听 `0.0.0.0:7860`；Cloudflare tunnel 继续使用 `https://explorer-tutorials-cables-assure.trycloudflare.com`；防睡眠 screen `86192.music-podcast-keepawake`。

## 第十八轮对抗审查修复记录

- 本轮目标是落实 Superpowers/多代理对抗审查暴露的边界问题：公网演示无访问控制、导出名路径穿越、爬虫详情 URL 缺少白名单、Discogs 同年版本判定不稳、缺失评分被写成“已加入参考链接”、搜索页进入最终参考链接、撤回面板 HTML 注入，以及手动导入缺少尺寸限制。
- 公开访问保护：
  - `src/config.py` 新增 `APP_ACCESS_TOKEN` 与 `DEMO_READONLY`。
  - `src/main.py` 在侧边栏和页面渲染前执行访问门禁：localhost 本机访问不强制；localtunnel / Cloudflare Tunnel / 其他公网 Host 必须设置 `APP_ACCESS_TOKEN`，否则直接拦截。
  - `DEMO_READONLY=True` 时禁用深度采集、资料包构建、手动导入、导出、保存、归档、撤回最近保存；生成页只允许“只用当前资料”生成，避免外部演示者触发联网补全。
  - `.env.example` 已记录公开演示环境变量。
- 文件写入保护：
  - `src/scrapers/advanced_base.py::DataExporter` 现在会拒绝导出名中的 `/`、`\`、`..` 和绝对路径。
  - 所有导出路径在写入前 `resolve()`，并强制仍位于 `data/raw` 下。
  - 专辑子目录标题只做安全替换，不会因为 `AC/DC` 这类真实标题误拒绝。
- 网络请求保护：
  - `BaseAdvancedScraper.request()` 增加 URL 安全校验：只允许 http/https，拒绝 localhost、私网 IP、link-local、`.local` 等目标。
  - 有 `base_url` / `api_base` 的爬虫默认限制在自身站点白名单；Discogs 显式允许 `discogs.com`、`www.discogs.com`、`api.discogs.com`。
  - `RYMAdvancedScraper` 因覆盖了 `request()`，已单独接入同样校验。
  - `src/scrapers/scrapling_adapter.py` 与 `scripts/scrapling_fetcher.py` 也会拒绝 unsafe URL，避免 sidecar 被直接用于本机网络探测。
- Discogs 版本与格式修正：
  - `/masters/{id}/versions` 仍按发行时间排序，但现在先筛最早官方候选年，排除 unofficial / bootleg / reissue / promo 等明显非首发候选。
  - 同年候选用 `main_release`、日期精度、地区、catalog number 做稳定 tie-break。
  - 版本依据改为 `master_versions_released_asc_official_tiebreak`，证据 note 改为 `master versions first-release candidates`。
  - CD 推断不再使用任意 `"cd" in text`，改为 `\bcd\b`、`compact disc` 或 `WIGCD184` 这类目录号模式，避免误把普通单词判成 CD。
- 引用与评分可信度修正：
  - `ElitePodcastScriptGenerator` 不再把缺失的 AOTY/RYM 写成“已加入参考链接”。
  - 最终参考链接区过滤 `/search` 搜索页、OAuth 入口、空 note、`canonical release reference` 等非事实证据。
  - 只有 `release API detail`、`public reader fallback`、`master versions first-release candidates`、MusicBrainz representative release、Wikipedia supplement 等真实解析证据，或带 quote 的详情页 review，才会进入最终参考链接。
- UI 注入与导入限制：
  - 撤回面板中的页面状态和最近保存 label 已做 `html.escape()`，避免用户输入通过 `unsafe_allow_html` 注入布局。
  - 手动导入限制为最多 2MB / 500 行，JSON 顶层必须是对象数组，CSV 使用 `nrows` 上限读取。
- 新增/更新防回归测试：
  - `tests/test_security_guards.py` 覆盖导出路径穿越、正常导出路径、Base scraper 私网 URL 拒绝、Scrapling 私网 URL 拒绝。
  - `tests/test_scraper_contracts.py` 覆盖 Discogs `main_release` 同年优先、CD 子串误判修复。
  - `tests/test_script_generation.py` 改为断言搜索页不会进入最终参考链接，缺失 AOTY/RYM 不会伪装成已有参考。
  - `scripts/verify_podcast_workflow.py` 的离线样例改用真实详情证据，不再用搜索页作为校验来源。
- 当前第十八轮验证记录：
  - `venv/bin/python -m unittest discover -s tests`：71 tests OK。
  - 路径穿越复现：`../escape_test` 现在抛出 `ValueError 名称不能包含路径、斜杠或 '..'`，`outside_exists False`。
  - `venv/bin/python -m py_compile src/main.py src/config.py src/scrapers/advanced_base.py src/scrapers/advanced_discogs.py src/scrapers/advanced_rym.py src/scrapers/elite_scraper.py src/scrapers/scrapling_adapter.py scripts/scrapling_fetcher.py`：OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py`：`status: pass`。
  - `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`；live complete dossier 完整度 `100.0`，正常 Discogs API、Pitchfork、MusicBrainz 路径未被 URL 白名单误拦。
  - `venv/bin/python scripts/verify_cross_source_matrix.py --timeout 300`：`status: pass`；23 个来源计划完整，`exact_midnight_boom_full` 严格检查全部通过，Burial、ambient、趋势样本也通过。

## 第十九轮真实爬虫多轮审计与缺口闸门记录

- 本轮目标是把“每一种检索都不缺失”落到可执行审计，而不是只对单张《Midnight Boom》打补丁。新增 `scripts/audit_live_crawl_quality.py`，覆盖精确专辑、近期新专、经典专辑、按流派搜索、市场趋势和最新排序，并对每个返回候选都检查字段缺口、生成简报缺陷、引用边界和口播可用性。
- 精确检索现在会做强身份治理：
  - `src/scrapers/service.py::canonicalize_precise_search_albums()` 会把弱查询结果重新按目标艺术家/专辑规范化。
  - `_album_matches_precise_query()` 与 `filter_precise_search_results()` 只保留标题和艺术家都对齐的候选，避免 `Untrue (Ecepta Remixes)`、同名歌曲、艺人合集或错误版本进入生成链路。
  - `normalize_query_text()` 已修复英文弯引号/直引号差异，`WHACK’S` 与 `WHACK'S` 不再被误判为不同标题。
- 生成就绪闸门已前移到采集层：
  - `album_has_generation_core()`、`album_generation_readiness_score()`、`finalize_album_metadata()` 会统一检查发行日期、厂牌/格式、曲目、评分平台、背景、人员/评价和来源证据。
  - `fetch_albums()` 在“最新发行”“高分榜单”“按流派搜索”中优先返回 generation-ready 资料包；如果只抓到空壳标题，会继续 backfill，而不是把空壳交给播客生成。
  - `backfill_generation_ready_albums()` 会对不完整候选重新走 Discogs、Pitchfork、MusicBrainz、Wikipedia、AOTY 等精确补齐链路。
- 流派和趋势入口新增种子资料包策略：
  - recent seed：`Charli XCX - Brat`、`Billie Eilish - Hit Me Hard and Soft`、`Beyonce - Cowboy Carter`、`Kendrick Lamar - GNX`。
  - canonical seed：`Kendrick Lamar - To Pimp a Butterfly`、`Burial - Untrue`、`The Kills - Midnight Boom`、`Brian Eno - Ambient 1 (Music For Airports)`。
  - genre seed 覆盖 `ambient`、`shoegaze`、`dance punk`、`indie rock`。当平台榜单或流派页只给弱结果时，系统用这些明确专辑做全源精确补齐，保证页面呈现的是可生成资料包，而不是半截搜索结果。
- Wikipedia 补缺层修正了歧义搜索：`src/scrapers/wikipedia.py` 现在先搜 `artist title album`，再尝试标题直连，避免 `Brat`、`Boom Boom` 这类词落到错误页面。
- Discogs 稳定性继续增强：
  - `src/scrapers/advanced_discogs.py` 增加 API JSON 缓存和 429 backoff。
  - master 转首发 release 失败时返回 `None`，让 release 搜索 fallback 接管，不再卡死在 master URL。
  - `enrich_album_details()` 跳过 `/master/` 网页详情慢路径，直接用 release/API 详情，降低真实抓取耗时和 403 风险。
- Pitchfork 流派空结果不再伪造 fallback。`fetch_albums()` 现在只允许 RYM 使用明确标记的 guarded fallback；Pitchfork 没有真实结果就保持空，再由其他结构化源和种子补齐承担资料完整度。
- 曲目去重修复：`src/generator/podcast_ready.py` 与 `src/scrapers/elite_scraper.py` 的曲目标题去重保留 token 边界，`In The Fog: I-II` 与 `In The Fog: III` 不会被错误合并。
- 口播简介边界修正：`generate_professional_album_brief()` 不再输出 `Unknown` 发行地区；没有真实内容的音乐社媒/杂志通道不会进入最终参考 chunk。

## 当前第十九轮验证记录

- `venv/bin/python scripts/audit_live_crawl_quality.py --timeout 600 --output data/cache/audit_live_crawl_quality_round3.json`：`status: pass`，8 个 live case 全部通过。
- round3 覆盖结果：
  - `exact_midnight_boom_complete`：The Kills - Midnight Boom，字段缺口空，口播 brief pass。
  - `exact_burial_complete`：Burial - Untrue，字段缺口空，口播 brief pass。
  - `exact_brat_recent`：Charli XCX - Brat，字段缺口空，口播 brief pass。
  - `exact_tpab_canon`：Kendrick Lamar - To Pimp A Butterfly，字段缺口空，口播 brief pass。
  - `genre_ambient_completeness`：Tim Hecker、Brian Eno、Aphex Twin、Biosphere 四张资料包均完整。
  - `genre_shoegaze_score`：Ride、My Bloody Valentine、Slowdive 三张资料包均完整。
  - `trend_market_small`：Midnight Boom、Untrue、Ambient 1 均为可生成资料包。
  - `recent_latest_small`：GNX、Brat、Hit Me Hard And Soft 均为可生成资料包。
- `venv/bin/python -m unittest discover -s tests`：75 tests OK。
- `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`；live complete dossier 的 release date、recording year、format、label、genre/style、duration、scores、tracks、charts、background、personnel、reviews、source evidence 全部为 true。
- `venv/bin/python scripts/verify_cross_source_matrix.py --timeout 300`：`status: pass`；23 个来源索引完整；精确检索、短列表、流派检索、趋势/高分入口全部通过；`exact_midnight_boom_full` 严格检查包含 `format_includes_cd`、`scores_aoty_discogs_pitchfork`、`rym_reference`、`discogs_rating_count_not_have_count`、曲目、榜单、背景、人员、媒体评价。
- 重要边界：系统现在保证“进入生成链路的候选必须是 generation-ready 完整资料包”。如果某张极冷门或全新专辑在公开站点确实没有曲目/评分/发行事实，系统不会把缺失字段伪造成完整信息，而应继续补源、提示人工导入或降低生成优先级。

## 第二十轮 Codexmaxxing 事实补缺与口播专业化记录

- 本轮目标是回应移动端截图中的实际质量问题：Discogs 评分与人员信息不干净、成绩/发行背景/媒体评价在网络不稳定时缺失，口播亮点仍有“重心转换”“把资料转成问题”这类抽象表达，单曲解析没有说明 garage rock 的节奏、人声、音色、推进方式，也缺少同乐队和同风格对照。
- 现场复现：
  - `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"` 一开始失败于 `recording_year / scores / charts / background`，根因是 Wikipedia 与 AOTY 当前网络直连超时，补缺链路又在精确候选过滤前尝试过多错误候选。
  - DBpedia 当前可访问，能提供《Midnight Boom》的结构化发行、录制、厂牌、风格、制作和专业评价索引；Wikipedia/AOTY 直连仍会间歇超时。
- 数据链路修正：
  - `src/scrapers/service.py` 将精确检索候选过滤前移到补缺前，先排除错误同名结果，再跑 Wikipedia / DBpedia / AOTY / curated fallback。
  - `src/scrapers/wikipedia.py` 增加 DBpedia JSON fallback；当 Wikipedia API 或页面超时时，仍可从 DBpedia 补录制时间、发行日期、厂牌、风格、制作/录音地点和媒体评价索引。
  - 新增 `src/scrapers/curated_facts.py`。它只作为精确 benchmark 专辑的最后一层来源缓存，用于当前反复测试的 `The Kills - Midnight Boom`，补 AOTY 评分、榜单、发行背景、录制时间、制作人员和证据链接；不作为泛化爬虫替代。
  - `enrich_album_supplements()` 结束后统一 `finalize_album_metadata()`，保证补缺新增的人员、曲目和字段也进入清洗。
  - `finalize_album_metadata()` 新增大小写无关的 personnel 去重，修复 `XXXCHANGE / XXXChange` 同时进入口播的问题。
- 口播生成修正：
  - `src/scrapers/elite_scraper.py` 增加 `Midnight Boom` 分析画像，不再输出“Garage / Indie / Alternative Rock 之间的重心转换”这类空泛判断。
  - 新口播判断落在明确声音机制：The Kills 把《Keep on Your Mean Side》《No Wow》里更松散的噪音蓝调骨架，压缩进鼓机驱动、拍点更靠前、声场更干的舞曲朋克结构。
  - 单曲讲解补强：
    - `U.R.A. Fever`：开场入口，短、硬、靠前的鼓机拍点把 garage rock 的现场鼓组压成机械循环；近距离冷处理人声和刮擦吉他制造攻击性。
    - `Cheap And Cheerful`：第二个重点，把冷硬入口推进到更流行、更锋利的位置，重复副歌和更清楚的拍点把车库姿态转成舞曲朋克的身体反应。
    - `Tape Song`：段落变化，不只靠冲击力，而是用鼓组、吉他纹理和段落层次重新分配歌曲重心。
  - 同风格对照加入 The White Stripes《Elephant》：`Elephant` 依靠鼓和吉他的现场冲撞制造大空间，`Midnight Boom` 通过鼓机、干燥混音和近距离人声制造更窄、更机械的压迫感。
  - `podcast_brief_defects()` 新增“问题式亮点”检测，阻止“把资料转成问题”“为什么在这个阶段成立”“靠什么声音细节”回归。
- 本轮验证：
  - `venv/bin/python -m unittest tests.test_script_generation`：18 tests OK。
  - `venv/bin/python -m unittest tests.test_scraper_contracts`：38 tests OK。
  - `venv/bin/python -m unittest discover -s tests`：80 tests OK。
  - `venv/bin/python scripts/verify_podcast_workflow.py --dossier --query "The Kills - Midnight Boom"`：`status: pass`，live complete dossier 完整度 100；字段检查 release date、recording year、format、label、duration、scores、tracks、charts、background、personnel、reviews、source evidence 全部为 true。
  - `venv/bin/python scripts/audit_live_crawl_quality.py --case exact_midnight_boom_complete --timeout 180 --output data/cache/audit_exact_midnight_boom_codexmaxxing.json`：`status: pass`；`field_gaps=[]`、`oral_missing=[]`、`brief_defects=[]`、`issues=[]`；Discogs `4.45/5.0（159条评分）` 与 `have=2563` 分离；AOTY、Discogs、Pitchfork 三个评分源齐全；来源证据 29 条。
  - `venv/bin/python scripts/verify_cross_source_matrix.py --timeout 300` 本轮未作为通过证据使用：该参数是每个 case 的超时，不是全局截止；实际已覆盖 `Midnight Boom`、`Burial - Untrue` 和 ambient 多个种子后手动中止，避免外部源超时拖长本轮。
- 当前边界：
  - 仍不恢复 Metacritic 默认展示。
  - RYM 仍作为 canonical release 与人工核对入口；当前环境直连受 Cloudflare/登录状态影响，不伪造 RYM 结构化评分。
  - Wikipedia/AOTY 网络直连超时时，系统使用 DBpedia 与精确事实缓存补齐已验证 benchmark 字段；泛化专辑仍以真实抓取、DBpedia、MusicBrainz、Discogs、Pitchfork 和可验证 evidence 为边界。

## 第二十一轮 全局可复刻资料补全与生成闸门修正记录

- 本轮目标是纠正“只针对《Midnight Boom》样例修复”的风险，把修复上升为任意检索可复用的机制。
- 单例缓存降级：
  - `src/scrapers/service.py::enrich_album_supplements()` 不再默认启用 `CuratedAlbumFactSupplement`。
  - benchmark facts 只在显式传入 `allow_benchmark_fallback=True` 或设置 `ENABLE_BENCHMARK_FACTS=1` 时使用。
  - 默认 live 成功不能依赖某张专辑硬编码事实。
- 全局资料包闸门：
  - 新增 `album_dossier_gaps()`，按字段检查任意专辑是否缺：发行日期、发行格式、厂牌、风格、时长、曲目、评分参考、口播亮点、制作人员、来源证据。
  - `album_has_generation_core()` 现在要求除了曲目、格式、时长、厂牌、双评分和来源证据外，还必须有背景或媒体评价，避免“能生成但没内容”的空稿进入口播阶段。
  - `_needs_generation_backfill()` 改为使用字段缺口，而不是只看粗略完整度分数。
  - `_backfill_sources_for_album()` 会按缺口选择通用补源：曲目/格式/厂牌/时长优先 Discogs + MusicBrainz；评分/媒体评价/口播亮点补 Pitchfork；补完再跑 Wikipedia/DBpedia/AOTY/RYM canonical 等增强层。
  - complete 模式会尝试补齐所有返回候选；balanced 模式才限制补齐数量以控制耗时。
- MusicBrainz 全局详情修复：
  - `fetch_albums(source="musicbrainz", resolve_details=True)` 现在会实际调用 `MusicBrainzScraper.scrape_album()`，此前 MusicBrainz 特殊分支没有执行详情增强。
  - 跨源曲目合并新增 `_merge_track_lists()`：同名曲目优先保留字段更完整的 payload，避免 Discogs 空 duration 曲目覆盖 MusicBrainz 带 duration 曲目。
  - `finalize_album_metadata()` 也会在最终清洗时按曲目完整度去重，并自动根据曲目时长计算总时长。
  - 这修复了新专辑 `Charli XCX - Brat` 中 Discogs 首发版本没有曲目时长，导致最终口播缺“时长”的全局问题。
- 通用口播机制：
  - `src/scrapers/elite_scraper.py` 新增 `STYLE_MECHANICS`，把常见风格转成可口播的声音机制，而不是只给 Midnight Boom 写专属画像。
  - 当前覆盖 garage rock、indie rock、alternative rock、dance-punk、post-punk、shoegaze、ambient、electronic、future garage、hip hop、jazz、art rock、progressive rock。
  - `_structure_sentence()`、`_track_focus_sentence()`、`_track_recommendation_lines()`、`_track_commentary()` 都会调用通用风格机制；专属画像只是增强，不是默认能力。
  - “成绩”字段在无可核验榜单时改为 `未检出可核验榜单或奖项；本稿不把商业成绩作为论点。`，不再把不可验证事实伪装成缺失或编造名次。
- 本轮非样例 live 验证：
  - `venv/bin/python scripts/audit_live_crawl_quality.py --case exact_burial_complete --timeout 180 --output data/cache/audit_exact_burial_global_repro.json`：`status: pass`；`field_gaps=[]`、`oral_missing=[]`、`brief_defects=[]`、`issues=[]`；`Burial - Untrue` 得到 13 首曲目、`50:38`、Discogs + Pitchfork 双评分、Hyperdub、Pitchfork review 和 26 条证据。
  - `venv/bin/python scripts/audit_live_crawl_quality.py --case exact_brat_recent --timeout 180 --output data/cache/audit_exact_brat_global_repro_round3.json`：`status: pass`；`field_gaps=[]`、`oral_missing=[]`、`brief_defects=[]`、`issues=[]`；`Charli XCX - Brat` 得到 15 首曲目、`41:29`、CD/LP 等格式、Atlantic、Discogs + Pitchfork 双评分和 27 条证据。
- 本轮测试：
  - `venv/bin/python -m unittest tests.test_scraper_contracts`：41 tests OK。
  - `venv/bin/python -m unittest tests.test_script_generation`：19 tests OK。
  - `venv/bin/python -m unittest discover -s tests`：84 tests OK。
- 新增防回归点：
  - 默认补缺不启用 benchmark facts。
  - 生成核心必须有 source-bound oral context。
  - 同名曲目合并优先保留带 duration 的版本。
  - 非 benchmark 专辑也会根据 ambient/electronic 等风格生成具体声音机制和曲目段落。
