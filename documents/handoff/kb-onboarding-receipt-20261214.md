---
title: 回执 · 本仓知识库接入（模式 B → A）
topic: governance-kb-onboarding
type: receipt
version: 1.0
date: 2026-12-14
author: dev
profile: dev
status: active
source_repo: llm-radar.lab
target_repo: hermes-manager
upstream: documents/handoff/governance-kb-onboarding-forward-v1.0-20261214.md（HM 转交件 · 只读参考）
---

# 回执 · 本仓知识库接入（模式 B → A）

按 HM 转交件 §三 SOP 五步在本仓执行完毕，四步判据全达标。本回执只改本仓，未 push、未动 cron、未改他仓。

## 一、笔 sha

| 内容 | 提交 |
|:--|:--|
| 知识库接入（声明层 + taxonomy + manifest/pages/data + 孤儿门禁口径） | `cacab22` `feat@knowledge: onboard the knowledge site (mode B → A, 12 pages / 4 groups) [LLM-RADAR]` |
| 本回执 | 见 `git log -1 --format=%h`（回执自身 sha 无法自指） |

提交范围 19 文件 / +13558 −5：`.hermes-project.yaml`、`web/knowledge/taxonomy.json`、`web/knowledge/{manifest.json,index.html,data/,pages/}`、`tests/test_knowledge_sources.py`。
未 push（`origin/main..HEAD` = 2 笔，交用户处置）。

## 二、两条校验输出摘要

1) `hm check knowledge /Users/jadenli/CodeSpace/llm-radar.lab` → **rc=0**

```
=== 知识库覆盖 · 模式 A: 9 模块 / 12 条 tax / manifest 12 条 ===
  产物一致性: skipped
  ⚠️  未登记进模块表的 tax 条目 3 条（择要登记，不判红）
  ⚠️  M3 产物一致性未校验：本仓无 scripts/hm-docs-site-gen.py（回真源仓重跑 check）
✅ 通过（gap 0）
```

`--json` 关键字段：`"ok": true, "mode": "A", "errors": []`，`uncovered = [overview › 项目说明 / 协作边界 / 功能清单]`。

2) `python3 ~/CodeSpace/hermes-manager/scripts/hm-docs-site-gen.py check --root /Users/jadenli/CodeSpace/llm-radar.lab` → **rc=0**

```
  ⚠️ taxonomy 未收录 1 篇（站点缺篇）: ['documents/emoji-mapping-v1.0-20260713.md']
  ⚠️ 菜单名硬违规 1 条（宽>24 或 汉字>8）: 采集报告与飞书告警（汉字 9>8）
✅ 知识库产物与源文档一致
```

两条 warn 均为存量，非本轮引入（见 §四 偏差 2/3），不阻断判据。

补充自证（本仓 pytest 口径，CI 也跑）：`tests/test_knowledge_sources.py` 5 passed；
`python3 -m pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q` → **709 passed / 2 deselected**（跑后已 `git checkout --` 还原 `timestamp.json`/`overview.json`/`data/snapshot.json`）。

## 三、端口与 URL

- 启动：`hs /Users/jadenli/CodeSpace/llm-radar.lab/web/knowledge -i index.html -p 8092 -d`
- URL：http://127.0.0.1:8092/
- 实测：`curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8092/` → **200**；`pages/readme.html` 200、`manifest.json` 200
- 浏览器核验：目录页 4 组（📌总览 / 🛠采集管线 / 🖥接口与入口 / ⚙️运维与自愈）+ 12 条条目全部渲染；正文页 `pages/agents.html` H1=协作边界、h2×3，代码块正常
- 未做持久注册（未跑 `hs web add`）：本轮 SOP 未要求，避免在 `hs` 侧留下跨会话条目；需要时补一条即可

## 四、结构差异与偏差

1. **本仓 taxonomy 原缺 `groups[]`**（转交件的 S2 示例只给 `items`）。生成器 `load_taxonomy()` 强制 `item.group ∈ groups[].key`，故补 4 组；组对象字段按 html-gen `knowledge` 契约用 `key/label/icon`（首版写了 `name`，页面渲染出 `undefined` ⇒ 已改 `label` 并重建）。写进交接：**他仓接入时 groups 用 `label` 不是 `name`**。
2. **存量标题硬违规 1 条**：`采集报告与飞书告警`（汉字 9>8）。该 title 被 `config/feature-modules.yaml` 的 `kb.item` 精确引用（M4 判据），改名必须同步改模块表 ⇒ 超出本次 path-scoped 范围，故保留并在此登记。新增的 3 条总览条目均 ≤8 汉字 / ≤24 列（项目说明 8、协作边界 8、功能清单 8）。
3. **存量未收录 1 篇**：`documents/emoji-mapping-v1.0-20260713.md`（warn，非阻断）。转交件 S4 明确「未收录文档是 warn」，本轮不扩目录面。
4. **孤儿门禁口径调整（本仓 pytest）**：`tests/test_knowledge_sources.py::test_no_orphan_tax_entry` 原断言「目录条目必须被模块表引用」，而本轮新增的 README/AGENTS/features 是「读的文档」不是「可敲可点的入口」，不该占模块位（上游模式 A 亦为「择要登记，不判红」）⇒ 该用例对 `group == overview` 增加显式豁免，其余分组仍逐一断言被引用。**这是本轮唯一改到既有测试的地方，请评审侧重看**。
5. **M3 产物一致性在本仓 skipped**：`hm check knowledge` 只委托「目标仓自带 `scripts/hm-docs-site-gen.py`」。按转交件边界「不复制脚本到本仓」，本仓永远 skipped ⇒ 产物一致性只能靠第 2 条命令（生成器 `check --root`）人工/脚本执行。若要把这条并入本仓 CI，需另行裁定（可选：CI 里直接调 HM 单源脚本路径，不改边界）。
6. **站点标题沿用生成器默认**「HM 治理知识库」+ 副标题 `documents + skills-governance · 12 篇 / 4 组`。生成器 `build` 未开标题参数通道，本轮不改他仓脚本；如需本仓品牌名，另派一项加 `--title`。
