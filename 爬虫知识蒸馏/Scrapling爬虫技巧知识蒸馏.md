# Scrapling 爬虫技巧知识蒸馏

来源项目：`D4Vinci/Scrapling`
本地保存：`/Users/fubinshu/Desktop/Vibe Coding Plan/音乐播客/爬虫知识蒸馏/D4Vinci scrapling`
检查版本：`v0.4.9`

## 一句话定位

Scrapling 不是单纯的 HTTP 请求库，而是“解析器 + HTTP fetcher + 浏览器 fetcher + stealth fetcher + spider 爬虫框架 + CLI/MCP”的一体化采集框架。它最适合把一次性网页抽取逐步升级成可恢复、可限速、可代理轮换、可处理页面改版的生产级爬虫。

## 音乐播客项目适用场景

- 抓取音乐新闻、厂牌公告、艺人官网动态、演出日程、发行信息。
- 从静态博客列表页抽取标题、摘要、封面、作者、日期、标签、详情页 URL。
- 处理需要 JavaScript 渲染的音乐平台页面。
- 对页面样式经常改版的网站，用 adaptive selector 提高选择器容错。
- 对多页归档、分页、sitemap、标签页，用 Spider 做可恢复的批量抓取。
- 对目标站有明显反爬但内容公开且授权允许的场景，才升级到 StealthyFetcher。

## 选择路线

| 场景 | 优先工具 | 说明 |
|---|---|---|
| 单篇文章转 Markdown | `scrapling extract get` | 最快，适合先看页面结构 |
| 静态列表页或 RSS | `FetcherSession` | 轻量，适合大量页面 |
| JS 渲染、滚动加载 | `DynamicSession` | 可等待 selector、滚动、点击、抓 XHR |
| Cloudflare/浏览器指纹检测 | `StealthySession` | 仅在合法授权下使用 |
| 多页链接跟踪 | `Spider` | 并发、去重、robots、checkpoint |

基本升级顺序：

```text
get / FetcherSession
  -> DynamicSession
  -> StealthySession
  -> Spider
```

## 安装

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "scrapling[all]>=0.4.9"
scrapling install --force
```

## 快速探测页面

```bash
scrapling extract get "https://example.com/blog" blog.md --ai-targeted -s "article"
scrapling extract get "https://example.com/blog" blog.html --ai-targeted -s "main"
```

要点：

- 给 LLM 看网页内容时加 `--ai-targeted`，减少提示注入和无关内容。
- `.md` 适合阅读，`.html` 适合调试选择器，`.txt` 适合纯文本。
- 先用 `-s "article"`、`-s "main"`、`-s ".post-list"` 缩小范围。

## 静态音乐播客列表抓取

```python
from datetime import datetime, timezone
from scrapling.fetchers import FetcherSession

def scrape_music_blog(url: str):
    items = []
    with FetcherSession(impersonate="chrome") as session:
        page = session.get(url, stealthy_headers=True)
        for card in page.css("article"):
            href = card.css("a::attr(href)").get("")
            items.append({
                "source_url": url,
                "url": page.urljoin(href),
                "title": card.css("h2::text").get("").clean(),
                "summary": card.css(".summary::text").get("").clean(),
                "date": card.css("time::attr(datetime)").get("") or card.css("time::text").get("").clean(),
                "tags": card.css(".tag::text").getall(),
                "status": page.status,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            })
    return items
```

实践重点：

- `page.urljoin()` 把相对链接转绝对链接。
- `.get("")` 给缺失字段默认值，避免脚本中断。
- `.clean()` 处理空白和 HTML entity。
- 每条记录保留 `source_url`、`status`、`fetched_at`，便于排错。

## JS 页面和滚动加载

```python
from scrapling.fetchers import DynamicFetcher

def scroll_once(page):
    page.mouse.wheel(0, 1800)
    page.wait_for_timeout(1000)

page = DynamicFetcher.fetch(
    "https://example.com/releases",
    wait_selector="article",
    network_idle=True,
    disable_resources=True,
    page_action=scroll_once,
)

items = [
    {
        "title": row.css("h2::text").get("").clean(),
        "url": page.urljoin(row.css("a::attr(href)").get("")),
    }
    for row in page.css("article")
]
```

技巧：

- `wait_selector` 比固定 sleep 更稳。
- `disable_resources=True` 可以少加载图片字体，但如果页面依赖图片懒加载事件，需关闭。
- 如果页面数据来自接口，优先用 `capture_xhr` 找 JSON 响应，再解析结构化数据。

## Stealth 模式的边界

```python
from scrapling.fetchers import StealthySession

with StealthySession(
    headless=True,
    real_chrome=True,
    block_webrtc=True,
    timeout=60000,
) as session:
    page = session.fetch(
        "https://example.com/protected-public-page",
        wait_selector="main",
        solve_cloudflare=True,
    )
```

只在这些条件同时满足时使用：

- 目标内容是公开内容，或你有授权。
- 普通 HTTP / Dynamic 模式失败。
- 你不会绕过登录、付费墙、账户权限或访问控制。
- 设置了合理限速和失败停止条件。

## Adaptive Selector：应对页面改版

适合音乐播客项目引用的内容源经常换主题、class 名变动，但内容结构相似的站点。

```python
from scrapling.fetchers import Fetcher

Fetcher.configure(
    adaptive=True,
    adaptive_domain="music-example.com",
    auto_save=True,
)

page = Fetcher.get("https://music-example.com/blog")
titles = page.css("article h2::text").getall()
```

建议：

- 初始采集时用稳定页面保存选择器特征。
- 标识符按 `站点/页面/字段` 命名，例如 `musicblog/list/title`。
- adaptive 是兜底，不是偷懒；仍然要写清晰 CSS/XPath。
- 列表页要验证数量，不要只验证第一条。

## 多页 Spider 模板

```python
from scrapling.spiders import Spider, Response

class MusicBlogSpider(Spider):
    name = "music_blog"
    start_urls = ["https://example.com/blog/"]
    allowed_domains = ["example.com"]
    robots_txt_obey = True
    concurrent_requests = 4
    concurrent_requests_per_domain = 2
    download_delay = 0.5
    development_mode = True

    async def parse(self, response: Response):
        for card in response.css("article"):
            href = card.css("a::attr(href)").get("")
            yield {
                "list_url": response.url,
                "url": response.urljoin(href),
                "title": card.css("h2::text").get("").clean(),
                "date": card.css("time::attr(datetime)").get("") or card.css("time::text").get("").clean(),
                "tags": card.css(".tag::text").getall(),
            }

        next_url = response.css("a.next::attr(href)").get()
        if next_url:
            yield response.follow(next_url)

if __name__ == "__main__":
    result = MusicBlogSpider(crawldir=".crawl-state").start()
    result.items.to_jsonl("music_blog_items.jsonl")
    print(result.stats)
```

生产建议：

- `allowed_domains` 防止跑出目标站。
- `robots_txt_obey=True` 默认遵守 robots。
- `development_mode=True` 只用于开发调试；生产可关闭。
- `crawldir` 支持中断后恢复。
- JSONL 比 JSON 更适合长任务和后续增量处理。

## 代理和封禁处理

Scrapling 有 `ProxyRotator`，可配合 fetcher/session 使用。Spider 遇到 blocked response 时会走重试逻辑，可以通过 `is_blocked()` 和 `retry_blocked_request()` 定制。

使用原则：

- 先降低并发和加延迟，不要第一步就堆代理。
- 记录每次请求的状态码、代理、重试次数。
- 对 403、429、503 等集中出现要停止排查，不要无限重试。
- 代理账号、Cookie、Authorization 一律用环境变量，不写进代码。

## 推荐文件结构

```text
music-blog-crawler/
  crawlers/
    music_blog_spider.py
    selectors.py
  fixtures/
    list_page.html
    article_page.html
  data/
    music_blog_items.jsonl
  .crawl-state/
  tests/
    test_selectors.py
```

## 验收清单

- 单页探测成功，状态码和最终 URL 正常。
- 列表页返回条数符合页面肉眼预期。
- 每条记录至少有 `url`、`title`、`source_url/list_url`。
- 相对链接已转绝对链接。
- 日期、播放量、标签等字段保留原始字符串，后处理再标准化。
- robots、并发、延迟、checkpoint 已配置。
- 失败 URL 和空字段有日志。
- 不采集登录后、付费、个人账号或敏感数据。

## 全局 skill

已把这套知识蒸馏为全局 skill：

`/Users/fubinshu/.codex/skills/scrapling-crawler`

之后可这样触发：

```text
使用 $scrapling-crawler 给我的音乐播客写一个可恢复的 Scrapling 爬虫
```

或直接说“用 Scrapling 做爬虫 / 抓取音乐播客资料源 / 处理动态页面 / 做 anti-bot 合法采集”，新会话重建索引后也应能自动触发。
