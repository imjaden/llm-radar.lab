# llm-radar 采集报告 → 飞书通知（模板定稿与落地）

> 需求：把「每天采集了什么」以飞书消息呈现，而不是只留日志。
> 定稿口径（2026-10-23 用户样张，逐字实现）：日期只出现在产物时间行（MM-DD）、分隔用 `・`、
> 中英文/数字之间补空格、`**…**` 为字面星号（飞书纯文本不渲染 markdown，用户已知并接受）、
> 异常消息为「根因优先」（根因 → 数据陈旧 → 连败 → 修复指令）；
> **v1.1（2026-12-12）起改为「证据优先」**：每条根因必须能指认证据（`metrics.run_history` / 日志末行 /
> pmset / ioreg），无证据时明说「无证据」，禁止用兜底话术代替（见 §7）。
>
> 相关：`twitter-login-persistence-v1.0-20261023.md`（X 侧登录态）、channel-notify-protocol（通知规范）。

---

## 1. 形态选择（为什么不是「每轮都发」）

| 形态 | 频率 | 判定 |
|:---|:---|:---|
| 每轮采集都发 | 8–9 条/天（主采集 :40 + X :20） | ❌ 噪音，违 channel-notify-protocol §5「监控/分析型不滥发」 |
| **每日日报** | 1 条/天（21:00） | ✅ 固定一条，0 新增也发（证明管线活着） |
| **异常告警** | 仅异常且指纹变化时 | ✅ watchdog：正常空 stdout 静默，恢复补一条 |

## 2. 消息模板（定稿）

### 2.1 日报 `📊 LLM Radar 日报`

```
📊 LLM Radar 日报
---
**今日热点（按日期倒序）**
1. {标题}（{来源}・{MM-DD}）        ← 最多 6 条, 按日期倒序, 按标题去重
...
---
- 实体：新增 {new_this_period}・更新 {updated_this_period}（模型 a / 公司 b / 人物 c / 工具 d 动态）
- 窗口：热点 X・公司 Y・模型 Z・人物 P・工具 Q
- X 热点：{账号数} 账号・{推文数} 条（{HH:MM} 采）
- 信源：本机 {ok}/{total} 成功

🕒 产物时间 {MM-DD HH:MM}
---
来源：cron job llm-radar-daily-digest({job_id})
```

口径细节：
- 「动态」计数 = 各维主事件日期字段 == 今天：llms/providers → `last_event_date`；people → `recent_activity_date`；tools → `last_update_date`
- 「窗口」= snapshot.stats 的 total_*
- 信源：`ok = round(run_history[-1].source_rate × SCRAPERS 数)`；三个分支：
  全成功 → `本机 6/6 成功`；有降级源 → `本机 4/6（2 源已降级）`；有失败但不足降级 → `本机 5/6（部分失败）`
  （**不能用 collector.log 的「抓取完成 X/Y」**：手动 `run` 只打 stdout 不落日志，会读到上一轮 cron 的旧值 — 2026-10-23 实测踩过）
- 「已降级」口径 = `source_health[k].last_result == 'fail'` 且该源 `consecutive_fails ≥ 3`；`last_result == 'reset'`
  （人工 `lr reset-health` 后的状态）不计入 —— 2026-10-23 收尾时 techcrunch/help 即为 `reset`。
- 产物缺失时降级为 `1. ❌ 产物不可用（原因）`，不发空正文

### 2.2 异常 `🔴 LLM Radar 异常`

```
🔴 LLM Radar 异常
---
**根因分析**
- {根因 1..3: driver 版本不匹配 / 源降级清单 / 兜底提示}
- 数据陈旧：快照产物 {MM-DD HH:MM}（{age}h 前，阈值 6.5h）     ← 仅在陈旧时输出
- 本机连续失败 {n} 次，首败 {MM-DD HH:MM}                       ← 仅 n≥3 时输出
- 修复指令：lr reset-health && lr run --force
---
来源：cron job llm-radar-collect-watch({job_id})
```

口径注记（评审 2026-10-23 实测）：`首败` 当前取的是 `run_history` 窗口内**最早一次** `success=False` 的记录
（`first_fail = fails[0]`），不是「本轮连败起点」。隔离演练里 `run_history[0]` 放一条 3 天前的旧失败，
告警就打出 `首败 10-20 09:40` 而真实连败起点是当天 —— 长窗口内出现过历史失败时会误导排障。
修法：从 `run_history` 末尾反向找第一条 `success=True`，其后的第一条失败即本轮首败。

### 2.3 恢复 `🟢 LLM Radar 已恢复`（异常消失时补一条，然后清状态）

```
🟢 LLM Radar 已恢复
---
- 数据：快照产物 {MM-DD HH:MM}（{age}h 前）
- 信源：本机 {ok}/{total} 成功
- 异常持续：{since} → 现在
---
来源：cron job llm-radar-collect-watch({job_id})
```

## 3. 触发阈值与去重

> **2026-12-16 起**：阈值不再写死在脚本里 —— 唯一真源 `config/llm-radar.yaml`，过期阈值 `alert.age_warn_hours = 36`，「未运行」判据改为**醒着**的 gap > 7h。详见 §9。

- 阈值：数据年龄 > **6.5h**（必须大于主采集 6h 节流）∪ 全局 `consecutive_fails ≥ 3` ∪ 已降级源 **≥ 2**
- 去重：指纹 = `{原因集合, 降级源清单, 是否连败}` 落 `cache/records/collect-report-state.json`；
  同指纹不重发；恢复时发一条并清 `active`
- 调度：日报 `0 21 * * *`；告警 `55 8-23 * * *`（夜间 0–7 点静默，夜间异常由次日日报体现）

### 3.1 阈值余量（评审实测校准 2026-10-23）

- **6.5h 对主采集只剩 0.25h 余量**。主采集节流 = 6h（`llm-radar-collector.py:1898`：`hours_since < 6` 即跳过），
  cron `40 * * * *` 每小时尝试 ⇒ 正常年龄峰值 ≈ 7.0h（`collector.log` 实证：`01:40 距上次成功采集仅 6.0h，跳过`
  → `02:40` 才真采；`08:40 6.0h 跳过` → `09:40` 真采）。告警在 `:55` 采样，紧邻跳过点的一次采样 ≈ 6.25h。
  ⇒ 任何 15 分钟级抖动（休眠唤醒错过 :40、单轮耗时变长、快照写入失败）都会把**正常态**判成 `stale`。
- 建议分管线取值：**主采集 7.5h**（= 6h 节流 + 1 轮 + 槽位抖动，与 X 侧 `6.5 = 5 + 1.5` 同一推导），
  **X 侧维持 6.5h**。当前两个脚本各自写死 `6.5`、注释各说各的（`llm-radar-collect-report.py:25` /
  `llm-radar-twitter-login-verify.py:31`），改一处不影响另一处，属漂移点。
- 若坚持 6.5h，则应在文档里明确语义 = **「缺 1 轮即报」**（今日 09:55 那次本可 15 分钟内发现），
  别写成「正常上限」；两种口径对应两种不同的运维期望，写混会导致后续误判为误报。
- **已知 fail-open（重要）**：`snapshot_facts()` 用 `datetime.fromisoformat(gen)` 解析 `generated_at`，
  Python 3.9 遇到 `...Z` 后缀会抛 `ValueError`，异常被吞掉 ⇒ `age=None` ⇒ `stale` 判据**静默失效**（告警不出、
  日志不留）。隔离演练已复现：把 `generated_at` 改成 30h 前的 `...Z`，`--alert` 输出 **0 字节**。
  当前采集器写的是本地 naive 时间（`2026-10-23T19:15:04.744471`）所以尚未触发；但格式一旦改成 UTC `Z`
  （或换成另一台机器产出），主新鲜度检查直接失效。修法：`datetime.fromisoformat(gen.replace('Z', '+00:00'))`
  + 全程 tz-aware 比较，并且 `age is None` 时按「陈旧」处理（fail-closed）。

### 3.2 对 2026-10-23 真实事故的反推（校准用）

当日 09:40–18:40 主采集 `chromedriver 154 vs Chrome 156` ⇒ 每轮 `抓取完成，0/6 个源成功`、`consecutive_fails`
一路累到 11，快照 `generated_at` 冻结在 03:02→11:03→19:03。若告警 job 当时已在：
`09:55` 命中 `stale`（03:02 起算 6.9h），`11:55` 命中 `fails`（≥3）—— 即当前阈值**能**覆盖这类事故，
延迟 15min–2h；同一事故因指纹变化会发两条（见 §6 O-5）。

## 4. 落地件

| 文件 | 作用 |
|:---|:---|
| `~/.hermes/profiles/ops/scripts/llm-radar-collect-report.py` | 主体：`--digest` / `--alert`，stdout 即消息正文 |
| `~/.hermes/profiles/ops/scripts/llm-radar-report-digest.py` | cron wrapper → `--digest` |
| `~/.hermes/profiles/ops/scripts/llm-radar-report-watch.py` | cron wrapper → `--alert` |
| cron `llm-radar-daily-digest` (4fb95acd0f81) | `0 21 * * *`，no_agent，deliver=feishu |
| cron `llm-radar-collect-watch` (e4bae95a6a40) | `55 8-23 * * *`，no_agent，deliver=feishu |
| `cache/records/collect-report-state.json` | 告警指纹/持续起点（gitignored） |

脚本特性：只读产物与 metrics/日志尾部，不写 repo；任意异常都 `exit 0` 并打印 `❌ 报告脚本异常 …`（避免 watchdog 自己静默挂掉）。

## 5. 复跑与验收

```bash
S=~/.hermes/profiles/ops/scripts/llm-radar-collect-report.py
python3 "$S" --digest          # 打印日报正文（不发送）
python3 "$S" --alert           # 健康态应输出 0 字节
~/.hermes/profiles/ops/scripts/llm-radar-report-digest.py   # wrapper 路径验证
hermes cron list --profile ops | grep llm-radar            # 两个 job 的 next_run/last_status
```

验收断言：日报含 6 条热点 + 4 条 `- ` 元信息 + 产物时间 + 来源行（带真实 job_id）；
告警在健康态零输出；`cache/records/collect-report-state.json` 仅在异常/恢复时出现。

**评审实测（2026-10-23，生产只读 + 隔离副本演练）**：

| 路径 | 方式 | 结果 |
|:---|:---|:---|
| 日报（健康态） | 生产直接跑 `--digest` | 6 条热点 + 4 条元信息 + `🕒 产物时间 10-23 19:15` + `来源…(4fb95acd0f81)` ✅ |
| 日报（降级态） | 隔离副本 `source_rate=0.667` + 2 源 fail | `信源：本机 4/6（2 源已降级）` ✅ |
| 告警（健康态） | 生产直接跑 `--alert` | stdout **0 字节**、rc=0 ✅ |
| 告警（stale+fails+degraded） | 隔离副本（副本内替换 REPO 常量） | 模板逐行成立：`源降级…` / `数据陈旧…（11.0h 前，阈值 6.5h）` / `连续失败 4 次，首败 …` / `修复指令…` / `来源…(e4bae95a6a40)` ✅ |
| 去重 | 同上，第二次跑 | 同指纹 **0 字节**，`state.json` 落 `{"active": true, "fp": …, "since": …}` ✅ |
| 恢复 | 隔离副本恢复健康后跑 | `🟢 已恢复` 模板成立，`state.json` → `{"active": false, "cleared_at": …}` ✅ |

注意：**生产 `cache/records/collect-report-state.json` 至今不存在**（健康态不落盘，符合设计），
即生产上的异常/恢复两条路径仍**未被真实触发过**；上表告警/去重/恢复三行是隔离副本证据。
上线后第一次真实告警请人工核对一次正文与 `state.json`。

## 6. 观察项

- **O-1 噪音复核**：上线后 3 天统计消息条数（应≈3 条日报 + 0 告警）。若告警因单源抖动误报，把 `DEGRADED_ALERT` 从 2 调到 3。
- **O-2 夜间盲区**：0–7 点不发告警；若夜间断采且次日早间无人看，08:55 的首条告警会是最早信号。
- **O-3 热点去重**：同标题不同 id 会重复出现在窗口内（2026-10-23 实测排序后出现两条同名），脚本按标题去重，因此日报条数可能少于窗口内实际条数。
- **O-4 信源口径**：`SCRAPERS` 键数变化（新增/删除源）会自动反映到 `x/y`，无需改脚本；但 `source_health` 里 techcrunch/help 属历史残留键，不计入分母。
- **O-5 同一事故可能连发两条（评审实测推演）**：指纹含「原因集合」，一次长事故里 `stale` 先成立、快照更新后
  转成 `fails`，两次指纹不同 ⇒ 各发一条。2026-10-23 场景反推就是 09:55（stale）+ 11:55（fails）。
  可接受（信息不全→更全），但要知道「恢复」只在**全部原因消失**时才发，别把中间的 stale→fails 当成两条独立事故。
- **O-6 driver 不匹配目前不是触发条件**：`driver_mismatch` 只在告警正文里作根因行输出，判定仍靠
  `stale`/`fails`/`degraded`。2026-10-23 的 `0/6`（driver 154 vs Chrome 156）等 `consecutive_fails` 累到 3 才响，
  白等 2 轮。建议把「日志出现 chromedriver 主版本不匹配」直接并入 `alert_reasons`（即时告警 + 现成根因行）。
- **O-7 夜间静默 × 主采集 6h 节流 = 最长约 10h 盲区**：`55 8-23` 不覆盖 0–7 点，若 23:00 后断采，最早信号是
  次日 08:55（≈9.9h）；其间 21:00 的日报若已生成，正文只带「产物时间」而无陈旧标记，读者容易当成当轮数据。
  若要缩短，需另加一条早间 07:xx 的探活（属调度变更，`AGENTS.md` Ask First）。
- **O-8 `age` 解析 fail-open**：见 §3.1 末条（`...Z` 格式 ⇒ `age=None` ⇒ 不告警）。修法是 tz-aware 解析
  + `age is None → stale`，属**优先级最高**的脚本侧待修项（当前只是尚未踩到）。

---

## 7. v1.1（2026-12-12）证据优先根因 · 外部依赖行 · 睡眠抑制门

### 7.1 起因（一条真实误报）

2026-12-10 08:5x 收到：

```
🔴 LLM Radar 异常
**根因分析**
- 采集器末轮失败，详见 cache/logs/llm-radar-collector/collector.log
- 数据陈旧：快照产物 12-09 21:43（11.2h 前，阈值 6.5h）
```

三条实测把这句话推翻了：

| 断言 | 实测 |
|:--|:--|
| 「末轮失败」 | `data/metrics.json` → `run_history` 末条 `2026-12-09T21:43:06 success=true error_kind=null` |
| 「详见 collector.log」 | 该日志**2026-12-10 全天 0 行**（无任何失败字样，也无任何内容） |
| 真实形态 | 下一轮 `12-10 09:42` 才发生 ⇒ 真实原因是「11–12h 没有新一轮」（6h 间隔 + 夜间休眠丢槽），不是失败 |

老实现 `build_alert()` 的兜底分支（「其它根因都没命中 ⇒ 写末轮失败」）是这句话的唯一来源。

### 7.2 根因决策表（按证据优先级取第一条命中，禁止编造）

| 优先级 | 根因 | 证据来源 | 正文写法 |
|:--|:--|:--|:--|
| 1 | 代理异常 | `flclash_proxy`：进程在但 7890 不通（Gatekeeper 待确认） | `代理异常：在运行但 7890 不可达…` |
| 2 | 驱动不匹配 | `chromedriver-manager check --json`（24h 内日志回退） | `chromedriver 158 与本机 Chrome 159 不匹配` |
| 3 | 源降级 | `metrics.source_health[源].consecutive_fails ≥ 3` | `源降级：x / y（N 个源连续失败 ≥3）` |
| 4 | 末轮失败 | `run_history` 末条 `success=false`（+ `error_kind`；日志 24h 内真含失败字样时贴末行原文） | `末轮失败（12-10 08:40・error_kind=network）` + `日志末行：…` |
| 5 | 采集器未运行 | `run_history` 末条 `success=true` 且 `now-末轮 > 7h`（6h 间隔 + 1h 容差） | `采集器未运行：末轮成功于 12-09 21:43，此后 11.2h 无新一轮` |
| 6 | 数据未刷新 | 末轮成功且间隔正常，但 `snapshot.generated_at` 陈旧 | `数据未刷新：末轮采集成功但产物未更新（疑似节流跳过/写盘失败）` |
| 7 | 无证据 | `run_history` 为空 | `根因无证据：metrics.run_history 无记录（不猜测）` |

另加首行业务句，取代读者自行推断：

```
- 触发原因：资讯数据过期（11.2h > 6.5h，产物 12-09 21:43）；采集器 11.2h 未运行
- 触发原因：信息源无法访问：x、y（2 个 ≥3 连败）
```

### 7.3 外部依赖行（固定出现在告警正文）

```
- 外部依赖：FlClash 未运行（按需启动）・GitHub 可达 200（418ms）
- 外部依赖：FlClash 运行中・7890 可用・GitHub 不可达（timeout）
```

- FlClash：复用 `proxy_state()` 三态（未运行 / 运行且 7890 可用 / 在运行但端口不通）。
- GitHub：`HEAD https://github.com/trending?since=weekly`（3s 超时）——选它因为 `github.com/trending` 本身就是信源
  （`llm-radar-collector.py:267`），比探测首页更贴题；结果缓存 10min（`cache/records/collect-report-netprobe.json`），
  探测失败只降级为 `未知`，不阻断告警。
- 实测基线（2026-12-12，代理未开时）：github.com 200 / 418ms、api 200 / 598ms、raw 200 / 1233ms
  ⇒ **「代理没开」≠「采不到」**，读者据此可排除代理假设。

### 7.4 睡眠抑制门（`scripts/sleep_gate.py`）

口径（用户 2026-12-12 裁定）：**pmset 睡眠窗口** 或 **合盖 ∧ 锁屏** ⇒ 抑制。

| 探针 | 命令 | 真机实测（2026-12-12） |
|:--|:--|:--|
| 睡眠 | `pmset -g log`（末事件 ∈ Sleep/DarkWake 且在 5 分钟宽限内） | 末事件 `Wake 14:53:02` |
| 合盖 | `ioreg -r -k AppleClamshellState -d 4` | `"AppleClamshellState" = No` |
| 锁屏 | `ioreg -n Root -d1 -a \| plutil -p -` | `"IOConsoleLocked" => false` |

（`pyobjc/Quartz` 本机不可用；`CGSessionCopyCurrentDictionary` 在 macOS 26 已无该键 —— 故不采用。）

抑制效果：**空 stdout**（cron 静默）+ 落 `cache/records/collect-report-deferred.jsonl` 一行
（`at/reason/detail/reasons/age_h`）+ **不写 STATE、不计连败**；醒来后若仍异常，按新指纹正常补发。
人工排查：`python3 scripts/sleep_gate.py --json`。

### 7.5 落点变更（单真源）

| 之前 | 现在 |
|:--|:--|
| `~/.hermes/profiles/ops/scripts/llm-radar-collect-report.py`（18,548 B，**不在任何 git 仓**） | `<repo>/scripts/llm-radar-collect-report.py`（受 git 管理，2026-12-12 迁入） |
| `llm-radar-report-watch.py` 直接 exec 同目录实现 | 同文件只留薄壳：exec `<repo>/scripts/…`，`LLM_RADAR_REPO` 可覆盖 |

旧 profile 副本改名为 `llm-radar-collect-report.py.pre-move-20261212` 留档（不再被执行）。

### 7.6 判据与复跑

```
python3 scripts/sleep_gate.py --json                      # 睡眠门三态
python3 scripts/llm-radar-collect-report.py --alert        # 正常态应 rc=0 且无输出
python3 scripts/llm-radar-collect-report.py --no-sleep-gate --alert   # 手工强制走告警判定
python3 -m pytest tests/test_collect_report_evidence.py tests/test_report_driver_facts.py -q -n0
```

新增测试（9 例）钉住：无失败证据不得说「末轮失败」、未运行来自 `run_history` 间隔、
日志末行只在真命中时引用、合盖∧锁屏 vs 只合盖、睡眠期零输出且不写 STATE、GitHub 探测降级 unknown。

### 7.7 观察项（v1.1 新增）

- **O-9 deferred 首次触发**：上线后第一次夜间断采应出现 deferred 行、且**无飞书消息**；若仍来消息 ⇒ 门的判据或调用位置有偏差。
- **O-10 GitHub 探测的误报面**：GitHub 偶发 5xx 会显示「不可达（HTTP 5xx）」但不影响告警成立；连续 3 次以上才值得怀疑网络。
- **O-11 O-6/O-8 已处理**：driver 不匹配现在仍在根因段输出（未并入触发条件，保持原判据）；`age` 解析已改用 tz 容错（`fromisoformat` 支持 `Z`）。

## 8. v1.2（2026-12-13）长睡唤醒宽限 · deferred 有界 · 真源 CI 断言

### 8.1 起因（v1.1 留下的那条误报面）

v1.1 的门只回答「**此刻**是否在睡」。它不回答「**刚醒**但还没来得及采集」这一形态：

```
合盖 10h（22:00 → 08:00）→ 08:00 唤醒 → 08:55 watchdog 运行
  run_history 末条 = 昨日 21:43 success=true，gap ≈ 11.2h > 7h
  ⇒ 命中「采集器未运行」分支 ⇒ 发告警
真实情况：机器睡了 10h，采集器没坏，下一次 :40 槽就会恢复
```

2026-12-13 复查实测：`deferred.jsonl` 已有 4 行抑制记录（12-12 22:55 / 12-13 00:08 / 08:55 / 09:55），
说明门在工作；但只要睡眠跨过 7h，醒来第一次判定就会误报 —— 这是**一定会再发生**的形态，不是偶发。

### 8.2 唤醒宽限判据（`WAKE_GRACE_HOURS = 2.0`）

```
sleep_break_state(f, h, reasons, now)
  前置：reasons 不含 fails / degraded（带真实失败的异常一律照报，宁报不抑）
  ① 末轮 success=true 且 gap > RUN_IDLE_HOURS(7h)
  ② pmset 最后一次 Wake 距今 ≤ 2h（`sleep_gate.last_wake()`）
  ⇒ 判「睡眠断采（唤醒宽限）」：空 stdout、不写 STATE、不计次、deferred 记一行
```

为什么宽限取 2h：采集 cron 每小时 :40，醒来后 1h 内必定有一轮；2h 给「唤醒后又锁屏」留余量。
超过 2h 仍无新一轮 ⇒ 才是真的停摆，照报「采集器未运行」。

`last_wake()` 读不到（无 Wake 事件 / pmset 异常）⇒ 返回空值 ⇒ **不抑制**（fail-open，漏抑比误抑安全）。

### 8.3 deferred 记账有界（`DEFERRED_MAX_LINES=1000` / `DEFERRED_KEEP_DAYS=30`）

每日最多约 24 行，一年上万行 ⇒ 追加写会无界增长。现在每次追加后裁剪：先按 30 天丢老行，
再留最新 1000 行；无变化不写盘（常见路径零 IO）。

### 8.4 真源与门禁进 CI（`tests/test_knowledge_sources.py`，5 例）

本仓 CI 只跑 pytest，`hm check` 靠人工。2026-12-12 修门禁时才发现
`documents/ops/twitter-login-persistence-…:91` 的裸 `|` 早就把表格切坏，而它只在人工跑门禁时才红。
现在改为 CI 断言：

| 断言 | 判据 |
|:--|:--|
| 目录条目可用 | 每条 `source` 文件存在且非空 |
| 模块 ↔ 目录闭合 | 模块表 `kb` 三元在 taxonomy 精确命中 **1** 次 |
| 无孤儿 | taxonomy 每条都被模块表引用（否则永远是 warn） |
| 形态合法 | `form ∈ {hm子命令, web页, cron, skill}`，且 `entry` 非空 |
| 被索引文档表格自洽 | 列数 == 表头列数（`\|` 是字面竖线） |

### 8.5 判据与复跑

```bash
python3 scripts/sleep_gate.py --json                     # 三态 + 末次事件
python3 -c "import sys;sys.path.insert(0,'scripts');from sleep_gate import last_wake;print(last_wake())"
python3 scripts/llm-radar-collect-report.py --alert       # 正常态 rc=0 且无输出
python3 -m pytest tests/test_collect_report_evidence.py tests/test_knowledge_sources.py -q -n0
```

新增 5 例（长睡刚醒静默 / 唤醒 3h 外照报 / 读不到唤醒不猜 / 带 fails 不抑制 / deferred 有界），
以及 5 例真源断言；负向验证：假 source、模块三元指空、表格裸 `|` 三种注错均被判红。

### 8.6 观察项（v1.2）

- **O-12 唤醒宽限的首个真实样本**：下次长睡（>7h）醒来后 2h 内应只落一条「睡眠断采」deferred、无消息；
  若仍来「未运行」⇒ 宽限条件或 `last_wake` 解析有偏差。复查 2026-12-20。
- **O-13 2h 宽限是否够**：若出现「唤醒后 2.5h 才恢复采集」的场景（锁屏后再次休眠），宽限需上调或改为
  「按睡眠区间计数」。复查 2026-12-20。

## 9. v1.3（2026-12-16）阈值真源化 · 36h 过期 · 醒着 gap · 抓取超时 30s

### 9.1 起因（每天早上的那两条）

```
触发原因：资讯数据过期（10.9h > 6.5h，产物 12-15 22:34）；采集器 10.5h 未运行
```

Mac 合盖休息 / 外出办公时采集**不可能**跑满 6h 节拍。实测 `run_history`：
12-15 22:56 success → 12-16 09:42 下一轮（gap 10.8h）。过夜约 11h 的空档是常态，
而 6.5h / 7h 两个阈值都在它下面 ⇒ 几乎每早必报。CL031 的唤醒宽限只覆盖「刚醒 2h」，
覆盖不了「合盖一整夜后 09:55 采样」。

### 9.2 真源化：`config/llm-radar.yaml` + `scripts/lr_config.py`

优先级 **env > yaml > 代码默认**；旧 env 名继续识别（不破 cron / wrapper）：

| 字段 | 值 | 旧 env 名 | 谁在读 |
|:--|:--|:--|:--|
| `collect.interval_hours` | 6 | `LLM_RADAR_MIN_INTERVAL_HOURS` | collector（run 节流） |
| `collect.idle_hours` | 7 | `LLM_RADAR_IDLE_HOURS` | collect-report（未运行判据） |
| `collect.fetch_timeout_s` | 30 | `LLM_RADAR_FETCH_TIMEOUT_S` | collector（Selenium / requests） |
| `alert.age_warn_hours` | **36** | `LLM_RADAR_ALERT_STALE_HOURS` | collect-report、alert |
| `alert.stale_hours` | 12 | `LLM_RADAR_STALE_HOURS` | collector、health（`lr status`） |
| `alert.channel` | local | `LLM_RADAR_ALERT_CHANNEL` | collector（通知派发） |
| `chrome.port` | 9222 | `TWITTER_CDP_PORT` | twitter-collector |

改造前是 4 处常量、2 个默认值（6.5 / 12），改一处不同步 —— 这正是本次要收的点。
非法 env（如 `nope`）回落 yaml，不把配置打坏。

### 9.3 过期阈值 6.5h → 36h（绝对上限）

36h = 6h 节流 × 6 轮余量，覆盖「合盖过夜 + 白天半日在路上」的典型外出形态；
再长就是真的该查了。副作用：真断采要 36h 才由「过期」这条线报 —— 所以必须有下一条。

### 9.4 「未运行」判据改为**醒着**的 gap

```
awake_gap = (now − last_run_at) − 期间睡眠小时数     # sleep_gate.asleep_hours_between()
未运行 ⇔ 末轮 success=true ∧ awake_gap > idle_hours(7h)
```

睡眠区间取 `pmset -g log` 的 Sleep/DarkWake → Wake 配对，与 `[last_run, now]` 求交求和；
读不到 pmset ⇒ 睡眠记 0（不抵扣，宁可照报）。
合成样本（Sleep 22:56 → Wake 09:42）给出 10.77h 睡眠 ⇒ 醒着 gap ≈ 0.03h；
但**本机实测与合成不同**：12-15 22:56 → 12-16 09:42 的窗口里 pmset 记了 62 次 Sleep / 64 次 Wake
（约 5s 一次的电量维持循环），睡眠合计仅 **0.14h**，醒着 gap 10.63h ⇒ 抵扣不生效，「未运行」照写。
真因是 macOS 夜间 cron 不跑（同一时段 twitter/collector 日志均 0 行），而 pmset 的睡眠形态不可靠。

⇒ 结论：**每早那条误报由 36h 阈值消除**（「未运行」不是独立触发条件，`alert_reasons()` 只认
stale / fails / degraded）；醒着 gap 抵扣是「能测到就测」的改进，测不到时按原样描述，不假装扣除。
若后续要把「夜间隔」真正说清，需要另找可信信号（launchd 未执行记录 / 系统日志），见 O-16。

### 9.5 抓取超时统一 30s

改造前三个值各写一遍：Selenium page load 25s、显式等待 25s、requests 15s。
现在统一读 `collect.fetch_timeout_s = 30`（用户提案）。

### 9.6 `lr help` 配置段 + `lr config`

```
lr help          【配置】段：config 命令用法 + 配置文档清单（含存在性标记、.env 键名）
lr config        核心字段生效值 + 来源（yaml / env / default）
lr config --json 机器面（fields / docs / config_path）
```

敏感字段（键名含 KEY/TOKEN/SECRET/WEBHOOK/PASSWORD）只输出「已设置（长度 N）」，不打印值。

### 9.7 判据与复跑

```bash
python3 scripts/lr_config.py                     # 生效值 + 来源 + 文档清单
lr config --json | head -20                      # 机器面
python3 scripts/llm-radar-collect-report.py --alert   # 正常态 rc=0 且无输出
python3 -m pytest tests/test_lr_config.py tests/test_collect_report_evidence.py -q -n0
```

测试 6 例（test_lr_config）：yaml 为唯一真源且键齐 / env 覆盖 yaml / 非法 env 回落 /
敏感值脱敏 / 文档清单存在 / 四处调用方同值；另 2 例在 evidence（醒着 gap 抵扣、pmset 区间配对）。

### 9.8 观察项（v1.3）

- **O-14 醒着 gap 的读数**：上线后一周看告警里是否还出现「采集器 Xh 未运行」的早晨误报；复查 2026-12-23。
- **O-16 夜间隔的可信信号**：pmset 在本机是 5s 级 Sleep/Wake 循环（实测 0.14h），无法支撑「按睡眠抵扣」；
  若要准确区分「合盖没跑」与「醒着坏掉」，需改用 launchd/cron 未执行记录或系统日志。复查 2026-12-23。
- **O-15 36h 上限是否过长**：若真断采超过 24h 才被发现，考虑加一条「醒着 7h 之外的中线告警（如 12h）」。复查 2026-12-23。
