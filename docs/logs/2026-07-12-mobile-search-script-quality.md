# 2026-07-12 Mobile Search and Script Quality

## Goal card

- Outcome: 将本轮 12 条移动端批注转成适用于所有专辑的交互、检索、来源可信度和中文口播质量门禁。
- Scope: Streamlit 滑块、查询规范化、候选检索与排序、评分/榜单来源绑定、脚本结构规划、跨段去重、中文表达规则、自动化与浏览器验证。
- Non-goals: 绕过 RYM 登录或 Cloudflare、伪造缺失评分/榜单、把《Midnight Boom》专属文案继续硬编码进通用生成器、公开本地原始数据。
- Constraints: 保留键盘可访问性；移动端纵向滚动不能误改滑块；所有评分和榜单必须绑定到可识别来源或版本；外站失败与数据缺失必须显式呈现。
- Done when: 反馈 1-12 均映射到通用代码或明确的数据边界；紧凑/大小写/标点变体查询在不同候选上限下稳定命中；脚本不出现整句重复、跨板块同一切口复用、插入式元评论和被禁 AI 句式；PC 与移动视口通过；离线测试和公开仓库门禁通过。
- Verification: 单元测试、离线工作流、长短候选对照、实时来源审计、Streamlit HTTP 冒烟、移动/桌面浏览器交互检查、生成稿质量报告。
- Risk: 外部站点限流或页面结构变化会让实时字段暂时缺失；移动端浏览器对原生 range 事件的实现存在差异，需要真实触屏复测。

## Feedback acceptance matrix

| # | Feedback | General acceptance rule | Status |
| --- | --- | --- | --- |
| 1 | 页面滚动误触采集数量 | 轨道不接收指针事件；只有滑块球可拖动/点击，键盘仍可操作 | Implemented; emulated touch passed; physical retest pending |
| 2 | 紧凑拼写、大小写与候选量变化导致搜不到 | 查询忽略大小写、空白和常见分隔符；目标命中不随返回上限增大而消失 | Done |
| 3 | Discogs 错分、RYM 缺失 | 评分绑定平台、版本和证据；无法结构化时显示缺失，不用搜索页冒充评分 | Done; RYM unavailable is explicit |
| 4 | 内容重复 | 阻止完全重复句、近重复句和同一素材跨段复制 | Done |
| 5 | 榜单缺失、判断不落地 | 榜单有证据才展示；分析句必须包含可听对象、动作和结果 | Done |
| 6 | 名词化、常见 AI 词 | 使用中文表达规则库和动词化改写，检测高频套话 | Done |
| 7 | 不同对比板块复用同一切口 | 每个板块领取独立分析轴；切口不足时合并板块 | Done |
| 8 | 信息密度低、长采集疑似反而丢目标 | 记录候选召回、详情深挖和字段增益；对照不同上限与采集深度 | Done |
| 9 | 插入式“笑点解析”段落 | 最终口播移除自检、生成说明、主播指令和元评论 | Done |
| 10 | 曲目段与结构段高度重合 | 曲目段只讲具体曲目推进；结构段只讲全局组织方式 | Done |
| 11 | 制作/见解与前文重复 | 制作段绑定人员/设备/空间证据；见解段只保留一个新结论 | Done |
| 12 | “真正…的是…”、长从句 | 禁用机械转折模板，限制句长和从句密度 | Done |

## Reproduction evidence

- User test surface: mobile browser through a public tunnel; PC not yet tested.
- Query example: `the kills-midnightboom`.
- Observed collection settings: search time about 5-6 minutes; target missing when the candidate count was above 20 in the reported run.
- Generated draft visibly repeated the opening thesis, reused the same compression/dry-space claim across comparison and production sections, repeated the track analysis, exposed self-check/meta sections, and printed a release-specific Discogs score without enough version context.

## Change log

- `src/ui/theme.py`: coarse-pointer 滑块的 group/track 不接收指针；隐藏 range 输入收束到滑块球周围 44×44 px；保留横向拖动和键盘操作。精确专辑身份不再显示会改变不了语义的“采集数量”滑块。
- `src/scrapers/service.py`、`advanced_discogs.py`: 查询统一做 NFKC、大小写、空白、Unicode 横线和紧凑标题处理；artist/title 边界进入缓存键；精确查询固定召回 50、先过滤身份再深挖一张；目标不命中时不再回填错误 RYM 示例专辑。
- `src/utils/score_format.py` 与评分消费链路：Discogs 数值必须同时绑定 `scope=release`、`release_id` 和匹配的 Discogs 官方 URL。未绑定或数值非法的评分不进入 UI、口播、排序、完整度、就绪判断或 Markdown 导出。
- `src/scrapers/rating_supplements.py`、`wikipedia.py`: RYM 与榜单都携带 `present / verified_none / unavailable` 状态；自动访问失败只保留人工复核入口，不编造数字。
- `src/generator/evidence_script.py`、`script_builder.py`、`script_quality.py`: 素材按发行、评分/榜单、背景、媒体评价、曲目证据和制作人员独占分配；加入整句/近句/跨段相似度、禁用句式、元标题和 P95 句长门禁；最终口播不输出自检与“笑点解析”式说明。
- `src/generator/style_corpus.py`、`src/storage/file_manager.py`: 公共中文动词化规则与本地私有批准语料分离；“保存定稿并学习表达”记录精确修订，包括批准删除，不把私人文稿提交到仓库。
- `src/main.py`: 编辑器内容成为保存/下载/校验的唯一当前稿；脚本绑定专辑身份，切换专辑不会把旧稿学到新专辑；归档继续编辑会清空旧 shownotes，避免遮挡正文。
- `scripts/audit_search_stability.py` 与测试：新增候选量稳定性、Discogs 三重发行身份、RYM 状态、来源耗时和隐私边界审计；覆盖非《Midnight Boom》专辑，防止案例特化。

## Review log

- 独立搜索对抗审查覆盖紧凑连字符、Unicode 横线、冒号标题、第 18 位 Discogs 候选、artist/title 边界碰撞与 release merge 漂移；发现项均补回归后关闭。
- 独立生成器对抗审查用 7 张非基准专辑检查专辑特例、无证据听感、跨专辑模板复用、语义重复、稀疏资料与重复乐评；移除流派标签推导声音、通用收尾和重复来源。
- 最终差异审查继续发现并关闭：精确 RYM 二次 fallback、未绑定 Discogs 在 UI/排序/导出/就绪判断中的泄漏、伪 Discogs 域名、缓存 identity 碰撞、紧凑查询标题格式回退、归档 shownotes 状态残留。
- 最终只读结论：未发现可复现 P0/P1；代码层验收签字以公开仓库门禁和 125 项单测为准。

## Verification log

- Unit: `python -m unittest discover -s tests`，125 项通过（最终门禁再执行一次）。
- Offline workflow: `python scripts/verify_podcast_workflow.py` 通过；质量分 100，重复出现 0，禁用句式 0，跨段最高相似度 0.109，P95 句长 41。
- Live complete audit: `the kills-midnightboom` 在 UI limit 5 与 36 下都只返回 `The Kills - Midnight Boom`；identity 均为 `thekills::midnightboom`；两轮耗时 24.787s / 24.209s；后台 recall 均为 50。
- Discogs live provenance: 两轮均为 master `65346` / release `1308403`，album URL、primary release 与 score source URL 三者一致；官方 release API 在 2026-07-12 返回 4.45/5、159 条评分、have 2563、want 654。该数字只作为“发行版本 #1308403”展示，不再冒充整张 master 的统一评分。
- RYM live boundary: 结构化评分仍为 `unavailable`；保留 `https://rateyourmusic.com/release/album/the-kills/midnight-boom/` 供人工核验。榜单抓到 16 条有来源记录。
- Mobile browser emulation: 轨道触摸点击 30→30；轨道纵向触摸使页面 scrollTop 1500→1625、数值 20→20；从 44×44 滑块球起手横拖 20→30；精确紧凑查询下“采集数量”滑块数量为 0，固定召回 50 提示可见。
- Desktop browser: main viewport 980 px，scrollWidth 980，无横向溢出；键盘 ArrowRight 20→21；页面标题和中文渲染正常。
- Public gate: `scripts/windows/check_public_repo.ps1 -RunTests` 在日志落盘后最终执行通过；路径、凭据扫描、大文件、Git LFS、125 项单测和离线工作流均通过。
- Private evidence: live JSON 保存在忽略目录 `data/audits/2026-07-12-search-stability-complete.json`；浏览器截图与探针保存在忽略目录 `output/playwright/`，不会进入公共仓库。

## Residual risks and next action

- 仍需在用户的真实 iPhone/Safari（以及实际使用的移动浏览器）复测一次滑页、点轨道、拖圆球；自动化已覆盖 Chromium 移动触摸，但不能代替全部厂商事件实现。
- RYM 自动访问仍受站点保护，当前正确行为是显示缺失并提供人工核验链接；不得把搜索摘要或第三方转述当成 RYM 评分。
- Discogs 版本评分、收藏数和外站页面结构会变化；后续报告必须保留 release ID 与抓取时间，不能把今天的 4.45 固化成永久事实。
- 下一步：用户完成真机与公开隧道复测；如发现平台差异，追加新的日期日志和最小复现，不改写本日志的历史证据。
