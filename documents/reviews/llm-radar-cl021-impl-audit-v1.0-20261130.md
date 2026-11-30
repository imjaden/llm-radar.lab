---
title: LLM-RADAR-CL021 [5/6] 实现审计（实现 vs 方案 v1.0 + 评审 DR-1~4）
topic: llm-radar-chromedriver-drift
type: review
version: 1.0
date: 2026-11-30
author: ops
profile: ops
loop: LLM-RADAR-CL021
impl_commit: a481d08
design: documents/solutions/llm-radar-cl021-chromedriver-drift-design-v1.0-20261129.md
review: documents/reviews/llm-radar-cl021-chromedriver-drift-review-v1.0-20261130.md
ops_check: documents/reviews/llm-radar-cl021-ops-check-v1.0-20261130.md
tags: [llm-radar, chromedriver, impl-audit, LLM-RADAR-CL021]
---

# CL021 [5/6] 实现审计

`[LLM-RADAR-CL021] [5/6] 实现审计（ops）@ 2026-11-30 15:50 CST`

判定：**PASS（95/100）** —— 方案 §6.3/§6.4/§7 与评审 DR-1~4 逐条落地，无遗漏；2 处**已声明偏差**（见 §3），均不改变对外承诺。

## 1. 方案条目 → 实现落点

| 方案条目 | 实现 | 证据 |
|:--|:--|:--|
| B1 `_driver_gate()` 契约 | ✅ `_driver_gate(refresh=False)`，返回 `ok/blocked/reason/path/source/driver_major/chrome_major/driver_full/chrome_full/detail` | `_driver_gate` 定义 + `test_gate_blocks_on_major_mismatch` |
| B2 `STABLE` 入候选序（env 之后、wdm 之前） | ✅ `_chromedriver_candidates()`：`env → stable → wdm → path`，`$CHROMEDRIVER` 仍第一 | 注释「显式指定仍排第一」+ `test_resolve_chromedriver_prefers_stable_pointer` |
| §6.4 P1（run 前置短路） | ✅ 落点 `run()`：`_last_error=None` → **gate** → `_sync_remote()` → `_think()` | `test_run_short_circuits_before_sync_and_keeps_push_channel` |
| §6.4 P2（fetch_all 入口） | ✅ 落在 `self.fetch_skipped = {}` **重置之后**，键集 = `source_keys` | `test_gate_runs_after_fetch_skipped_reset` / `test_fetch_all_short_circuits_without_touching_sources` |
| §6.4 P3（rc 映射） | ✅ run: `0 if (ok or outcome=='skip') else (2 if outcome=='driver_blocked' else 1)`；fetch: 漂移 ⇒ 2 | `test_cli_run_rc_mapping` |
| §7.2 typed reason | ✅ `_ERR_KINDS` 含 `driver_version_mismatch` | A2 实测 `last_error.kind` / `run_history.error_kind` |
| §7.4 告警文案 + 逃生阀 | ✅ 单条 ❌ 主串 + ℹ️ 修法；`LLM_RADAR_ALLOW_DRIVER_MISMATCH=1` ⇒ 降级 warn 放行 | `test_drift_round_prints_one_warning_only` / `test_explicit_env_driver_is_probed_first_and_still_blocks` |
| §7.7 源健康不变量 | ✅ 漂移轮 `success=None` ⇒ 不动 `last_time`、不推 `consecutive_fails` | A2 实测 `consecutive_fails==0` + `last_skipped` |
| §9 T7'（`test_selenium` 假红） | ✅ 无 `~/.wdm` 时 `pytest.skip`，保留目录形态匹配 | `git show a481d08 -- tests/test_selenium.py` |

## 2. 评审 DR 条目的落地核对

| 编号 | 要求 | 实现 | 钉子 |
|:--|:--|:--|:--|
| DR-1（P1） | 漂移轮也要走推送通道 | ✅ 分支内 `self._push_ahead_on_skip()`，理由写进注释 | `test_run_short_circuits_before_sync_and_keeps_push_channel` |
| DR-2（P2） | gate 必须在 `fetch_skipped` 重置之后 | ✅ 代码注释明写位置硬约束 | `test_gate_runs_after_fetch_skipped_reset` |
| DR-3（P2） | skip 键集 = `target_keys` | ✅ 仅遍历 `source_keys`；另传 `_source_keys`（`_observe` 跳过 `_` 前缀键） | `test_run_single_source_marks_only_target_keys` |
| DR-4（P2） | `_note_error` 后单一连续块 | ✅ 注释「以下四步是单一连续块，中间不得再调其它 `_note_error`」 | `test_drift_round_metrics_shape` |

## 3. 已声明偏差（不改变承诺）

1. **`fetch` 分支 rc**：方案 §6.4 P3 写「fetch 分支映射 0/1/2」，实现只在**漂移**时 `sys.exit(2)`，其余保持 0 —— 代码注释给了理由「不把 fetch 的对外语义扩大变更」。判：**接受**（需求原文只点名 `run` 的 rc；扩大 fetch 语义属额外风险）。
2. **`source_results['_source_keys']`**：方案未写这个键。实现用它把本轮 target 集告诉 `_observe`；`_observe` 对 `_` 前缀键 `continue`，不进 `source_health`。判：**接受**（无副作用，已被 A2 与 T8 覆盖）。
3. **`_driver_gate` 每轮重置缓存**（`_driver_gate_result = None`）：方案 §6.4 只写「同轮只探测一次」。实现更严（跨轮不缓存，因 Chrome 会自更新）。判：**优于方案**。

## 4. 判据与测试映射

```
tests/test_driver_gate.py  19 passed（16 函数，3 参数化）
主套件（not selenium）     661 passed / 2 deselected
AC-1 沙箱                  rc=2 / 1 条告警 / 0 次浏览器拉起 / real 1.78s / kind 双写 / consecutive_fails=0
AC-2 沙箱                  rc=1 / 无漂移告警 / 进入抓取阶段
真实环境 gate              blocked=False, source='stable', 158==158
生产抽查                   run_history[-1]=10:32 success, last_error=None
```

## 5. 遗留（均为方案已登记的 OBS，不阻断）

- OBS-2（评审）：`lr chrome` 人工排障入口不走 gate，漂移期仍可能用错驱动起窗 —— 范围外。
- 方案 OBS-4：MCP 旁路写路径与本条无关（CL018 已登记）。
- 方案 §12 三项待决（rc 语义 / STABLE 入候选序 / 逃生阀）由实施按推荐取值（A2 / B2 / C2），与本审计一致。
