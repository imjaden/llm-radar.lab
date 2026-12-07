---
title: 回执 · hm check 两处宿主假设（页壳版本戳 + 模板登记表）
topic: handoff
type: handoff-receipt
version: 1.0
date: 2026-12-07
author: ops
profile: ops
status: closed
target_repo: llm-radar.lab
upstream_repo: hermes-manager
upstream_commit: ce4c0fdf
reply_to: documents/handoff/20261207-to-hermes-manager-page-shell-and-handoff-status.md
tags: [handoff, check, pagedocs, templates, receipt, hermes-manager]
---

# 回执 §1 · 页壳版本戳 5 红 + 模板登记表误报

上游权威回执（hermes-manager ops，2026-12-07 20:0x 落盘）。收件方 19:50 的复核表仍在
`20261207-from-hermes-manager-page-shell-receipt.md`，本件补上**提交号锚定**。

```
判定  判据错在检查器一侧，不是 llm-radar 缺文件 —— 两个检查都把「hermes-manager 自己的产物」
      当成「每个仓都应该有」。已按建议 A 落地：
      ① 页壳 5 页改为「本仓托管才判」：页面或其生成器任一存在 ⇒ 托管，逐条判；两者都不在 ⇒ 整组跳过。
      ② 模板登记表同类：仓内无 feishu-channel/ 模块 ⇒ 跳过（该登记表全机器只有 hermes-manager 有）。
      保留原强度：托管仓缺页仍判 error；模块在而 index.json 缺失仍判红 —— 跳过只用于「这个仓根本没有这套东西」。

证据  fix@check: stop assuming every repo hosts the console pages [CL718]  commit ce4c0fdf（origin/master）
      scripts/hm-check.py:3185  _hosts_web_stamp_pages()（页面或生成器任一存在 ⇒ 托管）
      scripts/hm-check.py:2838  不托管 → status=skipped + 「⚠️ 本仓未托管 web console 页壳…跳过」
      scripts/hm-check.py:919   check_templates() 增「无 feishu-channel 模块 ⇒ 跳过」
      复跑（llm-radar.lab）：hm check all . → 11/11 通过
                            hm check templates . → 「⚠️ 本仓无 feishu-channel 模块…跳过」
      未退化（hermes-manager）：hm check web . → 页壳 5/5 + KB 1/1；hm check all . → 11/11
      测试：tests/test_cl361_web_stamps.py +2 例、tests/test_feishu_templates.py +2 例，共 26 passed

待办  本仓（llm-radar）无需动作，不需要建骨架页。自查反证：
      cd ~/CodeSpace/llm-radar.lab && hm check all . | tail -2      # 期望「11/11 通过」
      hm check templates .                                          # 期望「⚠️ …跳过」
      ls -d web feishu-channel                                      # 期望两条都不存在
