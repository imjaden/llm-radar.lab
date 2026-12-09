---
title: 系统通知（macOS 本地通道）主题说明 —— 场景 / 三槽模板 / 业务语言 / 判据
topic: system-notify-local-channel
type: summary
version: 1.0
date: 2026-12-09
author: ops
profile: ops
status: active
tags: [notify, osascript, notification, template, alert, macos]
---

# 系统通知（macOS 本地通道）—— 场景、模板与判据

> 覆盖范围：本仓**发往 macOS 通知中心**的全部消息（2 个站点 / 10 类文案），以及它们的三槽模板、
> 业务语言映射、触发门槛与去重、复跑判据。
> 不覆盖：飞书日报与飞书告警（见 `collect-report-notify-v1.0-20261023.md`）；
> FlClash / macOSX Monitor 的通知链（在 daily-checker 与 script-miner 仓，属跨仓，只做口径对照）。
> 定稿依据：2026-12-09 用户裁定「通知内容需按业务语言表达，'已恢复 x_health' 不明就里」；
> 本章即该裁定的落地说明。转交件：`documents/handoff/20261209-to-script-miner-notify-usage-scenarios.md`（上游主题文档补章）。

---

## 1. 通道能力边界（选型前必须知道的三条事实）

| 事实 | 实证方式 | 影响 |
|:--|:--|:--|
| `display notification` **无时长参数** | `StandardAdditions.sdef`：参数只有 `with title` / `subtitle` / `sound name` | 横幅停留时长由通知中心按发送方 App 的样式决定（横幅约 5 秒自动收起、提醒样式常驻），脚本改不了 |
| `terminal-notifier 2.0.0` 同样**无时长参数** | `terminal-notifier -help`：只有 message/title/subtitle/sound/group/activate/sender/appIcon/contentImage/open/execute/ignoreDnD | 换工具解决不了「停留 10 秒」；它唯一的价值是 `-group`（同组覆盖） |
| 能定时自关的只有对话框 | `display dialog` / `display alert` 有 `giving up after N` | 要「N 秒可配自动消失」，必须改用模态对话框（代价：抢焦点、不进通知中心、不随勿扰） |

**结论**：本仓选 `osascript display notification`（零依赖、与 X 登录墙同一命名空间），
接受「时长由系统决定」；不以 terminal-notifier 为主通道，因为它的 `-group` 优势在本仓频控已由状态文件承担，
而它的点击回调在 macOS 26 已实测失效。

## 2. 三槽模板（现行规范）

```
title     「<级别图标> llm-radar · <业务对象·事件>」      级别图标：🔴 critical / 🟡 warning / 🟢 info
subtitle  「<当前状态> · <是否需要人工>（<具体读数>）」    具体读数如「连败 3 轮」「10.0h 未更新 · 最近一轮 12-09 01:00」
message   「影响：<对数据/页面的后果> · 下一步：<可复制命令>」
```

纪律四条（都由测试钉住）：

1. **人读面不出现内部标识符**（`x_health` / `source_degraded` 这类只作去重键）；
2. **级别只换图标，不换对象名**（warning 与 critical 的 title 除图标外逐字相同）；
3. **AppleScript 正文不得含裸换行**（系统字典限制）⇒ 多行信息用 `·` 串成单行；
4. **命令必须可直接复制执行**，不留占位符（`lr fetch <源>` 是唯一例外，源名由用户替换）。

## 3. 场景清单与现行文案

### 3.1 站点 S1：采集告警分流 `scripts/llm_radar_alert.py`

触发：cron `40 * * * *` 每轮采集后由 `llm-radar-collector.py::_dispatch_alerts()` 调用；
通道 `channel=os.environ.get('LLM_RADAR_ALERT_CHANNEL', 'local')`。

| # | kind（内部） | 级别 | title | subtitle | message |
|:--|:--|:--|:--|:--|:--|
| 1 | `auth_missing` | 🔴 | 采集中断 | DeepSeek 凭据未配置 · 需人工补（连败 N 轮） | 影响：新数据停止更新 · 下一步：在 .env 填 DEEPSEEK_API_KEY 后运行 lr run --force |
| 2 | `auth` | 🔴 | 采集中断 | DeepSeek 鉴权失败 401/403 · 需人工核对（连败 N 轮） | 影响：新数据停止更新 · 下一步：核对 .env 的 DEEPSEEK_API_KEY 后运行 lr run --force |
| 3 | `model` | 🟡 | 采集受阻 | DeepSeek 模型不可用 · 会自动重试（连败 N 轮） | 影响：本轮可能少采 · 下一步：换用可用模型或稍后重试 lr run --force |
| 4 | `quota` | 🟡 | 采集受阻 | DeepSeek 额度/限流 · 等窗口恢复（连败 N 轮） | 影响：本轮可能少采 · 下一步：等待窗口恢复或换 key 后 lr run --force |
| 5 | `network` | 🟡 | 采集受阻 | 网络不可达 · 需检查代理（连败 N 轮） | 影响：本轮可能少采 · 下一步：检查网络/代理后 lr fetch qbitai |
| 6 | `other` | 🟡 | 采集失败 | 未分类错误 · 需看日志（连败 N 轮） | 影响：本轮数据可能不完整 · 下一步：看 cache/logs/llm-radar-collector/collector.log 尾部 |
| 7 | `stale` | 🔴 | 数据停止更新 | 超过阈值无新数据 · 需人工（X.Xh 未更新 · 最近一轮 MM-DD HH:MM） | 影响：页面停留在旧数据 · 下一步：lr status；crontab -l \| grep llm-radar；./llm-radar-run.sh run |
| 8 | `source_degraded` | 🟡 | 部分源被跳过 | 连败源已降级 · 其余源正常（a、b 连败 ≥3） | 影响：部分来源的新闻缺失 · 下一步：lr fetch &lt;源&gt; 单源排查 |
| 9 | `x_health` | 🔴 | X 热点中断 | X 采集链路异常 · 需人工（page targets=0 之类） | 影响：X 热点板块停止更新 · 下一步：lr chrome --wait；lr chrome --status |

代码锚点：`LEVEL_ICON` `:49` · `BUSINESS` `:50-74` · `BUSINESS_FALLBACK` `:75` · `_present()` `:91` ·
`classify()` `:119`（detail 在此填）· `decide()` `:200`。

### 3.2 站点 S1 的恢复回执（`RECOVERY` `:78`）

| kind | 恢复文案（title 统一 `🟢 llm-radar · 已恢复`，subtitle `无需操作`） |
|:--|:--|
| `auth_missing` | 已恢复：DeepSeek 凭据已补全，采集恢复正常 |
| `auth` | 已恢复：DeepSeek 鉴权已通过，采集恢复正常 |
| `model` | 已恢复：模型调用恢复正常 |
| `quota` | 已恢复：额度/限流已解除，采集恢复正常 |
| `network` | 已恢复：网络已连通，采集恢复正常 |
| `other` | 已恢复：采集失败已消失，采集恢复正常 |
| `stale` | 已恢复：数据已恢复更新 |
| `source_degraded` | 已恢复：所有数据源均已恢复抓取 |
| `x_health` | 已恢复：X 热点采集恢复正常（登录态有效，可正常抓取） |

> 痛点对照：改前恢复消息是 `已恢复: x_health`（回吐内部键，既不说哪个业务、也不说要不要动手）；
> 现在一律「已恢复：<业务对象><状态>」，并显式给出「无需操作」。

### 3.3 站点 S2：X 登录墙 `scripts/twitter-collector.py::_notify_login_required()` `:165`

| 项 | 内容 |
|:--|:--|
| 触发 | `main()` 收到 `cmd_collect` 的 exit 2（登录墙）时，每轮最多一次 |
| title | `🔐 llm-radar · X 登录失效` |
| subtitle | `登录态已失效 · 需人工扫码` |
| message | `影响：X 热点与推文停止更新 · 下一步：lr chrome --wait（已登录浏览器 + ≥1 页面）` |

> 改前：裸 `title="llm-radar"` + `X 登录态失效，需人工登录: lr chrome --wait`（无级别图标、无 subtitle、无影响面）。

## 4. 触发门槛与去重

| 参数 | 值 | 出处 |
|:--|:--|:--|
| 凭据类门槛 | `auth_missing` / `auth` = **1 次即报** | `classify()` 凭据分支；一次性确定，不等重试 |
| 可自愈类门槛 | `model` 2 · `quota` 2 · `network` 3 · `other` 3 | `RETRY_GATE` `:39` |
| 数据陈旧阈值 | `6.5h`（env `LLM_RADAR_ALERT_STALE_HOURS`） | `STALE_HOURS` `:36` |
| 降级源门槛 | 单源连败 `≥3` ⇒ 计入 `source_degraded` | `DEGRADED_FAILS` `:40` |
| X 链路 sidecar 新鲜度 | 只认 12h 内的 `x-health.json`，过期不当故障 | `classify()` 的 `fresh` 判断 |
| 同 kind 去重窗口 | `24h`（env `LLM_RADAR_ALERT_DEDUPE_HOURS`） | `DEDUPE_HOURS` `:37` |
| 跃迁规则 | 首次发 / 升级为 critical 发 / 恢复发；同级在窗口内不发 | `decide()` `:200` |
| 状态文件 | `cache/state/alert-state.json`（env `LLM_RADAR_ALERT_STATE`） | `STATE_PATH` `:33` |

通道侧无法做覆盖去重（osascript 无 `-group`）⇒ 频控**全部由状态文件 + 门槛承担**，这是本仓不用 terminal-notifier 的前提。

## 5. 真机文案预览（2026-12-09 11:5x，classify+decide 实跑，非手写）

```
[X 链路异常]
  title    🔴 llm-radar · X 热点中断
  subtitle X 采集链路异常 · 需人工（page targets=0）
  message  影响：X 热点板块停止更新 · 下一步：lr chrome --wait；lr chrome --status
[X 链路异常 · 恢复]
  title    🟢 llm-radar · 已恢复
  subtitle 无需操作
  message  已恢复：X 热点采集恢复正常（登录态有效，可正常抓取）
[数据陈旧]
  title    🔴 llm-radar · 数据停止更新
  subtitle 超过阈值无新数据 · 需人工（10.0h 未更新 · 最近一轮 12-09 01:00）
  message  影响：页面停留在旧数据 · 下一步：lr status；crontab -l | grep llm-radar；./llm-radar-run.sh run
[数据陈旧 · 恢复]
  title    🟢 llm-radar · 已恢复
  subtitle 无需操作
  message  已恢复：数据已恢复更新
```

AppleScript 合法性：生成串经 `osacompile` 只编译不执行 ⇒ 编译通过（转义、emoji、中文标点均合法）。

**行为面实拍（2026-12-09 20:52，真发一条横幅并截屏）**：

```
$ osascript -e 'display notification "已恢复：X 热点采集恢复正常（登录态有效，可正常抓取）" \
                with title "🟢 llm-radar · 已恢复" subtitle "无需操作"'      → rc=0
$ screencapture -x /tmp/lr-notify-banner.png                                → 2,178,961 B
渲染实测（截图逐字读）：title 🟢 llm-radar · 已恢复 / subtitle 无需操作 /
正文「已恢复：X 热点采集恢复正常（登录态有效，可正常抓取）」按两行折行、无截断；
🟢 在 title 前正常显示为绿点。截图存证：cache/records/lr-notify-banner-20261209.png（gitignored）
```


## 6. 落地件与判据

| 件 | 作用 |
|:--|:--|
| `scripts/llm_radar_alert.py` | BUSINESS / RECOVERY / `_present()` / `_osa_notification()` / `deliver()` |
| `scripts/twitter-collector.py` | X 登录墙三槽文案 |
| `tests/test_alert_dispatch.py`（+6 例） | 三槽齐 / 无内部标识符 / 恢复说清业务对象 / RECOVERY 覆盖全 kind / subtitle 真进 osascript / 登录墙同口径 |
| `documents/handoff/20261209-to-script-miner-notify-usage-scenarios.md` | 上游主题文档补「使用场景说明 A1–A7」的转交件 |

判据红线（改动这些文案时必读）：

1. `BUSINESS` 与 `RECOVERY` 的键集合必须等于 `classify()` 可能产出的全部 kind（少一个 ⇒ 测试红）；
2. 任一槽出现 kind 字面量或旧拼接符 `⇒` ⇒ 测试红；
3. 生成脚本含裸换行 ⇒ 测试红；
4. `deliver()` 必须把 subtitle 送进 AppleScript（历史缺陷：subtitle 从未被使用）。

## 7. 复跑与验收

```bash
# 1. 判据全跑（不弹通知）
python3 -m pytest tests/test_alert_dispatch.py -q -n0                 # 期望 21 passed

# 2. 只看文案（不写状态、不发通知）
python3 scripts/llm_radar_alert.py classify --json | python3 -m json.tool | head -30
LLM_RADAR_ALERT_STATE=/tmp/s.json python3 scripts/llm_radar_alert.py check --dry-run   # 期望 stderr 打印 [dry-run] 三槽

# 3. 语法合法性（不弹横幅）
osacompile -o /tmp/n.scpt /tmp/lr-notify.applescript                   # 期望 rc=0

# 4. 真发一条（人工验收用；会真弹横幅）
python3 - <<'PY'
import sys; sys.path.insert(0, 'scripts')
import llm_radar_alert as A
A.deliver([{'level': 'info', 'kind': 'x_health', 'title': '🟢 llm-radar · 已恢复',
            'subtitle': '无需操作', 'text': '已恢复：X 热点采集恢复正常（登录态有效，可正常抓取）'}],
          channel='local')
PY
```

## 8. 决策记录与坑

| # | 决策 / 坑 | 依据 |
|:--|:--|:--|
| D1 | 用 osascript 而非 terminal-notifier 作本地通道 | 零依赖；`-group` 的价值已被状态文件去重覆盖；点击回调在 macOS 26 失效 |
| D2 | 不追求「横幅停留 N 秒」 | `display notification` 无时长参数（sdef 实证）；真要可控只能改对话框 |
| D3 | 业务语言表独立于 `classify()` 的 `text`/`fix` | 后者是**日志/状态**口径（历史断言依赖它），前者才是**人读**口径；两者分开后互不绑架 |
| D4 | 具体读数（连败 N 轮 / X.Xh / 源名）进 subtitle 而非 message | message 保持「影响 + 下一步」的稳定结构，便于扫读与复制命令 |
| D5 | subtitle 此前完全未用 | `deliver()` 只拼 title + text；本轮补齐（osascript 原生支持） |
| D6 | 恢复文案不带时间戳 | `decide()` 手上没有时间源，要带需把 ts 传进来；权衡后选择不扩签名（见观察项 O1） |

## 9. 观察项

| # | 观察 | 现状 | 触发条件 |
|:--|:--|:--|:--|
| O1 | `stale` 恢复文案可补「最新一轮 HH:MM」 | 现为「已恢复：数据已恢复更新」 | 若要求溯源精度，把 `ts_data` 传入 `decide()` |
| O2 | 无 `-group` ⇒ 告警与恢复会并存两条 | 接受（语义上本应并存） | 若要求「新覆盖旧」需换 terminal-notifier 或对话框 |
| O3 | Automation/TCC 未授权时 osascript 静默失败 | 未做自检 | 首次部署新机时验一次 `osascript -e 'display notification "t"'` |
| O4 | 勿扰模式下通知被抑制，状态文件仍会写 | 已知 | 需要「勿扰也必达」时走飞书 |
| O5 | 飞书侧文案与本地三槽是两套口径 | 飞书见 `collect-report-notify-v1.0-20261023.md` | 若统一，需单独立项 |

## 10. 关联件

- 索引：`documents/README.md` §保留原位（ops 主题说明清单）
- 同期兄弟主题：`ops/collect-report-notify-v1.0-20261023.md`（飞书日报/告警）、`ops/twitter-login-persistence-v1.0-20261023.md`（登录态）
- 通知规范（跨仓）：本 profile 的 `channel-notify-protocol` skill；上游主题文档 `script-miner/documents/solutions/cl135-macosx-monitor-notify-dedup-design-v1.2-20261024.md`
- 代码：`scripts/llm_radar_alert.py`（329 行）、`scripts/twitter-collector.py::_notify_login_required()`、`llm-radar-collector.py::_dispatch_alerts()`
- 测试：`tests/test_alert_dispatch.py`（241 行 / 21 例）
