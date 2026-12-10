---
title: 转交 · macOS 通知主题文档补「使用场景说明」章（A1–A7）
topic: notification-usage-scenarios
type: handoff
version: 1.0
date: 2026-12-09
author: ops
profile: ops
status: closed
target_repo: script-miner
upstream_receipt: script-miner documents/handoff/20261209-receipt-script-miner-notify-usage-scenarios.md · SCRIPT-MINER-CL459 · ff65253d（v1.3 附录A +68行）/ 718ee6e5（v1.4 与四槽并存）· closed 2026-12-10
target_check: "grep -q '使用场景说明' documents/solutions/cl135-macosx-monitor-notify-dedup-design-v1.2-20261024.md"
reply_to: documents/solutions/cl135-macosx-monitor-notify-dedup-design-v1.2-20261024.md
tags: [handoff, notification, macosx, banner, dialog, script-miner]
---

# 转交 · 给 macOS 通知主题文档补一章「使用场景说明」

## 1. 为什么提这条

源件 `script-miner/documents/solutions/cl135-macosx-monitor-notify-dedup-design-v1.2-20261024.md`
（22,806 B / 295 行 · topic `macosx-monitor-unified-notify`）把「四槽模板是什么」和「去重键怎么对」写透了，
但通篇没有回答**「什么时候用哪种通道」**：banner 还是对话框、留痕还是催办、可配时长还是交给系统。

llm-radar.lab 侧刚按同一口径统一了自己的两条 osascript 通知（`scripts/llm_radar_alert.py` 的 BUSINESS / RECOVERY 表
+ `scripts/twitter-collector.py` 的登录墙通知），过程中反复需要这几条判据 —— 说明它不是某个仓的私事，
而是这份主题文档应有的公共章。故以转交形式提给贵仓，**不改贵仓文件**。

## 2. 建议新增：§附录 A 使用场景说明（可直接采纳或改写）

### A1 三条通道的适用面

| 通道 | 用在哪 | 不要用在哪 |
|:--|:--|:--|
| 通知中心 banner（`terminal-notifier` / `osascript display notification`） | 状态变更留痕、不必立刻处置、需要事后回看 | 需要当场决策、需要按钮、错过就等于丢 |
| osascript 对话框（`display dialog` / `display alert … giving up after N`） | 需要人当场选、有按钮、错过等于丢失 | 高频告警、无人值守窗口、需要历史可查 |
| 飞书（`hermes send`） | 人不在机器前、跨设备、要可搜索 | 高频噪音、纯本机事务 |

### A2 时长与可见性（选型的硬约束，先看这三条）

- **banner**：展示时长由通知中心按「发送方 App 的样式」决定（横幅约 5 秒自动收起、提醒样式常驻等手动关）。
  脚本**没有任何参数可以改** —— 系统字典实证：`display notification` 只接受 `with title` / `subtitle` / `sound name`；
  `terminal-notifier 2.0.0` 的选项里也没有时长项（只有 message/title/subtitle/sound/group/activate/sender/appIcon/contentImage/open/execute/ignoreDnD）。
- **对话框**：`giving up after N` 秒后自动视为取消，**N 可配** —— 动作类推荐 10–30s；无人值守长任务用 300s
  （现网 `macosx-monitor.sh` 即 300s）。
- **飞书**：永久留痕，无「自动消失」概念。

### A3 判定表

| 诉求 | 选哪条 |
|:--|:--|
| 需要人立刻做决定 | 对话框 |
| 只是告知状态 | banner |
| 人可能不在机器前 | 飞书（可叠加 banner） |
| 既要留痕又要催办 | banner + 对话框双轨（monitor 现状） |

### A4 去重与覆盖

- `-group` 的语义：同 group 的新通知**替换**旧通知（不叠加）——这是 banner 唯一的频控手段，属承重件。
- 无 `-group` 的通道（`osascript display notification`）必须靠**上游状态文件 / dedupe 窗口**控频，不能指望通道本身。
- `group` 与 `event_key` 不可互换：`group` = 展示层去重粒度，`event_key` = 聚合/抑制口径（`dc:flclash:uptime-over`）。

### A5 回退与失败面

- `terminal-notifier` 缺失 → 回退 `osascript` banner，功能损失三项：无 `-group`、无点击回调、多行正文折成 `a | b | c`。
- Automation/TCC 未授权 → `osascript` 静默失败（返回非 0 但无人看）⇒ 需一条自查命令 + 首次授权说明。
- macOS 26 实测：`terminal-notifier` 的 `-open` / `-execute` 点击回调已失效 ⇒ **交互必须落在对话框**，banner 只能纯展示。

### A6 文案三槽的填写纪律

```
title     = 级别图标 + 对象 · 事件      （工具名不进 title）
subtitle  = 当前值 · 处置态              （是否需人工要写出来）
message   = 行动入口（查看 / 手工）+ 溯源行
```
反例两条（都是真实踩过的）：
- 正文出现内部字段名 —— 「已恢复 x_health」读不出「哪个业务恢复了」；应写「已恢复：X 热点采集恢复正常（登录态有效，可正常抓取）」；
- 正文回显 shell 链 —— 命令只在「手工」行出现一次，且必须是可直接复制执行的形式。

### A7 验收清单（每次改模板都跑）

1. `title` 含级别图标 + 业务对象，且**无内部标识符**（`x_health` / `uptime-over` 这类）；
2. `subtitle` 说清「当前值 + 是否需要人动」；
3. `message` 里的命令可直接复制执行（无占位符残留）；
4. 同 `group` 连发只剩一条；无 `group` 的通道靠状态文件控频（复跑一次应静默）；
5. 错过通知后，能从「通知中心历史 / 飞书 / 日志」三处之一还原事实。

## 3. 本仓（llm-radar.lab）已按此口径落地的部分（可作交叉参考）

- `scripts/llm_radar_alert.py`：新增 `BUSINESS`（9 类 kind → 业务文案）+ `RECOVERY`（恢复回执文案）+ `_present()` 三槽拼装；
  `deliver()` 的 osascript 分支改为 `display notification <message> with title <title> subtitle <subtitle>`。
- `scripts/twitter-collector.py`：X 登录墙通知从裸 `title="llm-radar"` 改为 `🔐 llm-radar · X 登录失效` + subtitle + 影响/下一步。
- 判据钉在 `tests/test_alert_dispatch.py`（6 条新用例）：三槽齐、无内部标识符、恢复说清业务对象、subtitle 真进 osascript、`\n` 不得进 AppleScript。

## 4. 边界

- 只在贵仓文档补一章（或按贵仓格式改写后合并）；本件不要求改任何代码。
- 本仓不改贵仓文件、不代提交、不代推送。
- 若贵仓判断该章应并入其它文档（如 `reference/` 或 features），按贵仓结构落即可，回执给出落点路径与 `target_check` 实际 rc 即可。

## 5. 转交记录

- **2026-12-09 21:0x**：用户已手工转交（prompt 由 llm-radar ops 打印，用户自行带进 script-miner 会话）。
  本仓不代派、不代改他仓；件保持 `status: pending`，直到对方回执给出落点与 `target_check` 实测 rc。
  回执到达后处置：改 `status: closed` + `upstream_receipt:` 记录，重跑
  `python3 ~/CodeSpace/hermes-manager/scripts/hm-handoff-docs.py --root documents/handoff --no-check` 确认未结归零。
- **2026-12-10 20:4x**：对方回执已到并复核，本件转 `closed`。
  - 回执件 `script-miner/documents/handoff/20261209-receipt-script-miner-notify-usage-scenarios.md`（status `delivered`，CL459）
  - 落点 `documents/solutions/cl135-macosx-monitor-notify-dedup-design-v1.2-20261024.md` §附录 A（v1.3 `ff65253d` 2026-12-09 11:49，+68 行；v1.4 `718ee6e5` 22:13 明确「四槽管文案结构、附录 A 管通道选型」并存）
  - A1–A7 **零驳回**（对方只做事实校准，未删条）；`target_check` 本仓复跑 `rc=0 (4ms)`
  - 台账：`hm-handoff-docs` 未结 1 → 0；本仓未代改、未代推对方仓
