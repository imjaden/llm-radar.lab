# LLM Radar 数据流程（含本地 / 云主机分工）

> 当前数据流：Think → Fetch → Extract → Verify → Merge → Observe → Push
> **2026-12-18 修订**（文件名沿用 v1.0-20260622，正文按现行实现重写）：
> 调度改为 Mac 每小时 `:40` / 云主机 `4,16` 点（2026-12-19 由 `3,11,19` 调整，见 §9 修订）；
> 节流基准 = 本机 metrics 与共享 `timestamp.json` 取新（跨机 6h，防两台机重复抓取）；补 X 热点采集链路；
> 运行配置收进 `config/llm-radar.yaml`（过期 36h / 未运行 7h 醒着 / 抓取超时 30s）；
> 日志与状态迁到 `cache/`；旧文件名 `llm-news-prompt.md` 订正为 `llm-radar-prompt.md`。

```text
┌─────────────────────────────────────────────────────────┐
│  CRON                                                     │
│   Mac 本机   :40 每小时  llm-radar-run.sh run             │
│   Mac 本机   :20 每小时  twitter-collector-cron.sh        │
│   云主机     0 4,16      llm-radar-run.sh run             │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Think] Collection Strategy                              │
│  · 节流：距上次采集 < 6h 跳过（本机+共享 ts 取新；force 绕过）│
│  · 源降级：连续 3 次失败的源跳过                           │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Fetch] Scrape 7 News Sources                            │
│  · Selenium 无头 → requests + BS4 降级                    │
│  · 单源超时 30s（collect.fetch_timeout_s）                 │
│  · 提取 {title, url, date}                                │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Extract] LLM Entity Extraction                          │
│  · DeepSeek API（deepseek-v4-flash），解析失败重试 1 次    │
│  · 5 维度：providers / people / tools / llms / hotspots    │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Verify] Quality Gate                                    │
│  · 事件中位数新鲜度 ≤ 7 天（168h）                         │
│  · 4 个实体维度不得全空                                    │
│  · 阻断 → 不 auto-push                                   │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Merge] Merge to data/snapshot.json                      │
│  · 按 name 去重，新增 / 更新 / 归档                        │
│  · 留存：每维最多 100 条 + 15 天滑动窗口                   │
│  · 写 changelog 增量                                       │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Observe] Write data/metrics.json                        │
│  · 源成功率 / 实体数 / 连续失败 / run_history（最近 30）    │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────────────────────┐
│  [Push] git commit + push（rebase → 语义并集收敛，禁 force）│
│  · 失败 → dead-letter.json；门禁不过 → 跳过推送            │
└──────────────┬────────────────────────────────────────────┘
               │
               ▼
   GitHub Actions「LLM Radar Tests」+ GitHub Pages 部署
               │
               ▼
   https://llm-radar.lab.jaden.tech （index.html / changelog.html）
```

---

## 1. 本地与云主机的分工

两台机器**共用同一个 GitHub 仓库与 main 分支**，都是「采集 + 自动推送」的生产节点；
区别在覆盖时段与角色：Mac 本机覆盖白天并承担 X 采集、通知与看护；云主机补夜间与上午的重卡时段。

| 维度 | Mac 本机（`~/CodeSpace/llm-radar.lab`） | 阿里云 ECS（`59.110.66.1`） |
|:---|:---|:---|
| 触发 | crontab `40 * * * *`（每小时，脚本内 6h 节流） | crontab `0 4,16 * * *`（6h 节流跨机共享） |
| X 热点 | `20 * * * *` twitter-collector-cron.sh（CDP 9222 + 登录态 Chrome） | 不跑 |
| 登录态自检 | `15 */6 * * *` twitter-login-verify | 不跑 |
| 告警看护 | hermes cron `55 8-23 * * *`（collect-report）＋ 21:00 日报 | 不跑 |
| 运行环境 | conda `py3.12` | conda `llm-radar` |
| 部署目录 | `~/CodeSpace/llm-radar.lab` | `/home/admin/codespace/llm-radar.lab` |
| 日志 | `cache/logs/llm-radar-collector/collector.log` | 同左（路径一致） |
| 角色 | 主力：白天采集 + X + 通知 + 代理/Chrome 看护 | 兜底：04:00 补夜 + 16:00 白天兜底（Mac 合盖/外出时不断档） |
| 采集健康巡检 | hermes cron `llm-radar-host-health`（每日 08:30）：ssh 读云主机 `data/metrics.json`，`consecutive_fails ≥ 3` 或 `last_success_time` 距今 > 26h 才告警 | 不跑 |
| 其他常驻 | — | 云主机同时跑 daily-tracker 的 **ops-hub**（systemd `ops-hub.service` 127.0.0.1:8088 面板；crontab `7 * * * *` 跑 `evernote_sync`：Supabase 今日体重 → 印象笔记；详见 daily-tracker 仓 `documents/daily-tracker-cloud-sync-handbook-v1.0-20261219.md`） |

两机 git 自愈完全对称（见 §7）：rebase → 语义并集收敛 → 不行写 dead-letter；**全程不 force push**。

---

## 2. 调度入口

| 层次 | 文件 | 说明 |
|:---|:---|:---|
| 定时器 | `crontab` | Mac `40 * * * *`；云主机 `0 4,16 * * *`（2026-12-19 调整） |
| 启动器 | `llm-radar-run.sh` | 跨平台（Mac / Linux），加载 `.env`、激活 conda 环境后调采集器 |
| 主程序 | `llm-radar-collector.py` | CLI 入口：`run / fetch / merge / auto-push / status / config / chrome …` |

```bash
# crontab 实际执行（Mac）
40 * * * * cd ~/CodeSpace/llm-radar.lab && ./llm-radar-run.sh run >> cache/logs/llm-radar-collector/collector.log 2>&1

# 手动执行
cd ~/CodeSpace/llm-radar.lab && ./llm-radar-run.sh run
lr help            # 子命令总览（含【配置】段）
```

---

## 3. 数据源（新闻 7 个 + X 名单 10 个）

| 分类 | 名称 | URL | 抓取方式 |
|:---|:---|:---|:---|
| 中文媒体 | 量子位 | `qbitai.com` | Selenium 无头（`h2 a`） |
| 中文媒体 | 机器之心 | `jiqizhixin.com` | Selenium 无头（`a.title`，懒加载滚动） |
| 中文技术媒体 | InfoQ | `infoq.cn/topic/AI` | Selenium 无头（`a[href*="/article/"]`） |
| 中文科技媒体 | 36氪 | `36kr.com/search/articles/大模型` | Selenium 无头（`a[href*="/article/"]`） |
| 英文媒体 | TechCrunch AI | `techcrunch.com/category/artificial-intelligence/` | Selenium 无头（`a[href*="/2026/"]`） |
| 开发者 | GitHub Trending | `github.com/trending?since=weekly` | Selenium 无头（`article.Box-row`） |
| 研究 | HuggingFace Papers | `huggingface.co/papers` | Selenium 无头（`a[href*="/papers/"]`） |

**抓取规则：**

- 每源间隔 2 秒（`time.sleep(2)`）
- Chrome Headless，关图片加载提速；`page_load_strategy = 'normal'` + `WebDriverWait`
- 单源超时统一 **30s**（page load / 显式等待 / requests 三条路径共用 `collect.fetch_timeout_s`）
- 失败重启驱动重试 1 次 → 仍失败降级 requests + BS4
- 连续 3 次失败的源自动跳过（计数在 `data/metrics.json`）
- 产出 `{title, url, date}` 列表，拼接后送 LLM 抽取

**X 热点（第二链路）**：`scripts/twitter-collector.py` 经本机调试 Chrome（CDP 端口 9222，`chrome.port`）
读取 `data/twitter-targets.yaml` 名单（10 人/机构），落 `data/twitter.json`；cron `20 * * * *`（脚本内 5h 节流）；
登录态由 `documents/ops/twitter-login-persistence-v1.0-20261023.md` 描述的常驻 Chrome 维护。

---

## 4. LLM 提取

| 参数 | 值 |
|:---|:---|
| 模型 | `deepseek-v4-flash` |
| Temperature | 0.1 |
| Max tokens | 8000 |
| API Base | `https://api.deepseek.com/v1` |
| 认证 | `DEEPSEEK_API_KEY`（`.env`） |

返回 JSON 五数组：`providers / people / tools / llms / hotspots`；解析失败重试 1 次（仅要求纯 JSON）。

维度字段（节选）：

- **providers**：name, name_en, country, hot_score, key_people, flagship_models, last_event …
- **people**：name, title, influence_level, employer_id, hot_score, known_for, recent_activity …
- **tools**：name, description, category, website, hot_score, maturity, pricing_model, ref(stars, …)
- **llms**：name, family, version, type, tier, provider_id, hot_score, open_weights, ref(pricing …)
- **hotspots**：title, summary, date, source, url, related_providers / people / tools / llms

---

## 5. 质量门禁（`_verify`）

| 检查 | 级别 | 判据 |
|:---|:---|:---|
| 事件中位数新鲜度 | ❌ 阻断 | 中位年龄 > 168h（7 天）⇒ 不 auto-push |
| 实体抽取为空 | ❌ 阻断 | providers / people / tools / llms 合计 0 |
| 热点数 < 3 | ⚠️ 警告 | 不阻断 |
| 空 URL > 5 / 截断 URL > 0 / 裸域名 > 2 | ⚠️ 警告 | 不阻断 |
| key_people 缺失率 > 50% | ⚠️ 警告 | 不阻断 |

---

## 6. 数据合并、留存与文件

- 去重键 `name`（精确匹配）；已存在则更新 hot_score / last_event，保留首次的 `id`
- 留存：每维最多 100 条 + 最近 15 天滑动窗口；超出的落 `data/archive/`
- weekly 归档写 `data/history/`

| 文件 | 用途 | 提交 | 生成 |
|:---|:---|:---:|:---|
| `data/snapshot.json` | 前端数据源（新闻） | ✅ | Merge |
| `data/twitter.json` | X 热点数据 | ✅ | twitter-collector |
| `data/twitter-targets.yaml` | X 采集名单 | ✅ | 手工 |
| `data/metrics.json` | 运行指标 | ❌ | Observe |
| `data/dead-letter.json` | 推送失败存档 | ❌ | Push 失败 |
| `data/archive/` / `data/history/` | 归档 / 周历史 | ❌ | Merge |
| `cache/logs/llm-radar-collector/collector.log` | 采集日志 | ❌ | crontab 重定向 |
| `cache/logs/twitter-collector/twitter.log` | X 采集日志 | ❌ | crontab 重定向 |
| `cache/records/collect-report-*.jsonl` | 告警抑制 / 状态 | ❌ | collect-report |
| `config/llm-radar.yaml` | 运行配置唯一真源 | ✅ | 手工 |

---

## 7. 部署与双机同步

```text
GitHub (imjaden/llm-radar.lab, main)
   ▲                       ▲
   │ push                  │ push
Mac 本机（:40 每小时）    阿里云 59.110.66.1（3/11/19 点）
   └──── 同一仓、同分支 ────┘
        GitHub Actions「LLM Radar Tests」＋ Pages 部署
                          ▼
              https://llm-radar.lab.jaden.tech
```

- push 失败自愈链：`rebase` → fork 时按文件语义并集（`_converge_fork`）→ 仍不行写 `dead-letter.json`
- **禁止 force push**（历史不重写）；数据冲突按语义并集收敛
- CI：每次 push 跑 `LLM Radar Tests`（pytest，不含 selenium）→ Pages 自动部署

---

## 8. 运行配置（`config/llm-radar.yaml`，2026-12-16 起）

优先级 **env > yaml > 代码默认**；所有脚本经 `scripts/lr_config.py` 读取：

| 字段 | 值 | 旧 env 名 | 用途 |
|:---|:---|:---|:---|
| `collect.interval_hours` | 6 | `LLM_RADAR_MIN_INTERVAL_HOURS` | run 的节流间隔 |
| `collect.idle_hours` | 7 | `LLM_RADAR_IDLE_HOURS` | 「采集器未运行」判据（醒着） |
| `collect.fetch_timeout_s` | 30 | `LLM_RADAR_FETCH_TIMEOUT_S` | 抓取超时 |
| `alert.age_warn_hours` | 36 | `LLM_RADAR_ALERT_STALE_HOURS` | 数据过期告警阈值 |
| `alert.stale_hours` | 12 | `LLM_RADAR_STALE_HOURS` | `lr status` warning 阈值 |
| `alert.channel` | local | `LLM_RADAR_ALERT_CHANNEL` | 通知通道 |
| `chrome.port` | 9222 | `TWITTER_CDP_PORT` | X 调试 Chrome 端口 |

`lr config [--json]` 打印生效值与来源；`lr help`【配置】段列配置文档清单。

---

## 9. 告警与睡眠口径（collect-report，Mac 本机）

- **数据过期**：产物年龄 > `alert.age_warn_hours`（36h）⇒ 告警；30 分钟 grace 防边界抖动
- **采集器未运行**：末轮成功且**醒着**的 gap > 7h（墙钟 gap 减去 `sleep_gate.asleep_hours_between` 解析的睡眠时长）
- **唤醒宽限**：长睡刚醒 2h 内、且无 fails / degraded ⇒ 静默（不发、记 `cache/records/collect-report-deferred.jsonl`、不计次）
- **睡眠抑制**：合盖∧锁屏，或 `pmset` 判定睡眠 ⇒ 抑制同上
- **deferred 有界**：30 天 / 1000 行
- 判据与模板见 `documents/ops/collect-report-notify-v1.0-20261023.md` §7–§9

（说明：本机实测过夜 pmset 是 5s 级 Sleep/Wake 循环，睡眠抵扣基本不生效；
每早的误报实际是被 36h 阈值消除的 ——「未运行」不是独立触发条件。）

---

## 10. 前端渲染

```text
data/snapshot.json + data/twitter.json
        │ index.html 读取（?t= 缓存爆破）
        ▼
5 页签：工具 / 大模型 / 厂商 / 人物 / 热点
 · CN/Global 筛选 · 数据源筛选 · 列排序 · 关联跳转
 · 搜索（cn.bing.com 站内） · 10 分钟自动刷新 · 热点浮动面板
```

`changelog.html` 读取同一份 snapshot 渲染增量变更记录。

---

## 11. 关键文件

| 文件 | 角色 | 行数 |
|:---|:---|:---:|
| `llm-radar-collector.py` | 采集主程序（Think → … → Push） | ~4,313 |
| `scripts/twitter-collector.py` | X 热点采集（CDP） | ~1,231 |
| `scripts/llm-radar-collect-report.py` | 告警 / 日报 watchdog | ~734 |
| `scripts/lr_config.py` | 配置读取层（env > yaml > 默认） | — |
| `llm-radar-run.sh` | 跨平台启动器 | ~83 |
| `llm-radar-prompt.md` | LLM 抽取 prompt | ~116 |
| `index.html` | 数据看板 | ~1,350 |
| `changelog.html` | 变更页 | ~252 |
| `config/llm-radar.yaml` | 运行配置真源 | ~42 |
| `data/snapshot.json` / `data/twitter.json` | 数据产物 | 动态 |

---

## 12. 一次采集的时间线

```text
T+0s    [Think]   6h 节流判断 + 连续失败计数
T+0s    [Fetch]   7 源（串行，间隔 2s）
T+15s   [Extract] DeepSeek 提取（5 维度）
T+60s   [Verify]  新鲜度 / 实体数门禁
T+60s   [Merge]   去重 + 合并 + 归档 + changelog
T+62s   [Observe] 写 metrics.json
T+62s   [Push]    commit + push（失败进 dead-letter / 冲突走 rebase + 并集）
```

---

## 修订记录

- **2026-12-19**：两机节流协同 —— `_think` 的节流基准改为「本机 metrics.last_success_time 与共享 `timestamp.json.last_run_at`（仅 success）取新」，云主机 crontab `0 3,11,19` → `0 4,16`（逐条理由见 CL036）。
- **2026-12-18**：按现行实现重写（调度槽位、X 链路、配置真源、告警口径、日志路径、关键文件行数）；
  新增 §1「本地与云主机分工」；订正旧文件名 `llm-news-prompt.md` → `llm-radar-prompt.md`。
- 2026-06-22：初版（单机 9:00 / 21:00 调度、data/ 日志路径）。

## 📋 元信息

| 项目 | 内容 |
|:---|:---|
| 创建时间 | 2026-06-22 21:50:00 |
| 最近修订 | 2026-12-18 |
| 信息来源 | `llm-radar-collector.py` / `scripts/*` / `config/llm-radar.yaml` / 两机 crontab 实测 |

> 2026-12-19（CL107）: 云主机新增 daily-tracker ops-hub 常驻服务与 Mac 侧「采集健康巡检」cron（`llm-radar-host-health`）。
