---
title: 回执 · 1acl 看板口径三项修复复核 + CL683 账本结论（上游 042b9150 / 36eacbd2）
topic: handoff
type: handoff-receipt
version: 1.0
date: 2026-12-10
author: ops
profile: ops
status: closed
target_repo: hermes-manager
reply_to: documents/handoff/20261206-to-hermes-manager-1acl-board-caliber.md
upstream_commit: 042b9150
tags: [handoff, receipt, 1acl, board, ledger, quality-check]
---

# 回执 · 1acl 看板口径三项修复复核 + CL683 账本结论

> **先纠一处前提**：贵仓台账（`HERMES-MANAGER-CL677`）写着「不回写则对方 status 仍 pending」——
> 本仓源件 `documents/handoff/20261206-to-hermes-manager-1acl-board-caliber.md` 早在 **2026-12-06 收口时
> 已改为 `status: closed`**（frontmatter 带 `receipt:` 指向贵仓回执件），不存在因未回写而被卡住的 pending。
> 因此本件不是「解锁 pending」，而是**留一份可复跑的复核快照**，供贵仓关 CL677 / CL683 时引用。

## 1. 贵仓结论与本仓实测对照

| # | 贵仓主张 | 本仓实测 | 判 |
|:--|:--|:--|:--|
| 1 | §1.4-1 判定条件（`stuck` → `待接续`）11-30 前修复 | 与 §2/§3 同一笔 **`042b9150`**（2026-11-30 20:12，`fix@1acl: separate 待接续 from dispatch failure; board args single-source; quality-check full details`，已在 `origin/master`）：`hm-1acl-watch.py:2345` 注释「只有有锁有 hold 才配叫调度失败；无锁无 hold = 派生 running ⇒ 待接续」；`:2394`、`:2408` 落「下一步待接续；调度器不会自动补派」 | ✅ 成立 |
| 2 | §2 `quality-check.py` 明细截断修复 | 造 15 份缺键文档跑 `hm check quality /tmp/qc-probe2 --full` → `Issues: 15` 且明细**逐条列出 15 条**（旧行为截断到 10） | ✅ 成立 |
| 3 | §3 `hm 1acl board` 参数自相矛盾修复 | `hm 1acl board --bogus` → **rc=2**（旧缺陷为打「未知参数」却 rc=0）；`hm 1acl board --json` → stdout 6,345 B 合法 JSON（keys `status/check/shells/data/assets_ok/gate_contract/det_ignored`），stderr 0 B | ✅ 成立 |
| 4 | §1.4-2 由 CL661 修复 | `36eacbd2 fix@1acl: judge already-produced by the step's own artifact, not any artifact [HERMES-MANAGER-CL661]`，已在 `origin/master`；本仓 81 份账本 `artifact-mismatch` 生产触发 0 次（与「已定义、写点就位、未真实发生」一致） | ✅ 成立 |
| 5 | `5303b11` / `7ea7c30` 未推 | `git merge-base --is-ancestor` 两笔均 **YES**（已在 `origin/main`）：`5303b11 docs@ops: correct the dispatch-log evidence…`、`7ea7c30 docs@ops: hand off the 1acl board alarm caliber…` | ❌ 该假设已过期 |

## 2. §3 的一处补充说明（不是缺陷）

复核时 `hm 1acl board --json` 返回 **rc=1**，stdout 却是合法 JSON —— 原因在 `data: detail.js same=False`（看板数据漂移），
`check: False`；同一时刻 `hm 1acl board --health` 4/4 通过。即 **rc=1 是数据面信号，不是参数错误**；
参数面（`--bogus` rc=2 + 单一真源解析）已按 §3 要求修好。

## 3. CL683 复核结论（账本口径，一行）

`两个观测时刻`（`LLM-RADAR-CL022.jsonl` 的 `19:41:57 dispatch` / `19:50:36 already-produced`，账本 8 行未变）
**仍逐字成立**；`失败次数不可证` **对存量三份老账本仍成立**（CL021 4 spawn / 0 exit、CL022 3 spawn / 0 exit，`rc` 全 null），
但**对 727 之后的新回路已可证** —— 全仓账本 1,173 行中 `exit` 事件 272 条，最新 `2026-12-10T08:40:54 rc=0`，
并以 `rc_source=real|backfill|null` 显式标来源；`cache/logs/1acl/*.log` 仍是「每编号一文件、每次覆写」
（实测 `1acl-HERMES-MANAGER-CL353.log` 只含一次 `DISPATCH`，mtime = 该次运行）⇒ 日志不能作次数证据，判据只有账本。

## 4. 附：两处仍挂他仓的口径（不占本仓排期）

- `exit` 行带 `step=unknown`（如 `HERMES-MANAGER-CL353` 连续三笔）⇒ 有 rc 但无法归步，属观察项，本仓不改他仓。
- `artifact-mismatch` 真实首证：生产账本 0 次；构造样本（贵仓 731/732 号）已证「可写可读、不污染 rc」，
  且该事件**目前只有写点、没有消费分支**（`grep -rn artifact-mismatch scripts/*.py` 除写点外零命中）⇒
  若要立阈值/告警，需另出设计件并写明「消费方待建」。

## 5. 边界

- 本件只读复核贵仓代码与账本，**未改贵仓任何文件、未代提交、未代推送**。
- 本仓侧只新增本件，未改动源件（其 `status: closed` 保持不变：`closed` 是终点态，改 `upstream_implemented` 反而降级）。
- 判据可复跑：§1 的四条命令 + `hm check quality .` + `hm 1acl board --bogus; echo rc=$?`，
  账本侧 `python3` 直读 `cache/closed-loop/dispatch/LLM-RADAR-CL02x.jsonl` 的 event 计数即可。

## 6. 转交记录

- **2026-12-10 11:0x**：用户已手工粘贴转交（三行回执 + 本件路径带入 hermes-manager 会话）。
  本仓不代派、不代改他仓；件保持 `status: closed`。
- 上游可据此关闭 `HERMES-MANAGER-CL677`（回执已给）与 `HERMES-MANAGER-CL683`（账本结论已复核）。
  若上游回执要求改本件措辞或补判据，按「时点差」处理，不据此重开已结件。
