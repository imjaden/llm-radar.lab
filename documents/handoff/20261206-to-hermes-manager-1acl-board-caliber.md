---
title: 转交 · 1acl 看板「调度连续失败」口径 + 两处工具缺陷（→ hermes-manager）
topic: handoff
type: handoff
version: 1.1
date: 2026-12-06
author: ops
profile: ops
status: closed
receipt: documents/handoff/20261206-from-hermes-manager-1acl-board-caliber-receipt.md
target_repo: hermes-manager
loop: LLM-RADAR-CL023
tags: [handoff, hermes-manager, 1acl, quality-check, board]
---

# 转交 · 看板告警口径 + 两处工具缺陷

来源：llm-radar.lab ops 会话（2026-11-30 首次定位，2026-12-06 复核后定稿）。
v1.1（2026-12-06）：按 `cache/closed-loop/dispatch/*.jsonl` 账本复核，撤回原「日志无法证明失败次数」的结论，
改为 R1「already-produced 产物跨步骤串味」+ R3「缺 exit 行」两条实证根因（见 §1.2/§1.3）。
本仓只登记与转交，**不越界改 hermes-manager 的代码**。

## 1. 主项：`hm 1acl board` 的「调度连续失败」是派生状态误报

### 1.1 现象

看板对停在某阶段、且该阶段无锁无进程的回路报：

```
调度连续失败，需要介入・<编号>
阶段 [N/6]・<阶段名>
原因：该步既无锁也无进程，步骤 JSON 未落盘，步骤状态停在 running 已逾 1 小时，调度器无法自动重派
```

### 1.2 账本实测（2026-12-06 复核，**取代**原先据 `.log` 的推断）

派发账本 = `cache/closed-loop/dispatch/<编号>.jsonl`（CL109 B1 起，只追加）。
`cache/logs/1acl/<编号>.log` 只是**单行槽位**（每次派发整文件覆写、行内 `rotate=0`），不作为证据源。

**LLM-RADAR-CL022（8 行，全量）**

| # | ts | event | step | pid | 说明 |
|:--|:--|:--|:--|:--|:--|
| 1 | 11-30 14:42:50 | dispatch | design | — | 认领 |
| 2 | 11-30 14:42:51 | spawn | design | 39647 | 派发成功（14:46 产出 design.json） |
| 3 | 11-30 14:51:10 | **already-produced** | design-review | — | evidence = `documents/solutions/20261130-…-design-v1.0.md` ⇒ note「只清 .sched, 不重派」 |
| 4 | 11-30 19:33:17 | dispatch | dev-impl | — | |
| 5 | 11-30 19:33:17 | spawn | dev-impl | 93493 | |
| 6 | 11-30 19:41:57 | dispatch | ops-check | — | |
| 7 | 11-30 19:41:57 | spawn | ops-check | 19432 | |
| 8 | 11-30 19:50:36 | **already-produced** | impl-audit | — | evidence = `documents/reports/llm-radar-cl022-ops-check-20261130.md` ⇒「不重派」 |

**LLM-RADAR-CL021（9 行）**：design dispatch+spawn（11-29 19:43，pid 63731）；**design-review already-produced**（19:51:09，evidence 同样是 `solutions/` 方案文档）；dev-impl **三组** dispatch+spawn（11-30 13:34 / 13:41 / 13:51，pid 72241 / 89159 / 13566）。

### 1.3 根因（三条，按证据强度）

**R1（真因，账本可复现）`already-produced` 的产物判定跨步骤串味。**
`design-review` 这一跳拿到的是 **design 的产物**（`documents/solutions/*-design-*.md`）；`impl-audit` 拿到的是 **ops-check 的报告**。
判定成立 ⇒ 记 `already-produced` + 「只清 .sched, 不重派」⇒ **该步永远不会被派发**。
看板那句「无锁无进程、调度器无法自动重派」正是它的下游症状：不是派发失败，而是**调度器主动决定不派**。

**R2（噪声来源）派生态被当运行态。**
`hm loop status` 把「最后完成步的下一步」渲染为 `🔄 进行中`（无 `status=running` 步骤件、无锁）；
看板以「running 逾阈值」为判据 ⇒ 每个回路在两步之间都报一次，R1 的真故障与普通空档混在一起。

**R3（不可归因）账本没有 exit 行。**
现有 event 只有 `dispatch` / `spawn` / `already-produced`，`rc` 与 `duration_s` 恒为 `null`
⇒ 能证明「派了几次」，不能证明「成没成」。CL021 告警里的「连续 3 次失败」在账本里对应三组 dispatch+spawn，
但三次各自 rc 无记录 —— **次数可证、成败不可证**。

### 1.4 建议

1. **判定条件**改为：存在 `status=running` 的步骤件、或存在真锁，才报「调度崩溃」；否则报「待接续」并给出 executor 要求。
2. **修 R1 的产物映射**（最高优先）：`already-produced` 必须按步骤查**该步专属产物**，例如
   `design → solutions/*design*`、`design-review → reviews/*review*`、`dev-impl → 代码提交`、
   `ops-check → reports/*ops-check*`、`impl-audit → reviews/*audit*`、`retro → retro 件`；
   产物与步骤不匹配时**不得**判 already-produced；对「产物存在但步骤 JSON 缺失」应告警而不是静默跳过。
3. **给账本补 exit 行**：`event=exit`，带 `rc` / `duration_s` / 末行摘要；「连续 N 次失败」按 `rc != 0` 计数。
   建议同时落一个 `duration_s`，否则「秒退」这类判断也只能靠猜。
   > **✅ 已实施（2026-12-08 上游回执 + 本仓复核）**：`6f78440f`（727 号）给 wrapper 加「有 spawn 无 exit」的兜底写点；
   > `46a72fd1`（729 号）修掉兜底行遮蔽真 rc —— 消费方取最后一条 `rc` 非 null 的 exit，并标 `rc_source=real|backfill|null`
   > （`lib_loop.py:7267/7317/7334` 已核）。兜底行 `rc=null` 不伪造成功。回执见
   > `20261208-from-hermes-manager-ledger-exit-receipt.md`。
4. **告警附账本末 3 行原文**，让人一眼看出是「没派」「派了没起」还是「起了挂了」。
   > **✅ 已实施（同一笔 `46a72fd1`）**：连续失败达阈值时 `last_msg` 追加账本末 3 行（event/step/pid/rc/HH:MM:SS），
   > 同出口 JSON 带 `ledger_tail` 供机读。

## 2. 次项 A：`quality-check.py` 明细截断

`details['missing_fields'][:10]` 只印 10 条，但计数可以是 12（实测 llm-radar.lab 2026-11-30：
`Issues: 12` 却只列 10 行；漏掉的是 `reviews/` 下两份复盘）。且 `--json` 的 `details` 为空、只回计数。

建议：去掉截断，或打印「… 另有 N 条，见 `--json`」，并让 `--json` 返回完整 `details`。

## 3. 次项 B：`hm 1acl board --json` 参数自相矛盾

```
$ hm 1acl board --json
❌ hm 1acl board 未知参数: --json
   合法参数: [--check] [--health] [--json]
$ echo $?
0
```

自认合法却拒绝，且 rc 仍 0 ⇒ 脚本消费面既拿不到数据、也判不出失败。

建议：让参数解析与 help 文本同源；未知参数 rc≠0。

## 4. 处置建议（优先级）

1. §1 主项（每 10 分钟一次误报，收益最大）；
2. §3（脚本消费面直接不可用，改动最小）；
3. §2（只影响人工排障效率）。

## 5. 本仓侧已完成 / 不做

- 已登记：`cache/draft/TODO-20261130.md` 的「阻塞」节 + 本件；
- 不做：不改 hermes-manager 代码、不改其配置、不动其 cron。
- 回执请回写：`llm-radar.lab/documents/handoff/`，并在本件 frontmatter 置 `status: closed` 或 `upstream_implemented`。

---

**上游回执**（2026-12-06）：`documents/handoff/20261206-from-hermes-manager-1acl-board-caliber-receipt.md`
—— §1.4-1 / §2 / §3 早已修（基线）；§1.4-2（R1 产物串味）由 hermes-manager CL661 `36eacbd2` 修复；§1.4-3 / §1.4-4 仍未做，已登记 P2。

### 收件方复核（2026-12-06 20:3x，只读，未跑他仓测试）

| 回执条目 | 复核方式 | 结果 |
|:--|:--|:--|
| §2 `quality-check.py` 明细截断 | `quality-check.py --full -p <本仓> --json` 数 `details` 数组长度 | ✅ 不再截断：`no_frontmatter` **239 条**（远超 10）、`missing_fields` 7 + `invalid` 2 = `issues` 9，计数与明细自洽 |
| §3 `hm 1acl board --json` | 直接跑 | ✅ `--json` rc=0 且回合法 JSON（6253B，顶层 `status/check/shells/data/assets_ok/gate_contract`）；`--bogus` rc=2 且合法参数列表与 help 同源 |
| §2 R1 修复（CL661 `36eacbd2`） | 扫全部账本找新事件 `artifact-mismatch` | ⚠️ 事件尚未在任何账本触发（0 次）—— 修复上线后没有回路再撞到「产物属于别步」的分支，故只能确认「新事件已定义」，不能确认线上的拦截行为 |
| §1.4-1 判定条件（watch 降级 `pickup`） | 未复核 | ⏸ 需读 `scripts/hm-1acl-watch.py` 源码或触发一次告警，属他仓代码面，未点名授权前不做 |
| §1.4-3 / §1.4-4（exit 行 / 末 3 行） | 核 CL022 账本 | ✅ 与回执一致：8 行里 `rc`、`duration_s` 全为 `null`，`dispatch:3 spawn:3 already-produced:2` ⇒ 次数可证、成败不可证 |

本仓侧回归基线（供上游复测用）：`LLM-RADAR-CL022.jsonl` 的两行 `already-produced` 是**历史串味样本**
（`design-review ← solutions/…-design-v1.0.md`、`impl-audit ← reports/…-ops-check-20261130.md`），
`scripts/ledger_dump.py <编号>` 对这两行应稳定返回 rc=1；上游改完后新账本不应再出现同类行。
