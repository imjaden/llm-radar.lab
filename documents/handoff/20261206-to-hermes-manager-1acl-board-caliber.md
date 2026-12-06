---
title: 转交 · 1acl 看板「调度连续失败」口径 + 两处工具缺陷（→ hermes-manager）
topic: handoff
type: handoff
version: 1.0
date: 2026-12-06
author: ops
profile: ops
status: pending
target_repo: hermes-manager
loop: LLM-RADAR-CL023
tags: [handoff, hermes-manager, 1acl, quality-check, board]
---

# 转交 · 看板告警口径 + 两处工具缺陷

来源：llm-radar.lab ops 会话（2026-11-30 首次定位，2026-12-06 复核后定稿）。
本仓只登记与转交，**不越界改 hermes-manager 的代码**。

## 1. 主项：`hm 1acl board` 的「调度连续失败」是派生状态误报

### 1.1 现象

看板对停在某阶段、且该阶段无锁无进程的回路报：

```
调度连续失败，需要介入・<编号>
阶段 [N/6]・<阶段名>
原因：该步既无锁也无进程，步骤 JSON 未落盘，步骤状态停在 running 已逾 1 小时，调度器无法自动重派
```

### 1.2 实测（2026-11-30 观测；2026-12-06 复核补正）

| 编号 | 告警所称 | 调度日志实测 |
|:--|:--|:--|
| LLM-RADAR-CL022 | [2/6] 设计评审「无法自动重派」 | 11-30 14:42 该文件内容为 `step=design`（产出 design.json 14:46）；11-30 19:41 被覆写为 `step=ops-check`；**始终没有 `step=design-review` 的记录** |
| LLM-RADAR-CL021 | [4/6] ops 核查「自动派发连续 3 次子进程秒退无输出」 | 11-30 13:51 该文件内容为 `step=dev-impl`；同样**没有任何失败条目** |

**补正（重要）**：`cache/logs/1acl/1acl-<编号>.log` 是**单行槽位，每次派发整文件覆写**（行内自带 `rotate=0`），
不是追加账本 ⇒ ① 它无法证明「连续 3 次失败」存在或不存在；② 任何「我看到只有一条 X」的结论都带观测时刻，
隔一段时间复核会看到别的步骤。这也正是本件建议的一部分（见 1.4 第 3 条）：需要一个**只追加**的派发账本，
否则告警里的失败次数既不可复核、也不可归因。

另：现存两条 DISPATCH 记录都是 `pid=- prompt=-`，即认领行本身不带执行证据。

### 1.3 根因判断

`hm loop status` 把「最后完成步的**下一步**」渲染为 `🔄 进行中`（该步没有 `status=running` 的步骤件、没有锁）。
看板据此判「running 逾阈值 + 无锁无进程 ⇒ 调度崩溃」，于是**每个回路在两步之间的空档都会报一次**。
⇒ 告警无法区分「没人接棒的待办」与「派发真的失败」，噪声常态化会掩盖真故障。

### 1.4 建议

- 判定条件改为：**存在 `status=running` 的步骤件，或存在真锁**，才报「调度崩溃」；
- 否则报「待接续」，文案给出该步的 executor 要求（如「需 ops 调度 `hermes -z` 执行」）；
- 若同一编号下确有 N 次派发失败，请在告警里附**该编号日志末 3 行的原文**，便于直接定位；
- 派发记录改为**只追加**（或至少保留最近 N 条），并在行内写 `pid` / `exit_code`；
  现状是单行覆写 + `pid=-`，失败次数与失败原因都无法复核（见 §1.2 补正）。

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
