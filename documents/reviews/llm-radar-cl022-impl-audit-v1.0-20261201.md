---
title: LLM-RADAR-CL022 [5/6] 实现审计 — 文档 frontmatter 存量缺键补齐（实现 vs 方案 v1.0 + 评审 DR-1~4）
topic: llm-radar-doc-frontmatter
type: review
version: 1.0
date: 2026-12-01
author: review
profile: review
loop: LLM-RADAR-CL022
impl_commit: e427f10
design: documents/solutions/20261130-llm-radar-cl022-frontmatter-backfill-design-v1.0.md
review: documents/reviews/llm-radar-cl022-frontmatter-review-v1.0-20261130.md
ops_check: documents/reports/llm-radar-cl022-ops-check-20261130.md
audited_head: 020f5da
tags: [llm-radar, frontmatter, impl-audit, LLM-RADAR-CL022]
---

# CL022 [5/6] 实现审计

`[LLM-RADAR-CL022] [5/6] 实现审计（review）@ 2026-12-01 16:2x CST`

判定：**PASS（96/100）** —— 实施笔 `e427f10` 与方案 §2 表**逐字一致**（12 文件 / 39 键，0 删除行），正文 12/12 逐字节不变，门禁 `Issues: 0` / `rc=0`；评审 DR-1 的**增量口径**已落地（增量 +12，不写死 41）。2 处**已声明偏差**（§4）与 3 处观察（§5）均不阻断。

| 维度 | 分 | 依据 |
|:--|:--:|:--|
| 实现 ↔ 方案 §2/§4 一致性 | 25/25 | 39 行取值逐字比对，12/12 命中；既有键零删改、零重复键 |
| 不变量（正文零改动 / 零删除） | 20/20 | 我独立按首处 `\n---\n` 切分比对：`body_same=12/12`；`git show` 删除行 0 |
| 验收判据可执行性（DR-1） | 20/20 | 增量口径复跑 +12；before 树经 `git archive` 导出复算，未 checkout |
| 范围与副作用 | 18/20 | 仅 12 份 `documents/` md；`type: handoff` 的下游消费者已实测无（§6） |
| 评审建议落地（DR-2/DR-3） | 8/10 | DR-2 的「实施笔说明一句」、DR-3 的改名/标注均未执行（P3，非阻断） |
| 元信息规范面完整性 | 5/5 | 本笔口径即门禁六键；规范面残留（`tags`）已在 §5 记明 |

## 1. 审计环境与锚点

```
$ git rev-parse HEAD                       # 020f5da（4 笔 auto-push 数据笔 + TODO-handoff 入口页更新在其后）
$ git rev-parse e427f10^                   # f53b9cc（方案 §1 基线 158b551 的下游）
$ git status --short                       # 空
$ git rev-list --count origin/main..HEAD   # 0（审计前后均 0）
$ git diff --stat e427f10..HEAD -- documents/handbooks documents/handoff documents/reviews
                                           # 空 ⇒ 12 份自实施后零漂移
$ git show --name-status e427f10           # 仅 12 份 M，无新增/删除/改名，无模式变更
$ git diff --stat 61f1263..HEAD -- documents/solutions/...cl022...design-v1.0.md   # 空 ⇒ 方案文档未被改口
```

链序核对：`61f1263`（方案）→ `bfac5a7`（设计评审）→ `e427f10`（实施）→ `40c33ad`（ops 核查），四段祖先关系均成立。`e427f10` 之后仅 `1310275`（根 `TODO-handoff.md`，不在 `documents/` 扫描面）与数据自动笔，未触碰被审面。

## 2. 方案 §2 表 → 实现落点（逐文件，独立复算）

39 行拆分（`git show e427f10 -- documents` 机械计数）与我独立解析的键差集一致：

```
12 version / 12 topic / 6 title / 5 type / 4 author  = 39 added, 0 deleted
```

| # | 文件（`documents/` 相对路径） | 方案缺键 | 实增键 | 取值 | 判 |
|:--|:--|:--|:--|:--|:--:|
| 1 | `handbooks/llm-radar-agents-guide-details-v1.0-20260916.md` | topic,version | topic,version | `llm-radar-agents-guide` / `1.0` | ✅ |
| 2-7 | `handbooks/llm-radar-{cli-governance,collector-pipeline,frontend,git-sync,ops,quality-loop}-handbook-v1.0-20260908.md` | title,topic,version | 同 | 逐字同 §2 表，6 条 `title` 与各自 H1 **逐字相等**（6/6） | ✅ |
| 8 | `handoff/crossrepo-llm-radar-staleness-receipt-20261027.md` | topic,type,version | 同 | `handoff` / `handoff-receipt` / `1.0` | ✅ |
| 9-10 | `handoff/handoff-llm-radar.lab-{dev,review}.md` | topic,type,version,author | 同 | `llm-radar.lab` / `handoff` / `1.0` / `dev`·`review` | ✅ |
| 11-12 | `reviews/llm-radar-cl{009,017}-…-retro-v1.0-20261112.md` | topic,type,version,author | 同 | `llm-radar-alert-dispatch`·`llm-radar-launchd-guard` / `review` / `1.0` / `ops` | ✅ |

机械不变量（我自己的脚本，不复用门禁代码）：

- 既有键 `removed=[] / changed=[]`（12/12）⇒ 纯增行，无改值;
- 新 frontmatter 文本无重复键（`dups=[]`，12/12）;
- 每份 `net_lines` = 2/3/4，合计 39；插入位置全部在闭合 `---` 之前（由「键差集只在 FM + 正文 sha 相同」双向锁死，非目测）。

锚点位置与方案 §4.4 声明一致（手册 `title→author→profile→topic→type→version→date`；details 加 `topic` 于 title 后、`version` 于 type 后；复盘 `loop→title→topic→type→version→date→author→level`）。

## 3. 验收判据独立复跑（AC1~AC6）

before 树用 `git archive e427f10^ documents | tar -x -C <scratch>` 导出（**未触碰工作区**）。

| # | 命令 | 期望 | 实测 |
|:--|:--|:--|:--|
| AC1 | `hm check quality . \| grep Issues` | `Issues: 0` | `❌  Issues:   0` ✅ |
| AC2 | `hm check quality . >/dev/null; echo rc=$?` | `rc=0` | `rc=0` ✅ |
| AC3 | 门禁增量口径 | `+12` | before `33/12/132` → impl `45/0/132`，`DELTA=+12` ✅ |
| AC3' | 独立 yaml 复算（非 archive，FM 件） | 12 文件 / 39 键 → 0 | before `ok14/miss12/keys39` → impl `ok26/miss0/keys0`，Δ=12 ✅ |
| AC4 | `git show --numstat e427f10` | 12 文件 / 39 插入 / 0 删除 | `12 files, 39 insertions(+), 0 deletions` ✅ |
| AC5 | 正文逐字节比对（首处 `\n---\n` 切分） | `bodies identical: 12` | `12/12 True` ✅ |
| AC6 | 12 份 `yaml.safe_load` + 6 必填键 | 12/12 | `12/12`，且门禁 `Complete` 交叉印证 ✅ |

现场基线漂移（如实记账，不是回归）：审计时 HEAD 为 `020f5da`，门禁读 `Complete 46 / Issues 0 / Total 133`。相对 impl 时 `45/132` 的 **+1 是 ops 核查报告自身入库**（`40c33ad` 的 `documents/reports/llm-radar-cl022-ops-check-20261130.md` 自带完整 frontmatter），与 ops 报告 §3 观察 3 的预告一致；`1310275` 改的 `TODO-handoff.md` 在仓根、不在 `documents/` 扫描面。

## 4. 评审 DR 条目落地核对

| 编号 | 要求 | 落地 | 判 |
|:--|:--|:--|:--|
| DR-1（P1） | AC 改增量口径，不写死 41/12files | ops 核查按 before 树复算增量，报告明确引用 DR-1；本轮我以 `git archive` 独立复现 `+12` | ✅ |
| DR-2（P2） | `version` 维持数值 `1.0`，并在**实施笔说明一句** | 取值 ✅（12 处数值 `1.0`）；**说明未写** —— `e427f10` 无 commit body | ⚠️ D1 |
| DR-3（P2） | 实施阶段 `git mv` 方案文档到仓内先例命名，或写明「已知 ⚠️」 | **均未执行**；方案文档仍为 date 前缀 `20261130-…-design-v1.0.md`，`hm check naming` 给 1 条 ⚠️ | ⚠️ D2 |
| DR-4（P2） | 步骤 JSON 不入库 | `git ls-files cache/` = 0；`git check-ignore` 命中 `.gitignore:15 cache/` | ✅ |

D1/D2 判定：**接受，不阻断**。D1 的实质承诺（数值取值）已达成，缺的是一句可读性说明；D2 属 P2 建议，且**本笔自身零新增文件 ⇒ 零新增 naming 噪声**——本 loop 三份新文档（[1/6] 方案、[4/6] ops 核查、本审计报告）各带 1 条 ⚠️，与 CL021 的 `impl-audit`/`ops-check` 同类报告形态一致（既有 2 条），`hm check naming` 总判仍 `✅ 命名规范检查通过`。二者记入 §7 后续项，不进返工。

## 5. 观察（不进返工）

- **O1（P3）规范面残留：`tags`**。`document-frontmatter.md` §3 要求 `tags` 至少 2 个，而门禁 `REQUIRED` 只查 6 键（`quality-check.py:346`）。实测 12 份里 **11 份仍无 `tags`**（仅 details 有 4 个）⇒ 本笔口径「门禁清零」达成，但元信息规范面未随同补齐。建议后续单笔补 tags，或显式裁定「门禁六键即仓内规范口径」。
- **O2（P3）`author` 风格两套**。旧手册为 `hermes-v0.20.6(2026.8.27)`（符合规范 §3「agent 名 + 版本 + 日期」），新增 4 处为角色名 `dev`/`review`/`ops`（设计 §3 明确按 role 取值、评审接受、仓内有 `author: ops` 先例）。属已裁定的口径不统一，记录备查。
- **O3（P3）存量 `title` ≠ H1 共 6 份**：details、crossrepo 回执、2 份 handoff、2 份复盘 —— 这些 `title` 均**先于本笔存在**，本笔未改（机械核对 `changed=[]`）。规范 §8「标题行与 frontmatter 一致」的存量偏差仍在，范围外。
- **O4（过程）`dev-impl` 步骤 JSON 带 `"clobbered": true`**：该步记录曾被并发写覆盖。内容与 `e427f10` 一致（commit 字段、role=dev），不影响结论，仅提示同一 loop 有多会话/多 profile 并发落盘。
- **O5（工具）门禁明细截断**：`quality-check.py:457` 只印前 10 条，本笔真实 12 条。评审 OBS-1 已转交 hermes-manager；本笔的修复者**未**被截断误导（12/12 全修，含 CLI 未显示的两份复盘）。

## 6. 安全面（本笔新增/变更攻击面）

| # | 面 | 结论 | 证据 |
|:--|:--|:--|:--|
| S-1 | 🟢 YAML 注入 / 解析 | 无新增面 | 只追加标量（中文/全角括号/斜杠），无 `!!` tag、无 `: ` 或 ` #` 冲突、无重复键；12/12 `safe_load` 通过 |
| S-2 | 🟢 敏感信息 | 无 | 新增值仅 topic/title/type/version/author（角色名），无 token/路径/凭据 |
| S-3 | 🟢 传播面（清单/门户/发布） | 12 份均不入选 | `hm-docs-index.py:43` 的 `EXCLUDED_DIRS` 含 `handoff`/`reviews`；`handbooks/` 由入口 ③「非根、非 solutions 顶层 ⇒ 非候选」剪枝（`:178-208`）；本仓亦未接入 docs-index（`hm check all` 报「未接入」） |
| S-4 | 🟢 行为副作用（`type: handoff`） | 本仓无消费者 | 若按 `lib_handoff` 口径，`type: handoff` 会让 `hm-handoff-docs.classify` 归 `session`（`:141`）；但该脚本 `ROOT` 固定为 hermes-manager（`:35-38`），实跑列出的件均不在本仓 ⇒ 本仓 `documents/handoff/*` 不被对账，新增 `type` 不改变任何统计 |
| S-5 | 🟢 门禁语义 | 不因取值放宽 | 判据只查键存在性（`quality-check.py:346/419`），无枚举/取值校验 ⇒ `handoff`/`handoff-receipt`/`reference` 不阻断（与评审 §2 复核一致） |
| S-6 | 🟢 提示词注入 / 供应链 | 无新增 | 被改面是 inert 元数据，无指令、无脚本、无依赖变更 |

无 🔴/🟡 安全发现。

## 7. 后续（不阻断本笔）

1. `tags` 补齐（O1）：11 份文件，建议并入下次 frontmatter 批次，**不要**与本笔混提。
2. 命名（D2/DR-3）：方案文档 date 前缀；若采纳评审建议可单笔 `git mv`，或维持派发路径并接受 1 条 ⚠️。
3. 门禁明细截断（O5）：已转交 hermes-manager，本仓不动工具。

## 8. 判定

```
LLM-RADAR-CL022 impl-audit = PASS (96/100)
  实现与方案逐条一致 · 不变量全绿 · 范围零外溢 · 安全面无新增攻击面
  2 处已声明偏差（P3）+ 3 处观察，均不进返工
```

复跑清单（本审计全部只读，未 push、未改数据）：

```bash
cd ~/CodeSpace/llm-radar.lab
hm check quality . | grep -E "Complete|Issues|Total"          # 46 / 0 / 133
hm check quality . >/dev/null; echo rc=$?                     # rc=0
git show --numstat e427f10 --format="" -- documents           # 12 文件 39/0
git show e427f10 --format="" -- documents | grep -cE '^\+[^+]'  # 39
git show e427f10 --format="" -- documents | grep -cE '^-[^-]'   # 0
```
