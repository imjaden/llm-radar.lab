---
title: LLM-RADAR-CL022 方案 v1.0 — 文档 frontmatter 存量缺键补齐（12 文件 / 39 键 → 0）
topic: llm-radar-doc-frontmatter
type: design
version: 1.0
date: 2026-11-30
author: dev
profile: dev
tags: [llm-radar, governance, frontmatter, quality-gate, design, LLM-RADAR-CL022]
---

# LLM-RADAR-CL022 方案 v1.0 — 文档 frontmatter 存量缺键补齐

> 阶段：方案（本笔只出方案文档 + 步骤 JSON，不改正文、不改源码）。
> 基线 commit：`158b551`（main，工作区 clean）。

## 0. 结论与范围

- 结论：`hm check quality .` 的 Issues=12 全部可由**纯增行**消除 —— 12 份文件各缺 2~4 个必填键，合计 **39 个键**；插入 39 行 frontmatter 后沙箱实测 `Issues: 0`、`rc=0`，且 12 份正文逐字节不变。
- 关键取证修正：CLI 报告只印前 10 条（`quality-check.py:457` 的 `[:10]` 截断），真实是 **12 文件**，被漏报的是 `documents/reviews/` 下两份复盘（CL009 / CL017）。按报告表面行数做方案会漏 2 份。
- 范围：只动 12 份文件的 YAML frontmatter（在既有 `---` 块内**插入新行**，不改写、不重排既有行）。
- 非目标：不动 `documents/archive/**`（豁免面）、不动 `No FM` 的 24 份（门禁不计错）、不动任何正文/源码/测试、不改 `_verify()` 与门禁阈值。

## 1. 现状取证（实测）

### 1.1 门禁基线

```
$ cd /Users/jadenli/CodeSpace/llm-radar.lab && hm check quality .
=== quality 检查: ~/CodeSpace/llm-radar.lab ===

=== Document Frontmatter Validation ===

  ✅  Complete: 29
  ❌  Issues:   12
  🟡  Exempt:   63  (archive/** 存量不追溯: archive/ | FM 缺字段 1 + 无 FM 62)
  ⚪  No FM:    24  (无 frontmatter，仅计数不判错)
  ─── Total:    128
```

判据真源：`~/CodeSpace/hermes-manager/skills-governance/quality-check.py`

- `REQUIRED = ['title', 'topic', 'type', 'version', 'date', 'author']`（`:346`）——**只校验键存在性**，不校验取值/格式/枚举。
- `hm check quality .` 实际执行 `quality-check.py --full --path <repo>/documents`（`scripts/hm-check.py:866-886`），即扫描面就是 `documents/`，rel 路径以 `documents/` 为基准。
- 豁免面：`EXEMPT_PATH_PREFIXES = ('archive/',)`（`:52`）；`No FM` 只计数不判错（`:404` 的 `_count('no_frontmatter')` 落独立桶、不进 `issues`），故修复面**只需这 12 份**。

### 1.2 取证陷阱：报告截断 10 条

`quality-check.py:455-459` 打印明细时写死 `details['missing_fields'][:10]`：

```
── Missing required fields ──
  handbooks/...: missing ...          ← 共 10 行
```

而 `❌ Issues: 12`。差额 2 条不在 stdout 任何位置（`--json` 也只回计数、`details` 为空、`status: error`），必须自行复算。复算结果：

```
$ python3 - <<'PY'   # 逐文件 yaml.safe_load + 6 键差集（基准 documents/，跳过 archive/）
...
Missing files: 12
PY
```

→ 被截断的两条：`reviews/llm-radar-cl009-alert-dispatch-retro-v1.0-20261112.md`、`reviews/llm-radar-cl017-launchd-guard-retro-v1.0-20261112.md`（各缺 topic/type/version/author）。

> 附带事实（不在本笔范围）：`details['missing_fields'][:10]` 的截断本身是门禁可读性缺陷 —— 计数 12 但只解释 10 条，会误导修复者；建议在 hermes-manager 侧单独提笔（本仓不改工具）。

## 2. 12 条缺键清单（文件 → 缺键 → 拟填值）

缺键合计 **39**：topic ×12、version ×12、title ×6（手册族）、type ×5、author ×4。
每个缺键对应 1 行新增，故插入行数亦为 39。

| # | 文件（相对 `documents/`） | 缺键 | 拟填值 |
|:--|:--|:--|:--|
| 1 | `handbooks/llm-radar-agents-guide-details-v1.0-20260916.md` | topic, version | `topic: llm-radar-agents-guide` / `version: 1.0` |
| 2 | `handbooks/llm-radar-cli-governance-handbook-v1.0-20260908.md` | title, topic, version | `title: llm-radar cli-governance handbook v1.0（CLI/工程治理）` / `topic: llm-radar-cli-governance` / `version: 1.0` |
| 3 | `handbooks/llm-radar-collector-pipeline-handbook-v1.0-20260908.md` | title, topic, version | `title: llm-radar collector-pipeline handbook v1.0（采集与数据流）` / `topic: llm-radar-collector-pipeline` / `version: 1.0` |
| 4 | `handbooks/llm-radar-frontend-handbook-v1.0-20260908.md` | title, topic, version | `title: llm-radar frontend handbook v1.0（站点渲染/前端）` / `topic: llm-radar-frontend` / `version: 1.0` |
| 5 | `handbooks/llm-radar-git-sync-handbook-v1.0-20260908.md` | title, topic, version | `title: llm-radar git-sync handbook v1.0（双机同步与自愈）` / `topic: llm-radar-git-sync` / `version: 1.0` |
| 6 | `handbooks/llm-radar-ops-handbook-v1.0-20260908.md` | title, topic, version | `title: llm-radar ops handbook v1.0（部署/cron/探针）` / `topic: llm-radar-ops` / `version: 1.0` |
| 7 | `handbooks/llm-radar-quality-loop-handbook-v1.0-20260908.md` | title, topic, version | `title: llm-radar quality-loop handbook v1.0（质量与流程）` / `topic: llm-radar-quality-loop` / `version: 1.0` |
| 8 | `handoff/crossrepo-llm-radar-staleness-receipt-20261027.md` | topic, type, version | `topic: handoff` / `type: handoff-receipt` / `version: 1.0` |
| 9 | `handoff/handoff-llm-radar.lab-dev.md` | topic, type, version, author | `topic: llm-radar.lab` / `type: handoff` / `version: 1.0` / `author: dev` |
| 10 | `handoff/handoff-llm-radar.lab-review.md` | topic, type, version, author | `topic: llm-radar.lab` / `type: handoff` / `version: 1.0` / `author: review` |
| 11 | `reviews/llm-radar-cl009-alert-dispatch-retro-v1.0-20261112.md` | topic, type, version, author | `topic: llm-radar-alert-dispatch` / `type: review` / `version: 1.0` / `author: ops` |
| 12 | `reviews/llm-radar-cl017-launchd-guard-retro-v1.0-20261112.md` | topic, type, version, author | `topic: llm-radar-launchd-guard` / `type: review` / `version: 1.0` / `author: ops` |

## 3. 补键口径（与仓内既有先例对齐）

| 键 | 取值规则 | 仓内先例 / 依据 |
|:--|:--|:--|
| `title` | 取正文首个 `# ` H1 去掉前缀，**逐字**（含 `v1.0` 尾注与全角括号） | `document-frontmatter.md:163`「版本号保留在标题行」；CL021 方案 `title: … 方案 v1.0 — …` 同为 H1 语义 |
| `topic` | `llm-radar-<主题>`，主题段取文件名中 `-handbook-/-retro-` 之前的主体（kebab-case） | CL018 `llm-radar-entity-space-variant-dedup`、CL021 `llm-radar-chromedriver-drift`：同一 loop 的 design/review topic 同串 |
| `topic`（交接族） | 沿用仓内交接件既有先例：跨 profile 交接用 `llm-radar.lab`，回执族用 `handoff` | `handoff/handoff-llm-radar.lab-ops.md`（`topic: llm-radar.lab` 已完整）、`20261129-to-daily-checker-x-login-check-receipt.md`（`topic: handoff`） |
| `version` | 文件名 `-vX.Y-` 段 → 数值 `1.0`（不加引号，YAML float） | `document-frontmatter.md:67` 示例 `version: 1.0`；10 份完整文档中 9 份为数值型（`1.0`×7、`1.1`×2），字符串型仅 1 份。唯一字符串先例（20261129 回执 `v1.0`）见 Q1 |
| `type`（只补 5 份缺键） | 回执 → `handoff-receipt`；跨 profile 交接 → `handoff`；复盘 → `review` | 回执同族先例（20261129 回执 `type: handoff-receipt`）、交接同族先例（`handoff-llm-radar.lab-ops.md` 的 `type: handoff`）；复盘 = 事后评审记录且落 `reviews/`，`review` 在 `hm-check.py:55` 的 VALID_TYPES 内 |
| `type`（已有值） | **不动**。6 手册 `summary`、details `reference` 保持原值 | `documents/README.md` 明载「手册 frontmatter：… type=summary …」；本笔只补缺不留改值口子 |
| `author`（只补 4 份缺键） | 取该文档所属会话 role：`profile:` 字段优先，无则取该 loop 步骤 JSON 的 `role` | dev/review 交接件各带 `profile: dev` / `profile: review`；CL009/CL017 复盘由 ops 出（`cache/closed-loop/20261112-llm-radar-ops-LLM-RADAR-CL00{9,7}-retro.json`，`operator: ops(hermes-agent)`） |
| 其它既有键 | `date` / `profile` / `tags` / `source` / `loop` / `level` / `status` 等**一律不动、不重排** | 纯增行策略：diff 零删除行，便于 AC 「正文零改动」机械核验 |

失败面提醒：`type` 的 VALID_TYPES（`hm-check.py:55` = handbook/spec/design/review/report/template/summary）只被**文件名**命名检查使用，frontmatter `type` 不做枚举校验；因此 `handoff` / `handoff-receipt` / `reference` 这类域内既有值不阻断门禁 —— 沿用先例优于强行套枚举（见 Q2）。

## 4. 逐文件改动预览（只列 frontmatter 行，39 行新增 / 0 行删除）

插入方式 = **锚点插入**：在全角面 `---` 块内，以既有键行为锚点，在其前/后插入新行，既有行一字不动。

### 4.1 手册族（`handbooks/` ×7）

`llm-radar-agents-guide-details-v1.0-20260916.md`（`title` 已有；`author: ops (llm-radar-ops session)` 原样保留）：

```
+ topic: llm-radar-agents-guide      # 插在 title 行后
+ version: 1.0                       # 插在 type 行后
```

其余 6 份（结构同构，仅 title/topic 值不同；`author: hermes-v0.20.6(2026.8.27)` / `profile: dev` / `type: summary` / `date: 2026-09-08` 原样保留）：

```
+ title: llm-radar <手册名> handbook v1.0（<中文名>）   # 插在 author 行前
+ topic: llm-radar-<手册名>                              # 插在 type 行前
+ version: 1.0                                           # 插在 type 行后
```

### 4.2 交接族（`handoff/` ×3）

`crossrepo-llm-radar-staleness-receipt-20261027.md`（`title`/`author: ops`/`date` 已有）：

```
+ topic: handoff
+ type: handoff-receipt
+ version: 1.0
```

`handoff-llm-radar.lab-dev.md`（另 `source_session` / `profile: dev` 原样保留）：

```
+ topic: llm-radar.lab
+ type: handoff
+ version: 1.0        # 前三行插在 title 行后
+ author: dev         # 插在 date 行后
```

`handoff-llm-radar.lab-review.md`：同上，`author: review`、`profile: review`。

### 4.3 复盘族（`reviews/` ×2，即报告未显示的两条）

`llm-radar-cl009-alert-dispatch-retro-v1.0-20261112.md`（`loop` / `level: L1` 原样保留）：

```
 loop: LLM-RADAR-CL009
 title: 失效静默 → 跃迁式告警（CL009 复盘）
+topic: llm-radar-alert-dispatch
+type: review
+version: 1.0
 date: 2026-11-12
+author: ops
 level: L1
```

`llm-radar-cl017-launchd-guard-retro-v1.0-20261112.md`：同上，`topic: llm-radar-launchd-guard`（`loop: LLM-RADAR-CL017`）。

### 4.4 改后 frontmatter 全貌（校验用）

手册（以 ops 为例）：`title` → `author: hermes-v0.20.6(2026.8.27)` → `profile: dev` → `topic: llm-radar-ops` → `type: summary` → `version: 1.0` → `date: 2026-09-08`。
details：`title` → `topic: llm-radar-agents-guide` → `author: ops (llm-radar-ops session)` → `profile: ops` → `type: reference` → `version: 1.0` → `date` → `source` → `tags`。
复盘（以 CL009 为例）：`loop` → `title` → `topic` → `type: review` → `version: 1.0` → `date` → `author: ops` → `level`。

## 5. 沙箱 dry-run 实测（本方案已在副本上跑通）

沙箱：`cp -a documents /Users/jadenli/.hermes/profiles/dev/cache/scratch/cl022/sandbox/documents`（**未触碰工作区**），脚本 `…/cl022/apply_dryrun.py` 按 §4 锚点插入 12 份。

```
=== Document Frontmatter Validation ===

  ✅  Complete: 41          (29 + 12)
  ❌  Issues:   0           (12 → 0)
  🟡  Exempt:   63
  ⚪  No FM:    24
  ─── Total:    128
rc= 0
```

逐文件断言（12/12 通过）：

```
<rel>: body_same=True yaml_ok=True added=N -> [新增行]
```

- `body_same=True`：剥离 frontmatter 后正文 sha 与原文件一致（零正文改动，实测非推断）。
- `yaml_ok=True`：`yaml.safe_load` 通过且 6 个必填键齐全。
- `added` 计数合计 39，无删除行。
- 每份仅 3~5 行 `@@ -N,0 +M @@` 纯插入 hunk，全部落在 frontmatter 内（最后一处 hunk 行号 < 闭合 `---` 行号）。

## 6. 风险与回滚

| 编号 | 风险 | 处置 |
|:--|:--|:--|
| R1 | 门禁语义漂移 | 无：`quality-check` 只判键存在性（`:419`），补 presence 不改任何判据 |
| R2 | 文档被索引/看板上收 | 无：`docs-index` 入口 ③ 不收 `handbooks/` `reviews/` `handoff/`（目录剪枝），入口 ① 只收根级 `documents/*.md`，入口 ② `solutions/` 只收 `type ∈ {design,spec}`；本笔 12 份全不入选 |
| R3 | YAML 解析失败 | 新增值为中文/全角括号/斜杠，无 `: ` 与 ` #` 冲突；沙箱 12/12 `safe_load` 通过。`archive/handoff-llm-radar.jaden.tech-review.md` 的既有 parse error 在豁免面，不属本笔 |
| R4 | 误伤正文 | 纯插入策略 + §7 两条机械核验（零删除行 + 正文 sha 相同）任一不过即 `git checkout -- documents/` 回退 |
| R5 | 回滚方式 | 未提交：`git checkout -- documents/`；已提交：`git revert <commit>`（无附属产物、无数据文件，回滚干净） |
| R6 | 命名检查新增告警 | `hm check naming .` 对本笔方案文档的 date-first 文件名会给 `⚠️ 非标准命名`（非阻断，`✅ 命名规范检查通过` 仍成立），见 Q3；12 份被修文档本身已含 `-vX.Y-` 且命名不变 |
| R7 | 其它 profile 只读面 | 不涉及：只改本仓 `documents/` 12 份 frontmatter |

正文零改动的机械验证（实施阶段必跑）：

```
# ① 零删除行
git diff -U0 -- documents | grep -cE '^-[^-]'        # 期望 0

# ② 正文逐字节相同（按首处 '\n---\n' 切 frontmatter）
python3 - <<'PY'
import subprocess
files = subprocess.run(['git','diff','--name-only','--','documents'],
                       capture_output=True, text=True).stdout.split()
for f in files:
    old = subprocess.run(['git','show',f'HEAD:{f}'], capture_output=True).stdout
    new = open(f,'rb').read()
    assert old.split(b'\n---\n',1)[1] == new.split(b'\n---\n',1)[1], f
print('bodies identical:', len(files))      # 期望 12
PY
```

## 7. 验收命令 + 期望输出

| # | 命令 | 期望 |
|:--|:--|:--|
| AC1 | `hm check quality . \| grep Issues` | `  ❌  Issues:   0` |
| AC2 | `hm check quality . >/dev/null; echo rc=$?` | `rc=0` |
| AC3 | `hm check quality . \| grep Complete` | `  ✅  Complete: 41` |
| AC4 | `git diff --stat -- documents` | `12 files changed, 39 insertions(+), 0 deletions(-)` |
| AC5 | §6 核验 ① | `0` |
| AC6 | §6 核验 ② | `bodies identical: 12` |

AC1 备注：Issues 行**始终打印**（`report_full` 无条件下发），故 grep 恒有一行；判据是计数为 `0` 且 AC2 的 `rc=0`（counts 为 0 时 `quality-check.py` 退出 0）。

## 8. 实施清单（下一阶段照此执行）

1. 逐文件读取（12 份，一次一批），确认真值仍是 §2/§4 的锚点结构（HEAD 未漂移）。
2. 按 §4 锚点插入 39 行；插入后立即 `yaml.safe_load` + 6 键断言（任一失败即停，不落盘）。
3. 跑 AC1~AC6 六条，全绿后再提交。
4. 提交：**只** `git add` 12 份被修文档（禁 `git add -A`）；subject `docs@llm-radar: 补齐文档 frontmatter 存量缺键（12 文件 39 键，LLM-RADAR-CL022）`。
5. 步骤 JSON 落 `cache/closed-loop/20261130-llm-radar-dev-LLM-RADAR-CL022-design.json`（`cache/` 在 `.gitignore:15` ⇒ 不入库，见 Q4）。
6. 不改工具、不改测试：仓内无任何测试读取这 12 份 frontmatter（`grep -rn "handbooks\|handoff-llm-radar" tests/*.py` 零命中），故无回归面；如需回归确认可跑 `python3 -m pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q`（与本笔无交集，非必需）。

## 9. 假设与待决

- **假设 A1**：`version` 统一取数值 `1.0`（而非字符串 `v1.0`）—— 采多数先例（9/10）+ 规范 §3 示例。若评审要求逐族照抄先例，则第 8 条回执改 `v1.0`（1 行改动，不影响 AC）。
- **假设 A2**：复盘 `type` 取 `review`（备选 `report`）。取 `review` 理由：复盘=事后评审记录，落 `reviews/`，与 CL018/CL021 评审件同目录同 type。
- **假设 A3**：details 手册 `type: reference` 保持不动（`reference` 不在 VALID_TYPES 内，但 frontmatter type 不做枚举校验，且改值超出「补缺键」范围）。
- **Q1（待评审确认）**：`version` 数值 vs 字符串 —— 建议按 A1。
- **Q2（待评审确认）**：交接/回执族的 `type` 用域内先例（`handoff` / `handoff-receipt`）而非枚举内的 `report` —— 建议沿用先例（仓内已有完整件按此通过门禁）。
- **Q3（待评审确认，低）**：本方案文件名遵循派发模板 `documents/solutions/<YYYYMMDD>-…-design-v1.0.md`（date 前缀），与仓内 `{topic}-{type}-v{major}.{minor}-{yyyymmdd}.md` 先例（date 后缀）不一致，`hm check naming` 会给 ⚠️（非阻断）。建议：本批保留派发路径（对齐派发单），若评审偏好仓内先例，实施阶段 `git mv` 一次即可。
- **Q4（已知，非待决）**：步骤 JSON 位于 gitignored `cache/closed-loop/`，与 CL021 先例一致（该目录 `git ls-files` 为空）⇒ 入库范围实为「方案文档 1 份」；步骤 JSON 仅作本地 evidence。不 `-f` 强加，避免与仓 `.gitignore` 策略冲突。

## 10. 参考

- 判据：`~/CodeSpace/hermes-manager/skills-governance/quality-check.py`（`:52` 豁免前缀、`:346` REQUIRED、:419` 缺键判定、`:457` 明细截断 10 条）
- 派发：`~/CodeSpace/hermes-manager/skills-governance/scripts/hm-check.py`（`:866` `check_quality`、`:55` VALID_TYPES）
- 元信息规范：`~/CodeSpace/hermes-manager/skills-governance/document-frontmatter.md`（§3 必填 6 键、§8 版本号保留在标题行）
- 仓内完整先例：`documents/solutions/llm-radar-cl021-chromedriver-drift-design-v1.0-20261129.md`、`documents/reviews/llm-radar-cl021-chromedriver-drift-review-v1.0-20261130.md`、`documents/handoff/handoff-llm-radar.lab-ops.md`、`documents/handoff/20261129-to-daily-checker-x-login-check-receipt.md`
- 沙箱复现：`~/.hermes/profiles/dev/cache/scratch/cl022/apply_dryrun.py`（+ `sandbox/documents`）
