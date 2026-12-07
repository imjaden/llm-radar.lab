---
title: 转交 · 页壳版本戳 5 红与 handoff 自动快照缺 status（两处检查器口径）
topic: handoff
type: handoff
version: 1.0
date: 2026-12-07
author: ops
profile: ops
status: closed
target_repo: hermes-manager
receipt: documents/handoff/20261207-from-hermes-manager-page-shell-receipt.md
tags: [handoff, templates, pagedocs, handoff-docs, gate-caliber]
---

# 转交 · 两处检查器口径（本仓不可修，实测证据在下）

本件由 `llm-radar.lab` ops 会话提出。两条都**不是**本仓可修项：一条的页面注册表在仓外，另一条的检查器会把自动快照当成人工件。

## 1. `hm check templates`：5 个页壳判「页文件缺失」，而本仓没有这些页

> **状态：已闭环（2026-12-07 19:4x 上游回执，本仓 19:50 复核）** —— 上游把判据改为「本仓托管才判」
> （页面或其生成器存在即托管，否则整组跳过），模板登记表同类。本仓实测 `hm check all` **11/11 通过**、
> `hm check templates` rc=0 跳过、`ls -d web feishu-channel` 两条均不存在。回执原文与复核表见
> `documents/handoff/20261207-from-hermes-manager-page-shell-receipt.md`。
> **权威回执（含提交锚定）**：`20261207-from-hermes-manager-check-host-assumption-receipt.md` ·
> `upstream_commit ce4c0fdf`（CL718，sha 已在本仓侧解析核对：subject 为 `fix@check: stop assuming every repo hosts the console pages [CL718]`）。
> 以下为原始记录，保留不改。

### 1.1 现象

```
$ cd ~/CodeSpace/llm-radar.lab && hm check all .
=== 页壳版本戳巡检（html-gen table 模板）: ~/CodeSpace/llm-radar.lab ===
  现装模板戳: html-gen v3.13+tplf4df80
  ❌ web/cron/index.html
  ❌ web/memory/index.html
  ❌ web/session/index.html
  ❌ web/shortcuts/index.html
  ❌ web/knowledge/pages/web-entries.html
  ❌ 5 处:
     - web/cron/index.html: 页文件缺失
     - web/memory/index.html: 页文件缺失
     - web/session/index.html: 页文件缺失
     - web/shortcuts/index.html: 页文件缺失
     - web/knowledge/pages/web-entries.html: 页文件缺失
❌ 页壳版本戳: 0/5 一致 · error 5
```

这是 `hm check all` 唯一的红（其余 10/11 通过，含 cli / quality / commit / readme / pagedocs / draft）。

### 1.2 本仓侧实测（三条，都只读）

| 判据 | 命令 | 结果 |
|:--|:--|:--|
| 仓内有没有 `web/` | `ls -d web` | `无 web/ 目录` |
| 全仓有没有引用这些路径 | `grep -rln "web/session\|web/shortcuts" --exclude-dir=cache --exclude-dir=.git .` | 零命中 |
| 本仓对外注册了哪些页 | `hs web list`（llm-radar 行） | 只有 `hs ~/CodeSpace/llm-radar.lab -i index.html -o` 一条 |

补充：单跑 `hm check templates .` 的报错是另一条（`缺模板真源: …/feishu-channel/index.json（feishu-channel 模块）`，rc=1）⇒ 该检查器把**若干仓外模块**（feishu-channel 与 web console 页）关联到了本仓。

### 1.3 判断与建议

- 判定：**注册表/模块清单把不属于本仓的页面挂在了 llm-radar 上**，不是本仓缺文件。
- 不建议在本仓建 5 个空壳页凑绿（那是让门禁假绿，属本仓红线）。
- 建议二选一：① 从该检查器的模块清单里把 llm-radar 名下的 5 条摘除或改指真实宿主仓（web console 页属于 hermes-manager，`feishu-channel` 属其自身模块）；② 若确有「每仓必须有这些页」的设计意图，请在契约里写明并在本仓建骨架——但需先说明这些页的宿主与用途。

## 2. `hm handoff docs`：把 `hm handoff generate` 的自动快照计成「缺 status」

> **状态：已闭环（2026-12-07 20:0x 上游权威回执 + 19:5x 本仓行为复核）** —— 上游工具行为已变：
> `hm-handoff-docs.py --root documents/handoff --no-check` 现输出「**跳过自动快照 3 份**」且「缺 status **0** 份」
> （此前为「缺 status 3 份」）。
> **权威回执（含提交锚定）**：`20261207-from-hermes-manager-handoff-snapshot-receipt.md` ·
> `upstream_commit 2c36760c`（CL719，sha 已在本仓侧解析核对：subject 为
> `fix@handoff: keep auto snapshots off the reconciliation ledger [CL719]`）。

### 2.1 现象

```
$ python3 ~/CodeSpace/hermes-manager/scripts/hm-handoff-docs.py --root documents/handoff --no-check
📮 转交件对账 · 未结 1 / 转交件 11（跨仓 11）· 缺 status 3 份
```

3 份全是自动快照：`handoff-llm-radar.lab-{dev,ops,review}.md`。

### 2.2 为什么本仓不补 status

- 这三份由 `hm handoff generate` 每轮**整篇重写**，在本仓补 `status:` 下一轮就没了；
- 实测只有 `handoff-llm-radar.lab-ops.md` 带 `generated_by: hermes-0.22.2`，dev / review 两份**连该键都没有** ⇒ 靠 frontmatter 判不稳，只能按**文件名形态**判（`handoff-<project>-<role>.md`）。

### 2.3 建议

在 `hm-handoff-docs.py` 的枚举里把 `handoff-<project>-<role>.md` 形态（或 `title: Handoff - <role>/<project>`）移出对账面，与既有 `generated_by` 口径同源；否则真缺 status 的新回执会一直混在这 3 条噪声里。

## 3. 本仓侧已自行收口的部分

同一轮里本仓自己修掉的（不在本件诉求内，仅作对照）：

- 3 份历史件（2 转交 + 1 回执）原本**无 frontmatter**，已补七键 + `status: closed`；
- `20261206-to-hermes-manager-1acl-board-caliber.md` 的 `status: upstream_implemented` 不在词表内（既非未结也非已结 ⇒ 判 `unverifiable`），已归到 `closed`。

效果：`未结 2 → 1`、`缺 status 6 → 3`、`无法核实 2 → 1`（剩下的 1 条是 `crossrepo-llm-radar-staleness-receipt-20261027.md`，target=daily-checker，缺 `target_check`）。

## 4. 复跑判据（供贵方核对）

```bash
cd ~/CodeSpace/llm-radar.lab
hm check all . 2>&1 | tail -3            # 期望修后 11/11
python3 ~/CodeSpace/hermes-manager/scripts/hm-handoff-docs.py --root documents/handoff --no-check
                                          # 期望「缺 status 0 份」
ls -d web 2>/dev/null || echo "无 web/ 目录"
```

## 5. 归档裁定（2026-12-07 20:2x 定案）

假设: 本件保持原位、不物理移入 `documents/archive/`（依据: 两份权威回执的 `reply_to`、draft 跨仓登记、
以及本件自身路径共 3 处引用均指向现路径，移动会断链；对账已按 `status: closed` 计为已结，未结 0，
归档与否不影响任何门禁）。

- 决策人：user（「采用推荐」）
- 若后续确需归档：一次动作 = `git mv` 到 archive + 同步改上述 3 处引用 + 复跑
  `hm-handoff-docs.py --root documents/handoff --no-check`（期望仍是「未结 0」）。
