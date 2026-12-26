# GEO & SEO Playbook Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-0b6e4f.svg)](LICENSE)
[![Skill](https://img.shields.io/badge/Agent%20Skill-geo--seo--playbook-1f6feb.svg)](SKILL.md)
[![Languages](https://img.shields.io/badge/Docs-English%20%2B%20中文-555.svg)](#english)

An end-to-end **SEO** and **GEO** (Generative Engine Optimization) playbook for SaaS and developer products. It covers the technical foundation, AI-crawler verification, webmaster-tool setup, high-intent content, free off-site entity and tutorial distribution, deterministic Search Console diagnostics, and post-index citation audits. It reports evidenced findings instead of a synthetic GEO score.

面向 SaaS 与开发者产品的端到端 **SEO** / **GEO**（生成式引擎优化）实战手册：技术底座、AI 爬虫核验、站长平台配置、高意图内容、免费站外实体与教程分发、确定性的 Search Console 诊断，以及收录后的引用复测。它报告可核验证据，不合成虚假的 GEO 分数。

All examples use the placeholders `example.com`, `ru.example.com`, and `Acme API`. The playbook is generic and sanitized — swap in your own brand and hosts before you publish anything.

所有示例均使用占位符 `example.com`、`ru.example.com` 和 `Acme API`。手册本身是通用脱敏版本，发布前请替换为你自己的品牌与域名。

---

## Evidence-led growth update / 搜索增长与审计升级

The playbook also applies to commerce and tool sites. Start with real keyword demand and fixed-market organic Top 10 evidence, map intents to existing URLs before creating new pages, use n-gram analysis as a diagnostic, and separate independent SEO/GEO reviews from development and release. See [the growth workflow](references/evidence-led-growth.md) for schemas, reviewer prompts, release gates, off-site eligibility and separate readiness/natural-visibility measurement.

本技能也适用于电商与工具站。先研究真实关键词及固定市场自然搜索 Top 10，再按搜索意图匹配现有 URL；词频用于诊断而非排名目标。开发与独立 SEO/GEO 审计分离，区分品牌准备度和无品牌提示的自然推荐测试。详见[增长与审计工作流](references/evidence-led-growth.md)，包含数据字段、审计提示词、发布门禁及站外收录规范。

## Contents / 目录

- [English](#english)
  - [What's inside](#whats-inside)
  - [Install](#install)
  - [Run the checks](#run-the-checks)
  - [How an agent should use this](#how-an-agent-should-use-this)
  - [License](#license)
- [中文](#中文)
  - [仓库里有什么](#仓库里有什么)
  - [安装](#安装)
  - [运行核验脚本](#运行核验脚本)
  - [Agent 应如何使用](#agent-应如何使用)
  - [许可证](#许可证)

---

## English

### What's inside

| Path | Role |
| --- | --- |
| [`SKILL.md`](SKILL.md) | The agent skill: five operational phases, written in English |
| [`references/evidence-led-growth.md`](references/evidence-led-growth.md) | Keyword/SERP evidence, proof ledger, independent review, measurement families, and release gates |
| [`references/offsite-channels.md`](references/offsite-channels.md) | Free-only off-site sequence, profile field standards, entity verification, canonical rules, and platform gotchas |
| [`references/compliance-and-audit.md`](references/compliance-and-audit.md) | Pre-deploy, isolation, honest-schema, and 14-day review checklists |
| [`scripts/check-crawlers.sh`](scripts/check-crawlers.sh) | Live HTTP audit for search and AI-search crawlers, with JSON/strict modes |
| [`scripts/audit-pages.py`](scripts/audit-pages.py) | Dependency-free page/sitemap evidence audit and snapshot diff; no aggregate score |
| [`scripts/analyze-gsc.py`](scripts/analyze-gsc.py) | Deterministic diagnostics from owner-exported Search Console CSV files |
| [`tests/test_scripts.py`](tests/test_scripts.py) | Offline tests for the three scripts |
| [`LICENSE`](LICENSE) | MIT License |

The five phases in `SKILL.md` are:

1. **Technical and multilingual foundation** — static / SSR HTML, `robots.txt`, canonical sitemaps, `canonical` / `hreflang`, optional strict regional-host isolation, honest JSON-LD (never fake ratings).
2. **CDN / WAF and webmaster infrastructure** — confirm Cloudflare (or similar) is not blocking AI-search crawlers; optionally enable Cloudflare Search for Agents (all plans, including Free, subject to AI Search limits) and Markdown for Agents (Pro / Business / Enterprise / SSL for SaaS only); verify hostname scoping before using Search for Agents on a zone that also serves a strict regional host such as `ru.example.com`; enable IndexNow (on Cloudflare, the free Crawler Hints toggle automatically notifies Bing and Yandex with no code changes; otherwise host a static IndexNow key file and ping on publish); then verify and submit sitemaps in Google Search Console, Bing Webmaster Tools, and Yandex Webmaster.
3. **Evidence-led, high-intent content** — build pages around real user jobs (integrations, 401 / 404 troubleshooting, model specs, billing FAQ, comparisons), with one service or decision per page (what it is, who it is and is not for, public pricing, how it works / turnaround, and a clear next step), question-style `H2` headings, a concise FAQ at the bottom of key landing pages, and strict no-fabrication rules.
4. **Free off-site entities and tutorials** — GitHub Organization, Crunchbase, F6S, Product Hunt, Tracxn, Dealroom, Dev.to, Hashnode (canonical back to first-party), and regional channels such as vc.ru and Habr Sandbox.
5. **Verification and post-index measurement** — live audits, a 1–2 week index wait, deterministic GSC CSV diagnostics, Bing AI Performance (Citation Share), GA4 AI referrals kept separate from citations, and repeated fixed-prompt checks on ChatGPT, Perplexity, and Grok.

### Install

Clone the repository:

```bash
git clone https://github.com/timmy2048/geo-seo-skill.git
```

Keep `SKILL.md`, `references/`, and `scripts/` together. The skill references those relative paths.

**Cursor / Grok Bot (Agent Skills).** Copy the repository into your personal or project skills directory and reload skills, or paste `SKILL.md` into the Skills library in settings. A typical project layout is:

```text
.cursor/skills/geo-seo-playbook/
  SKILL.md
  references/
  scripts/
```

Invoke it by name (`geo-seo-playbook`) when you want the agent to run this playbook.

**Claude Code.** Copy the same three entries into a skill folder Claude Code can load, for example:

```bash
mkdir -p ~/.claude/skills/geo-seo-playbook
cp -R geo-seo-skill/SKILL.md geo-seo-skill/references geo-seo-skill/scripts \
  ~/.claude/skills/geo-seo-playbook/
```

A project-level `.claude/skills/geo-seo-playbook/` directory also works. After restart or skill refresh, ask Claude Code to follow the GEO & SEO playbook.

You can also keep the clone wherever you like and point the agent at `SKILL.md` explicitly.

### Run the checks

The crawler check requires `bash`, `curl`, and common coreutils (`grep`, `sed`, `paste`, `wc`). The Python tools use only the standard library.

```bash
cd geo-seo-skill

# Crawler access; --strict exits non-zero on warnings, --json emits evidence rows
bash scripts/check-crawlers.sh --strict https://example.com https://ru.example.com
bash scripts/check-crawlers.sh --json --strict https://example.com

# Page evidence and release drift (findings only, no aggregate score)
python3 scripts/audit-pages.py --sitemap https://example.com/sitemap.xml --max-pages 50 --strict
python3 scripts/audit-pages.py https://example.com/ --snapshot-out /tmp/geo-snapshot.json
python3 scripts/audit-pages.py https://example.com/ --diff /tmp/geo-snapshot.json

# Search Console diagnostics from owner-exported CSV files (no credentials/API)
python3 scripts/analyze-gsc.py current.csv --previous previous.csv --json

# Offline tests
python3 -m unittest discover -s tests -v
```

For each base URL the script requests `/`, `/robots.txt`, and `/sitemap.xml` as `ChatGPT-User`, `OAI-SearchBot`, `GPTBot`, `PerplexityBot`, `ClaudeBot`, `Googlebot`, `Bingbot`, and `YandexBot`. It prints the HTTP status, payload size, redirect target, and any `cf-mitigated` or `x-robots-tag` header. Redirects are reported, not followed.

Exit codes:

- `0` — every request completed (any HTTP status counts as completed)
- `1` — usage error or `curl` is missing
- `2` — one or more requests failed at the transport layer

A `200` with a real body, or a `301` / `302` to your canonical host, is a pass. Treat `cf-mitigated`, `403`, `429`, `x-robots-tag: noindex`, or a near-empty `200` homepage as a problem to fix. Optional timeout override: `CHECK_CRAWLERS_TIMEOUT=30 bash scripts/check-crawlers.sh https://example.com`. With `--strict`, soft warnings exit `3`; transport failures still exit `2`.

`audit-pages.py` checks initial-HTML evidence (title, description, H1, canonical/hreflang, robots directives, JSON-LD syntax, visible FAQ parity, duplicate metadata, sampled internal links, and answer-readiness signals). It refuses private/non-global URL hosts unless `--allow-private` is explicitly supplied for an owner-controlled local test. `analyze-gsc.py` reports quick-win candidates, CTR outliers, possible cannibalization, collapsed queries/pages, and hidden-query arithmetic only when matching totals are supplied. Neither tool predicts rankings, clicks, or citations.

### How an agent should use this

1. Read `SKILL.md` and work the five phases in order.
2. Close crawlability and WAF gaps before writing new articles.
3. Prove crawler access with `scripts/check-crawlers.sh --strict`, inspect representative pages with `scripts/audit-pages.py`, and keep findings/snapshots as evidence rather than converting them into a score.
4. Follow `references/offsite-channels.md` for free entity and tutorial distribution, including canonical rules and publisher gotchas.
5. Sign off against `references/compliance-and-audit.md`. Do not invent metrics, legal entities, ratings, or addresses.
6. After launch, wait 1–2 weeks before judging AI citations. A chat product's "failed to fetch this new URL" message is not proof of a crawler block if the live script returns `200`.

### License

[MIT](LICENSE) © 2026 timmy2048

---

## 中文

### 仓库里有什么

| 路径 | 作用 |
| --- | --- |
| [`SKILL.md`](SKILL.md) | Agent Skill 正文（英文）：完整的五阶段执行手册 |
| [`references/evidence-led-growth.md`](references/evidence-led-growth.md) | 关键词/SERP 证据、事实台账、独立审计、度量分类与发布门禁 |
| [`references/offsite-channels.md`](references/offsite-channels.md) | 免费站外渠道顺序、资料字段规范、实体核验、canonical 规则与平台避坑 |
| [`references/compliance-and-audit.md`](references/compliance-and-audit.md) | 上线前检查、隔离规范、诚实结构化数据，以及 14 天复查清单 |
| [`scripts/check-crawlers.sh`](scripts/check-crawlers.sh) | 搜索引擎与 AI 搜索爬虫的在线 HTTP 核验脚本，支持 JSON/strict |
| [`scripts/audit-pages.py`](scripts/audit-pages.py) | 零依赖页面/sitemap 证据审计与快照 diff；不合成总分 |
| [`scripts/analyze-gsc.py`](scripts/analyze-gsc.py) | 基于站长自有 Search Console CSV 导出的确定性诊断 |
| [`tests/test_scripts.py`](tests/test_scripts.py) | 三个脚本的离线测试 |
| [`LICENSE`](LICENSE) | MIT 许可证 |

`SKILL.md` 中的五个阶段是：

1. **技术与多语言底座** — 静态 / SSR HTML、`robots.txt`、只含规范 URL 的 sitemap、`canonical` / `hreflang`、可选的严格区域主机隔离、诚实的 JSON-LD（绝不伪造评分）。
2. **CDN / WAF 与站长基建** — 确认 Cloudflare（或同类产品）没有拦截 AI 搜索爬虫；可按需开启 Cloudflare Search for Agents（所有套餐含 Free，占用 AI Search 免费额度）和 Markdown for Agents（仅 Pro / Business / Enterprise / SSL for SaaS）；若同一 Zone 还托管了需严格隔离的区域站（如 `ru.example.com`），开启 Search for Agents 前必须先核对主机名范围；启用 IndexNow（在 Cloudflare 上打开免费的 Crawler Hints 即可自动通知 Bing 和 Yandex，无需改站代码；非 Cloudflare 站点则托管静态 IndexNow key 文件并在发布时 ping）；然后在 Google Search Console、Bing Webmaster Tools、Yandex Webmaster 完成验证并提交 sitemap。
3. **证据导向的高意图内容** — 围绕真实用户任务写页面（工具接入、401 / 404 排错、模型说明、账单 FAQ、竞品对比）；每个服务或决策单独成页（是什么、适合谁/不适合谁、公开价格、如何运作/周期、明确下一步）；关键 `H2` 写成用户会问的问题，并在核心落地页底部放简短 FAQ；严禁编造事实。
4. **免费站外实体与教程** — GitHub 组织、Crunchbase、F6S、Product Hunt、Tracxn、Dealroom、Dev.to、Hashnode（canonical 指回主站），以及 vc.ru、Habr 沙盒等区域渠道。
5. **核验与收录后衡量** — 上线实测、等待 1–2 周建索引、确定性的 GSC CSV 诊断、Bing AI Performance（Citation Share）、与引用分开记录的 GA4 AI 引荐，以及在 ChatGPT、Perplexity、Grok 上的固定问题重复采样复测。

### 安装

克隆仓库：

```bash
git clone https://github.com/timmy2048/geo-seo-skill.git
```

请把 `SKILL.md`、`references/` 和 `scripts/` 放在一起，Skill 里使用的是相对路径。

**Cursor / Grok Bot（Agent Skills）。** 将本仓库复制到个人或项目的 skills 目录并刷新，或在设置里的 Skills 库中导入 `SKILL.md`。常见的项目内布局：

```text
.cursor/skills/geo-seo-playbook/
  SKILL.md
  references/
  scripts/
```

需要执行本手册时，按名称调用 `geo-seo-playbook` 即可。

**Claude Code。** 将同样的文件复制到 Claude Code 可加载的 skill 目录，例如：

```bash
mkdir -p ~/.claude/skills/geo-seo-playbook
cp -R geo-seo-skill/SKILL.md geo-seo-skill/references geo-seo-skill/scripts \
  ~/.claude/skills/geo-seo-playbook/
```

项目级目录 `.claude/skills/geo-seo-playbook/` 同样可用。刷新技能后，让 Claude Code 按这份 GEO & SEO 手册执行即可。

你也可以把仓库放在任意位置，并在对话里直接指定 `SKILL.md`。

### 运行核验脚本

爬虫核验依赖 `bash`、`curl`，以及 `grep`、`sed`、`paste`、`wc` 等常见 coreutils。Python 工具只用标准库。

```bash
cd geo-seo-skill

# 爬虫访问；--strict 在出现警告时非零退出，--json 输出证据行
bash scripts/check-crawlers.sh --strict https://example.com https://ru.example.com
bash scripts/check-crawlers.sh --json --strict https://example.com

# 页面证据与发布漂移（只报发现项，不合成总分）
python3 scripts/audit-pages.py --sitemap https://example.com/sitemap.xml --max-pages 50 --strict
python3 scripts/audit-pages.py https://example.com/ --snapshot-out /tmp/geo-snapshot.json
python3 scripts/audit-pages.py https://example.com/ --diff /tmp/geo-snapshot.json

# 基于站长自有 Search Console CSV 导出的诊断（无需凭据/API）
python3 scripts/analyze-gsc.py current.csv --previous previous.csv --json

# 离线测试
python3 -m unittest discover -s tests -v
```

对每个基础 URL，脚本会以 `ChatGPT-User`、`OAI-SearchBot`、`GPTBot`、`PerplexityBot`、`ClaudeBot`、`Googlebot`、`Bingbot`、`YandexBot` 的身份请求 `/`、`/robots.txt` 和 `/sitemap.xml`，并打印 HTTP 状态码、响应体大小、重定向目标和可能出现的 `cf-mitigated` / `x-robots-tag` 响应头。脚本不会跟随跳转，只会把跳转目标报出来。

退出码：

- `0` — 全部请求完成（任意 HTTP 状态都算完成）
- `1` — 用法错误，或系统缺少 `curl`
- `2` — 至少一次请求在传输层失败

`200` 且响应体正常，或 `301` / `302` 到你的规范主机，视为通过。若出现 `cf-mitigated`、`403`、`429`、`x-robots-tag: noindex`，或首页 `200` 但几乎没有内容，就需要先修复。可用环境变量调整超时：`CHECK_CRAWLERS_TIMEOUT=30 bash scripts/check-crawlers.sh https://example.com`。加 `--strict` 后软警告以 `3` 退出；传输失败仍以 `2` 退出。

`audit-pages.py` 检查初始 HTML 证据（title、description、H1、canonical/hreflang、robots 指令、JSON-LD 语法、可见 FAQ 一致性、重复元数据、抽样内链与答案就绪信号）。默认拒绝私有/非全球 URL 主机，只有站长明确做本地测试时才加 `--allow-private`。`analyze-gsc.py` 报告速赢候选、CTR 异常、可能的关键词蚕食、塌陷的查询/页面，以及在提供匹配总量时的隐藏查询差值。两个工具都不预测排名、点击或引用。

### Agent 应如何使用

1. 先读 `SKILL.md`，按五个阶段的顺序执行，不要跳步。
2. 先补齐可抓取性和 WAF 放行，再写新文章。
3. 用 `scripts/check-crawlers.sh --strict` 证明爬虫可访问，用 `scripts/audit-pages.py` 检查代表页面；保留发现项/快照作为证据，不把它们换算成分数。
4. 站外分发严格按照 `references/offsite-channels.md`，包括 canonical 规则和各平台限制。
5. 用 `references/compliance-and-audit.md` 做发布前签字。不得编造指标、法律主体、评分或地址。
6. 上线后先等 1–2 周再评估 AI 引用。如果在线脚本已经返回 `200`，聊天产品提示「无法抓取这个新 URL」通常只说明尚未建索引，而不是网站被拦截。

### 许可证

[MIT](LICENSE) © 2026 timmy2048
