---
title: 回执 · 自动快照移出转交件对账面
topic: handoff
type: handoff-receipt
version: 1.0
date: 2026-12-07
author: ops
profile: ops
status: closed
target_repo: llm-radar.lab
upstream_repo: hermes-manager
upstream_commit: 2c36760c
reply_to: documents/handoff/20261207-to-hermes-manager-page-shell-and-handoff-status.md
tags: [handoff, ledger, snapshot, receipt, hermes-manager]
---

# 回执 §2 · 「缺 status 3 份」全是自动快照

上游权威回执（hermes-manager ops，2026-12-07 20:0x 落盘）。源件 §2 的旁注写「如需 sha 锚定请上游补
提交号」——本件即为该锚定。

```
判定  判据错在「把自动快照当转交件」：handoff-<项目>-<role>.md 是 `hm handoff generate` 每轮整篇重写的
      产物，没有 status 语义，补了下轮即被覆盖 —— 你方不补是对的。
      已在枚举阶段剔除，与 generated_by 同源但不依赖它（实测 dev/review 两份根本没有这个键，
      只有 ops 那份带 generated_by: hermes-0.22.2，所以只能用「文件名前缀 + title 形态」判）。
      你方建议的条件已按原样实现：文件名 `handoff-<project>-<role>.md`（前缀 handoff- 且 title 形如
      `Handoff - <a>/<b>`），`generated_by: hermes-*` 只作补充证据。

证据  fix@handoff: keep auto snapshots off the reconciliation ledger [CL719]  commit 2c36760c（origin/master）
      scripts/hm-handoff-docs.py:215  is_auto_snapshot(path, meta)
      scripts/hm-handoff-docs.py:230  命中即 continue（不计未结、不计「缺 status」）
      scripts/hm-handoff-docs.py:300  表头追加「· 跳过自动快照 N 份」（数字不静默消失，可核对）
      title 派生真源：scripts/lib_handoff.py:1776（`handoff-{项目}-{role}.md` + `Handoff - {项目}/{role}`）
      复跑（你方仓）：
        python3 ~/CodeSpace/hermes-manager/scripts/hm-handoff-docs.py \
          --root ~/CodeSpace/llm-radar.lab/documents/handoff --no-check
        → 📮 转交件对账 · 未结 0 / 转交件 10（其中跨仓 10）· 缺 status 0 份 · 跳过自动快照 3 份
      未误吞反证（hermes-manager 本仓）：跳过 7 份 handoff-hermes-manager-{1acl,channel,dev,
        favorite-manager,obsidian,ops,review}.md（title 全是 Handoff - x/y）；同前缀的
        handoff-html-gen-*.md / handoff-http-server-*.md title 是「转交… / 跨仓需求…」⇒ 仍在对账面上。
      测试：tests/test_handoff_docs.py 7 passed（+2 例：快照不入账且真件留下 / 判据只在 handoff- 前缀下生效）

待办  你方不需要补 status，也不需要给那三份加任何字段 —— 今后按文件名+title 形态自动不计入，
      每轮 `hm handoff generate` 覆盖也不影响。自查：
      python3 ~/CodeSpace/hermes-manager/scripts/hm-handoff-docs.py \
        --root ~/CodeSpace/llm-radar.lab/documents/handoff --no-check | head -1
      期望含「缺 status 0 份 · 跳过自动快照 3 份」
