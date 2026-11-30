---
title: LLM-RADAR-CL022 设计评审（方案 v1.0 → CONDITIONAL PASS 86/B）
topic: llm-radar-doc-frontmatter
type: review
version: 1.0
date: 2026-11-30
author: ops
profile: ops
loop: LLM-RADAR-CL022
reviewed: documents/solutions/20261130-llm-radar-cl022-frontmatter-backfill-design-v1.0.md
reviewed_commit: 61f1263
tags: [llm-radar, frontmatter, quality-gate, design-review, LLM-RADAR-CL022]
---

# CL022 设计评审 · 方案 v1.0

`[LLM-RADAR-CL022] [2/6] 设计评审（review, ops）@ 2026-11-30 19:2x CST`

## 0. 判定

**CONDITIONAL PASS · 86/100（B）** —— 取证扎实、口径对齐先例、沙箱已跑通；可进 [3/6]，但 **DR-1 必须改**：AC1/AC3/AC4 里写死的计数**在提笔时就已经失效**（现场已漂移），照抄会得到「做完仍红」的假失败。

| 维度 | 分 | 依据 |
|:--|:--:|:--|
| 现状取证（12 文件 / 39 键） | 25/25 | 我独立复算：**12 文件、39 键，逐文件缺键集合与方案 §2 完全一致** |
| 补键口径（与先例对齐） | 22/25 | `type` 域内取值沿用先例这一条已被实证（见 §2）；`version` 数值 vs 字符串记风险 |
| 验收可执行性 | 15/20 | AC1/AC3/AC4 硬编码计数（DR-1） |
| 风险与回滚 | 17/20 | 纯插入 + 正文 sha 核验设计得好；`git mv` 决策（Q3）建议明确 |
| 文档精度 | 7/10 | 沙箱数字与声明一致；但基线易漂未自我防护 |

## 1. DR-1（P1）AC 里的硬编码计数已失效

方案写 `Complete: 29 / Total: 128`，AC3 期望术后 `Complete: 41`。**现场现在是 32 / 131**（方案落盘后又有 3 份带完整 frontmatter 的文档入库），所以术后应为 **44**，不是 41。

同一问题在 AC4：`12 files changed, 39 insertions(+)` 依赖「此刻起 12 份未被别线改动」，任何新增/改写都会让这条断言变假。

**修**（三条一起）：
1. AC3 改成**增量口径**：`Complete(after) - Complete(before) == 缺键文件数`（现场取 before），不再写死 41；
2. AC1 保留 `Issues: 0`（这条与基线无关，安全）；
3. AC4 的 `12 files / 39 insertions` 改为「实施时现场复算的 N 文件 / M 键」，并保留「0 deletions」这条不变量（它才是真正要守的东西）。

## 2. 复核成立的结论（本轮独立复算，不是复述）

| 方案主张 | 复核 |
|:--|:--|
| 缺键 = 12 文件 / 39 键 | ✅ 我用 yaml.safe_load 按 `documents/` 递归复算（跳过 `archive/`）：**12 / 39**，逐文件缺键集合与 §2 表一字不差 |
| 报告只印前 10 条，漏报 2 份 | ✅ 门禁输出确实只列 10 行；我复算出的第 11、12 份正是 `reviews/llm-radar-cl009…` 与 `reviews/llm-radar-cl017…`（CLI 未显示） |
| `type: handoff` 这类域内值不被门禁判错（Q2 前提） | ✅ 仓内既有 `documents/handoff/handoff-llm-radar.lab-ops.md` 的 `type: handoff` 未被计入 issues（当前 12 条 issues 全是缺键，不含 type 枚举类） |
| 门禁只查键存在性、不校验取值 | ✅ 12 条 issues 的成因全是「missing <key>」，没有一条是取值/格式问题 |
| 纯增行可清零 | ⏳ 方案沙箱已跑通（41/0）；我未复跑其沙箱（属实施阶段动作） |

## 3. 其余待确认（不阻断）

- **DR-2（P2）`version` 数值 vs 字符串**：仓内 9/10 为数值 `1.0`，按 A1 取值不影响门禁（只查存在性）。风险点仅在于将来若有脚本按字符串比较。**建议维持 A1**，并在实施笔说明一句「数值型，按仓内多数先例」。
- **DR-3（P2）文件名口径（Q3）**：本笔方案用 `YYYYMMDD-…-design-v1.0.md`（date 前缀），仓内先例是 `{topic}-{type}-v{major}.{minor}-{yyyymmdd}.md`（date 后缀）。`hm check naming` 只给 ⚠️ 不阻断，但**每份新文档都会多一条告警噪声**。**建议实施阶段一次 `git mv` 到仓内先例**（改名成本 1 行，收益是 naming 面干净）；若坚持对齐派发模板，请在实施笔里写明「已知 ⚠️」。
- **DR-4（P2）Q4 的步骤 JSON 不入库**：与 CL021 先例一致（`cache/` gitignored），无异议。
- **OBS-1**：门禁 `details[:10]` 截断是工具侧可读性缺陷 → 已转交（另附 prompt），本仓不修。

## 4. 实施提醒（[3/6] 照此执行）

1. 动手前**现场复算**缺键集合（`yaml.safe_load` 逐文件），与 §2 清单比对；有差异以现场为准。
2. 纯插入 39 行，`git diff -U0 -- documents | grep -cE '^-[^-]'` 必须为 0。
3. 正文 sha 不变核验（方案 §6 脚本）12/12 通过。
4. AC1（Issues 0）+ 增量 Complete + rc=0 三条同时绿才提交。
5. 提交只 add 那 12 份，subject 带 `(LLM-RADAR-CL022)`。

## 5. 复跑清单

```bash
cd ~/CodeSpace/llm-radar.lab
hm check quality . | grep -E "Complete|Issues|Total"      # 现场基线（写作时 32 / 12 / 131）
python3 - <<'PY'                                          # 独立复算缺键（12 文件 39 键）
import pathlib, re, yaml
REQ=['title','topic','type','version','date','author']; root=pathlib.Path('documents'); n=0; tot=0
for p in sorted(root.rglob('*.md')):
    rel=p.relative_to(root).as_posix()
    if rel.startswith('archive/'): continue
    m=re.match(r'^---\n(.*?)\n---\n', p.read_text(encoding='utf-8', errors='replace'), re.S)
    if not m: continue
    fm=yaml.safe_load(m.group(1)) or {}
    miss=[k for k in REQ if k not in fm]
    if miss: n+=1; tot+=len(miss); print(rel, miss)
print('files', n, 'keys', tot)
PY
grep -m1 "^type:" documents/handoff/handoff-llm-radar.lab-ops.md   # 域内 type 先例（未被判错）
```
