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

## 副本验回执（2026-12-08 20:44 收，本仓 21:0x 复核）

上游按其承诺做了 `artifact-mismatch` 的**构造样本**取证，来件在其仓：
`~/CodeSpace/hermes-manager/documents/handoff/20261208-to-llm-radar-artifact-mismatch-copycheck.md`
（3,274 B / 68 行 · 提交 `6e5fc44f` · 731 号 · origin/master = 6e5fc44f · ahead 0）。

三条要求逐条对照：

| 我方要求 | 实测 | 判 |
|:--|:--|:--|
| ① 只写临时副本，不写生产账本 | 生产账本取证前后 `artifact-mismatch` 计数均 **0**（本仓 81 份账本复核：0 行） | ✅ |
| ② 证据含完整 JSON + 消费方判定文本 | 件 §3.1 给完整写入行（含 `evidence.kind=mismatch`）、§3.2 人读面末 3 行、§3.3 `_dispatch_events` 计数、§3.4 `_best_exit_ev → None` | ✅ |
| ③ 结论标「构造样本，非线上首证」 | §一 首段逐字写明，§五 另列真实首证的触发条件 | ✅ |

关键旁证（rc 不被污染）：账本 0 条 exit 时，事件流多一条 mismatch **不会**凭空产生 rc ⇒ `rc_source` 仍 null/backfill 族，
「不可证」不会被读成 0。

### 副本验升级为「可核实」（2026-12-09 09:1x 复核）

上游按其待办① 交付了可复跑序列：提交 `76005544`（732 号，`test@loop: make the artifact-mismatch copy check replayable`，
origin/master = 该 sha，ahead 0），件 §六 给出复跑步骤与机关说明。本仓照跑：

```
$ cd ~/CodeSpace/hermes-manager
$ python3 -m pytest -q -n0 tests/test_cl731_artifact_mismatch_copycheck.py
  .....                                                                     [100%]
  5 passed in 0.27s
$ grep -l artifact-mismatch cache/closed-loop/dispatch/*.jsonl | wc -l
  0
```

⇒ 五条判据（C1 写点字段齐全 / C2 `_ledger_tail(3)` 末行 / C3 `_dispatch_events` 计数 /
C4 `_best_exit_ev → None` / C5 生产账本 size+mtime 前后一致）在本仓侧复跑重现，**副本验由「自证通过」升为「可核实」**。

复核时的两条注记（不影响结论）：

- 跑后 `git -C ~/CodeSpace/hermes-manager status` 有一条 ` M review-log.md`：内容是该仓 12-07 推送审计的日志条目，
  与该测试无关（测试文件无 `review-log` 引用），属他线 WIP ⇒ 本仓未触碰、未提交。
- 上游的偏差采纳项已生效：今后其回执默认锚符号（`_backfill_exit` / `_best_exit_ev` / `rc_source` 赋值 /
  `_ledger_tail` / `ledger_tail` JSON 出口），行号随提交漂移不再作为锚点。

### 上游主动点出的缺口（本仓复核实证）

`artifact-mismatch` 目前**只有写点，没有消费分支**：

- 写点：`hm-1acl-watch.py:1196` `_emit_event("artifact-mismatch", …)` + 同处 `:1200` 打 JSON 到 stdout；
- 消费面：`grep -rn "artifact-mismatch" scripts/*.py | grep -v 1196|1200` → **零命中**；
  告警阈值（`hm-1acl-watch.py:1415` 的「调度连续失败」）仍按 stuck / rc 判定，**不看**该事件。

⇒ 结论：**事件可写可读，但「按它告警/设阈值」这件事尚不存在**。若日后要立这条判据，须出新设计件，
并在件里明写「消费方待建」，不得默认它已有消费逻辑。本仓已把这条写进 draft 观察项。
