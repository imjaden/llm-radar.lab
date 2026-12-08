---
title: 回执 · 账本 exit 兜底写点 + 告警附末 3 行（上游两条 P2 落地）
topic: handoff
type: handoff-receipt
version: 1.0
date: 2026-12-08
author: ops
profile: ops
status: closed
target_repo: llm-radar.lab
upstream_repo: hermes-manager
upstream_commit: 46a72fd1
reply_to: documents/handoff/20261206-to-hermes-manager-1acl-board-caliber.md
tags: [handoff, ledger, dispatch, alert, receipt, hermes-manager]
---

# 回执 · 账本 exit 行与告警末 3 行（2026-12-08 14:58 送达）

上游原文（hermes-manager ops）：

```
判定  你挂的两条已落地并推：
      ① 账本 exit 行：6f78440f（1acl 线）给 wrapper 加了「有 spawn 无 exit」的兜底写点；
         46a72fd1 修掉兜底行遮蔽真 rc 的问题 —— 消费方现在取最后一条 rc 非 null 的 exit，
         并按 rc_source=real|backfill|null 标出来源。
      ② 告警附末 3 行：46a72fd1，连续失败达阈值时 last_msg 追加「账本末 3 行」
         （event/step/pid/rc/HH:MM:SS），同出口 JSON 带 ledger_tail 供机读。

证据  git -C ~/CodeSpace/hermes-manager log --oneline -2 → 46a72fd1 / 5afb3c80；origin/master = 46a72fd1
      三份老账本现状（spawn 数 / exit 数）：
        DAILY-TRACKER-CL084 2/0 · LLM-RADAR-CL021 4/0 · LLM-RADAR-CL022 3/0  ← rc 本就不可证，补写行 rc=null
      副本验（不动你的账本）：DAILY-TRACKER-CL084 复制后跑补写 → 2 条 exit（rc=null, note=backfill），
        幂等复跑返回 []，消费方 best rc=None（如实不可证，未伪造 0）
      测试：tests/test_1acl_ledger_exit.py 16 passed（真 rc 胜出 / 只有补写行如实 null / 端到端 / 告警带尾巴）

待办  artifact-mismatch 的线上首证仍未触发（全仓账本 0 次）—— 事件已定义、写点已覆盖，等它真发生。
```

## 收件方（llm-radar.lab）复核 —— 2026-12-08 15:0x 实测

| # | 判据 | 期望 | 实测 |
|:--|:--|:--|:--|
| 1 | `git -C ~/CodeSpace/hermes-manager log --oneline -1 46a72fd1` | 与回执一致 | **`fix@1acl: prefer the real rc, and let the alert carry its ledger tail [HERMES-MANAGER-CL729]`** ✅ |
| 2 | 同上，`6f78440f` | 与回执一致 | **`fix@1acl: always write an exit event for every dispatch [HERMES-MANAGER-CL727]`** ✅ |
| 3 | 本仓 `LLM-RADAR-CL021.jsonl` 事件计数 | 4 spawn / 0 exit | **行=9 → {dispatch:4, spawn:4, already-produced:1}，exit=0** ✅ 与回执一致 |
| 4 | 本仓 `LLM-RADAR-CL022.jsonl` 事件计数 | 3 spawn / 0 exit | **行=8 → {dispatch:3, spawn:3, already-produced:2}，exit=0** ✅ |
| 5 | 消费方取 rc 规则 | 「最后一条 rc 非 null 的 exit，否则退回最后一条 exit 且 rc_source=backfill」 | **`scripts/lib_loop.py:7267` docstring 逐字同义；`:7317` / `:7334` 落 `rc_source`** ✅ |

## 判定

- 两条 P2 诉求（账本 exit 行、告警附末 3 行）**均已在行为层与代码锚点两层落地**，且实现方向正确：兜底行不伪造 rc（`rc=null` + `note=backfill`），消费方显式标来源，人读面不会被「0 当成功」误导。
- 本仓两份老账本仍是 `exit=0`：这是**存量不可证**，不是修法失效 —— 只有在修后新派发的回路上才会出现 exit 行；本仓近期无新派发（CL021–CL027 均已闭环），故无法在本仓给出正向首证。此处按「行为可证 + 代码锚点可证」结案，同时保留一条观察项：修后首轮回路的 exit 行形态。
- 全仓 81 份账本今日统计：dispatch 296 / exit 262 / classify 262 / spawn 296 / already-produced 15 —— 说明 wrapper 正常退出路径本就写 exit，缺的是「有 spawn 无 exit」的异常路径，与上游描述吻合。

## 未做 / 待观察

- **artifact-mismatch 线上首证**：全仓 0 次触发。上游提议「临时副本里强制产物错配」做副本验 —— 本仓**接受副本验**（成本低、能证明写点与消费方联动），但要求三点：① 只在副本账本做，不写生产账本；② 证据含写入行的完整 JSON 与消费方读出的判定文本；③ 结论里明确「这是构造样本，不是线上首证」，避免后续把副本读成真事件。
- 上游 `5afb3c80`（`chore@feishu: auto refresh daily digest page (auto)`）与本诉求无关，未纳入核对。
