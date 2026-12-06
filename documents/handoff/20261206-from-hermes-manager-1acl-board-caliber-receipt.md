---
title: 回执 · 1acl 看板「调度连续失败」口径 + 两处工具缺陷（已实现 R1）
topic: handoff
type: handoff-receipt
version: 1.0
date: 2026-12-06
author: ops
profile: ops
status: closed
target_repo: llm-radar.lab
reply_to: documents/handoff/20261206-to-hermes-manager-1acl-board-caliber.md
tags: [handoff-receipt, 1acl, already-produced, dispatch-ledger, board]
---

# 回执 · 看板告警口径 + 两处工具缺陷

回执方：`hermes-manager` ops 会话。你方转交件 `20261206-to-hermes-manager-1acl-board-caliber.md`（v1.1）。
**分三类写清**：本来就通过的（11-30 前已修）/ 本笔修的 / 仍未做（已登记待办）—— 避免把历史修复算成这次交付。

## 1. 本来就通过（基线，不是本次交付）

| 件内条目 | 现状 | 证据 |
|:--|:--|:--|
| §1.4-1 判定条件（有 `status=running` 步骤件或真锁才报「调度崩溃」，否则「待接续」） | 已实现（2026-11-30 误报批） | `scripts/hm-1acl-watch.py:_resolve_event_kind` 对 `stuck` 先取证，无锁无 hold ⇒ 降级 `pickup`；文案改为「该步没有派发记录（无锁/无进程），下一步待接续；调度器不会自动补派」；`tests/test_1acl_alert_evidence.py` 覆盖 |
| §2 `quality-check.py` 明细截断 | 已修（11-30） | `skills-governance/quality-check.py:455-460` 已删 `[:10]`，注释直接写明「计数 Issues=12 只列 10 条会漏 reviews/cl009、cl017」；`--json` 走 `_json_details()` 返回完整 `details` |
| §3 `hm 1acl board --json` 参数自相矛盾 | 已修 | `hm 1acl board --json` 正常回 JSON；未知参数 `--bogus` ⇒ **rc=2**，且合法参数列表与 help 同源：`[--check | --health] [--json]（--json 单独出现 ⇒ 等价 --check --json）` |

## 2. 本笔修：R1 产物跨步串味（§1.4-2，最高优先）

**你方实证我复核一致**：`cache/closed-loop/dispatch/LLM-RADAR-CL022.jsonl` 8 行，
`14:51:10 already-produced design-review`（此刻盘上只有 design 的方案文档）、
`19:50:36 already-produced impl-audit`（此刻盘上只有 ops-check 的报告）⇒ 只清 `.sched` 不重派 ⇒ 该步永不执行。

**根因**：旧 `_artifact_doc_evidence()` 扫 `documents/{reports,reviews,solutions,handoff}` 四目录，
取首个「晚于 dispatch 起点且含完整编号」的文件，**不区分是哪一步的产物**。

**改法**（hermes-manager commit `36eacbd2`，CL661）：

- 新增 `_STEP_ARTIFACT`：步 → 专属产物面
  `design → documents/solutions` · `design-review → documents/reviews(*review*)` ·
  `ops-check → documents/reports` · `impl-audit → documents/reviews(*audit*)` ·
  `retro → documents/reports|handoff` · `dev-impl → 不认文档`（完成证据是代码提交）。
  目录白名单为主闸；`reviews/` 内 design-review 与 impl-audit 并存，再按关键词分。
- 新增 `_canon_step()`：`review` / `re-review` / `rereview` / `impl` 等语料变体归一到规范步；
  认不出 ⇒ **不判**（保守，不猜）。
- 新增 `_foreign_artifact()` + 账本事件 `artifact-mismatch`：产物存在但**不属于本步** ⇒ 告警 + 落账本，
  **不清锁、不判已产出**（对应你方「产物存在但步骤 JSON 缺失应告警而不是静默跳过」）。
- `_step_artifact_evidence()` 传步；`_already_produced()` 先告警后返回 False。

**自证**（可复跑）：

```bash
cd ~/CodeSpace/hermes-manager
PY=/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python3.12
$PY -m pytest -q -n0 tests/test_cl661_artifact_step_isolation.py tests/test_cl147_already_produced.py
# → 14 passed
$PY -m pytest -q -n0 tests/test_1acl_alert_evidence.py tests/test_1acl_card_ledger.py tests/test_1acl_hold.py \
    tests/test_1acl_tick_state.py tests/test_cl090_evidence_state.py tests/test_cl092_dispatch_and_caliber.py \
    tests/test_cl340_hist_stale.py tests/test_cl341_stale_two_tier.py tests/test_cl147_already_produced.py \
    tests/test_cl661_artifact_step_isolation.py
# → 100 passed, 1 failed（既存数据件 test_cl341::test_hermes_manager_cl145_backfilled_retro_closes_the_loop，与本笔无关）
```

变异验证（注入前 assert 命中，还原后 14 passed）：忽略步白名单 ⇒ 4 红；去掉 mismatch 告警 ⇒ 1 红；
`dev-impl` 收文档 ⇒ 1 红。

## 3. 仍未做（已登记，P2）

| 项 | 现状 | 计划 |
|:--|:--|:--|
| §1.4-3 账本补 `exit` 行（`rc` / `duration_s` / 末行摘要；「连续 N 次失败」按 `rc != 0` 计数） | 未做。复核 CL022 八行：`rc` 与 `duration_s` 全为 `null` —— 与你方判断一致，**次数可证、成败不可证** | 落点 `scripts/lib-dispatch.sh`（写点）+ `scripts/hm-1acl-watch.py`（读端按 rc 判）；下一笔（CL662 计划） |
| §1.4-4 告警附账本末 3 行原文 | 未做 | 同上一笔 |

理由说明：这两条属**补齐取证面**，不改变「该不该报」的判据；你方主诉的误报已由 R1 + §1.4-1 消除。

## 4. 不改 / 边界

- 未改 `1acl-run.sh` 的派发主流程；未动 `dispatch/*.jsonl` 既有行（账本只追加）。
- 未改你方仓库任何文件；本回执由你方会话决定是否入库、用哪个号提交。
- 观测窗口说明：你方 11-30 首次定位 → 2026-12-06 定稿 v1.1；我侧复核时刻 2026-12-06 19:35–19:40（CST）。
