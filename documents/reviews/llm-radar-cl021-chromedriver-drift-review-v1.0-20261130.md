---
title: LLM-RADAR-CL021 设计评审（方案 v1.0 → CONDITIONAL PASS 84/B）
topic: llm-radar-chromedriver-drift
type: review
version: 1.0
date: 2026-11-30
author: ops
profile: ops
loop: LLM-RADAR-CL021
reviewed: documents/solutions/llm-radar-cl021-chromedriver-drift-design-v1.0-20261129.md
reviewed_commit: 20a5108
tags: [llm-radar, chromedriver, design-review, fail-fast, rc, LLM-RADAR-CL021]
---

# CL021 设计评审 · 方案 v1.0

`[LLM-RADAR-CL021] [2/6] 设计评审（review, ops）@ 2026-11-30 12:02 CST`

## 0. 判定

**CONDITIONAL PASS · 84/100（B）** —— 方向与主要取证成立，可进 [3/6]，但 **DR-1（P1）必须在实施前落进方案口径**，DR-2/DR-3 必须写成实施约束，否则实施完会在两处产生与方案承诺不一致的行为。

| 维度 | 分 | 依据 |
|:--|:--:|:--|
| 问题定位（缺口 1/2 + rc 根因） | 24/25 | 四处锚点逐个复核成立（见 §1） |
| 方案取舍（B 为主 / A 不重写） | 20/20 | 与既有 `chromedriver-manager` / `bootstrap` 的分工说得清，且给出「A 也省不掉 B」 |
| 判据可执行性（AC / T1–T10） | 18/20 | AC-1 可跑；但键集口径与顺序约束未钉（DR-2/DR-3） |
| 副作用与边界（rc / 源健康 / 推送） | 14/20 | rc 语义核查到位；**漏了漂移轮对 `_push_ahead_on_skip` 的影响（DR-1）** |
| 文档精度 | 8/15 | 行号基本准确；skip 轮开销与 error_kind 时机两处未写明 |

## 1. 复核成立的结论（本轮逐条真跑，不是复述）

| 方案主张 | 复核结果 |
|:--|:--|
| 缺口 1：解析层不匹配只 warn 仍返回 | ✅ `_resolve_chromedriver` `:1061-1102`，`:1100` 打印 ⚠️ 后 `return c` |
| 缺口 2：`lr` 入口绕守卫、候选序无稳定指针 | ✅ `cache/system-command/lr-wrapper.sh` 内 `grep bootstrap\|CHROMEDRIVER` **零命中**；候选序实测为 `$CHROMEDRIVER → ~/.wdm → PATH`（`:1067-1080`），**无 `STABLE`** |
| rc 根因 | ✅ `main()` `:3905-3909` 只调 `collector.run(...)` 丢弃返回值；`:3971` `sys.exit(main())` ⇒ `sys.exit(None)` ⇒ rc 0 |
| 短路必须早于 `_sync_remote()` | ✅ `run()` `:2569` → `_last_error=None` `:2571` → `_sync_remote()` `:2578` → `_think()` `:2579`；而 `_sync_remote` 内 `:507` 是 `timeout=90` 的 `git fetch` |
| skip 语义可承载「漂移」 | ✅ `_observe` `:2494-2499`：`ok is None` ⇒ 记 `last_skipped` / `last_skipped_time`，**不动 `last_time`、不推 `consecutive_fails`** |
| AC-1 的合成 HOME 能隔离稳定指针 | ✅ `chromedriver_bootstrap.py:34` 的 `STABLE = Path.home() / 'Library' / …` 是 HOME 派生 ⇒ `HOME=$H` 时自然不存在 |
| `run.sh` 用 `exec` 透传 rc | ✅ `llm-radar-run.sh:79-83` 三个分支都是 `exec` |

## 2. 待修（实施前必须落）

### DR-1（P1）漂移短路会绕过「已提交未推送」的推送通道

`_push_ahead_on_skip()` 只被 **`_think()` 返回 False 的 6h 防抖分支**调用（`:2584`，定义 `:587`）。
方案把 gate 放在 `_think()` **之前**并直接 `return False`，于是：

- 漂移轮若本地有已提交未推的数据笔（例如上一轮 push 失败），**这一轮不会走 `_push_ahead_on_skip()`**，推送被推迟到下一次成功或 6h 跳过轮；
- AC-1 只断言 rc / 告警 / 耗时，看不出这条。

**修**（二选一，推荐前者）：漂移分支 `return False` 前同样调一次 `self._push_ahead_on_skip()`；
或在 §7.5 明确写「漂移轮不承担推送职责，最多延迟 1 轮」并把该取舍写进 R4。T3 建议补一条断言：漂移轮 `_push_ahead_on_skip` 被调用（`monkeypatch` 计数）。

### DR-2（P2）P2 gate 必须排在 `fetch_all` 的 `fetch_skipped` 重置之后

`fetch_all()` 首行 `self.fetch_skipped = {}`（`:1294`）会清空 P1 预置的跳过标记。
方案 §6.4 只写「P2 落 `:1285` 之后」——**「之后」包含重置之前**，按字面实施会把 P1 的 6 个 skip 标记清掉，
AC-1 的 `last_skipped` 断言随之失败。实施口径写死：gate 判定在 `:1294` 之后、`:1300` 之前，并在 T2 里钉
「P1 预置 + P2 不重置」的组合行为。

### DR-3（P2）`last_skipped` 断言的键集口径未钉

AC-1 写 `source_health.*` 全部 `last_skipped=driver_version_mismatch`，但 `lr run qbitai` 这类**单源调用**只会处理 `target_keys`（`run()` `:2593`）。
实施须明确：P1 构造 `source_results` 的键集 = `target_keys`（不是全 6 源），AC-1 断言限定为「本轮 target_keys 内全部」，
并在用例里加一条单源场景（否则 CI 跑 `lr run <单源>` 会读到未初始化的键）。

### DR-4（P2）`run_history[].error_kind` 依赖「`_note_error` 后立即返回」

`_observe` 在 `:2481` 读 `self._last_error` 落 `last_error`。方案没写死「漂移分支 `_note_error(...)` 之后不得再调其它 `_note_error`」，
若实施时把告警、修法提示、metrics 记录拆成多个步骤并再次 `_note_error`，`error_kind` 会被后一次覆盖（`:1503` 的「根因优先」只保护非空场景）。
实施时把「`_note_error('driver_version_mismatch')` → 构造 source_results → `_observe` → `return False`」写成单一连续块，T8 断言最终 kind。

## 3. 观察项（不阻断）

- **OBS-1**：6h 防抖 + 漂移同轮时 gate 先跑 ⇒ **跳过轮也要付 0.66s 探测**。方案 §3.5 写「每轮 1 次」但未区分 skip 轮，建议在 §3.5 补一句，别让后续人以为 skip 轮零开销。
- **OBS-2**：`lr chrome`（人工排障入口）不进 gate，漂移期间仍会用错驱动起窗；本方案范围外，登记即可。
- **OBS-3**：候选序插入 `STABLE` 后，`_resolve_chromedriver` 的探针次数 +1（`--version` 子进程）。实测 0.66s 已含该成本量级，无需额外预算。
- **OBS-4**：方案 §12 的三项待决（rc 语义 / STABLE 入候选序 / 逃生阀）**默认按推荐先行**已写明，与「未获答复按推荐实施并记账」的既定口径一致，不再要求单独裁决。

## 4. 结论与下一步

1. 方案主结构（B1 gate + B2 STABLE 接线 + rc 映射 + typed reason）**批准实施**；
2. [3/6] 实施时**必须**先落 DR-1 的口径（推荐：漂移分支也调 `_push_ahead_on_skip()`），并把 DR-2 的「重置之后」写进代码注释与 T2；
3. DR-3/DR-4 属判据与顺序约束，写进 tests 即可，不要求改方案正文；
4. 本评审**只读复核 + 文档**，未改源码、未动 `data/*.json`、未 push。

## 5. 复跑清单（本文所有结论可独立重算）

```bash
cd ~/CodeSpace/llm-radar.lab
grep -n "def run(" llm-radar-collector.py                     # 2569
sed -n '2569,2586p' llm-radar-collector.py                    # 顺序: _last_error → _sync_remote → _think
sed -n '2490,2500p' llm-radar-collector.py                    # skip 语义
grep -n "sys.exit(main())\|collector.run(" llm-radar-collector.py   # 3971 / 3909
grep -n "STABLE = " scripts/chromedriver_bootstrap.py         # 34（Path.home() 派生）
grep -n "bootstrap\|CHROMEDRIVER" cache/system-command/lr-wrapper.sh   # 零命中 = 缺口 2
grep -n "fetch_skipped = {}" llm-radar-collector.py           # 361 / 1294
grep -n "_push_ahead_on_skip" llm-radar-collector.py          # 587 定义 / 2584 唯一调用
```
