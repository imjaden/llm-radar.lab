# LLM Radar — review-log

> 作用: review运行日志。由 review profile 在审查后 append。
>
> 文件命名: 固定为 `review-log.md`，放项目根目录。
> 适用: 风格 B 文件（无版本号，持续 append），不可删除历史条目。

## 2026-08-10 — 治理规范审查 (5 commits)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 5 个未 push commit — d0aee7f, 2652160, a0fcc67, b3ce8de, 7ab70b7
- **Tracking**: 无安全发现 (纯治理审查)
- **状态**: ⏳ CONDITIONAL PASS — 80/100 (B)
- **报告**: documents/reviews/llm-radar-governance-review-v1.0-20260810.md
- **实现 prompt**: ⬜ 无需生成 (非 PASS)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| C-1 | 🟡 | b3ce8de `chore@project:` type 不在项目既定类型集 | Open |
| N-1 | 🟡 | features.md 前导 YAML 缺 type/version/date/author/tags | Open |
| N-2 | 🟡 | review-log.md 模板未定制 (本条为首个实际条目) | Fixed |
| A-1 | 🟡 | review-log 0 条目 vs .review-level.yaml 4 条目 gap | Open |

### 历史条目说明

.review-level.yaml 中有 4 条 review_history (2026-07-11 ~ 2026-07-13)，对应 LR-SEC-001 ~ LR-SEC-010。此 review-log.md 由 7ab70b7 初始化，历史条目未回填。详见 .review-level.yaml。

---

## 2026-08-10 — 治理规范审查 (2 commits)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 2 个未 push commit — 0058fcb, 63de4b3
- **Tracking**: 无安全发现 (纯治理审查)
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-governance-review-v1.1-20260810.md
- **实现 prompt**: ✅ 已生成

### 发现摘要

无发现 — 2 个 commit 全部合规。data 管线刷新 + model 切换 fix。

### 实现 prompt

────────────────────────────────────────
  实现 prompt — review 待修正项 (v1.0)
────────────────────────────────────────

对 llm-radar 项目 ~/CodeSpace/llm-radar.jaden.tech 修正 v1.0 审查的 4 项待修正。

聚焦文件: v1.0 审查报告 (documents/reviews/llm-radar-governance-review-v1.0-20260810.md)

核心变更:
  1. b3ce8de `chore@project:` → `feat@project:` 或在 .review-level.yaml 添加 commit_types
  2. features.md 前导 YAML 补全 type/version/date/author/tags
  3. review-log.md 模板已定制（本条标记为 Fixed）
  4. review-log.md 回填 4 条历史条目或标注 "pre-template reviews"

实现文件:
  - features.md (补全前导 YAML)
  - .review-level.yaml (添加 commit_types enum 或修正 b3ce8de type)
  - review-log.md (回填历史条目)

参考:
  - 审查: documents/reviews/llm-radar-governance-review-v1.0-20260810.md
  - 审查: documents/reviews/llm-radar-governance-review-v1.1-20260810.md

产出:
  1. 按治理规范 commit规范提交
  2. 修正后通知 review profile 复查

---

## 2026-08-12 — git flow fix 设计评审 v1.1

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计文档 v1.1 + 2 个 commit — db8d792 (v1.0), 5254ea4 (v1.1)
- **Tracking**: REA-1, RIG-1, RIG-2, RIG-3
- **状态**: ✅ RESOLVED — 见 2026-08-12 re-review v1.2 (PASS 100/100)
- **报告**: documents/reviews/llm-radar-git-flow-fix-review-v1.0-20260812.md
- **实现 prompt**: ✅ 已生成 (v1.2 PASS)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-1 | 🟡 | D1 时序依赖 "本地优先→auto-push 收敛" 未显式标注 | ✅ Fixed (v1.2) |
| RIG-1 | 🟡 | checkout --theirs 对 untracked 文件未覆盖 | ✅ Fixed (v1.2) |
| RIG-2 | 🟡 | fetch 失败场景未覆盖 | ✅ Fixed (v1.2) |
| RIG-3 | 🟡 | 写盘函数调用时序未在文档中显式标注 | ✅ Fixed (v1.2) |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 根因链完整, 方案对比充分, 确认项集成到位 |
| 严格性 | 🟡 | 3 个边界/时序遗漏 |
| 安全性 | 🟢 | subprocess list-form, force-with-lease, 0 注入面 |

---

## 2026-08-12 — git flow fix 设计复审 v1.2

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计文档 v1.2 + 1 个 commit — 117e382 (修复 v1.1 4 项 🟡)
- **Tracking**: REA-1/RIG-1/RIG-2/RIG-3 ✅ all fixed; O-1 🟢 (optional)
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-git-flow-fix-rereview-v1.2-20260812.md
- **实现 prompt**: ✅ 已生成

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-1 | 🟡 | D1 时序标注 | ✅ Fixed — §D1 要点 + 底部调用顺序图 |
| RIG-1 | 🟡 | checkout --theirs untracked | ✅ Fixed — git ls-files 分叉 + os.remove |
| RIG-2 | 🟡 | fetch 失败 | ✅ Fixed — D1 步骤 1 新增 fetch 失败→warning |
| RIG-3 | 🟡 | 写盘时序 | ✅ Fixed — 底部 run() 调用顺序图 |
| O-1 | 🟢 | os.remove 原子性 | 建议实施时用 tempfile + rename |

---

## 2026-08-13 — git flow fix 实现审计 v1.0

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 实现 commit cb82792 + 实现报告 1464f80 + data 5e95ebd
- **Tracking**: 无安全发现; 2 🟢 (test_timestamp 日期 / handbook type enum)
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-git-flow-fix-impl-audit-v1.0-20260813.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| D1 | ✅ | _sync_remote fetch+ff-only+分叉本地优先 | Verified |
| D2 | ✅ | _push_with_recovery rejected→rebase→force-lease→dead-letter | Verified |
| D3 | ✅ | _clean_conflict_file tracked/untracked 分叉 | Verified (test 覆盖) |
| D4 | ✅ | CRON_SCHEDULE Darwin 每小时 / Linux 7/14/21 | Verified |
| O-2 | 🟢 | test_timestamp.py 硬编码日期 (pre-existing) | Non-blocking |
| O-3 | 🟢 | handbook §2 type enum 缺 impl | Non-blocking |

### 测试

12/12 gitflow 单测 ✅; 全量 86 passed / 2 failed (pre-existing, 与本改动无关)

---

## 2026-08-13 — health probe 设计评审 v1.1

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计文档 v1.1 + 2 个 commit — 203c62a (v1.0), b6d7335 (v1.1)
- **Tracking**: REA-1, REA-2, RIG-1, RIG-2
- **状态**: ✅ RESOLVED — 见 2026-08-13 re-review v1.2 (PASS 100/100)
- **报告**: documents/reviews/llm-radar-health-probe-review-v1.0-20260813.md
- **实现 prompt**: ✅ 已生成 (v1.2 PASS)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-1 | 🟡 | B1 脚本路径 (~/.hermes) 与 C2 确认 (项目 scripts/) 矛盾 | ✅ Fixed (v1.2) |
| REA-2 | 🟡 | status==success 混入质量门禁语义 (待确认) | ✅ Fixed (v1.2) |
| RIG-1 | 🟡 | last_run_at 无时区后缀, 新鲜度计算歧义 | ✅ Fixed (v1.2) |
| RIG-2 | 🟡 | 探针 fetch 无 cache-busting, CDN 陈旧副本未覆盖 | ✅ Fixed (v1.2) |

### 数据验证要点

- 字段名 last_run_at/last_run_status/last_news_date 与 collector `_write_timestamp` schema 一致 ✅
- 线上实测 last_run_at=2026-07-13 (30 天陈旧), 探针需求真实存在
- last_run_at 为 `datetime.now().isoformat()` 无时区 — RIG-1 根因

---

## 2026-08-13 — health probe 设计复审 v1.2

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计文档 v1.2 + 1 个 commit — 81ddac2 (修复 v1.1 4 项 🟡)
- **Tracking**: REA-1/REA-2/RIG-1/RIG-2 ✅ all fixed; O-1/O-2 🟢 (optional)
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-health-probe-rereview-v1.2-20260813.md
- **实现 prompt**: ✅ 已生成

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-1 | 🟡 | 脚本路径统一 scripts/ | ✅ Fixed — 0 残留 ~/.hermes |
| REA-2 | 🟡 | 告警语义分离 | ✅ Fixed — 新鲜度 exit1 / 质量 exit0 |
| RIG-1 | 🟡 | 时区契约 | ✅ Fixed — +08:00 显式声明 |
| RIG-2 | 🟡 | cache-busting | ✅ Fixed — ?t=<epoch> |
| O-1 | 🟢 | 三态 exit code 契约注释 | 实施时写入脚本注释 |
| O-2 | 🟢 | 时区假设固化 | 实施时脚本顶部注释 |

---

## 2026-08-15 — git flow fix v1.3 设计评审

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计文档 v1.3 + 1 个 commit — 3acce2b (补 D2 rebase 冲突后 force-with-lease 路径)
- **Tracking**: RIG-1
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-git-flow-fix-v1.3-review-v1.0-20260815.md
- **实现 prompt**: ✅ 已生成

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-1 | 🟡 | 数据覆盖语义低估 (并发覆盖对方新实体, 非仅旧数据) | Open (待文档澄清) |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 根因代码级成立, force-with-lease 安全边界清晰 |
| 严格性 | 🟡 | 1 处数据覆盖语义低估 |
| 安全性 | 🟢 | --force-with-lease lease 保护, list-form, 0 注入面 |

### 根因验证

`_push_with_recovery()` else 分支 (collector.py:350-355) abort 后未尝试 force-with-lease, 直接 dead-letter — 与设计描述一致 ✅

---

## 2026-08-15 — git flow fix v1.3 re-review + 实现审计

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: RIG-1 修复 (a16e0d5) + 实现 (3d2c991) — force-with-lease path + 2 单测
- **Tracking**: RIG-1 ✅ fixed; A1/B1 ✅ 确认; 实现逐项 verified
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-git-flow-fix-v1.3-rereview-v1.1-20260815.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-1 | 🟡 | 数据覆盖语义 | ✅ Fixed — 风险表改「临时丢失对方本轮新实体, 下轮重新合并」 |
| A | — | force-with-lease 用法 | ✅ A1 采用 |
| B | — | 测试覆盖 | ✅ B1 采用 |

### 实现验证

- else 分支 +7 行 force-with-lease 与设计逐项对应 ✅
- 14/14 单测通过 (12 原 + 2 新) ✅
- 无新安全发现 ✅

---

## 2026-08-23 — CLI 治理与全局注册设计 v1.0 (CL-SEC11)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: documents/solutions/llm-radar-cli-governance-design-v1.0-20260823.md (commit a714a7c) — 设计评审 (合理性/严格性/安全性 + 治理合规)
- **Tracking**: REA-11, RIG-1~5 待修 (6 findings); GOV-1~6 合规
- **状态**: ⏳ CONDITIONAL PASS — 70/100 (B)
- **报告**: documents/reviews/llm-radar-cli-governance-review-v1.0-20260823.md
- **实现 prompt**: ⬜ 未生成 (非 PASS, 修复后重审)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-11 | 🟡 | §6 引用 mcp-server.py, 实际文件为 llm-radar-mcp-server.py | Open |
| RIG-1 | 🟡 | §4.4 48h 阈值"实施时二选一"未锁定 (STALE_HOURS*7=49h ≠ 48h 与 §4.2 表格矛盾) | Open |
| RIG-2 | 🟡 | wrapper .env 加载无实现路径 (install.py 模板不含 .env, collector 不读 .env) | Open |
| RIG-3 | 🟡 | cli-registry install.py 模板硬编码 script-miner calls.log 路径, 复用会写脏 | Open |
| RIG-4 | 🟡 | §6 测试隔离仅提示无方案 (temp_snapshot 不隔离 project_root, 08-15 污染源仍在) | Open |
| RIG-5 | 🟡 | §4.2 "连续失败 ≥3" 级别未明确 (全局 consecutive_fails vs source_health, qbitai=37 会永久 critical) | Open |

### 数据验证要点

- 现状评估全部属实: main() 1985-2101, 空入参 exit=1 (实测), help 平铺, 无 --json, 10 命令。
- checkpoint 协议与 dt-status 一致 (七字段/四态/icon emoji/message 无 emoji/shell action 用 cmd 字段)。
- STALE_HOURS=7 与 llm-radar-health.py:38 一致; _think force 绕过已内建 (1377-1379)。
- cli-registry 结构与 script-miner 先例一致, 但 wrapper.sh.tmpl 无 .env + script-miner 耦合。
- 无 🔴 安全发现: status 全只读, actions cmd 静态, help 拦截防误执行。

---

## 2026-08-23 — CLI 治理与全局注册设计 v1.1 re-review (CL-SEC11)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: documents/solutions/llm-radar-cli-governance-design-v1.1-20260823.md (commit 7bd8f26) — 设计复审 (6 🟡 + 3 🟢 修复核验 + 新问题扫描)
- **Tracking**: REA-11, RIG-1~5, RIG-6/7/9 已修复 ✅; RIG-10 (新 🟡) 并入 impl prompt #5; O-2~O-5 🟢
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-cli-governance-rereview-v1.1-20260823.md
- **实现 prompt**: ✅ 已生成 (cache/review-prep/prompt-llm-radar-cli-governance-impl-20260823.md)

### 修复核验

| # | v1.0 问题 | v1.1 验证 |
|---|----------|---------|
| REA-11 | mcp-server.py 文件名 | ✅ L191 llm-radar-mcp-server.py, 无残留 |
| RIG-1 | 48h 二选一 | ✅ CRITICAL_HOURS=48 独立常量 (L139), 无二选一残留 |
| RIG-2 | .env 无实现路径 | ✅ fork 模板 + set -a source .env (L182-185) |
| RIG-3 | calls.log 模板耦合 | ⚠️ fork+移除 ✅; 但 install.py 无 --template → RIG-10 |
| RIG-4 | 测试隔离无方案 | ✅ fixture patch project_root + 预置 3 文件 (L194-200) |
| RIG-5 | 连续失败级别未明确 | ✅ 全局 run 级 consecutive_fails (L121,127-129) |
| RIG-6/7/9 | 🟢 三项 | ✅ 路径标注 / 不主动 fetch 语义 / §4.5 文本输出 |

### 新增发现

- 🟡 RIG-10: §5.2 "用 install.py --template 指向 fork 模板" — install.py 无此标志 (TEMPLATE 硬编码 install.py:20, main() 仅 --dry-run/--force/uninstall, 未知参数静默忽略 → 照字面执行会静默回用硬编码模板, calls.log 污染重现)。修法 ② 手工从 fork 模板生成 wrapper, 已并入 impl prompt 核心变更 #5。
- 🟢 RIG-8 残留: §4.1 示例数字仍为占位符未标注 (实测 stats 100/50/100/55/61)。
- 🟢 O-2: 页脚 L225 仍写 "版本: 1.0" (frontmatter 1.1)。
- 🟢 O-4: DATA_DIR/SNAPSHOT_PATH 为模块常量 (collector.py:43-45), status 读取须走 project_root 派生路径, fixture 防御性 patch data_dir/snapshot_path。
- 🟢 O-5: .cli-registry.yaml 示例 env.conda: py3.12 本 Mac 可用 (env 存在且含依赖); Linux 主机按 AGENTS.md 需改 conda `llm-radar` env。

### 数据验证要点

- 9 项修复逐项 grep/read 核验, 8.5/9 完全落地; 实测 conda py3.12 存在且含 openai/selenium/requests/bs4/prettytable。
- 验收标准 8 条可测; 命名 kebab-case / frontmatter v1.1 / commit 7bd8f26 docs@design 合规。

---

## 2026-08-23 — CLI 治理与全局注册实现审计 (CL-SEC11)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 实施 commit 26219ba (feat@cli) 最终审计 — 实现 vs 设计 v1.1 一致性 + 测试质量 + 治理合规 + 安全性; 全量 pytest 复跑 120 passed
- **Tracking**: LR-SEC-011 (🟡) 1 项; LR-SEC-012/013/014 (🟢 确认项); O-1~O-5 🟢 观察
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-cli-governance-implementation-review-v1.0-20260823.md

### 审计结论

- 实现与设计 v1.1 一致性 C1~C11 全 ✅: 分组 help / 空入参 exit=0 / positional help 拦截 (实测 run help 0.24s 秒回) / status --json 七字段 / 四态评估 / 数据源全只读 / STALE_HOURS=7 + CRITICAL_HOURS=48 env 可配 (实测 override 生效) / .cli-registry.yaml 入 git / wrapper fork 模板去 calls.log + exec 前 .env (实测 wrapper L81-83)。
- 测试: tests/test_status.py 四态+边界+fixture 隔离 (patch project_root → tmp, 不触真实项目根), test_cli.py 拦截+空入参; 独立复跑 120 passed。
- 治理: commit type@scope 全合规, AGENTS.md 已更新, wrapper 生成物在 gitignored cache/。
- 安全: status 全只读 (rev-list 不 fetch, 测试断言), actions cmd 静态, user-level symlink 无提权面。

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-SEC-011 | 🟡 | `run --force help` 绕过 positional help 拦截 (help 非首位), 实测触发 run 流水线副作用 (git fetch + metrics 写入, 'help' 非合法源快速失败, 有界) | ✅ Closed (90b5aa5 全 args 扫描 + 2 测试, 实测拦截) |

### 数据验证要点

- 16 项全部实测/读取, 含 stdout 纯净性 (JSON 可 json.loads)、双命令 help/status 输出 diff 为空、敏感信息扫描 0 hits。
- pytest 写脏数据文件已 git checkout 还原; 唯一遗留 .hermes-project.yaml 修改为会话前既有, 不动。
- 待 push 实况: 仅 5830b5b + 26219ba 两个 ahead (prompt 所列 6 个中 4 个已在 origin/main)。

---

## 2026-08-23 — CLI 治理实现审计尾项复核 (CL-SEC11)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 尾项复核 — 90b5aa5 fix@cli (LR-SEC-011), 59c8b92 docs@design (O-5); 独立实测 + pytest tests/test_cli.py 13 passed
- **Tracking**: LR-SEC-011 → Resolved; O-5 → Resolved; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-cli-governance-recheck-v1.0-20260823.md

### 复核结论

- 90b5aa5: `any(a.upper()=='HELP' for a in args)` 全 args 扫描替换 `args[0]` 首位检查 (collector.py:2213-2220), 防 `run --force help` / `fetch qbitai help` 绕过; 拦截作用域仍限 fetch/run/commit/crontab 四子命令, 无扩大。
- 59c8b92: 设计 v1.1 §4.2 ok 行补 "严格小于; 恰 7h 判 ok, 实现 `> STALE_HOURS` 才 warning" — 与实现 collector.py:1845 (`age_hours > STALE_HOURS` → warning, `>` 非 `>=`) 一致, 恰 7h 保持 ok, 无 off-by-one。
- 实测: `run --force help` → stdout 仅"用法:" 一行, exit=0, 无采集副作用; `crontab --list` → exit=0 正常输出 cron 行。
- pytest tests/test_cli.py → 13 passed in 3.79s (原 11 + 新 2)。

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-SEC-011 | 🟡 | help 拦截仅检查 args[0], `run --force help` 可绕过 | ✅ Resolved (90b5aa5) |
| O-5 | 🟢 | 设计 §4.2 ok 行边界标注缺失 | ✅ Resolved (59c8b92) |

### 数据验证要点

- 全部独立实测: git show 两 commit diff / `run --force help` / `crontab --list` / 读 collector.py:1843-1846 边界逻辑 / pytest 13 passed。
- pytest 写脏数据文件为 test_timestamp 已知问题, 已还原, 非本次引入; .hermes-project.yaml 为会话前既有修改, 不动。

---

## 2026-08-23 — 收敛复核 + CL-SEC11 链批量审计 (13 commits, 9d88886→21b50c5)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 双机分叉 rebase 收敛后的 13 个已 push commit — 收敛正确性 / CL-SEC11 8 步链完整性 / CLI 代码质量 / mcp-server 重构正确性 / commit 治理合规
- **Tracking**: LR-SEC-015/016 → ✅ Resolved (6b69de8/b55c8fb); LR-SEC-017 → 注记/Closed; findings_open 0
- **状态**: ✅ PASS — 90/100 (A); 尾项修复复核见 2026-08-23 recheck v1.1 (PASS 100/100)
- **报告**: documents/reviews/llm-radar-cli-governance-convergence-review-v1.0-20260823.md

### 结论摘要

- 收敛正确性 ✅: 13 commits 全为功能/文档/审计, 无本地旧数据 auto-push 混入; HEAD snapshot = 远端最新 21:02 (server=linux, 324 entities), isolation-test 0 hits; 148774b 被 skip 符合设计。
- CL-SEC11 链 ✅: 9d09745(设计)→3d38e18(修复)→b8ebbf2(复审)→f371d49(dev)→53608b4(核查)→3926f65(审计)→2f827ac+9897d6c(尾项)→77840ff(尾项复核) 全齐, 双轨记录完整。
- 代码质量 ✅: status 全只读四态评估, help 全 args 扫描拦截; pytest 32 (CLI) + 122 (全量非 selenium) passed。
- 重构 ⚠️: mcp-server → scripts/ 移动正确 (PROJECT_ROOT parent→parent.parent), 但遗漏 2 个消费者路径 → LR-SEC-015。

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-SEC-015 | 🟡 | mcp-server 重构遗漏: scripts/mcp_submit_update.py:13 + scripts/mcp-protocol-demo.py:44 仍指向项目根 | ✅ Resolved (6b69de8) |
| LR-SEC-016 | 🟡 | README.md:139 config 示例 + integ 文档 L230 路径未同步 scripts/ | ✅ Resolved (b55c8fb) |
| LR-SEC-017 | 🟢 | 审计记录 SHA 为 rebase 前 (90b5aa5/59c8b92/26219ba), 当前历史为 2f827ac/9897d6c/f371d49 | 注记/Closed (映射见 recheck v1.1) |

### 数据验证要点

- git rev-list origin/main...HEAD = 0/0; git log fec3c58..21b50c5 = 恰好 13。
- pytest tests/test_cli.py + tests/test_status.py = 32 passed; 全量非 selenium = 122 passed, 2 deselected。
- pytest 写脏数据文件已还原 (git checkout --), .hermes-project.yaml 为并发会话修改, 不动。

---

## 2026-08-23 — 收敛审计尾项复核 (LR-SEC-015/016/017, recheck v1.1)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 收敛复核 (be7464d, PASS 90/A) 尾项修复复核 — 6b69de8 fix@cli (LR-SEC-015), b55c8fb docs@llm-radar (LR-SEC-016), LR-SEC-017 SHA 映射注记
- **Tracking**: LR-SEC-015 → ✅ Resolved; LR-SEC-016 → ✅ Resolved; LR-SEC-017 → 注记/Closed; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-cli-governance-recheck-v1.1-20260823.md

### 复核结论

- **LR-SEC-015 ✅**: 两脚本路径补 `'scripts'` 段 — mcp_submit_update.py:13 `SERVER = str(_PROJECT_ROOT / 'scripts' / 'llm-radar-mcp-server.py')`, mcp-protocol-demo.py:44 同理 + L18 依赖注释同步。复算解析为项目根/scripts/llm-radar-mcp-server.py 且文件存在 (30KB); Popen (demo:191-192) 用 `str(MCP_SERVER)` 变量非裸文件名; py_compile 3 脚本 OK; scripts/ + tests/ 全量 grep 0 残留根路径引用。
- **LR-SEC-016 ✅**: 2 文件 5 处 — README.md:139 config 示例补 `scripts/`; integ 文档 L230/L239/L266/L304 共 4 处。残留裸引用仅 documents/archive/ (历史修复计划, 不改写) + documents/reviews/ (审计记录本身) + requirements-spec.md:38 文件名提及 (非路径消费者)。
- **LR-SEC-017 注记**: SHA 映射逐条验证 — 90b5aa5→2f827ac (fix@cli help 全 args 扫描), 59c8b92→9897d6c (docs@design O-5 边界标注), 26219ba→f371d49 (feat@cli 全局注册), 提交信息匹配无歧义。按 append-only 原则不改写历史条目, 仅注记。

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-SEC-015 | 🟡 | mcp-server 重构消费者断链 | ✅ Resolved (6b69de8) |
| LR-SEC-016 | 🟡 | 文档路径未同步 scripts/ | ✅ Resolved (b55c8fb) |
| LR-SEC-017 | 🟢 | 审计记录 SHA 为 rebase 前 | 注记/Closed |

### 数据验证要点

- git show 两 commit diff / Python 复算路径解析 / grep 残留扫描 / git log 对照 SHA 映射 / pytest tests/test_security.py + tests/test_gitflow.py = 19 passed (test_security 直接覆盖 mcp_server 路径 3 处)。
- 待 push 实况: git log origin/main..HEAD = 恰好 6b69de8 + b55c8fb 两个。
- pytest 写脏数据文件为 test_timestamp 已知问题, 已还原; .hermes-project.yaml 为会话前既有修改, 不动。

---

## 2026-08-23 — 目录改名旧路径清理审计 (4d7095b/ae05a70/1d8699c)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 3 个未 push commit — 4d7095b fix@llm-radar (5 文件路径修正), ae05a70 docs@llm-radar (handoff/README/data-flow + 旧命名归档 rename), 1d8699c chore@project (.hermes-project.yaml 命名规范)
- **Tracking**: LR-SEC-018 (commit subject 语义) + LR-SEC-019 (handoff 文件名命名漂移), 均 🟢 注记; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-path-refs-review-v1.0-20260823.md
- **实现 prompt**: ✅ 无需生成 (纯路径清理, 无新功能)

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-SEC-018 | 🟢 | 1d8699c subject "fix handoff doc pointer" 描述的动作不在 diff (指针自 530f875 即 lab-review); 实际变更 = 命名去 .lab 化 + updated_at | 注记 |
| LR-SEC-019 | 🟢 | session title (llm-radar-*) 与 handoff 文件名 (handoff-llm-radar.lab-*) 命名漂移, 无功能影响 | 注记 |

### 数据验证要点

- 活跃层 grep `llm-radar.jaden.tech` + 变体 `llm-radar[\.-]jaden` (排除 reviews/archive/mcp/ops/integ/loop/cache/audit-log/review-log/logs/data-*.log/pyc) = 0 文本命中; tests/*.py 源码 0 命中; 仅 gitignored 运行时产物 (pyc/collector.log/mcp-server.log) 含旧路径, 非源码残留。
- al-scanner.py:93 与 agents-teamwork.yaml:3 聚合常量一致 (`llm-radar`); index.html:788 复制命令 cd 路径 = llm-radar.lab 与现目录一致。
- CNAME = llm-radar.lab.jaden.tech, 活跃层域名引用全部为现域名 (prompt 背景"域名不变"已过时, 代码侧无矛盾)。
- pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py = 109 passed, 2 deselected, 0 failed; 测试污染 (snapshot/overview/timestamp) 已 git checkout 还原, 工作区 clean。
- git log origin/main..HEAD 复核 = 恰好 3 commit, 与 prompt 一致。




---

## 2026-08-25 — X热点采集与分栏详情设计评审 (CL-SEC19)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计 v1.0 (29045ed docs@design) — 采集器 (scripts/twitter-collector.py) / 数据 schema (data/twitter.json) / 前端 X热点 tab + 分栏详情 / crontab 并列 / 测试验收; 决策 Q1-Q11 + D1-D6 锁定
- **Tracking**: SEC-1 🔴, REA-1/REA-2, RIG-1/RIG-2 待修 (设计 v1.0, CL-SEC19); findings_open 5
- **状态**: ⏳ CONDITIONAL PASS — 70/100 (B)
- **报告**: documents/reviews/x-hotspot-review-v1.0-20260825.md
- **实现 prompt**: 未生成 (🔴 SEC-1 阻塞, ops 修后 bump v1.1 重审)

### 结论摘要

架构方向正确、决策闭环完整、采集方案可行 (36h 窗口 × 2/day cadence 匹配, 单轮失败被次轮覆盖; Selenium 登录态方案标准可行; 选择器多级 fallback 充分)。阻塞项为 🔴 SEC-1: 推文文本 (攻击者直接可控数据类) 经 innerHTML 直插渲染, 设计未指定输出编码, 现有 index.html 亦无 escape helper → stored XSS。另 4 🟡: REA-1 入库链路未闭环 (twitter-collector 无 commit/push, 仅靠主采集 git add -A 顺带, 质量门禁失败时 Pages 无限期陈旧); REA-2 cadence 前提与实况不符 (实测主采集每小时, 设计称每日 2 次) + 同刻并发 (双 Chrome + git add 竞争); RIG-1 部分成功语义与 last_error 持久化矛盾; RIG-2 CLI 签名未定义 (--login/--collect/默认模式矛盾)。

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| SEC-1 | 🔴 | X热点渲染路径未指定输出编码 (推文 innerHTML → stored XSS); 现有前端无 escape helper | 待修 v1.1 |
| REA-1 | 🟡 | twitter.json 入库链路未闭环 ("同 snapshot.json 机制"不成立) | 待修 v1.1 |
| REA-2 | 🟡 | cadence 前提与实况不符 (主采集实测 hourly) + 同刻 :00 并发 | 待修 v1.1 |
| RIG-1 | 🟡 | 部分成功语义 + last_error 持久化矛盾 | 待修 v1.1 |
| RIG-2 | 🟡 | CLI 签名未定义 (--login/--collect/默认模式) | 待修 v1.1 |

### 数据验证要点

- 全部独立验证: git log 29045ed / crontab -l (主采集 hourly `0 * * * *`) / collector.py:2048 CRON_SCHEDULE + 371-429 auto-push (git add -A, partial 仅 timestamp.json) / index.html grep escape helper = 0 命中 (renderHotspotPanel L732-737 innerHTML 直插) / .gitignore (cache/ + data/*.log 覆盖) / scripts/ 5 个独立脚本先例 / country filter Han 检测 L296-298 / 36h×12h cadence 覆盖计算。
- 未修改任何项目文件 (只读审查); 报告 + review-log + .review-level.yaml 三件产物待 ops 统一处理 commit (本评审不 push)。

---

## 2026-08-26 — X热点设计复审 v1.1 (CL-SEC19)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计 v1.1 (7238949 docs@design) — 复审 v1.0 的 5 修正项 (SEC-1/REA-1/REA-2/RIG-1/RIG-2) + 3 观察项 (O-1/O-4/O-6) 修复核验 + 新问题扫描
- **Tracking**: SEC-1/REA-1/REA-2/RIG-1/RIG-2 ✅ all fixed; O-1/O-4/O-6 ✅; O-7/O-10 顺带解决; X-REV-1~3 🟢 观察; v1.0 余项 O-2/3/5/8/9/11/12/13 挂账 (不阻塞); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/x-hotspot-rereview-v1.1-20260826.md
- **实现 prompt**: ✅ 已生成 (cache/review-prep/prompt-x-hotspot-impl-20260826.md)

### 修复核验

| # | v1.0 问题 | v1.1 验证 |
|:--|:----------|:---------|
| SEC-1 | 🔴 XSS 输出编码 | ✅ §5.2 esc() 字符集 `& < > " ' \` `; §5.3 URL 白名单+noopener+图片二次校验; §5.4 src https 前缀 |
| REA-1 | 🟡 入库链路未闭环 | ✅ §4/§6 采集器自带 commit+push (auto-push@llm-radar: update twitter), push 失败记 last_error 不轰炸 |
| REA-2 | 🟡 cadence 实况+同刻并发 | ✅ Q6/§3.6 独立选择非"同 cadence", 主采集实测每小时已注明; cron `20 9,21` 错峰 |
| RIG-1 | 🟡 部分成功语义 | ✅ §3.5 四场景表 (全成功/部分成功/全失败/登录失效) 无矛盾, last_error 写盘条件显式 |
| RIG-2 | 🟡 CLI 签名 | ✅ §3.2 默认 collect / --collect / --login / --dry-run + 退出码 0/1/2 + 未知参数 exit 1 |
| O-1 | 时区混用 | ✅ 全 Z, grep +08:00 = 0 |
| O-4 | 缺退出码用例 | ✅ §7.1 exit-2 登录墙/挑战/全失败/部分成功用例 |
| O-6 | country filter 语义 | ✅ X tab 国家 chips 隐藏/置灰, 仅源 chips 生效 |

### 新增发现 (🟢, 不阻塞)

- X-REV-1: §3.6 "9:21 与 21:21" 表述残留 vs cron `20 9,21` (09:20/21:20) — 建议改 "9:20 与 21:20"。
- X-REV-2: push 失败 last_error 写入时机未定义 (写盘后 push 失败) + git add 范围未限定 — 实现时限定 data/twitter.json。
- X-REV-3: AGENTS.md 依赖清单未声明 PyYAML (环境已装, 无运行缺口)。

### 数据验证要点

- git show --stat 7238949: 设计 rename + 126 行实改 (修复声明均有正文支撑, 非仅追加); e4c22cb docs@review 记录两件套。
- 全部 8 项修复逐条读设计文档核验; grep +08:00 = 0; grep yaml → 仅 tasks/al-scanner.py 在用 PyYAML; .gitignore 覆盖 cache/ + data/*.log, twitter.json 不入 ignore。
- 复审执行日期 2026-08-26 (prompt 中 20260825 为设计文档日期, 报告文件名按实际执行日命名)。
- 未 commit / 未 push (1A 约束, commit 由 ops 处理); 本评审仅新增报告 + review-log + .review-level.yaml 三件 + cache/review-prep/ 实现 prompt。

---

## 2026-08-26 — X热点实现审计 v1.0 (CL-SEC19 闭环)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 实现 commit 04b7866→23e3401 (11 CL-SEC19 + 2 auto-push 交错) — 采集器/前端/测试/AGENTS.md/cron 包装脚本 vs 设计 v1.1 一致性 + 测试质量 + 治理合规 + 安全性 + 运维闭环
- **Tracking**: 无 🔴🟡; IMPL-OBS-1~3 🟢 注记; 注记项 Q5(5A→--attach)/Chrome151/D1A/D4 已确认
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/x-hotspot-impl-audit-v1.0-20260826.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成, 闭环)

### 审计结论

- 一致性 ✅: CLI 签名 (默认/--collect/--login/--dry-run + --attach 注记) / 退出码四场景 / schema UTC Z / esc() 转义 + 既有渲染点回填 / 分栏 + 抽屉 / chips / crontab 全落地。
- 测试 ✅: test_twitter_collector.py (配置/36h 容差/去重截断/DOM/写盘/退出码映射/O-12) + test_html.py TestXHotspotFrontend (11 断言); 复跑 184 passed。
- 治理 ✅: commit type@scope 合规; AGENTS.md 补 PyYAML (X-REV-3); §3.6 改 9:20/21:20 (X-REV-1); console 前缀/CSS 无引号。
- 安全 ✅: esc() 全字段 + textContent + URL/https 白名单 + CSP img-src; 无敏感入库 (git ls-files 0 命中); profile 登录态 gitignored; subprocess list-form。
- 运维 ✅: cron 包装 D1A 自动拉起; ProfileLock 互斥 (O-5); 原子写盘 + 去重幂等; git add 限定 twitter.json (X-REV-2); D4 attach 友好提示。

### 发现 (🟢, 不扣分)

| # | Severity | Title | Status |
|---|----------|-------|--------|
| IMPL-OBS-1 | 🟢 | prompt 所列 commit SHA 与仓库不符 (subjects 1:1 匹配, rebase 前记录残留, 同 LR-SEC-017 类) | 注记 |
| IMPL-OBS-2 | 🟢 | 指标字段 num() 直通未 esc() (int 类型保证, 非攻击者可控; 文本已全 esc) | 注记 |
| IMPL-OBS-3 | 🟢 | 图片 src 前端仅 https:// 前缀校验 (CSP img-src 为权威白名单, 三层闭合无风险) | 注记 |

### 数据验证要点

- git rev-parse HEAD origin/main = 6219fe1 双端一致, status clean; 实现 commit 全部已推送 (prompt "origin 0/0" 属实)。
- pytest 184 passed 复跑; 测试污染 (snapshot/overview/timestamp) 已 git checkout 还原。
- --attach 引入点 git log -S = 275918d (混入"首屏先抓再滚动" fix commit, 注记确认可接受)。
- 遗留注记项: O-9 (健康度入 metrics.json, 后续迭代), O-13 (主采集 cron 指向核对, ops 侧)。

---

## 2026-08-26 — X热点设计 v1.2 评审 (CL-SEC20)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计 v1.2 (82d8d1a docs@design) — CL-SEC20 增强 5 项 (配置迁移 data/ 账号 1→10 / forward 字段 / 条数窗口 30+24h / 全站搜索 Cmd+F / 采集时长 5-8min); 继承 v1.1 机制核验
- **Tracking**: REA-1, RIG-1/RIG-2, SEC-1 (🟡 待修, findings_open 4); O-1~O-5 🟢 观察
- **状态**: ✅ RESOLVED — 见 2026-08-26 re-review v1.3 (PASS 100/100)
- **报告**: documents/reviews/x-hotspot-review-v1.2-20260826.md
- **实现 prompt**: ⬜ 未生成 (非 PASS, 待 ops 修 4 🟡 bump v1.3 重审)

### 发现摘要

| # | Severity | 维度 | Title | Status |
|:-:|:--------:|:----:|-------|--------|
| REA-1 | 🟡 | 合理性 | D1 条数窗口回填语义 §3.4 ("取最近 30") vs §7.1 ("补足到 30") 矛盾 | 待修 |
| RIG-1 | 🟡 | 严格性 | window_hours→retention 影响未完整枚举 (3 处测试断言 break + "写盘不变" 错误) | 待修 |
| RIG-2 | 🟡 | 严格性 | §3.6 "跳过本轮" vs "提前终止本轮" 风控语义矛盾 | 待修 |
| SEC-1 | 🟡 | 安全性 | 搜索 "高亮" innerHTML 注入面 + 查询词转义未约束 | 待修 |
| O-1~O-5 | 🟢 | — | forward esc 专项断言 / 作者 fallback 粒度 / ctrlKey / max_tweets 语义 / steipete 移除 | 观察 |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟡 | 决策闭环完整、继承一致; D1 回填语义自相矛盾 (REA-1) |
| 严格性 | 🟡 | schema→测试影响遗漏 (RIG-1); 风控语义矛盾 (RIG-2); 30/24h 边界用例缺失 |
| 安全性 | 🟡 | "全字段 esc()" 覆盖 forward (O-1); 搜索高亮新注入面未约束 (SEC-1) |
| 继承一致性 | 🟢 | CLI/登录态/反爬/分栏/抽屉/crontab 无破坏 |

### 数据验证要点

- grep index.html `window_hours`/`retention` = 0 命中 → §4 "前端无需读" 成立; grep `doSearch`/`header-search` = 0 命中 → 搜索为净新增 (仅 searchIcon Bing 图标)。
- read tests/test_twitter_collector.py: 3 处 `assert ...['window_hours'] == 36` (L317/340/513) + TestWindowFilter 整类 36h 用例 + max_tweets 默认 20 断言多处, §7.1 未提及 → RIG-1。
- grep collector.py `WINDOW_HOURS` = 5 处 (within_window/filter_window/build_document/fetch_target/truncate_tweets), "废弃 36h" 缺函数级改造映射 → RIG-1。
- read 设计 §3.6 ("跳过本轮" vs "提前终止本轮") + §8 ("挑战跳过") 三处并存 → RIG-2。
- read index.html L468-471 esc() 存在并已用于 searchIcon title; read .gitignore 无 data/*.yaml 忽略 → §3.1 "入库" 成立。
- 未 commit / 未 push (1A 约束, commit 由 ops 处理); 本评审仅新增报告 + review-log + .review-level.yaml 三件。

---

## 2026-08-26 — X热点设计 v1.3 复审 (CL-SEC20 闭环)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 设计 v1.3 (b9b025d docs@design) — 复审 v1.2 的 4 🟡 (REA-1/RIG-1/RIG-2/SEC-1) + O-1 🟢 修复核验 + 新问题扫描
- **Tracking**: REA-1/RIG-2/SEC-1 ✅ 全修; RIG-1 ✅ 主修 (残余 🟢 并入 impl prompt); O-1 ✅; 残余 🟢 O-2~O-5 + D3 名单基数; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/x-hotspot-rereview-v1.3-20260826.md
- **实现 prompt**: ✅ 已生成

### 修复核验

| # | v1.2 问题 | v1.3 验证 |
|:--|:----------|:---------|
| REA-1 | 🟡 条数窗口回填语义矛盾 | ✅ §3.4 步骤5 三规则 (a/b/c) + 边界 (=30/=24h 整点); §7.1 用例同步 |
| RIG-1 | 🟡 schema 影响未完整枚举 | ✅ §4 retention + 3 处测试断言影响 + "写盘不变"更正; ⚠️ 残余: 函数映射 + 方法级命名 + max_tweets 20→30 断言 (→ impl prompt) |
| RIG-2 | 🟡 风控语义矛盾 | ✅ §3.6 单账号跳过 / 连续≥2 提前终止(已抓写盘) / 全未抓成 exit1 |
| SEC-1 | 🟡 搜索高亮注入面 | ✅ §5.2 结构化 DOM (span+textContent) 禁 innerHTML + 双转义; §7.2 `<script>` 用例 |
| O-1 | 🟢 forward XSS 断言 | ✅ §7.2 `<img onerror>` → 纯文本断言 |

### 残余观察 (🟢, 并入 impl prompt, 不阻塞)

- RIG-1 残余: 函数级改造映射缺失 (within_window/filter_window/truncate_tweets/build_document/fetch_target 5 函数); 断言未命名到方法级 (test_build_document_keys L316-317 / test_write_document_roundtrip L340 / test_all_disabled_writes_empty L513) + TestWindowFilter 36h 用例 + max_tweets 默认 20→30 断言 (test_max_tweets_default / test_max_tweets_zero_falls_back)。
- O-4 残余: "补足至 30" 硬编码 vs "N=max_tweets" 未显式等价 ("30" 应写作 max_tweets 默认 30)。
- O-2/O-3/O-5 残余: forward 作者 fallback 粒度 / ctrlKey 跨平台 / steipete 归档说明。
- 新 🟢: §2.2 D3 "新增 3 账号" vs §3.1 10 账号清单基数未说明。

### 数据验证要点

- read 设计 §3.4/§7.1 三规则+边界一致; §3.6 三态自洽; §5.2/§7.2 编码约束+注入用例齐。
- read tests/test_twitter_collector.py: 3 处 `assert ...['window_hours'] == 36` (L317/340/513) 确认存在; grep index.html retention/window_hours = 0 → §4 "前端不读" 成立。
- read collector.py: WINDOW_HOURS=36 5 处引用 + build_document `window_hours` 键 + cmd_collect ChallengeError 现为"跳过本轮" continue (无提前终止) — v1.3 设计描述的是待实现语义, 非现状矛盾。
- git show --stat b9b025d: design v1.2→v1.3 rename + 263 insertions, 修复声明有正文支撑。
- 未 commit / 未 push (1A 约束)。


---

## 2026-08-26 — X热点实现审计 v1.1 (CL-SEC20 闭环)

- **review者**: review/llm-radar.lab-review (hermes-1.2.0)
- **范围**: 实现 commit (2c11397→2899b06, 9 个) — CL-SEC20 5 增强 (配置迁移 data/ + 10 账号 / forward / 30-24h 条数窗口 / 全站搜索 + Cmd+F / 动态滚动) vs 设计 v1.3 一致性 + 测试质量 + 治理合规 + 安全性 + 运维闭环; CL-SEC19 收尾项 (9ff4536/dee96c2) 并入
- **Tracking**: 无 🔴🟡; IMPL-OBS-1~4 🟢 注记; 注记项 D1 1A 条数偏差/依赖约束/push 时机 已确认; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/x-hotspot-impl-audit-v1.1-20260826.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成, 闭环)

### 审计结论

- 一致性 ✅: 配置迁移 (data/twitter-targets.yaml + 根路径移除) / 10 账号 / forward "by @作者: 原文" / 条数窗口三规则 (apply_retention a/b/c + 边界 =30/=24h 整点 + per-account override) / 风控三态 (challenge_streak 单/连续 2/非连续) / retention schema (window_hours→retention, 0 残留 36h) / 全站搜索 + Cmd+F/Ctrl+F + 高亮结构化 DOM (禁 innerHTML) / forward 渲染 (esc + textContent) 全落地。
- 复审残余 🟢 落地: RIG-1 函数改造 (apply_retention/retention 键) ✅ / O-2 forward 作者 fallback (unknown) ✅ / O-3 ctrlKey ✅ / O-4 max_tweets 参数化 ✅; O-5 (steipete 归档) + D3 名单基数 未显式落地 (IMPL-OBS-3, 非阻塞)。
- 测试 ✅: test_twitter_collector.py (770 行, 条数窗口三规则+边界/forward 7 用例/风控三态/schema retention) + test_html.py TestSearchFeature (11 断言); 复跑 211 passed (184→211, CL-SEC20 新增)。
- 治理 ✅: commit type@scope 全合规; AGENTS.md 同步 (b11812f); console 前缀/CSS 无引号。
- 安全 ✅: esc() 全字段 + textContent + https 白名单 + CSP; 高亮禁 innerHTML; forward XSS 专项断言; 无敏感入库 (0 命中); git add 限定 data/twitter.json; subprocess list-form。
- 运维 ✅: cron 包装 D1A 自动拉起; attach 友好提示; ProfileLock 互斥; 原子写盘 + 去重幂等; 动态滚动 200513e (84→109 提升)。

### 发现 (🟢, 不扣分)

| # | Severity | Title | Status |
|---|----------|-------|--------|
| IMPL-OBS-1 | 🟢 | 审计 prompt 所列 commit SHA 与仓库不符 (subjects 1:1 匹配, rebase 前记录残留, 同 LR-SEC-017 类) | 注记 |
| IMPL-OBS-2 | 🟢 | 指标字段 num() 直通未 esc() (int 类型保证, 非攻击者可控; 文本已全 esc, 同 v1.0) | 注记 |
| IMPL-OBS-3 | 🟢 | 复审残余 O-5 (steipete 归档说明) + D3 名单基数 doc clarity 未显式落地 | 注记 |
| IMPL-OBS-4 | 🟢 | searchIcon 注释/代码不符 (encodeURIComponent 未调用), pre-existing 8907a76, 不在 CL-SEC20 diff | 注记 |

### 数据验证要点

- git rev-parse HEAD origin/main = 2899b06 双端一致, status clean, 0 未推送; 实现 commit 全部已推送。
- read data/twitter-targets.yaml (10 目标) + data/twitter.json (retention '30/24h' + 4 顶层键 + forward 格式正确, 7-14 条/账号)。
- grep 36h 残留: collector/tests/index.html `window_hours`/`WINDOW_HOURS`/`==36`/`filter_window`/`truncate_tweets` = 0 功能残留。
- pytest 211 passed 复跑; 测试污染 (snapshot/overview/timestamp) 待 git checkout 还原。
- 注记项 1 (D1 1A 条数偏差): 实测 30 条不可达 (X 对 CDP attach 降级无限滚动), 用户决策 B 接受 "24h 内全保留 + 首屏可达"; 动态滚动已尽力。
- 未 commit / 未 push (1A 约束, commit 由 ops 处理; push 已由 auto-push 完成)。

---

## 2026-08-27 — X热点弹框体验+CI修复 设计 v1.1 评审 (LLM-RADAR-CL001)

- **review者**: ops/llm-radar-x-preview-review (hermes-1.2.0)
- **范围**: 设计 v1.1 (adf9b2a docs@llm-radar) — 弹框居中720px / 三图标按钮行 / 完整拷贝素材 / sp-title 序号+sp-meta 完整时间 / CI pyyaml 补依赖+排除浏览器测试
- **Tracking**: D1~D5 与两轮确认串 (A1 B1 C2 D1 E1 + A1 B1 C1 D1) 完全对应, 无遗漏无越界; 7 项重点审查 6 ✅ + RIG-1 🟡 (版本命名, Bucket A 机械修复, 随 dev commit 落地); OBS-1~4 🟢; findings_open 0
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-x-preview-review-v1.0-20260827.md
- **实现 prompt**: ✅ 已生成

### 数据验证要点

- read index.html:69/:172/:86-87/:316 + JS 1080-1108: 基线 transform translate(-50%,-50%) 与 <1200px 分支 transform:none 成对; .sp-link 替换面完整。
- 实测 data/twitter.json: 10 targets url 全 https://, handle/name 无 null; 109 tweets 无空 text/url/posted_at。
- read test.yml:13-14: pip 列表确缺 pyyaml; 命令无排除 → §3.5 根因链逐环成立 (twitter-collector.py:37-40/:83-84 + test_twitter_collector.py:763)。
- grep tests/test_twitter_collector.py: 无 requests/webdriver/Chrome 调用 (全 FakeDriver + fixture HTML), CI 保留执行合理。
- 版本一致性: frontmatter/文件名 v1.0 vs 内容 v1.1 → RIG-1 (dev 随 commit 落地)。
- 未 commit / 未 push (1A 约束)。

---

## 2026-08-27 — X热点弹框体验+CI修复 实现审计 (LLM-RADAR-CL001)

- **review者**: ops/llm-radar-x-preview-impl-audit (hermes-1.2.0)
- **范围**: 实现 eea7482 (feat@llm-radar) — 对照评审报告「实现验收清单」7 项 + 验证清单 5 项, 独立核验
- **Tracking**: 7 项验收全 ✅ (基线 CSS / transform:none / .sp-actions 三按钮零 sp-link 残留 / 序号+三按钮逻辑 / fmtFull+copyTweet / test.yml pyyaml+排除 / RIG-1 rename+frontmatter); RIG-1 ✅ 已落地; OBS-1 ✅ 已在实现闭环 (失败 2s 复原); IMPL-OBS-1~3 🟢; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-x-preview-impl-audit-v1.0-20260827.md
- **实现 prompt**: ⬜ 不适用 (实现审计)

### 数据验证要点

- git 证据: eea7482 --stat (test.yml 4 +- / 评审报告 +143 / design rename 4 +- / index.html 66 ++--); d930df7 (.review-level +9 / review-log +20); status clean, 3 未推送。
- 独立复跑: 主套件 211 passed (2 deselected) + twitter 专项 82 passed + test_cli 13 passed = 306 项, 全部与预期一致; 测试污染 (timestamp/overview/data/snapshot) 已精确 `git checkout --` 还原, 工作区 clean。
- SEC-1 专项: copyTweet lines.join 纯文本无 HTML; sp-act href 仅 /^https:\/\// 白名单 + 非 https removeAttribute; innerHTML 仅静态标签 + esc(src); 表格行 esc() 全字段。
- 设计 §3.3 vs copyTweet 模板逐行比对一致; §3.4 序号 sameIdx 子集与 spNav 同子集逻辑天然一致。
- 已知事项 (不视为缺陷): 评审报告文件被 dev 纳入 eea7482 (归属轻微混入, 内容正确); review-log/.review-level 由 ops 恢复后 commit d930df7。
- 未 commit / 未 push (1A 约束)。

---

## 2026-08-27 — 页面加载优化 设计 v1.0 评审 (LLM-RADAR-CL002)

- **review者**: ops/llm-radar-perf-optimize-review (hermes-1.2.0)
- **范围**: 设计 v1.0 (138f62d docs@llm-radar) — 4 项优化决策 (A1 Tailwind 预编译 / B1 条件缓存 / C1 snapshot compact / D1 渲染缓存) + 编号 1A=CL002 逐项核验
- **Tracking**: RIG-1~4 🟡 待修 (findings_open 4); O-1~4 🟢 观察; 修复后 bump v1.1 重审
- **状态**: ⏳ CONDITIONAL PASS — 80/100 (B)
- **报告**: documents/reviews/llm-radar-perf-optimize-review-v1.0-20260827.md
- **实现 prompt**: ⬜ 未生成 (非 PASS, 待 ops 修 4 🟡 bump v1.1 重审)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-1 | 🟡 | B1 `?t=` 枚举不全: 设计列 3 处, 实际 5 处 (漏 index.html:1282 init 首屏加载 + changelog.html:157/:166); D2 "去掉全部" 未落实 | 待修 v1.1 |
| RIG-2 | 🟡 | D4 缓存失效遗漏 filter/sort 交互: 过滤/排序内嵌 renderer (renderLLMs:696 等 6 处), setFilter/toggleSource/toggleSort 命中缓存 → 面板陈旧 + 计数不一致 | 待修 v1.1 |
| RIG-3 | 🟡 | C1 写盘点误判: :1353 是 _archive_snapshot 写 data/history/{week}.json (周归档), 非 snapshot.json (仅 1279); 与 D3 "history 保持 pretty" 矛盾 | 待修 v1.1 |
| RIG-4 | 🟡 | §4 测试影响遗漏: test_html.py:147 硬断言 `?t=` 模式, B1 落地必挂 | 待修 v1.1 |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟡 | 决策闭环完整、9 项确认完全映射; A1/CSP 方向正确; B1 枚举与"去掉全部"矛盾 (RIG-1) |
| 严格性 | 🟡 | D4 失效条件 (RIG-2); C1 写盘点 (RIG-3); 测试影响 (RIG-4) |
| 安全性 | 🟢 | 去 CDN 收窄第三方 JS 面; 缓存复用既有 renderer 输出, 无新注入路径 |

### 数据验证要点

- 独立盘点: grep `?t=` → index 4 处 (452/1027/1235/1282) + changelog 2 处 (157/166); grep json.dump 10 处逐点归属 (1279=_save_snapshot, 1353=_archive_snapshot→history, 其余 keep-pretty 列表正确)。
- read renderers 6 处确认 filterMode/sourceFilter/sortState 内嵌; doSearch→applySearchFilter 每次重跑, 搜索无陈旧 (设计该声明成立)。
- grep tests/ `?t=` 唯一命中 test_html.py:147; 缩进断言 0 命中 (设计 §4 "预期无" 正确)。
- 环境: node v26.0.0/npx 11.16.0 可用; static/ 已有 favicon 先例; .gitignore 覆盖 cache/ + *.log, static/tailwind.css 可入库; snapshot 316K/twitter 69K 与设计一致。
- 未 commit / 未 push (1A 约束); 本评审仅新增报告 + review-log + .review-level.yaml 三件。

---

## 2026-08-27 — 页面加载优化 设计 v1.1 复审 (LLM-RADAR-CL002)

- **review者**: ops/llm-radar-perf-optimize-rereview (hermes-1.2.0)
- **范围**: 设计 v1.1 (4c98e52 docs@llm-radar) — 复审 v1.0 的 4 🟡 (RIG-1~4) + 2 观察 (O-1/O-4) 修复核验 + 新问题扫描
- **Tracking**: RIG-1~4 ✅ 全修; O-1/O-4 ✅ 落地; N1 🟡 (§6 冒烟 grep .text-cobalt-500 类不存在, 并入 impl 验收清单); N2/N3 🟢; findings_open 0
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-perf-optimize-rereview-v1.1-20260827.md
- **实现 prompt**: ✅ 已生成 (见报告「实现验收清单」)

### 修复核验

| # | v1.0 问题 | v1.1 验证 |
|:--|:----------|:---------|
| RIG-1 | ?t= 枚举不全 | ✅ §3.2 枚举 6 位置 (index 452/1027/1235/1282 + changelog 157/166) = grep 全量 100% 一致; 页面级重定向 (index 337-345 / changelog 12-15) 标注不动; "共 5 处" 应为 6 (N2 🟢) |
| RIG-2 | 缓存失效漏 filter/sort | ✅ §3.4 复合 key (tab\|filterMode\|sourceFilter\|JSON.stringify(sortState[tab])) 覆盖 renderer 内嵌全部状态 (renderLLMs:696 等 6 处); 数据刷新置空; 计数每轮重算; 搜索独立于缓存 |
| RIG-3 | 写盘点误判 history | ✅ §1+§3.3 只列 1279 _save_snapshot; :1353 history 保持 pretty; keep-pretty 列表逐点 grep 归属一致 |
| RIG-4 | 测试断言漏 ?t= | ✅ §4 列出 test_html.py:147; 断言同步方案 (无 ?t= + {cache:'no-cache'} + console.warn 保留) 意图一致 |
| O-1 | changelog 重定向补注 | ✅ §3.2 补 changelog.html:12-15 标注不动 |
| O-4 | 边缘缓存窗口 | ✅ §3.2 注记 GH Pages ~10min 窗口 + 自动刷新自愈 |

### 新增发现

| # | Severity | Title | Status |
|:-:|:--------:|-------|--------|
| N1 | 🟡 | §6 冒烟 grep `.text-cobalt-500` 必挂 — 页面 0 使用 (仅 cobalt-300/400), JIT 只生成 content 扫描类 → 产物必不含; 改 `.text-cobalt-400` 或删 | 并入 impl 验收清单 #1 |
| N2 | 🟢 | "共 5 处 ?t=" 数字应为 6 (4 index + 2 changelog); 上轮 RIG-1 "实际 5 处" 亦应为 6 | 注记 |
| N3 | 🟢 | §6 "(O-3)"/"(O-2 阶段注记)" 引用上轮观察项编号, 与 §5 重排后 O-1~O-4 冲突 | 注记 |

### 数据验证要点

- 独立盘点: grep `?t=` → index 4 (452/1027/1235/1282) + changelog 2 (157/166) = 6 处, 与 §3.2 枚举逐一相等; 页面重定向 index 337-345 / changelog 12-15 实际读取确认与数据 fetch 可区分。
- grep json.dump 10 处: 1279=_save_snapshot→snapshot.json (SNAPSHOT_PATH L44), 1353=_archive_snapshot→history, 327/674/1312/1372/1700/2041 keep-pretty, 1343 overview compact — 与 §3.3 列表一致。
- read renderTab:738-749 (renderers 含 xhotspots; 计数 743-749 尾部无条件执行), renderLLMs:696, setFilter/toggleSource/toggleSort/doSearch 调用面 — §3.4 复合 key + 搜索独立声明成立。
- grep index/changelog cobalt 类: `text-cobalt-300`×4 + `text-cobalt-400`×6, `text-cobalt-500` = 0 → N1; tailwind.config 内联 (index.html:12-21) 定义 cobalt 400/500 + accent 400/500, 与 §3.1 提取范围一致。
- read tests/test_html.py:144-148: :147 硬断言 `'data/twitter.json?t=' + Date.now()` 属实, §4 修法精确。
- git: 4c98e52 design v1.1 修正 commit 为 HEAD (rename + 55+/30-), 与修正声明相符; 上轮三件产物 (报告/review-log/.review-level) 仍工作区未 commit, 本次追加不冲突。
- 未 commit / 未 push (1A 约束); 本复审仅新增报告 + review-log 追加 + .review-level.yaml 追加。

---

## 2026-08-27 — 页面加载优化 实现审计 (LLM-RADAR-CL002)

- **review者**: ops/llm-radar-perf-optimize-impl-audit (hermes-1.2.0)
- **范围**: 实现 commit 8f008e7 (feat@llm-radar: 页面加载优化 A1+B1+C1+D1) — 复审报告实现验收清单 5 项 + N1~N3 修正落地核验
- **Tracking**: 验收 1-7 ✅ 全落地; N1~N3 ✅ 设计文档修正已提交; IMPL-OBS-1~6 🟢 观察; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-perf-optimize-impl-audit-v1.0-20260827.md

### 验收核验

| # | 验收项 | 结果 | 证据 |
|:--|:-------|:----:|:-----|
| 1 | D1 样式预编译 (config/产物<30KB/CDN→link/CSP/内联style/关键类) | ✅ | tailwind.config.js cobalt/accent; static/tailwind.css 14,061B 入库; 双文件 :10 link; CSP script-src 移除 cdn; 内联 <style> 保留; .text-cobalt-400 + .max-w-\[1400px\] 命中, .text-cobalt-500 0 命中 (N1 预期) |
| 2 | D2 条件缓存 (6 处 ?t= 删 + 页面重定向保留 + 10min 保留) | ✅ | grep ?t= 双文件 = 0; 6 处 fetch {cache:'no-cache'} 逐一读取 (index 445/1023/1233/1280 + changelog 157/166); 页面重定向 index 324-333 / changelog 11-16 完整; setInterval 10min (index:435) |
| 3 | D3 snapshot compact (1279 唯一改) | ✅ | grep json.dump 9 处: 1279 indent=None; 327/674/1312/1353/1372/1700/2041 全 indent=2; 1343 overview 本就 compact; 1917 print |
| 4 | D4 渲染缓存 (复合 key + 刷新置空 + 计数/搜索每轮) | ✅ | index:344-345 RENDER_CACHE/clearRenderCache; :735 复合 key (tab\|filterMode\|sourceFilter\|sortState); :446/:1027/:1031 三处置空; :739-746 计数/搜索每轮执行 |
| 5 | 测试同步 (:147 断言 + TestPerfOptimize 4 用例) | ✅ | test_html.py:144-149 无 ?t= + no-cache + console.warn; TestPerfOptimize 4 用例独立复跑 4 passed |
| 6 | AGENTS.md 构建命令 (O-2) | ✅ | AGENTS.md 107-124「样式构建」节: npx tailwindcss@3.4.17 命令 + 新增类重构建规则 |
| 7 | N1/N2/N3 设计文档修正 | ✅ | 8f008e7 内设计文档: 枚举改 6 处 (N2); §6 冒烟改 .text-cobalt-400 并注明 cobalt-500 勿作目标 (N1); 观察项编号引用改文字 (N3) |

### 数据验证要点

- 独立复跑全量: `python3 -m pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q` → **215 passed, 2 deselected** (与预期 215 一致); TestPerfOptimize → **4 passed**。
- 冒烟: `grep cdn.tailwindcss.com index.html changelog.html` = 0; `ls -lh static/tailwind.css` = 14K (14,061B < 30KB); `grep -c text-cobalt-400` / `max-w-\[1400px\]` = 各 1; `.text-cobalt-500` = 0 (N1 修正后预期)。
- D3 体积收益实测: 当前 snapshot.json 315.5KB (323,086B) 内存重序列化 compact → 251.7KB (257,740B), **-20.2%**, 与设计估算 (~250K/-20%) 一致; round-trip 正常; 实际写盘待 collector 下次 run 生效。
- 条件缓存计数: `{cache:'no-cache'}` index 4 + changelog 2 = 6 处, 与设计枚举 100% 一致。
- 全仓残留扫描: cdn 仅文档/测试断言/历史归档/review-prep 提示; tests/ 内 ?t= 全为"不应存在"断言; 无其他数据 fetch ?t=。
- 测试污染精确还原: timestamp.json / overview.json / data/snapshot.json git checkout 指定 3 文件, 哈希与基线逐字节一致, git status clean。
- IMPL-OBS 🟢: (1) loadTwitterData 失败路径也清缓存 (正向增强); (2) 产物 13.7KB 余量充足, 自定义色类全生成; (3) refreshData 失败不清缓存 (与设计一致, catch 静默为既有行为); (4) ?t= 断言与页面重定向 p.set('t') 无冲突; (5) TestPerfOptimize 计数断言精确; (6) RENDER_CACHE 内存面有界。
- 未 commit / 未 push (1A 约束); 本审计仅新增报告 + review-log 追加 + .review-level.yaml 追加。

---

## 2026-08-27 — 拷贝降级修复+按钮图标化 设计 v1.0 评审 (LLM-RADAR-CL003)

- **review者**: ops/llm-radar-copy-fix-review (hermes-1.2.0)
- **范围**: 设计 v1.0 (75826f2 docs@llm-radar) — 按钮纯图标化 (用户手工微调, 工作区 M index.html) + copyTweet 拷贝降级链 (clipboard 防御 → execCommand 兜底, 返回值反馈) + 测试
- **Tracking**: RIG-001 🟡 (test_html 断言规格防假阳性) 并入实现验收清单; O-1~O-4 🟢 观察; findings_open 0
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-copy-fix-review-v1.0-20260827.md
- **实现 prompt**: ✅ 已生成 (设计 PASS, 可进 dev)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-001 | 🟡 | §3.3 测试断言规格防假阳性不足: 裸子串 `navigator.clipboard.writeText` 会被 index.html:1208 ago.onclick 既有裸调用满足 (修复前即绿, 零保护); D1 表 `?.` 与 §3.2 `&&` 双形式需正则兼容; 须 scope 到 copyTweet 函数体 | 并入实现验收清单 |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 决策 D1-D5 与确认串 (A1 B2+B3 C1 D1 + 残余 1A 2A) 完全对应; 图标化+title 补偿、降级链、反馈语义方向正确; 改动面最小 |
| 严格性 | 🟡 | 降级链三分支 (API 缺失/promise 失败/返回值反馈) 完整; §3.3 断言规格有假阳性风险 (RIG-001) |
| 安全性 | 🟢 | textarea 临时节点 + value/textContent 赋值, 无 innerHTML → 无注入面 (SEC-1 声明成立) |

### 数据验证要点

- grep tests/ + changelog.html: 📋/拷贝/copyTweet/sp-act 断言 0 命中 (仅 changelog.html:31 无关 h1) → 设计"无 '📋 拷贝' 文本断言依赖"声明属实。
- 现状: index.html:1143 裸 `navigator.clipboard.writeText` — TypeError 发生在 promise catch 前, 与设计 bug 描述完全一致; :1208 ago.onclick 同款裸调用但仅 localhost (secure context) 触发, 不受影响 (O-1)。
- `document.execCommand('copy')` 与 `navigator.clipboard && navigator.clipboard.writeText` 当前 index.html 均 0 命中 → 新断言 RED-前成立; 裸 `navigator.clipboard.writeText` 2 处 (1143/1208) → 全文件子串断言假阳性 (RIG-001)。
- 测试基线: `pytest tests/test_html.py -m "not selenium"` = 27 passed / 2 deselected; 全量非 selenium/cli = 215 → +1 = 216, 与设计 §4 "预期 216+" 一致。
- git: HEAD=75826f2 (design v1.0); 工作区仅 index.html (按钮图标化 3+/3-); 分支 14 ahead/3 behind 为既有分叉, 与本评审无关。
- 未 commit / 未 push (1A 约束); 本评审仅新增报告 + review-log 追加 + .review-level.yaml 追加。

## 2026-08-27 — 拷贝降级修复+按钮图标化 实现审计 (LLM-RADAR-CL003)

- **review者**: ops/llm-radar-copy-fix-impl-audit (hermes-1.2.0)
- **范围**: 实现 commit 0013b84 (feat@llm-radar: X弹框按钮图标化+拷贝降级修复) — 设计 D1-D5 + 评审验收清单 3 项核心变更 + RIG-001 断言规格落地核验
- **Tracking**: 验收 1-8 ✅ 全落地; RIG-001 ✅ 断言规格落实 (区域截取+正则双形式+禁裸子串); IMPL-OBS-1~6 🟢 观察; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-copy-fix-impl-audit-v1.0-20260827.md

### 验收核验

| # | 验收项 | 结果 | 证据 |
|:--|:-------|:----:|:-----|
| 1 | D1 降级链 — clipboard 防御 (&& / ?.) | ✅ | index:1149 `if (navigator.clipboard && navigator.clipboard.writeText)` — undefined 短路不再抛 TypeError (根因修复) |
| 2 | D1 降级链 — promise catch → fallback | ✅ | index:1150 `.catch(() => feedback(copyTextFallback(text)))` |
| 3 | D1 降级链 — API 不可用分支 | ✅ | index:1151-1153 else → `feedback(copyTextFallback(text))`; 三分支完整 |
| 4 | D1 copyTextFallback (textarea + execCommand boolean + finally 移除; SEC-1) | ✅ | index:1157-1172: value/setAttribute 赋值 0 innerHTML; try { select; return execCommand('copy') } catch false; finally removeChild |
| 5 | D2 B2 — orig='📋' + 1500/2000ms 复原; 无残留 | ✅ | index:1143 orig='📋'; :1145-1148 feedback(ok) 1500/2000ms; grep '📋 拷贝' index.html = 0 |
| 6 | D3 B3 — 三按钮 title + 纯图标保留 | ✅ | index:306-308 title 打开原文/作者主页/拷贝推广内容; 🔗/👤/📋 无文字 (用户微调已入库未还原) |
| 7 | D4 D1 测试 — TestCopyTweetFallback 4 用例 (RIG-001) | ✅ | test_html.py:159-200: _copy_region 截取至 spNav 前含 copyTextFallback; 防御断言正则 `navigator\.clipboard(?:\?\.|\s*&&)\s*navigator\.clipboard\.writeText`; execCommand 断言; orig 正+负断言; 三 title; 无全文件裸 writeText 子串 |
| 8 | 改动面最小化 | ✅ | git show --stat = index.html + tests/test_html.py 2 文件 (78+/12-); 数据/CI/collector 0 改动 |

### 数据验证要点

- 独立复跑全量: `python3 -m pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q` → **219 passed, 2 deselected** (与预期 219 一致); TestCopyTweetFallback → **4 passed**。
- 断言真实性推演: 防御正则要求 clipboard 与 writeText 间有 `&&`/`?.`, ago.onclick (:1230) 裸 writeText 无法满足 → 测试真实防护 (RIG-001 假绿风险排除); execCommand('copy') 仅存在于 copyTextFallback → 区域截取含 fallback 由该用例独立证明。
- clipboard 调用面: 仅 2 处 — :1149-1150 (copyTweet 已防御) + :1230 (ago.onclick, localhost 专用 secure context, 设计范围外, 评审 O-1 已知)。
- '📋 拷贝' 残留: index.html 0 命中; tests/ 2 命中均为负断言本身 (docstring + `not in region`)。
- 用户微调保留: 0013b84 diff 按钮行 = 纯图标 + title 共存, 与设计 §3.1 逐字一致。
- IMPL-OBS 🟢: (1) fallback 用 top:-9999px+readonly 替代设计 opacity:0 — 功能等价更稳; (2) feedback() 合并 done/fail 闭包 — 语义一致更精简; (3) 评审 O-3 (iOS setSelectionRange) 未补 — 非验收项; (4) ago.onclick 裸 writeText 未动 — 范围外; (5) 区域截取边界依赖函数位置, assert message 已注明; (6) orig 负断言锁定 B2 核心。
- 测试污染精确还原: timestamp.json / overview.json / data/snapshot.json git checkout 指定 3 文件, 哈希与基线逐字节一致, git status clean。
- 未 commit / 未 push (1A 约束); 本审计仅新增报告 + review-log 追加 + .review-level.yaml 追加。

---

## 2026-08-27 — skills 供给站+prompt 子命令 设计 v1.0 评审 (LLM-RADAR-CL004)

- **review者**: ops/llm-radar-skills-prompt-review (hermes-1.2.0)
- **范围**: 设计 v1.0 (8f14683 docs@llm-radar) — x-twitter-collector skill 沉淀 + `llm-radar prompt` 子命令 (全量对齐 hs cli.py:685-800) + test_cli 扩展 + AGENTS.md 双处同步
- **Tracking**: RIG-001 🟡 (help 补行格式非两行式) + RIG-002 🟡 (行为矩阵含 `<不存在> --json` 但 7 用例缺自动化) 并入实现验收清单; OBS-1~5 🟢 观察; findings_open 0
- **状态**: ✅ PASS — 90/100 (A)
- **报告**: documents/reviews/llm-radar-skills-prompt-review-v1.0-20260827.md
- **实现 prompt**: ✅ 已生成 (设计 PASS, 可进 dev)

### 发现摘要

| # | Severity | Title | Status |
|:-:|:--------:|-------|--------|
| RIG-001 | 🟡 | §3.4 help 补行为单行内联+全称令牌, 与 print_grouped_help 两行式/短名格式不符 | 并入实现验收清单 (两行式 `prompt` + 缩进描述行) |
| RIG-002 | 🟡 | 行为矩阵含 `<不存在> --json` 错误信封但 7 用例无自动化 (hs 有 test_not_found_json) | 并入实现验收清单 (补第 8 用例) |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 三件事与确认串内容逐项对应; 行为矩阵 8 行实测对齐 hs; main() 分支位置消除 key 日志论证闭环; B1 边界分工清晰 |
| 严格性 | 🟡 | 2 项规格精度缺陷 (help 格式 / 错误信封测试); brief ^#{2,3} 为 hs ^## 超集 (OBS-1) |
| 安全性 | 🟢 | 纯文档+只读子命令, 无新依赖/无注入面; no_key_log 防回归 |

### 数据验证要点

- 运行时实测: `help` 出 NotOpenSSLWarning (python3.9 urllib3 + LibreSSL) → D4 "所有命令均有"成立; `prompt` 现状 = 构造器噪音 + `❌ 未知命令: prompt` + exit 1 → 设计修复前提属实。
- main() 2204-2302: help 分支 2222-2224 不实例化 / status 2227-2228 / 实例化 2230 / else 2300-2302 → prompt 插入点可行, key 日志 (L180/182) 不再触发。
- hs 对照: cli.py:685-800 _cmd_prompt 全逻辑逐行比对 (8 行矩阵全对齐, brief 扫 `^## `, 详情追加 refs); test_prompt.py 9 用例含 test_not_found_json。
- CI: test.yml:14 未 ignore test_cli.py → 自动覆盖属实; 本地传统命令 --ignore=tests/test_cli.py 已由设计显式标注必须另跑。
- skills/ 现状 = {github-workflow} (无 references/) → 精确集合断言基线成立; test_cli.py 基线 13 passed (扩展后 20)。
- AGENTS.md grep skills/prompt = 0 有效命中 → O-2 双处同步确需; Key Commands 节为第三处 (OBS-4)。
- 确认串回溯 (探讨会话 20260827_205047_35d6ad): D 组选项 D1=全局抑制/D2=不动; 复述批准"不动（D2）"+「开始」→ 设计 D4=2D 内容正确, 字面 "D1" 为标签歧义 (OBS-2)。
- 编号: review_history 实测 CL001 (x-preview) / CL002 (perf-optimize) / CL003 (copy-fix) 2026-08-27 已占 → CL004 正确。
- 未 commit / 未 push (1A 约束); 本评审仅新增报告 + review-log 追加 + .review-level.yaml 追加。

---

## 2026-08-27 — skills 供给站+prompt 子命令 实现审计 (LLM-RADAR-CL004)

- **review者**: ops/llm-radar-skills-prompt-impl-audit (hermes-1.2.0)
- **范围**: 实现 commit f0276ea (feat@llm-radar: add x-twitter-collector skill and prompt subcommand) — 设计 D1-D6 + 评审实现验收清单 5 项 + RIG-001/002 落地核验
- **Tracking**: 验收 1-5 ✅ 全落地; RIG-001 ✅ 两行式落地 (2+10 空格与既有行一致); RIG-002 ✅ 第 8 用例落地; AUD-001 🟡 (no_key_log 断言 scope 盲点, 非阻塞); IMPL-OBS-1~5 🟢 观察; findings_open 1
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-skills-prompt-impl-audit-v1.0-20260827.md

### 验收核验

| # | 验收项 | 结果 | 证据 |
|:--|:-------|:----:|:-----|
| 1 | SKILL.md frontmatter + 正文 7 节 | ✅ | name/description 首 57 字符自含 "Use when operating" 触发/category devops; 7 节 (CLI 签名退出码 0/1/2 / targets 配置 / schema 30/24h / 双 profile 概念表 (OBS-3) / auto-push / cron 20 9,21 / 故障浓缩→x-twitter-scraping) 与 twitter-collector.py 实况逐一核验一致 |
| 2 | collector prompt 分支 + 行为矩阵 8 行 | ✅ | main():2346-2349 help 后/实例化前/sys.exit 于分支内; _cmd_prompt 2207-2321 vs hs cli.py:685-800 逐行对齐; SKILLS_DIR L47; 参数三形态实测; 无 key 日志 grep 0 |
| 3 | RIG-001 help 两行式 | ✅ | L2178-2179 `  prompt` + 10 空格描述行, 与同组 help/<cmd> help 行字节级同格式 (评审修正块字面亦 10 空格, "11"系评审笔误) |
| 4 | test_cli 8 用例 + RIG-002 | ✅ | L137-220 8 用例; json_not_found (L206-213) status error + data None + exit 1; 独立复跑 21 passed; 防假阳性: 精确集合相等/exit code/分流断言 — no_key_log scope 盲点 → AUD-001 |
| 5 | AGENTS.md 三处同步 | ✅ | :20 (结构节 skills/) / :33 (Key Commands prompt) / :45 (CLI 治理 lr prompt) 逐一命中 |

### 数据验证要点

- 独立复跑: `python3 -m pytest tests/test_cli.py -q` → **21 passed** (13 既有 + 8 新增; 评审验收清单预测 "20 (13+8−1)" 系算术笔误); `python3 -m pytest tests/ -m "not selenium" -q` → **243 passed, 2 deselected** — 与审计预期完全一致。
- 手工实测 6 项全过: prompt 列表 exit 0 / prompt x-twitter-collector 全文无 key 日志 / prompt nope exit 1 (stderr 报错 + stdout 可用列表) / prompt --json 信封 (status ok, names 精确 = 双 skill) / prompt nope --json 错误信封 (status error/data null, exit 1) / help【其他】组两行式。
- NotOpenSSLWarning 实测出现于 prompt stderr (urllib3 v2 + LibreSSL) — D4 已知 ("所有命令均有"), 与 help 一致, 非缺陷。
- AUD-001: no_key_log 断言串 "DeepSeek API key" 仅匹配构造器成功路径日志 (L181); 失败路径 "DEEPSEEK_API_KEY 未配置" (L183, 全大写+下划线) 不含该串 — 本地无 key 环境假绿风险, CI (secrets key) 守卫有效; 断言串出自评审验收清单原文, 建议后续 test 硬化 (双串或时间戳前缀断言)。
- 测试污染精确还原: timestamp.json / overview.json / data/snapshot.json git checkout 指定 3 文件, git status 回到仅 3 件评审产物 (与审计前一致)。
- 未 commit / 未 push (1A 约束); 本审计仅新增报告 + review-log 追加 + .review-level.yaml 追加。

---

## 2026-09-02 — 质量门禁放宽与重试优化设计 评审 (LLM-RADAR-CL005)

- **review者**: review/llm-radar-quality-gate-relax-design (hermes-1.2.0)
- **范围**: 设计文档 llm-radar-quality-gate-relax-design-v1.0-20260902.md (961d666) — D1~D7 决策 + §3 详细设计 + §4 测试影响 + §5 观察项
- **Tracking**: REA-1 🟡 (实体0判定 5维度 vs 4实体维度口径 + 拦截位置误述) / RIG-1 🟡 (重试日志 4 处只列 1 处) / RIG-2 🟡 (status_str 因子误述, "实体数"非因子) / RIG-3 🟡 (~40s/次 vs 实测 324s/6≈54s, O-1 "≤200s" 余量不足) / O-1~O-6 ℹ️; findings_open 4
- **状态**: ⏳ CONDITIONAL PASS — 80/100 (B)
- **报告**: documents/reviews/llm-radar-quality-gate-relax-design-review-v1.0-20260902.md
- **实现 prompt**: ⬜ 无需生成 (非 PASS)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-1 | 🟡 | 实体0判定维度口径 (5维度 vs 4实体维度) + 拦截位置误述 (run L1739 vs _verify L1428) | 待修 |
| RIG-1 | 🟡 | 重试日志 4 处计数只列 1 处 (L788 漏; L784/L794 既有漂移) | 待修 |
| RIG-2 | 🟡 | status_str 因子枚举误述 ("实体数"非因子, 漏 quality_status/git_status) | 待修 |
| RIG-3 | 🟡 | 耗时估算 ~40s/次 vs 实测 54s/次, O-1 "≤200s" 余量不足 | 待修 |
| O-1~O-6 | ℹ️ | 跨项目锚点/用例落点/热点数读存量/实体数冗余/空changelog/方法名typo | 观察 |

### 数据验证要点

- 源码锚点全命中: _verify L1419-1463 (热点阻断 L1447-1449) / checks L1894-1899 / status_str L1857-1863 / merge_entities quality_ok 链路 L951→1141→1155→1283 / _auto_push partial L372-399。
- 漂移: 方法名 `_extract_entities` → 实际 `extract_entities` (L681); status_str 因子实为 5 项 (快照缺失/新鲜度/连续失败/质量门禁status/git分叉), 无 "实体数"。
- 重试块 4 处计数: L780 `/5` / L784 `/3` / L788 `/5` / L794 `3 次` — 设计只列 L780, L788 漏改。
- 测试影响: test_ok_checks labels 断言需加 '热点数' (L96); test_warning_quality_failed (L165) 语义不变; test_timestamp.py 不调 _verify 不变; tests/ 无 _verify 直接单测 (新增 2 用例为首批)。
- 未 commit / 未 push (任务显式约束); 本评审仅新增报告 + review-log 追加 + .review-level.yaml 追加 (3 件产物, 不碰 WIP 的 .hermes-project.yaml / data/snapshot.json / overview.json)。

---

## 2026-09-02 — 质量门禁放宽与重试优化设计 复审 (LLM-RADAR-CL005 v1.1)

- **review者**: review/llm-radar-quality-gate-relax-design-rereview (hermes-1.2.0)
- **范围**: 设计文档 v1.1 (ba76927) — 上轮 4 🟡 (REA-1/RIG-1/RIG-2/RIG-3) + SEC-001 逐项回归
- **Tracking**: REA-1 ✅ / RIG-1 ✅ / RIG-2 ✅ / RIG-3 ✅ / SEC-001 ✅; N1 🟡 (§6 冒烟 ≤200s 未同步, 并入 impl); N2~N4 ℹ️; findings_open 0
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-quality-gate-relax-design-rereview-v1.1-20260902.md
- **实现 prompt**: ✅ 已生成 (报告末「实现验收清单」段, 含 N1 修正)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| REA-1 | ✅ | 实体0判定 4 实体维度 (排除 hotspots) + 分层拦截 (L1739 拦 None / _verify 新检查拦空 dict / L1428 防御) | 已修 |
| RIG-1 | ✅ | 重试日志 4 处计数全列 (L780/L788 →/3; L784/L794 既有漂移) + L779 循环 | 已修 |
| RIG-2 | ✅ | status_str 5 因子枚举 (快照/新鲜度/连续失败/质量门禁status/git分叉) | 已修 |
| RIG-3 | ✅ | 耗时重ground 216s (324/6=54, 4×54), O-1 不承诺 ≤200s | 已修 |
| SEC-001 | ✅ | §3.3 + §5 O-1b 取舍显式声明 | 已修 |
| N1 | 🟡 | §6 冒烟「计时 LLM 阶段 ≤200s」与 216s 矛盾 (RIG-3 放宽未同步 §6) | 并入 impl |
| N2~N4 | ℹ️ | 背景 ~40s 旧值 / D2 ~200s 略乐观 / L776-L778 注释+_verify docstring 同步未列 | 观察 |

### 数据验证要点

- 源码锚点复核: L1739 `if not entities: return False` / L1428 `return ['实体提取为空']` / L1433 4 维度循环 / L1857-1863 5 因子 / L1896 实体数 status='info' / 重试块 L779-794。
- RIG-1 grep 全量: collector 重试块硬编码计数恰 L780/L784/L788/L794 四处 + L779 循环, 无遗漏; tests/ 无 retry 计数断言。
- RIG-3 算术: 324/6=54s/次; 4 次调用×54=216s; 6 次=1 首次 + range(1,6) 5 重试, 自洽。
- N1: §6 项 3「计时 LLM 阶段 ≤200s」与 §3.1/§5「≤200s 非承诺/非目标」自相矛盾, 照单必挂。
- commit 报告 + review-log + .review-level.yaml (3 件产物), 不 push; 不碰 WIP (.hermes-project.yaml / data/snapshot.json / overview.json)。

---

## 2026-09-02 — 质量门禁放宽与重试优化 实现审计 (LLM-RADAR-CL005)

- **review者**: review/llm-radar-quality-gate-relax-impl-audit (hermes-1.2.0)
- **范围**: feat commit 1dc7ddf (retry 5→3 + 质量门禁放宽 + status checks 第5项) + tests + design v1.1 §6 N1 修正
- **Tracking**: D2/D5/D6/D7 ✅ 全落地; DOC-1/2/3 🟡 文档漂移 (docstring/features.md 审计中修复, AGENTS.md 待用户改); findings_open 1
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-quality-gate-relax-impl-audit-20260902.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成, PASS 后 push)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| DOC-1 | 🟡 | _verify docstring 仍称「热点数量」为阻断硬指标 (N4 清单项漏改) | 审计中修复 |
| DOC-2 | 🟡 | features.md 质量门禁「热点 ≥3 条」旧口径 | 审计中修复 |
| DOC-3 | 🟡 | AGENTS.md L82/L145 仍描述旧门禁 (protected 文件无写权限) | 待用户改 |

### 数据验证要点

- 独立复跑: `pytest -m "not selenium" --ignore=test_cli.py --ignore=test_selenium.py` → 223 passed, 2 deselected; test_verify.py 4 用例 + test_status.py::test_ok_checks 5 labels 全绿。
- 源码锚点: L780 range(1,4) + L781/785/789/795 四处 /3 计数; L1449-1451 实体 4 维度 ==0 阻断; L1454-1455 热点 <3 warning; L1429 防御; run L1745 拦 None; L1911 checks 第5项; L1864-1869 status_str 5 因子无热点。
- 联动面核验: merge_entities quality_ok=False 时空实体 dict merge 为 no-op (不 wipe 存量) + _auto_push partial 仅推 timestamp.json; 前端 index.html 空热点态 (L570) 已兜底, 无破坏。
- 冒烟: `lr status --json` 5 checks 含「热点数」(81 条 info); 主 status=warning 因 Git 6 ahead 非热点。
- D3 需求 prompt 已落盘 cache/review-prep/cl005-daily-checker-handoff-prompt.md。
- 测试污染还原: timestamp.json / overview.json / data/snapshot.json git checkout 还原; .hermes-project.yaml WIP 不碰。

---

## 2026-09-02 — wrapper env 修复 补充审计 (LLM-RADAR-CL005)

- **review者**: review/llm-radar-cl005-wrapper-env-fix-audit (hermes-1.2.0)
- **范围**: 补充修复 commit 07baf8f (conda_sh/brew_prefix → wrapper env, 修 NotOpenSSLWarning)
- **Tracking**: SEC-1 🔴 (预存密钥副本, 审计中删除); GOV-1 🟡 (.env 段不可复现); HYG-1 🟡 (orphan lr-wrapper.sh); findings_open 2
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-cl005-wrapper-env-fix-audit-20260902.md
- **实现 prompt**: ⬜ 无需生成 (修复已完成, PASS 后 push)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| SEC-1 | 🔴 | cache/cli-registry/wrapper.sh.tmpl 与 .env 字节相同 (live key, 误 cp) | 审计中删除 |
| GOV-1 | 🟡 | wrapper .env 段为手工 patch, install.py --force 再生成丢失 | 后续 P2 |
| HYG-1 | 🟡 | orphan cache/system-command/lr-wrapper.sh (旧坏 wrapper) | 后续 P3 |

### 数据验证要点

- 根因实测: /usr/bin/python3 3.9.6 (LibreSSL 2.8.3) import requests → NotOpenSSLWarning; py3.12 3.12.13 → 无。旧 lr-wrapper.sh CONDA_SH 空 → /Caskroom/... 缺 /opt/homebrew 前缀 → conda 未激活。
- 修复实测: env -i 干净 env lr status → py3.12 3.12.13, grep -c NotOpenSSLWarning = 0; 交互 shell 同 0。
- diff 最小性: git show 07baf8f = 仅 .cli-registry.yaml +2 行 (conda_sh/brew_prefix); 两路径 ls 存在。
- 可复现性: install.py L124-125 填充 {{conda_sh}}/{{brew_prefix}} 占位符; 复刻模板填充 diff 仅 .env 4 行手工 (GOV-1)。
- symlink: ~/.local/bin/{lr,llm-radar} → cache/system-command/llm-radar-wrapper.sh (同一 wrapper)。
- SEC-1: cache/cli-registry/wrapper.sh.tmpl 与 .env 同 sha256 (26d9944a...); git check-ignore + git ls-files cache/ 空 → 未入 git/未泄漏; 审计中删除。

---

## 2026-09-02 — 分叉修复 merge 审计 (LLM-RADAR-CL005)

- **review者**: review/llm-radar-cl005-fork-merge-audit (hermes-1.2.0)
- **范围**: merge commit 3633cf4 (merge origin/main into local CL005 chain, 修复 Git 分叉 16 ahead/3 behind)
- **Tracking**: SEC-1 🟢 (服务器数据 commit 无代码回退); findings_open 0
- **状态**: ✅ PASS — 98/100 (A)
- **报告**: documents/reviews/llm-radar-cl005-fork-merge-audit-20260902.md
- **实现 prompt**: ⬜ 无需生成 (merge 已完成, PASS 后 push)

### 审计结论

- Merge 双方保留 ✅: Parent1=4362e84 (CL005 tip) + Parent2=ad62fa8 (server 21:02); CL005 代码链 10 commits + 服务器 3 数据 commits 全保留。
- 冲突解决 ✅: 数据文件 (snapshot/overview/timestamp) 取 origin/main 版 (21:02:05 > 18:42:04, 数据新鲜度优先); 非数据文件零冲突。
- 代码完整性 ✅: retry 5→3 (L780) / conda_sh (L7) / test_verify.py / features.md 全部 CL005 版存活; 服务器 3 commit 均纯数据 (timestamp/snapshot/overview), 无代码/test.yml 变更。
- 工作区 ✅: 17 ahead / 0 behind / clean; 17 = 16 CL005 + 1 merge。

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| SEC-1 | 🟢 | 服务器数据 commit 无代码文件变更，无回退风险 | 已验证 |

### 数据验证要点

- `git show 3633cf4` 确认双 parent (4362e84 + ad62fa8)。
- `git diff 4362e84..3633cf4` = 仅 3 数据文件 (snapshot/overview/timestamp), 代码零变更。
- `git diff ad62fa8..3633cf4 -- data/snapshot.json overview.json timestamp.json` = 空 (merge = origin/main 版)。
- `git diff ad62fa8..3633cf4 -- llm-radar-collector.py tests/ .cli-registry.yaml features.md` = CL005 代码变更存在 (retry 5→3 / conda_sh / test_verify.py / features.md 实体数检查)。
- 服务器 3 commit (685a3e2/ac3cc0f/ad62fa8) 逐个 `git show --stat` = 纯数据文件, 0 代码变更。
- timestamp.json 当前值: generated_at=2026-09-02T21:02:05.317946, server=linux, hostname=iZ2ze0mvn4qle5b5jp7ndlZ。

---

## 2026-09-03 — Push 防覆盖修复审计 (v1.4)

- **review者**: Security Reviewer (review profile)
- **范围**: commit 074ac1b `fix@llm-radar: disable force-with-lease on rebase conflict (CL005 fork prevention v1.4)`
- **Tracking**: (无发现); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-push-anti-overwrite-audit-20260903.md
- **实现 prompt**: ⬜ 无需生成 (修复已完成, PASS 后 push)

### 审计结论

- else 分支修改 ✅: rebase 冲突 → 禁 force-with-lease → dead-letter + 提示人工 merge (L356-366)
- rebase 成功路径 ✅: r2 force-with-lease 保留 (L348-355), 该路径 push 内容含远端, force 安全
- 测试更新 ✅: 3 用例覆盖新行为 (冲突禁 force + dead-letter 断言), 旧 v1.3 用例正确移除
- _sync_remote / 正常 push ✅: 不受影响 (独立路径)
- 无遗漏 ✅: finally abort 清理保留, dead-letter 字段语义正确

### 数据验证

- 全量测试: `pytest -m "not selenium" --ignore=test_cli.py --ignore=test_selenium.py` → 222 passed
- diff 最小性: 2 files changed, 22 insertions(+), 41 deletions(-)

实现 prompt: ✅ 已生成

---

## 2026-09-03 — STALE_HOURS 7→12 调整审计

- **review者**: Security Reviewer (review profile)
- **范围**: commit 2ff9b51 `fix@llm-radar: STALE_HOURS 7->12 for cross-night gap (2026-09-03)`
- **Tracking**: 🟡 SEC-280 (docstring L28 minor); findings_open 0 blockers
- **状态**: ✅ PASS — 98/100 (A)
- **报告**: documents/reviews/llm-radar-stale-hours-audit-20260903.md
- **实现 prompt**: ⬜ 无需生成 (常量调整, 无实现任务)

### 审计结论

- 双文件默认值同步 ✅: collector.py L53 + health.py L38 均为 `'12'`
- 注释一致 ✅: collector L50-52 + health L37 注释已更新为 12h
- docstring minor 🟡: health.py L28 docstring 仍写 "默认 7" (不影响运行时)
- tests ✅: 222 passed, mod.STALE_HOURS 自动跟随
- env 覆盖 ✅: LLM_RADAR_STALE_HOURS 环境变量机制完好
- AGENTS.md L50 🟡: 仍写 STALE_HOURS=7 (protected 拦截, 待用户改)
- 服务器 🟡: df9ef61 需后续 pull 同步

### 数据验证

- 全量测试: `pytest -m "not selenium" --ignore=test_cli.py --ignore=test_selenium.py` → 222 passed
- diff 最小性: 2 files changed, 6 insertions(+), 4 deletions(-)
- env 覆盖实测: `LLM_RADAR_STALE_HOURS=5` → 正确返回 5

实现 prompt: ⬜ 无需生成

---

## 2026-09-04 — FlClash 代理跳过海外源审计

- **review者**: Security Reviewer (review profile)
- **范围**: commit d73188b `feat@llm-radar: skip github/huggingface when FlClash proxy down`
- **Tracking**: 无 🔴/🟡; OBS-1 (重复实现, 符合单脚本设计) / OBS-2 (无独立单测) ℹ️
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-flclash-proxy-skip-audit-20260904.md
- **实现 prompt**: ⬜ 无需生成 (无实现任务)

### 审计结论

- 改动范围 ✅: 2 files, +44/-0 (collector.py +22, twitter-collector.py +22), 无测试脏文件
- FlClash 检测 ✅: `pgrep -f FlClash` (list 形式, 无注入), 非 Darwin 返回 True 跳过检测, except → False fail-closed
- fetch_all 跳过 ✅: `NEEDS_FLCLASH={github-trending,huggingface}` 与 SOURCES key 一致, TechCrunch 已移除无遗漏
- twitter exit 1 ✅: 位置在 login/dry-run/空 targets 之后、cmd_collect 之前, 仅 collect/attach 触发
- tests ✅: 222 passed, 2 deselected (非 selenium 全量)
- 实测 ✅: 本机 FlClash 运行中 (pgrep 命中 PID 77742/77746), 检测返回 True 无跳过

### 数据验证

- 全量测试: `pytest -m "not selenium" --ignore=test_cli.py --ignore=test_selenium.py` → 222 passed
- diff 最小性: 2 files changed, 44 insertions(+), 0 deletions(-)
- 测试后已 `git checkout --` 还原 timestamp.json / overview.json / data/snapshot.json

实现 prompt: ⬜ 无需生成

---

## 2026-09-06 — 双端分叉自动收敛设计评审 v1.0 (LLM-RADAR-CL006)

- **review者**: Security Reviewer (review profile)
- **范围**: documents/solutions/llm-radar-git-fork-converge-design-v1.0-20260906.md (commit b981e9e docs@llm-radar) — L2 设计评审; 本轮仅评审不 push (仓库 3 ahead/3 behind 分叉态, Phase 0 收敛由 ops 在 PASS 后执行)
- **Tracking**: RIG-1~6 🟡 待修; 无 🔴; 安全性 🟢 (v1.4 意图保留并强化)
- **状态**: ⏳ CONDITIONAL PASS — 70/100 (B)
- **报告**: documents/reviews/llm-radar-fork-converge-design-review-v1.0-20260906.md
- **实现 prompt**: ⬜ 未生成 (非 PASS, ops 修 v1.1 后复评)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-1 | 🟡 | overview.json 合并规则字段漂移 (generated_at vs 实际 `t`; `h`/s.pr/pe/to/ll/ho 未覆盖) | 待修 v1.1 |
| RIG-2 | 🟡 | 「复用 _merge_single(语义同)」不成立 (参数序 new-wins ≠ 较新胜出; 取并未定义) | 待修 v1.1 |
| RIG-3 | 🟡 | D0 Phase 0 硬编码 SHA/「2 ahead/2 behind」已漂移 (实况 3/3 + e01c6dd) | 待修 v1.1 |
| RIG-4 | 🟡 | _sync_remote/_push_with_recovery docstring 契约未同步 (D3 加 push/删 force) | 待修 v1.1 |
| RIG-5 | 🟡 | partial 分支复用 _push_with_recovery 参数映射未锁定 (无 changelog) | 待确认 |
| RIG-6 | 🟡 | 「平局保留本地」与「确定性(评审可审)」矛盾 (跨机非确定 tie-break) | 待修 v1.1 |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 根因代码级成立, 语义并集方案正确, 非目标守界良好 |
| 严格性 | 🟡 | 6 个规格精度/字段名/文档同步/开放决策缺口 |
| 安全性 | 🟢 | 删 force-with-lease 已验证安全; v1.4 意图保留并强化; 0 注入面 |

### 数据验证要点

- 分叉拓扑实测: merge-base af48ced; 本地 ahead 3 (8eee136→7d0a990→b981e9e) / 远端 ahead 3 (d0ad26e→08cae7d→e01c6dd); 每 auto-push commit 仅动 3 数据文件 (4 笔实证)。
- 真实并集佐证: providers union=101 (local=100/remote=100/local_only=1/remote_only=1) 与设计一致; hotspots union=92 > max(90) (RIG 观察)。
- collector.log 全量: 110「远端分叉本地优先」+ 23「残留 rebase 状态」+ 6 dead-letter + 5「双向数据分叉需人工 merge」(设计「13+ 次」为保守低估)。
- 代码锚点全核对: _sync_remote L293-295 分叉分支 / _push_with_recovery L366-371 force 分支 + L372-382 冲突分支 / _auto_push L411 partial / _merge_single L1185 / run L1745 sync 先于 L1748 _think, 行号全部属实。
- force-with-lease 仅存 L367 一处 (D3 删除目标); anti-overwrite 3 用例 (test_gitflow L82/L99/L135) 存在且需改写语义。
- 未修改任何项目数据文件; 报告 + review-log + .review-level.yaml 三件产物 commit 用 audit@review (不 push)。

---

## 2026-09-06 — 双端分叉自动收敛设计复审 v1.1 (LLM-RADAR-CL006)

- **review者**: Security Reviewer (review profile)
- **范围**: documents/solutions/llm-radar-git-fork-converge-design-v1.1-20260906.md (commit 1985ca8 docs@llm-radar) — 复审 v1.0 的 6 🟡 (RIG-1~6) + 3 🟢 (O-1~3) 修复核验 + 新问题扫描; 本轮仅评审不 push
- **Tracking**: RIG-1~6 + O-1~3 ✅ 全修; RIG-7/8/9 (新 🟡 残余) 待 v1.1-r2
- **状态**: ⏳ CONDITIONAL PASS — 85/100 (A 阈值线)
- **报告**: documents/reviews/llm-radar-fork-converge-design-rereview-v1.1-20260906.md
- **实现 prompt**: ⬜ 未生成 (非 PASS, ops 出 v1.1-r2 后复评)

### 修复核验

| # | v1.0 问题 | v1.1 验证 |
|---|----------|---------|
| RIG-1 | overview.json 字段漂移 | ⚠️ 部分 — t/s.p\|pe\|to\|ll\|ho/h ✅, 遗漏 v/r/rd → RIG-7 |
| RIG-2 | _merge_single 复用不成立 | ✅ _union_record 独立规则 (空值填补/时间胜出/字典序 tie-break) + 单测 |
| RIG-3 | D0 SHA/计数漂移 | ✅ 以 fetch 后实况为准 + 时间点快照标注 |
| RIG-4 | docstring 未同步 | ✅ D3 两行显式纳入 _sync_remote/_push_with_recovery |
| RIG-5 | partial 参数未锁定 | ⚠️ 参数映射 ✅ (changelog_count:0/snapshot:[] 与 _write_dead_letter 一致), 但 dirty 守护矛盾 → RIG-8 |
| RIG-6 | 平局非确定 | ✅ JSON 字典序 tie-break (跨机确定), 删「平局保留本地」 |
| O-1~O-3 | 3 🟢 观察 | ✅ 均接受/声明 (目标1 限 4 维度 / changelog 折叠 / scope 维持现状) |

### 新增发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-7 | 🟡 | overview.json D1 规则遗漏 v/r/rd 三字段 (实测 _write_overview 7 字段只覆盖 4) + h top-3 截断未声明 | 待 v1.1-r2 |
| RIG-8 | 🟡 | partial→converge (D3 L176) 与 D2 步骤3 脏工作区守护矛盾 (partial 模式 snapshot/overview 未提交 dirty → converge 必 bail, 兜底为 no-op) | 待 v1.1-r2 |
| RIG-9 | 🟡 | D1 规则2「时间较新侧胜出」未指定多时间字段优先级 (last_event_date/updated_at/date 并存时较新侧无定义) | 待 v1.1-r2 |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 根因/方案不变, v1.0 已代码级确认 |
| 严格性 | 🟡 | 6 RIG + 3 O 全修; 复评发现 3 新残余 (规格精度/一致性) |
| 安全性 | 🟢 | v1.4 契约维持 (无 force/白名单外 abort/清理残留态), 0 新攻击面 |

### 数据验证要点

- 分叉实况复核: merge-base af48ced; 本地 ahead 5 (1985ca8 链) / 远端 ahead 3 (e01c6dd 链) — 设计 L41「3/3」为 v1.0 时快照, RIG-3 修复已免疫。
- 代码锚点复核对: _write_overview L1358-1366 (7 字段 v/t/p/s/h/r/rd) / _auto_push partial L395-416 (仅 add timestamp.json) / _write_dead_letter L332-347 (changelog_count/snapshot 契约) / _sync_remote L271-297 / _push_with_recovery L349-387 / _merge_single L1185, 行号全部属实。
- RIG-8 根因链实证: run() L1164/1168 始终写盘 snapshot/overview → partial 仅 commit timestamp.json → converge D2 步骤3 脏守护拦截。
- 全文 grep 无「平局保留本地」/「复用 _merge_single」活性残留 (仅修订记录描述「已删」)。
- 未修改任何项目数据文件; 报告 + review-log + .review-level.yaml 三件产物 commit 用 audit@review (不 push)。

---

## 2026-09-06 — 双端分叉自动收敛设计复审 v1.1-r2 (LLM-RADAR-CL006)

- **review者**: Security Reviewer (review profile)
- **范围**: documents/solutions/llm-radar-git-fork-converge-design-v1.1-r2-20260906.md (commit 5c1bf42 docs@llm-radar) — 复审 v1.1 的 3 🟡 (RIG-7/8/9) 修复核验 + 新问题扫描; 本轮仅评审不 push (PASS 后由 ops 执行 Phase 0 收敛并 push, 随后另行调度实现审计)
- **Tracking**: RIG-7/8/9 ✅ 全修; O-4 🟢 观察 (twitter-targets.yaml 白名单表放置, 实施时明确人工); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-fork-converge-design-rereview-v1.1-r2-20260906.md
- **实现 prompt**: ✅ 已生成 (cache/review-prep/prompt-llm-radar-fork-converge-impl-20260906.md)

### 修复核验

| # | v1.1 问题 | v1.1-r2 验证 |
|---|----------|-------------|
| RIG-7 | overview.json D1 规则遗漏 v/r/rd + h 截断 | ✅ 7 字段 v/t/p/s/h/r/rd 全覆盖, 与 _write_overview L1358-1366 逐字段一致; h 按 (date,hot_score) 降序 top3 (非并集) |
| RIG-8 | partial→converge 与 D2 脏守护矛盾 | ✅ D3 L172 锁定先 checkout -- data/snapshot.json overview.json 丢弃 → clean → _converge_fork; dead-letter changelog_count:0/snapshot:[] 与 L332-347 契约一致; 行号 L1164/L1168/L399 全属实 |
| RIG-9 | 多时间字段优先级未定 | ✅ D1 L126 锁定 last_event_date > date > updated_at (存在即用不交叉, updated_at fallback) + 单测冲突断言 (L187) |

### 新增发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| O-4 | 🟢 | twitter-targets.yaml 在 D1「数据白名单」表内但标注「非合并对象」, 与 L59「前者纳入白名单」措辞轻微张力 (意图明确: config 人工) | 实施时一行澄清 |

### 3D 评分

| 维度 | 评级 | 说明 |
|:-----|:----:|:-----|
| 合理性 | 🟢 | 根因/方案不变, 三轮已代码级确认 |
| 严格性 | 🟢 | RIG-7/8/9 全修无新矛盾; 仅 O-4 🟢 文档清晰度 |
| 安全性 | 🟢 | v1.4 契约维持 (无 force/白名单外 abort/清理残留态), 确定性 (跨机 tie-break) 成立, 0 新攻击面 |

### 数据验证要点

- 分叉实况复核: merge-base af48ced; 本地 ahead 7 / 远端 ahead 3 (本地较 v1.1 复审时 5/3 再增 2 审计 commit), RIG-3 修复已免疫。
- RIG-7/8/9 逐行源码实证: _write_overview L1358-1366 (7 字段) / _save_snapshot L1164 + _write_overview L1168 (partial 写盘) / _auto_push partial L395-416 仅 add timestamp.json L399 / _write_dead_letter L332-347 / _sync_remote L271-297 / _push_with_recovery L349-387 / run() L1745 sync 先于 L1748 _think, 行号全部属实。
- 全文无「平局保留本地」/「复用 _merge_single」活性残留; 时间优先级锁定为确定性闭环。
- 未修改任何项目数据文件; 报告 + review-log + .review-level.yaml + cache/review-prep/ 实现 prompt 产物 commit 用 audit@review (不 push)。

---

## 2026-09-07 — 双端分叉自动收敛实现审计 (LLM-RADAR-CL006)

- **review者**: Security Reviewer (review profile)
- **范围**: 实现 commit ea9172c feat@llm-radar (collector +338 / test_gitflow +499) — 实现 vs 设计 v1.1-r2 (5c1bf42) 一致性 + 代码质量 + AC1-AC5 + 安全性
- **Tracking**: D1/D2/D3 ✅ 全落地; O-4 ✅ 落地 (白名单外); AC1-AC5 ✅ (AC4 docstring ✅ / AGENTS.md 待用户); DOC-1 🟡 (AGENTS.md L190 待用户授权); IMPL-OBS-1~2 🟢; findings_open 1
- **状态**: ✅ PASS — 95/100 (A)
- **报告**: documents/reviews/llm-radar-fork-converge-impl-audit-20260907.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成)

### 实现 vs 设计逐项核对

| 模块 | 设计项 | 实现 | 状态 |
|:-----|:-------|:-----|:----:|
| D1 | 白名单 4 文件 + twitter-targets.yaml 排除 (O-4) | L249 `_CONVERGE_WHITELIST` 仅 4 文件 + L16-17 注释 | ✅ O-4 落地 |
| D1 | 4 实体维度 id 并集不丢数据 | L463 `_union_snapshot` → L447 `_union_by_id` | ✅ |
| D1 | 时间优先级 last_event_date > date > updated_at (RIG-9) | L252 `_TIME_FIELDS` + L424-428 存在即用不交叉 | ✅ |
| D1 | 空值填补 / 平局字典序 / 跨机对称 | L407 `_is_empty` + L412 `_lex_key`(sort_keys) | ✅ |
| D1 | hotspots/changelog 并集+截断 / stats total_* 重算 | L476-497 / L499-505 | ✅ |
| D2 | fetch→判定→脏守护→merge→白名单校验→解决→commit→push→finally | L596 `_converge_fork` | ✅ |
| D3 | sync 分叉收敛 / push 冲突收敛(删 force) / partial checkout 收敛 | L300-304 / L381-391 / L702-713 | ✅ |

### 发现

| # | Severity | Title | Status |
|---|----------|-------|--------|
| DOC-1 | 🟡 | AGENTS.md L190 描述过期 (仍写「分叉本地优先」+「rebase→force-with-lease→dead-letter」, 与 v1.4/CL006 不符) | 待用户授权 (CL005 同先例) |
| IMPL-OBS-1 | 🟢 | `_union_twitter` 同 id 取较新经字典序近似 (tweet 无采集时间戳入 _TIME_FIELDS) | 注记 |
| IMPL-OBS-2 | 🟢 | `_union_snapshot` generated_at 精确相等时 base=local 理论非对称 (微秒级不可达) | 注记 |

### 数据验证要点

- 写盘格式三处对齐: snapshot compact(indent=None) / overview min(separators) / timestamp pretty(indent=2) ↔ `_write_json_file` 三 mode 全一致。
- AC3 复验: grep 全文 0 处 `--force-with-lease`/`push --force`, 仅 CLI `--force` 采集参数。
- 测试独立复跑: test_gitflow 33 passed; 全量 `pytest tests/` 266 passed / 2 skipped / 0 failed (ops 报告 263, +3 计数差源于调用集合/数据态, 结论一致全绿)。
- **生产实测自动收敛**: 审计期间分叉已自愈 — `299e97a merge@llm-radar: auto-converge dual-writer data (semantic union)` 双亲 = ea9172c + eccc122, 消息与 `_CONVERGE_MSG` 精确一致; 随后 `6ee0c5d auto-push`。当前 `git rev-parse HEAD == origin/main == 6ee0c5d` (0/0, clean)。AC2 真实世界验证。
- pytest 写脏 3 数据文件 (snapshot/overview/timestamp) 已 `git checkout --` 还原, 工作区 clean。
- 审计产物 (报告 + review-log + .review-level.yaml) commit 用 audit@review 并 push (分叉已收敛, 普通 push)。


---

## 2026-09-07 — W6 过期文档清理复审 (F1/F2 修复闭环)

- **review者**: Security Reviewer (review profile)
- **范围**: 3 commit — b46ffc4 docs@cleanup (rm audit-log.md + requirements.md stub) / 5f63370 fix@agent-loop (F1) / af38d47 docs@sync (F2); 复审首审 F1 🔴 / F2 🟡 修复闭环
- **Tracking**: F1 ✅ Closed (al-scanner.py:203-204 根聚合→review-log.md, py_compile 通过); F2 ✅ Closed (design L29/L180/L210/L269 + 演进注记); L201 有意未改复核正确 (per-task 语义); L23 requirements.md 维持原文正确 (活跃文件非废弃, 🟢 澄清); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-w6-cleanup-rereview-v1.0-20260907.md
- **实现 prompt**: ✅ 无需生成 (纯文档清理复审, 无新功能)

### 修复核验

| # | 首审问题 | 修复验证 |
|---|---------|---------|
| F1 | handle_passed 根聚合写入已删 audit-log.md, open("a") 会重建 | ✅ L203-204 改 review-log.md; py_compile 通过; open("a") 目标为既存 review-log.md |
| F2 | design 根聚合日志引用仍指 audit-log.md | ✅ L29(+演进注记)/L180/L210/L269 改 review-log.md; L201 有意保留正确 (reviewer 写 per-task audit-log.md) |

### 新观察裁定

| # | 观察 | 裁定 |
|---|------|------|
| L23 | 核心文件表仍列根 requirements.md (b46ffc4 同批删除) | ✅ 维持原文正确 — requirements.md 为活跃工作流输入 (al-init.py:27 / al-scanner.py:161 / design L156 入口), 删除的是 9B 空 stub 非废弃文件; commit message 亦归为 "empty stubs" 非 "deprecated" |

### 数据验证要点

- grep 三模式 (tasks/ scripts/ documents/loop/ AGENTS.md, *.py *.md) 根聚合 audit-log.md = 0 命中; 剩余全为 per-task 形态或历史归档/一次性迁移脚本 (al-rename.sh)。
- per-task audit-log 引用有效保留: al-dev.sh:26-27 / al-init.py:155 / al-scanner.py:247 / al-dev.prompt:12,34 / al-review.prompt:21,26。
- git 状态漂移: 简报「ahead 3」实况「ahead 2」— b46ffc4 已随 auto-converge merge 28aaf20 上 origin (origin/main:audit-log.md 已不存在); 本次 push 交付 5f63370 + af38d47 + 审计产物。
- 净 diff = 2 文件 (al-scanner.py +2/-2, design +4/-4), 6/6; 工作区 clean。
- 删除内容确为历史: b46ffc4^:audit-log.md = 188 行止于 07-13 (LR-SEC-005/009/010); requirements.md 9B stub; agent-todo.md gitignored 已 rm。

---

## 2026-09-08 — cli-runtime-files data/ 运行时迁移审计

- **review者**: Security Reviewer (review profile)
- **范围**: 3 commit — f9928eb feat@collector (runtime files → cache/) / 7e7e41d docs@sync (README + skill cron) / 7006ee2 docs@sync (AGENTS.md); 承接 cli-runtime-files 规范 v1.0 (HM-DESIGN-SEC-265) P4 W2
- **Tracking**: 无安全发现; OBS-1~2 🟢 (gitignore 过期条目 / 远端 59.110.66.1 重部署); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-runtime-files-migration-audit-20260908.md
- **实现 prompt**: ⬜ 无需生成 (实现已完成)

### 审计项核验

| # | 项 | 结果 |
|---|----|------|
| 1 | 源码迁移仅路径段 + docstring, 逻辑/格式零改动; mkdir parents 自建 | ✅ |
| 2 | grep *.py/*.sh data/ 运行时路径 = 0; AGENTS/README/skill cron 已同步 | ✅ |
| 3 | cache/logs/* + fetch-cache 就位; data/ 零 .log/.pid/fetch-cache | ✅ |
| 4 | conda py3.12: 263 passed + 2 skipped, 0 failed (dev 自报 242, 套件增长) | ✅ |
| 5 | ahead 仅 7006ee2 (只含 AGENTS.md); auto-converge 3 笔正常; worktree clean | ✅ |
| 6 | daily-checker lr status --json 不读 log; 远端重部署 OBS-2 | 🟢 已声明 |

### 数据验证要点

- 路径迁移逐行实证: collector L62/63/2387/2397/2465 + L999(fetch mkdir)/L1604(data mkdir 保留); mcp-server L416-419 + L56-58/234-235(snapshot 保持 data/)。
- git check-ignore 确认 cache/ 3 运行时文件忽略; git ls-files cache/ = 0 (未跟踪)。
- ls-remote ground truth: origin/main=6903089, local=7006ee2 (ahead 1/behind 0); f9928eb/7e7e41d 已随 auto-converge 上 origin。
- pytest 写脏数据文件已 git checkout -- 还原 (worktree clean)。

---

## 2026-09-08 — docs-consolidation 审计 (P5 推广 #2)

- **review者**: Security Reviewer (review profile)
- **范围**: 3 commit — c572028 docs@consolidate (6 handbooks) / d5e2405 docs@archive (76 files) / a439553 docs@sync (README rebuild + Q3 renames/Q4-Q7 fixes); 承接 P5 推广 #2
- **Tracking**: 无安全发现; OBS-1~2 🟢 (测试计数口径 / review-log 历史路径); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-docs-consolidation-audit-20260908.md
- **实现 prompt**: ⬜ 无需生成 (纯文档整合, 无新功能)

### 审计项核验

| # | 项 | 结果 |
|---|----|------|
| 1 | 手册与实现一致 (STALE_HOURS=12 / CRON_SCHEDULE L2389 / parse_args L849 / frontend 行号 7 项逐字命中; frontmatter ×6 合规) | ✅ |
| 2 | 归档 76 份 = reviews 50 + solutions 14 + theme 12; R100 保历史; 原位 data-flow/linux-deployment/github-ci/emoji-mapping 未动 | ✅ |
| 3 | 引用零残留 (76 basename × 非豁免 86 命中全 archive 上下文, 0 dangling; al-rename.sh L90 豁免合理) | ✅ |
| 4 | Q3/Q4/Q5 修复 (git-flow-fix-impl+cl005 落 reviews 桶 / git- 段统一一次 commit / requirements-spec 行号剥离 0 残留 / README 树+链接 / YAML parse 46 条) | ✅ |
| 5 | pytest 266 passed + 2 skipped + 0 failed 无回归; 脏数据还原 worktree clean | ✅ |
| 6 | git 卫生 (3 commits 各只含目标 / 无 -A / auto-push 未混入 / review-log 未动 / yaml 仅注记) | ✅ |
| 7 | 安全面 (纯文档/路径; 源码仅 twitter docstring + twitter-targets.yaml 注释) | ✅ |
| 8 | AGENTS.md 未擅改 (protected, git log 空) | ✅ |

### 数据验证要点

- 手册常量逐字实核 (collector L70 / health.py L38 / L2389 / twitter L849-871); frontmatter 六份一致。
- frontend 行号逐条命中 TABS L336 / EMOJI_M L597 / DIM_EM L598 / entEmoji L599 / hl L479 / he L480 / copyTweet L1133 / 1333 行。
- 归档桶分布与 documents/README.md 口径一致 (14/50/12); 原位 4 件未动。
- requirements-spec 行号 token 0 残留; .review-level.yaml safe_load 通过 (46 条)。
- pytest 独立复跑 266/2/0 (108.83s); snapshot/overview/timestamp 脏数据已 git checkout -- 还原。

### 观察裁定

| # | 观察 | 裁定 |
|---|------|------|
| OBS-1 | 简报「242 passed 2 deselected」vs 实测「266 passed 2 skipped」— dev 自报滞后 (runtime-files 审计同源), 「deselected」实为 2 个 @pytest.mark.selenium skip | 🟢 记录, 无回归 |
| OBS-2 | review-log.md 末两条报告路径仍指 documents/reviews/ 未随归档改, 与 yaml 不对称 | 🟢 记录 (review 侧 append-only 豁免面) |

---

## 2026-09-09 — P7 gitignore 清理 + integ 指针审计

- **review者**: Security Reviewer (review profile)
- **范围**: 1 commit — d113aee chore@cleanup（本地 main，未 push）; 承接 runtime-files 审计 OBS-1「gitignore 过期条目」
- **Tracking**: 无安全发现; OBS-1 (runtime-files 审计 gitignore 过期条目) ✅ 本 commit 关闭; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-p7-gitignore-cleanup-audit-20260909.md
- **实现 prompt**: ⬜ 无需生成 (纯清理, 无新功能)

### 审计项核验

| # | 项 | 结果 |
|---|----|------|
| 1 | 移除 4 条 data/ 过期行正确 (fetch-cache.json 0 引用 / *.log+collector.log 被 *.log 宽规则覆盖 / *.pid 运行时已迁 cache/) | ✅ |
| 2 | 保留 data/history\|archive\|metrics\|dead-letter 有据 (collector L1676/L1686/L346/L964/L1957 仍写入) | ✅ |
| 3 | cache/ 整目录忽略 (L15) 兜底; check-ignore 实证 cache 文件 + 保留 data 规则命中 | ✅ |
| 4 | integ 指针改对: documents/mcp/mcp-protocol-design-v1.0-20260623.md 存在, 旧指针 grep 零残留 | ✅ |
| 5 | 工作树 clean; commit 仅 2 文件无 -A 混入 | ✅ |

### 数据验证要点

- 移除 4 条逐条实证: fetch-cache.json 全仓 0 引用; *.log/collector.log 被 .gitignore L35 `*.log` 宽规则覆盖 (check-ignore -v 实证); *.pid 代码写 cache/pids/ + cache/twitter-profile/.collector.lock。
- 保留 4 条逐行实证 (llm-radar-collector.py): history L1676 / archive L1686 / metrics L964/L1714/L1957/L2363 / dead-letter L346。
- git check-ignore: cache 4 项 + data 保留 6 项全命中。
- integ 指针: 新指针 3 处 (README L157 / integ L269/L306); 旧形 `documents/mcp-protocol-design-` 零残留。
- git 卫生: --stat 仅 .gitignore + integ 文档; worktree clean。

---

## 2026-09-09 — P7 AGENTS.md gate 口径对齐审计 (DOC-3/SEC-1/GOV-1)

- **review者**: Security Reviewer (review profile)
- **范围**: 1 commit — 7fab719 docs@agentsync (AGENTS.md gate 口径对齐 CL005 + wrapper 表述修正); 承接 CL005 实现审计遗留 DOC-3 (AGENTS.md 待用户改)
- **Tracking**: 无安全发现; DOC-3 ✅ Closed (CL005 实现审计 findings_open 1→0); SEC-1/GOV-1 表述复核正确; findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-p7-agentsmd-gate-audit-20260909.md
- **实现 prompt**: ⬜ 无需生成 (纯文档审计, 无新功能)

### 审计项核验

| # | 项 | 结果 |
|---|----|------|
| 1 | diff 范围: 仅 AGENTS.md, 6+/6-; 无 -A; 无其他文件 | ✅ |
| 2 | 口径对源码: _verify L1746-1796 / partial L1481-1482+L680-717 / wrapper L78-80 | ✅ |
| 3 | 表述无歧义/无冲突 (L191/L54/L196 未动准确) | ✅ |
| 4 | worktree clean; ahead 仅 7fab719 (ls-remote=098fa7c) | ✅ |
| 5 | 登记 review-log/.review-level + push | ✅ |

### 数据验证要点

- `_verify` 硬阻断逐行实证 (llm-radar-collector.py): entities empty L1756-1757 / 4 维度全 0 L1776-1778 / median_age >168h L1772-1773; 热点 <3 → warnings L1780-1782; URL/key_people → warnings L1783-1794。与 AGENTS.md L145/L146 逐字对应。
- partial 实证: L1482 `partial=not quality_ok` → `_auto_push` partial 分支仅 `git add timestamp.json` L689 + CalledProcessError → checkout snapshot/overview L710-711 → `_converge_fork` L712 (CL006 v1.1-r2, docstring L600/L706)。与 AGENTS.md L147 逐字对应。
- wrapper 实证: `~/.local/bin/{llm-radar,lr}` 双 symlink → cache/system-command/llm-radar-wrapper.sh; L78-80 .env 加载 (`set -a && source .env && set +a`) 在 `exec` L101 之前; `git check-ignore` 命中 cache/ 忽略; `git ls-files` 无 .tmpl, cache/cli-registry/ 空 (SEC-1 已删成立)。
- GOV-1 口径: install.py 为外部 cli-registry 工具组件 (仓库内无此文件), `.cli-registry.yaml` 无 .env 字段 — 与 review-log GOV-1 一致。
- git 状态: worktree clean; `git ls-remote origin main`=098fa7c (7fab719 父), `git rev-parse HEAD`=7fab719 → ahead 1 / behind 0, 无 auto-converge 插入。
- 未修改任何项目数据文件; 报告 + review-log + .review-level.yaml 三件产物 commit 用 audit@review 并 push。

---

## 2026-09-09 — 部署收尾审计 (conda_sh 对齐 + cron 实况注记, 2 commits)

- **review者**: Security Reviewer (review profile)
- **范围**: 2 commits — 843feb1 fix@llm-radar (conda_sh 对齐 Linux) + c678e70 docs@llm-radar (cron 实况注记); 承接远端部署闭环收尾
- **Tracking**: 无安全发现; OBS-1 🟢 注记 (机器特定值入共享 origin); findings_open 0
- **状态**: ✅ PASS — 100/100 (A)
- **报告**: documents/reviews/llm-radar-deploy-closeout-audit-20260909.md
- **实现 prompt**: ⬜ 无需生成 (配置+文档收尾, 无新功能)

### 审计项核验

| # | 项 | 结果 |
|---|----|------|
| 1 | 843feb1 diff 仅 .cli-registry.yaml 1+/1- conda_sh → /root/miniconda3; env.conda=llm-radar 保持; 无 -A | ✅ |
| 2 | c678e70 diff 仅 linux-deployment doc +4 行 (第 6 节, 第 5 节后 footer 前); 内容与源码实况一致 | ✅ |
| 3 | 影响面注记 (记录不阻塞): Mac wrapper 硬编码 conda 路径不受影响 | ✅ |
| 4 | worktree clean; ahead 仅 2 commits (ls-remote=306f0c1 为父) | ✅ |
| 5 | 登记 review-log/.review-level + push origin main (ls-remote 核验) | ✅ |

### 数据验证要点

- 843feb1: `git show --stat` 仅 .cli-registry.yaml 2 +/-; diff 1 行 conda_sh `/opt/homebrew/Caskroom/miniconda/base/etc/profile.d/conda.sh` → `/root/miniconda3/etc/profile.d/conda.sh`; env.conda=llm-radar 未动 (在 diff 上方)。
- c678e70: `git show --stat` 仅 linux-deployment-v1.0-20260701.md 4 插入; 第 6 节在 L139 (第 5 节后) 与 L144 footer 之间。`CRON_SCHEDULE` L2389 = `'0 * * * *' if Darwin else '0 7,14,21 * * *'` → 注记 "Linux 默认 0 7,14,21 (collector L2389)" 准确; `COLLECTOR_LOG` L63 = `CACHE_DIR/logs/llm-radar-collector/collector.log` → 注记重定向路径准确。调度行为零改动 (纯文档)。
- OBS-1 (影响面注记, 不阻塞): `.cli-registry.yaml` 现为机器特定值 (conda=llm-radar / conda_sh=/root/miniconda3) 已入共享 origin。Mac 侧 `~/.local/bin/{lr,llm-radar}` symlink → cache/system-command/llm-radar-wrapper.sh, wrapper `load_environment` 硬编码 Mac conda 路径 (`CONDA_SH=/opt/homebrew/Caskroom/miniconda/base/etc/profile.d/conda.sh` + `conda activate py3.12`), 运行时不读 .cli-registry.yaml → Mac lr 当前不受影响。install.py 仓库内不存在 (外部 cli-registry 工具组件); 若未来 Mac 用外部工具重生成 wrapper 读 .cli-registry.yaml, 会产出 Linux 路径 → 需本地配置覆盖后重生成。
- git 状态: worktree clean; `git rev-parse HEAD`=c678e70 / origin/main=306f0c1 → ahead 2 / behind 0, 无 auto-converge 插入。
- 未修改任何项目数据文件; 报告 + review-log + .review-level.yaml 三件产物 commit 用 audit@review 并 push。

---

## 2026-10-23 — 2026-10-23 ops 交接评审 (2 份 ops 文档 + 系统层落地件)

- **review者**: Security Reviewer (review profile)
- **范围**: 已 push 历史 b89b123 / ae8b6e3 / bc7fcae（docs@ops 3 个 + README 索引 2 行）+ 当日 auto-push 数据 commit；系统层只读核对 LaunchAgent / chromedriver 双缓存 / ops 4 脚本 / 2 cron
- **Tracking**: SEC-1 LR-SEC-020 / SEC-2 LR-SEC-021 / SEC-3 LR-SEC-022（🟡，SEC-1 已登记入文档）; DOC-4~DOC-6 ✅ 已修; OPS-1~OPS-5 ⬜ 待 ops; OBS-5 🟢; findings_open 5
- **状态**: ⏳ CONDITIONAL PASS — 80/100 (B)
- **报告**: documents/reviews/llm-radar-ops-handoff-review-v1.0-20261023.md
- **实现 prompt**: ⬜ 无需生成 (文档/运维交付；OPS-1~4 的 patch 已在报告 §10.2 给出)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| SEC-1 / LR-SEC-020 | 🟡 | 常驻 CDP 9222（24/7 + 有效 X 登录态）= 全天候会话接管面，原文档 O-1~O-4 未覆盖 | ✅ 已登记 O-5 + §8 安全影响（方案 a/b 待决策） |
| SEC-2 / LR-SEC-021 | 🟡 | /tmp/twitter-chrome.log 固定路径、644、2.1MB 无轮转（已核无凭据串） | ✅ 附录 A 注明；改 ~/Library/Logs 可选 |
| SEC-3 / LR-SEC-022 | 🟡 | 留档校验只数 page target，不查 visibilityState / /login ⇒ hidden 空采与登录墙回归不可发现 | ✅ O-6 给判据；脚本待 ops |
| DOC-4 | 🟡 | 17:35 假 FAIL 年龄口径混用（记录 4.1h vs 正文 3.9h）；「定时留档」实为两个已 disabled 的 once job | ✅ Fixed（改为实测日志值 + 调度实况） |
| DOC-5 | 🟡 | O-4 只写 ~/.cache/selenium，漏主采集 ~/.wdm（今日 11 轮 0/6 正是 .wdm 侧 154 vs 156） | ✅ Fixed |
| DOC-6 | 🟡 | collect-report §2.1 信源三分支口径不全（缺「部分失败」）+ reset 态未写 | ✅ Fixed |
| OPS-1 | 🟡 | age 解析遇 `...Z` 在 py3.9 抛错被吞 ⇒ age=None ⇒ 陈旧告警静默失效（隔离副本 30h stale 输出 0 字节） | ⬜ 待 ops（最高优先） |
| OPS-2 | 🟡 | 首败取 run_history 最早失败而非本轮连败起点（演练打出 10-20 首败） | ⬜ 待 ops |
| OPS-3 | 🟡 | FRESH_HOURS=6.5 套两条管线（5h/6h），主采集余量仅 0.25h（实测正常峰值 ≈7.0h） | ⬜ 待 ops（建议主 7.5h） |
| OPS-4 | 🟡 | driver 主版本不匹配只作根因行、不作触发条件（今日白等 2 轮） | ⬜ 待 ops |
| OPS-5 | 🟢 | twitter-login-verify.py:12 docstring 仍写 <2h（改常量未同步） | ⬜ 待 ops |
| OBS-5 | 🟢 | 生产 collect-report-state.json 从未生成 ⇒ 告警/恢复路径生产未触发，本次用隔离副本演练闭环 | ✅ 文档 §5 已注明 |

### 数据验证要点

- twitter.log: `grep -c 本轮无可用数据` = 214、`未找到 tweet 元素` = 2313（与文档逐字一致）；/tmp/twitter-chrome.log `Failed to decrypt` = 11。
- X 侧: eff931a 98 条（11:25）、09d4dce/0fd08eb 各 300 条（10 账号 × 30）、1b2eef8 102 条（19:25，19:20 槽位）；冻结前 eff931a~1 = `2026-10-21T10:02:28Z` ✓。
- 主采集: SCRAPERS 6 键（qbitai/jiqizhixin/infoq/36kr/github-trending/huggingface），`run_history[-1].source_rate`=1.0 ⇒ 6/6 ✓；source_health 另有 techcrunch/help=reset（历史残留键，不计分母）✓。
- LaunchAgent: `launchctl print` state=running / pid=8334 / runs=2 / last exit code=0；`lsof` 9222 仅 127.0.0.1；cache/pids 空、pid 未变 ✓。
- cookie: 复制库只查 name/expires —— auth_token 2027-10-23、ct0 2027-11-27、twid 2027-10-23，共 49 条 ✓（未打印任何值）。
- 阈值实证: collector.log `01:40 距上次成功采集仅 6.0h，跳过` → `02:40` 真采；主采集节流 = llm-radar-collector.py:1898 `hours_since < 6`。
- 今日事故: 09:40–18:40 每轮 `chromedriver 主版本 154 与本机 Chrome 156 不匹配` → 0/6，consecutive_fails 累至 11，快照 gen 03:02→11:03→19:03（告警若在: 09:55 stale、11:55 fails）。
- 隔离副本演练（cache/scratch/simrepo，替换 REPO 常量）: 告警模板 5 行全成立 / 同指纹 0 字节 / 恢复模板成立且 state 转 active:false / `...Z` + 30h stale ⇒ 0 字节（fail-open 复现）。
- git 状态: 评审开始时 clean + `origin/main...HEAD` = 0 0；reflog 仅 commit / Fast-forward，无 force；`git log --since=2026-10-22 -- AGENTS.md CLAUDE.md` 为空。
- 未改任何数据产物 / 未跑全量测试；仅跑文档 §5/§6 的只读命令（--digest / --alert / launchctl print / lsof / log show）。

---

## 2026-10-24 — CL151 ensure-proxy 实现评审 (0044fb5 + 1c2e21b)

- **review者**: Security Reviewer (review profile)
- **范围**: 已 push `0044fb5`（`flclash_proxy` 补 `-g` / cron「跳过≠失败」/ `_ensure_proxy_ready()` / attach 重连一次）+ `1c2e21b`（ops 实施记录 + daily-checker 回执 + README 索引）；对照件 = `daily-checker/.../CL151-twitter-collector-ensure-proxy-20261024.md`（仓外只读）
- **Tracking**: SEC-1 LR-SEC-023 就绪判据「已在运行」分支不探 7890（与 CL151 §3 偏差，未声明）; SEC-2 LR-SEC-024 cron 自动拉起 quarantine+adhoc 签名 app; TST-1 attach 重连分支零覆盖; DOC-1 三处仍写 `open -a` / exit 1; DOC-2 `ENSURE=0` 语义漂移; OBS-1~4 🟢; findings_open 2
- **状态**: ⏳ CONDITIONAL PASS — 86/100 (B+)
- **报告**: documents/reviews/llm-radar-cl151-ensure-proxy-review-v1.0-20261024.md
- **实现 prompt**: ⬜ 无需生成 (2 项行为变更挂 Q-1/Q-2 待决策；6 项文档/测试修订已 push)

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| SEC-1 / LR-SEC-023 | 🟡 | `ensure_ready` 在 `is_running()` 真时短路 ok、不探 7890（cron 同款短路）⇒「在运行但端口关闭」走采集失败 exit 1，与 CL151 §2/§3「代理未就绪 ⇒ 跳过」相反 | ⬜ 待确认 Q-1（建议 CL152）；文档已纠偏（§1/§4-3/O-6） |
| SEC-2 / LR-SEC-024 | 🟡 | cron `open -g` 拉起带 `com.apple.quarantine` + adhoc 签名的 FlClash（`spctl` rejected）；升级/重装后首次需 GUI 确认 ⇒ 每轮静默跳过；O-1/O-2 未覆盖 | ⬜ 待用户接受；O-4 已登记 |
| TST-1 | 🟡 | attach 重连分支零覆盖：删掉整段逻辑 119 例全绿 | ✅ 补 `TestAttachReconnect` 4 例 + 非 Darwin 1 例；3 组变异全变红 |
| DOC-1 | 🟡 | cron 头注释/日志、handbook §2.3、SKILL.md 仍写 `open -a FlClash` 与「未就绪 exit 1」 | ✅ 已修 |
| DOC-2 | 🟡 | `TWITTER_FLCLASH_ENSURE=0` 只停包装层，python 入口仍拉起且不释放（FlClash 可常驻） | ✅ O-5 已声明；Q-2 待决策 |
| OBS-1 | 🟢 | 跳过路径仍印 `❌ … 无法访问 X`（日志侧易误判失败） | ✅ 改为 `⏸️ … 本轮跳过` |
| OBS-2 | 🟢 | 重连守卫近乎恒真（入口已 ensure）⇒ 等价无条件重试一次；锁持有期间可等 ensure ≤180s | ✅ 记录不改 |
| OBS-3 | 🟢 | 同轮 ensure 调 2~3 次（cron → python → 重连），已在运行分支零成本 | ✅ 记录不改 |
| OBS-4 | 🟢 | `twitter-collector._is_flclash_running` 仅被「两入口委托一致」测试使用 | ✅ 保留 |

### 数据验证要点

- 变异矩阵（真跑）：M1 去 `-g` → 2 failed；M2 cron `exit 0`→`1` → 1 failed；M3 python `return 0`→`1` → 1 failed；补测前删整段重连 → **119 passed（零覆盖）**；补测后 M4/M5/M6 → 2/1/2 failed。
- 只读探针：`ensure_ready(running=True, port7890=False)` → `{'ok': True, 'reason': 'already_running'}`；attach 失败 = 2 次 `start_driver` + 1 次 ensure；非 attach = 1 次 + 0 次 ensure；无 `.collector.lock` 残留。
- 复跑：三件 **142 passed**；全量（非 selenium）**321 passed, 2 deselected**；跑后 `git checkout -- data/snapshot.json overview.json timestamp.json` 已还原。
- `grep -rn "无法访问 X" scripts/` = 空（修前命中 `twitter-collector-cron.sh:177`）；X 管线无连败计数器（`grep consecutive scripts/` 仅注释）⇒「不计连败」天然成立。
- 系统层只读：`Info.plist` 无 `LSUIElement`（Dock 图标仍现）；`codesign -dv` → `Signature=adhoc`；`xattr` 有 `com.apple.quarantine`；`spctl -a -vv` → rejected；`crontab -l` 未设 `TWITTER_FLCLASH_ENSURE`（默认 1）；评审侧未启动 FlClash（`pgrep -x FlClash` 空、7890 未监听）。
- git：评审开始 `origin/main...HEAD` = `0 0`；reflog 全为普通 commit（无 force/amend）；`git log --since=2026-10-20 -- AGENTS.md CLAUDE.md` 为空。

---

## 2026-10-24 — CL151 Q-1/Q-2 闭环 delta 复审 (9662e3f + 799ca8e + a9a83a0)

- **review者**: Security Reviewer (review profile)
- **范围**: 已 push `9662e3f`（docstring 同步 `open -g`）/ `799ca8e`（Q-1 端口判据 + Q-2 只探测 + 4 处测试）/ `a9a83a0`（ops §2b + 回执补实测）；`origin/main...HEAD` = `0 0`
- **Tracking**: SEC-1 LR-SEC-023 ✅ **已闭合**; DOC-2 ✅ **已闭合**; 新增 RIG-1 🟡 / DOC-3 🟡 / TST-2 🟡（均本批修复）; RIG-2 / OBS-5 🟢 记录; SEC-2 LR-SEC-024 仍 ⬜ 待用户接受; findings_open 1
- **状态**: ✅ PASS — 93/100（delta 评分，见报告 §11.9）
- **报告**: documents/reviews/llm-radar-cl151-ensure-proxy-review-v1.0-20261024.md（**追加 §11 delta**，未新开文件）
- **实现 prompt**: ⬜ 无需生成（PASS；两项非阻塞建议见报告 §11.10，其中 ops 侧告警属另仓）

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| SEC-1 / LR-SEC-023 | 🟡 | 就绪判据「已在运行」分支不探端口 ⇒ 代理暂停时走采集失败 | ✅ **闭合**（`799ca8e`：先探端口 + 10s 短预算 + `port_closed` 不拉起；探针实测 10.21s / 外部命令 `[]`） |
| DOC-2 | 🟡 | `TWITTER_FLCLASH_ENSURE=0` 语义漂移（python 入口仍拉起且不释放） | ✅ **闭合**（`799ca8e` 注入 `TWITTER_PROXY_NO_ENSURE=1`；本批补 wrapper→采集器接线钉子） |
| RIG-1 | 🟡 | 端口两侧不同源：Q-1 使端口成硬门禁后，`TWITTER_FLCLASH_PORT=7899` 会被 wrapper 放过、采集器按默认 7890 判 `port_closed` ⇒ 每轮静默跳过、永不采集 | ✅ 已修（wrapper `export TWITTER_FLCLASH_PORT` + 采集器 `_flclash_port()`；N3/N4 变异变红） |
| DOC-3 | 🟡 | ops 文档 §1/§4-3/O-5/O-6、handbook §2.3、SKILL、cron 头注释仍描述修复前行为（`a9a83a0` 只追加 §2b，没改既有断言） | ✅ 已修（本批就地改写 + 标注历史） |
| TST-2 | 🟡 | 两处零覆盖：`RUNNING_PORT_GRACE` 改 0 全绿；删 `export TWITTER_PROXY_NO_ENSURE=1` 全绿 | ✅ 已补 2 钉（`test_running_port_grace_is_declared_and_bounded` / `test_flclash_ensure_disabled_exports_probe_only_flag`） |
| RIG-2 | 🟢 | `_flclash_owned` 用 `was_running` 而非真源 `started`（ops §2b 文述与实现不符）+ 两个 µs 级竞态 | ⬜ 记录不改（建议后续 `owned = res['started']`） |
| OBS-5 | 🟢 | 10s 预算实际 10.21s（末次探针在 deadline 之后） | ✅ 已记录 |
| SEC-2 / LR-SEC-024 | 🟡 | cron 拉起 quarantine + adhoc 签名 app（上一轮遗留） | ⬜ 待用户接受（O-4） |

### 数据验证要点

- 逐项核对请求 §1 的 5 项改动 → 全部落地（报告 §11.1 表）；请求 §2 四问 → §11.2/§11.3/§11.4/§11.5。
- 变异矩阵 14 组（全部真跑）：delta 自带钉子 **8/10 命中**（M2/M3/M5/M6/M7/M8/M9/M10 红），2 缺口（M1 `RUNNING_PORT_GRACE` 改 0、M4 删 `NO_ENSURE` 注入）⇒ 已补钉，新 4 钉在 N1–N4 变异下 **1/1/2/2 failed**。
- mock 端口探针（未启 GUI / 无真实连接）：端口恒不通 ⇒ `port_closed` **10.21s** 且外部命令调用 `[]`（不二次拉起）；第 3 次探测起来 ⇒ `already_running` **4.14s**；`port=7899` ⇒ 响应含 `"port": 7899`。
- 复跑：全量（非 selenium）**329 passed, 2 deselected**（324 + 本批 5 钉）；跑后 `git checkout -- data/snapshot.json overview.json timestamp.json` 已还原。
- 主采集归属：`release_flclash_if_owned()` 先清 flag 再释放 ⇒ 幂等成立；`release()` 对已退出进程返回 `not_running` ⇒「端口中途断开」不会造成误动作。
- 真机侧**未启动 FlClash**（`pgrep -x FlClash` 空、7890 未监听）⇒ 请求 §3 的 `ensure --port 7899` 未重跑（会拉起用户 app），改用 mock 探针 + 沿用 ops §2b 真机证据。
- 治理：reflog 无 force/amend；`git log --since=2026-10-20 -- AGENTS.md CLAUDE.md` = 0 条；`crontab -l` 未变（`:40` / `:20`），未设 `TWITTER_FLCLASH_ENSURE`。
- 注：`documents/handoff/cl151-ensure-proxy-receipt-20261024.md` 评审期间出现**并发未提交改动**（ops 侧在改 SC1–SC5 状态表），本批按路径提交、未触碰该文件。

---

## 2026-10-26 — chromedriver 自动跟随 + CL151 收尾 (b8b4b3c → 4b54e10)

- **review者**: review (Security Reviewer, L2)
- **范围**: `b8b4b3c` feat 守卫脚本+采集注入 / `9a50cee` fix FlClash notify 删除+env int 解析 / `135a3eb` docs /
  **`b9207f6`** 采集前置 `--ensure`（评审开始后由并发 ops 会话追加并推送）/ `fb653c6`+`4b54e10` 本批修正
- **Tracking**: LR-CDG-001（🔴 SIG-1 指纹盲区）✅ **已闭合**; LR-CDG-002 RIG-1（rc=3 误判/未注册稳定路径）✅ 已闭合;
  LR-CDG-003 SEC-1（三入口并发 copy2 非原子）✅ 已闭合; LR-CDG-004 ENV-1（模块级 float(os.environ)）✅ 已闭合;
  LR-CDG-005 RIG-2（永久性 download 也重试）✅ 已闭合; LR-CDG-006 CLI-1（--check 双调 + rc 用全局 verdict）✅ 已闭合;
  DOC-1 🟢 已修; LR-CDG-007 采集前置 ensure 无 deadline / LR-CDG-008 X 采集零版本复核 ⬜ 待决策; findings_open 2
- **状态**: ⏳ CONDITIONAL PASS — 74/100（🔴 已在本批修正，待复审，预期 ~90）
- **报告**: documents/reviews/llm-radar-chromedriver-guard-review-v1.0-20261026.md
- **实现 prompt**: ⬜ 无需生成（非 PASS 首次评审；修正已随 `fb653c6`/`4b54e10` 落地并 push，`origin/main...HEAD` = 0 0）

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-CDG-001 / SIG-1 | 🔴 | `watch()` 指纹只含 `verdict\|chrome\|good`；manager 的 `verdict=compatible` 只要任一注册路径兼容 ⇒ **稳定路径被覆盖成旧驱动（本设计核心场景）时三项全不变**，升级成功与失败消息都被去重吞掉（实测 `('',1)`，飞书零告警） | ✅ 闭合（`fb653c6`：指纹含 `ready`+`action`；`upgraded` 事件永不去重；补 3 钉） |
| LR-CDG-002 / RIG-1 | 🟡 | 稳定路径存在但**未注册**给 manager ⇒ `stable_compatible` 永假、`upgrade --all` 只覆盖受管路径返回 `rc=3(noop)` ⇒ 旧实现报 `upgrade_failed` 且指令（download && upgrade）无效 | ✅ 闭合（`rc=3` 归入非失败 + `stable_unmanaged` 消息给 `add --path`） |
| LR-CDG-003 / SEC-1 | 🟡 | `:05` 守卫 / `:20` X 采集 / `:40` 主采集三入口并发 `ensure()`；manager `upgrade` 是 `shutil.copy2` 覆盖同一稳定路径（非原子）⇒ 可 exec 半二进制（正是本方案要消灭的失败态）；守卫最坏 990s 可跨到 `:21:30` 与 `:20` 重叠 | ✅ 闭合（`flock` 非阻塞；`busy` 立即跳过不排队） |
| LR-CDG-004 / ENV-1 | 🟡 | CL151「env 安全解析」只收口 int：collector 两处**模块级** `float(os.environ)`，`LLM_RADAR_FLCLASH_READY_TIMEOUT=''` ⇒ import 期 `ValueError` ⇒ 整轮采集失败（实测） | ✅ 闭合（`_env_float` + `tests/test_env_parsing.py` 19 例） |
| LR-CDG-005 / RIG-2 | 🟡 | `download` 对永久性失败（无可用下载地址/读不到 Chrome）也重试 ⇒ 白等 300s + 多打 API | ✅ 闭合（永久特征短路，网络抖动仍重试 1 次） |
| LR-CDG-006 / CLI-1 | 🟡 | `--check` 调两次 manager（2×0.86s 且打印与 rc 非同一次快照），rc 用**全局 verdict** ⇒ 稳定路径旧了仍返回 0 | ✅ 闭合（单次调用 + `rc=_ready()`） |
| DOC-1 | 🟢 | `skills/x-twitter-collector/SKILL.md` 与 `flclash_proxy.py` docstring 仍写已删除的 `notify` 子命令 | ✅ 已修（`4b54e10`） |
| LR-CDG-007 | 🟡 | 采集前置 `ensure` 无总预算（check 90 + download 300×2 + upgrade 300 ≈ 990s 挡在采集之前），且采集路径新增「下载+覆盖驱动」写面 | ⬜ 待决策（建议 `--ensure --deadline`） |
| LR-CDG-008 | 🟡 | X 采集 `_resolve_chromedriver()` 命中 `TWITTER_CHROMEDRIVER` 即返回，不做主版本复核（主采集仍 `--version` 比对） | ⬜ 记录（建议 print-path 带版本） |

### 数据验证要点

- 请求 §1 三个数字**逐项复算命中**：`wc -l` = 25269；`grep -c` 不匹配 = 53（末条 `24594:2026-10-23 11:40`）；
  `awk NR==24070` = `2026-10-21 13:40:01`、`sed -n 24104p` = `2026-10-21 17:40:05 … 154 与本机 Chrome 155`。
- 告警修法探针（合成日志，未动生产数据）：有 24h 内命中 ⇒ 取**最近**一条并带 `最近一次 10-26 06:10`；只有 9 天前 ⇒ `None + log:stale`。
- 平台：`--check` = compatible / `156.0.8078.47` / `stable_compatible=true`（rc=0）；`--print-path` → 稳定指针；
  `--ensure` = `noop`；guard `--watch` 静默 rc=0；单次 `--print-path` 实测 **0.86/0.86/0.88s**（文档写 0.4s，低报）。
- 变异（8 组全红）：M1 `_ready`→verdict（7 failed）、M2 裸 `upgrade`、M4 指纹退回三项、M5 `--check` rc 用 verdict、
  M6 `rc=3` 当失败、M7 去 flock、M8 去 `upgraded` 事件分支；**M3 告警回退分支改回正序扫 ⇒ 无从变红**
  （`driver_facts()` 在 ops profile 不入本仓，`tests/` 零引用）。
- 复跑：bootstrap **21 passed**、env 新文件 **19 passed**、全量 **370 passed / 2 deselected**（343+27）；
  跑后 `git checkout -- data/snapshot.json overview.json timestamp.json` 已还原。
- 治理：`origin/main == HEAD == 4b54e10`、`rev-list --left-right --count` = `0 0`、无 force/amend、`AGENTS.md` 未动、crontab 未改。
- 并发注记 G-1：评审中 `b9207f6`（采集前置 `--ensure`）由另一 ops 会话追加并推送，已纳入审计（SEC-1 的并发窗口正由它放大）。


---

## 2026-10-26 — chromedriver 守卫未闭合项闭环 delta2 复审 (63e9368 + bb60333)

- **review者**: Security Reviewer (review profile, L2)
- **范围**: 已 push `63e9368`（LR-CDG-007 预算 / LR-CDG-008 注入复核 / Q-4 rc 恒 0 + 新钉子）/ `bb60333`（docs §4.2）；`origin/main...HEAD` = `0 0`（前后各核一次）
- **Tracking**: LR-CDG-007 ✅ **已闭合**; LR-CDG-008 ✅ **已闭合**; Q-4 ✅ **已闭合**（harness 前提首次拿到源码级证据）;
  回退钉子 ✅ **已落地**; 新增 LR-CDG-009 RIG-3 / LR-CDG-010 RIG-4 / LR-CDG-011 OBS-6 / LR-CDG-012 TST-3（均 🟡，下一批）; findings_open 4
- **状态**: ✅ **PASS — 86/100**（无 🔴；4 项 🟡 属标注/覆盖面类，不阻塞）
- **报告**: documents/reviews/llm-radar-chromedriver-guard-review-delta2-v1.0-20261026.md
- **实现 prompt**: ✅ 已生成（下一批 4 项，见报告 §7）

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-CDG-007 | 🟡 | 采集前置 `ensure` 无总预算（最坏 990s） | ✅ **闭合**（`ensure(deadline)` + `--ensure --deadline 60`；真 subprocess 探针 0.00/1.00/2.01s 收口；变异 M2 红） |
| LR-CDG-008 | 🟡 | X 采集注入路径零版本复核 | ✅ **闭合**（`_target_major`/`_driver_major` 三分支 + stderr 告警；变异 M3 2 failed；真机 driver major=156） |
| Q-4 | 🟡 | `--watch` rc 语义未定义 | ✅ **闭合**（全出口 0 + 异常兜底成正文；`cron/scheduler_script.py:526` rc≠0 → `cron/scheduler.py:1559` 独立 alert 前提核实成立） |
| 钉子 | 🟡 | 回退分支零钉子（变异无从变红） | ✅ **闭合**（`tests/test_report_driver_facts.py` 5 例；变异 M1 1 failed） |
| LR-CDG-009 / RIG-3 | 🟡 | 预算在首步 `check` 耗尽 ⇒ 报成 `no_manager`（文档写 `deadline`）；两条钉子靠 stub `_run` 才为真 | ⬜ 下一批（探针实测：`action='no_manager'`, manager 实际可用） |
| LR-CDG-010 / RIG-4 | 🟡 | 注入被拒后先回落 `shutil.which('chromedriver')` 且**零复核** ⇒ 「回退缓存扫描」不是实际落点（探针：目标 156 仍返回 PATH 的 154） | ⬜ 下一批（钉子把 `which` stub 成 None 故未覆盖） |
| LR-CDG-011 / OBS-6 | 🟡 | 60s 预算非端到端：两入口 `--print-path`(check timeout=90) 各一次 ⇒ shell 最坏 ≈240s，文档「990s→60s」高报 | ⬜ 下一批（`--ensure` JSON 已带 `stable`，可删二次 print-path） |
| LR-CDG-012 / TST-3 | 🟡 | 钉子跨仓依赖未版本化 `~/.hermes/profiles/ops/scripts/llm-radar-collect-report.py` + skipif ⇒ 换机静默跳过，`381` 与 M1 变红仅本机成立 | ⬜ 下一批（建议 `driver_facts()` 收进本仓） |

### 数据验证要点

- 复跑：`test_report_driver_facts.py`+`test_chromedriver_bootstrap.py` **30 passed**（5+25）；`test_twitter_collector.py` **108 passed**；全量 **381 passed, 2 deselected**（98.16s）；跑后 `git checkout -- data/snapshot.json overview.json timestamp.json` 已还原。
- 变异 4 组全部真跑全红：M1 回退改正序 **1 failed**（`test_fallback_takes_latest_recent_hit`，形态为 `msg=None` 的 TypeError）、M2 `budget→base` **1 failed**（观测 upgrade timeout=300）、M3 去注入复核 **2 failed**、M4 `--watch` 失败 rc=1 **2 failed**；改名/还原后逐项复绿（25 / 5 / 108 passed），ops 报告脚本 sha256 复原 `011f9c0a…68e0`。
- deadline 探针（假 manager，真 subprocess）：预算 0 ⇒ 0.00s `no_manager`；预算 1 ⇒ 1.00s `no_manager`；预算 2（check 快/download 慢）⇒ 2.01s **`deadline`**（`detail='预算耗尽: 放弃 download 重试'`）⇒ 边界收口成立、标签在首步失真。
- LR-CDG-008 探针：目标 major=156 / 注入 154 ⇒ stderr 告警「主版本 154 ≠ 目标 Chrome 156」；随后解析落点 = **PATH 上的 154 驱动**（`source='PATH'`）。
- 清口径判定：Q-1 **接受「告警 + `add --path` 指令」不自愈**（自愈会把写面扩到 manager 配置；本机现 `stable_compatible=true` 已注册，属一次性配置债）；Q-2 **接受 60s**（check 1.19s + iCloud copy 亚秒级；需 download 时交回 :05 全预算守卫），但要求按 OBS-6 修正最坏等待表述与「三入口同用 60s」的说法（:05 守卫实际无预算）。
- 治理：`origin/main...HEAD` = `0 0`（前后各一次）、无 force/amend、`AGENTS.md`/crontab/`.cli-registry.yaml`/`_verify()` 未动；ops cron `llm-radar-chromedriver-guard`（`5 7-23 * * *`, no_agent, 薄壳）口径一致。
---


## 2026-11-03 — CL007 CLI 中断收敛（Ctrl-C 守卫）复审 (14dc48f)

- **review者**: Security Reviewer (review profile, L2)
- **范围**: 本地 `ahead 1` 未 push 的 `14dc48f fix@cli: Ctrl-C 守卫覆盖 import 期并统一 exit 130 (CL007)`（10 文件 +304/−35）；基线 `db61a76`；规范真源 `cli-args-reference.md` v1.28 §11/§7（只读）
- **Tracking**: 硬条 4/4 **达标**（§11.1-1/-2/-3/-4 各有独立取证）；变异 M1–M6 全红（M3 精确 9F/3P）+ 补充 M6b/M6c 鉴别力对照；新增 🟡 6 + 🟢 3（均下一批）; findings_open 6
- **状态**: ✅ **PASS — 91/100**（无 🔴；核心四条硬条实测闭环）；`authorized_for_push = YES`
- **报告**: documents/reviews/llm-radar-cli-interrupt-guard-review-v1.0-20261103.md
- **实现 prompt**: ✅ 已生成（下一批 7 项，见报告 §10）

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-CLI-001 | 🟡 | 仓门禁 `hm check cli . --strict` 仍 ❌（中断收敛 7/8，缺 `scripts/mcp-protocol-demo.py`；基线 2/8） | ⬜ 下一批（demo 补 5 行守卫，或门禁登记豁免） |
| LR-CLI-002 | 🟡 | wrapper `--json` 模式 env 段中断的人类提示写 stderr **全丢**（out 58B / err 0B；trap 首行 `echo >&2` 探针亦 0B）；`exec 3>&2` + `>&3` 实测恢复 81B | ⬜ 下一批（模板侧 fd3 修正 + shell 级钉子） |
| LR-CLI-003 | 🟡 | `_rerun_line()` 无 shell 引号 ⇒「可复制命令」对含空格/`;` 的实参语义漂移 | ⬜ 下一批（`shlex.join`；wrapper 侧 `printf %q`） |
| LR-CLI-004 | 🟡 | 静态回退钉子只断言字符串 `cli_interrupt` 出现（注释即满足）：M6b 删代码留注释仍绿，M6c 连注释删才红 | ⬜ 下一批（锚定 `__main__` 段切片 + `emit(`） |
| LR-CLI-005 | 🟡 | 验收命令不可复现：非交互 shell 后台作业继承 `SIGINT=SIG_IGN` ⇒ `lr fetch qbitai & …kill -INT` 7/7 `rc=0` 零提示；加 `set -m` 后 7/7 `rc=130` | ⬜ 下一批（handbook §六 + 交接模板补 `set -m`） |
| LR-CLI-006 | 🟢 | handbook 写「11 例」，实测 12 例 | 📝 记录（改数字） |
| LR-CLI-007 | 🟢 | `emit()` 写 stdout/stderr 无 `OSError` 兜底（`\| head` 关管道 + Ctrl-C ⇒ BrokenPipeError 覆盖文案） | 📝 记录（待确认 T-2） |
| LR-CLI-008 | 🟢 | bash 侧手抄第二份文案（§11.2「禁手抄第二份」）；人类模式首行多前导 `\n` | 📝 记录（换模板时改调单源） |
| LR-CLI-009 | 🟡 | 受审笔 subject 含 CJK 与 CL008「全英文」冲突：`hm check commit` 默认 ✅ / `--strict` ❌（31 条新笔同病，含 6 笔历史 review 笔） | ⬜ 待用户裁定（T-4：默认 / 仓级 strict / 只管新笔） |

### 数据验证要点

- 复跑：`test_cli_interrupt.py` **12 passed**、全量 **427 passed / 2 deselected**（95.32s，基线 `db61a76` worktree **415 passed** ⇒ 427 = 415 + 12，零回归）、`test_cli.py + test_gitflow.py` **62 passed**；`cl007_guard_matrix.py` **6/6 PASS**、`cl007_a4_probe.py` **3/3 rc=130 envelope_ok=True**（stdout 恰好 58B 单行信封）。
- 真实路径（关键取证）：交接单原样命令 7/7 `rc=0`（SIGINT 被 `SIG_IGN` 继承，**易误判守卫失效**）；`set -m` 后 7/7 `rc=130` + 两行提示 + 零 traceback。wrapper env 段 0.02–0.40s 7/7 `rc=130`。
- import 期护栏：`sys.settrace` 在 `json/__init__.py` / `socket.py` / `shutil.py` / `flclash_proxy.py` 四个真实 import 点注入 KeyboardInterrupt ⇒ 全部 `SystemExit=130`、零 traceback；AST 扫描确认 collector 模块级 54 条执行语句全轻量（重依赖确已惰性化，无回漂）。
- 变异：M1 1F / M2 1F / M3 **9F 3P**（3 绿为无 rc 断言的层）/ M4 1F / M5 1F / M6 1F（静态钉子仍绿）；M6b 静态绿、M6c 红；三文件 `sha256` 逐字节还原 + `py_compile rc=0`。
- 门禁：`hm check cli . --strict` = `中断收敛 7/8`（基线 2/8）⇒ 净改善未闭合；`AGENTS.md`/`CLAUDE.md`/`.cli-registry.yaml`/crontab/`_verify()` 未动。
- 测试脏产物：`git checkout -- timestamp.json overview.json data/snapshot.json` 已还原；`git status --short` 空。
- 口径事实：`hm check commit`（默认）✅；`--strict` 把 `14dc48f` 计入 CL008 中文 subject 违规（31 条新笔同病）⇒ 本审维持 PASS、不单方面 amend 受审 hash，CL008 执行口径交用户裁定（T-4）。

## 2026-11-03 — CL007 CLI 中断收敛 delta 复审 (9b777b6)

- **review者**: Security Reviewer (review profile, L2)
- **范围**: 本地 `ahead 1` 的 `9b777b6 fix@cli: CL007 复核轮 — demo 入口补守卫 + 重跑行 shell 引用 + 钉紧静态判据`（4 tracked +61/−12 + 1 gitignored wrapper）；基线 `df00d9c`（= push 前 `origin/main`）；只处置上轮 §10 的 5 条 + 2 条附带，未扩域（`tasks/al-*.py` 未触）
- **Tracking**: 5 项 ✅ 闭合（001/002/003/005/006）+ 1 项 🟡 部分（004）；无 🔴；新增 🟡4 + 🟢2，全部下一批；findings_open 6
- **状态**: ✅ **PASS — 92/100**；`authorized_for_push = YES`
- **报告**: documents/reviews/llm-radar-cli-interrupt-guard-review-v1.0-20261103.md（§12 追加，前 §1–§11 未改）

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| LR-CLI-001 | 🟡→✅ | demo 入口补守卫：`hm check cli` 中断收敛 **7/8 → 8/8**（基线 worktree 实测 ❌ 缺 `mcp-protocol-demo.py`）；D1 只留注释 ⇒ 2 failed | ✅ 闭合 |
| LR-CLI-002 | 🟡→✅ | wrapper `exec 3>&2` + 提示走 `>&3`：实测 58B 信封 / **80B 两行提示**；D4 变异（→`>&2`）0B | ✅ 闭合（**申报的 59B 不可复现**，实为 80B） |
| LR-CLI-003 | 🟡→✅ | `_rerun_line` 改 `shlex.join`：D2 ⇒ 1 failed/13 passed；12 组对抗 argv 在 bash+zsh 复粘 **48/48** 等价 | ✅ 闭合 |
| LR-CLI-004 | 🟡→🟡 | 静态钉收紧到 `__main__` 切片 + 行锚定：D1 红、报错串精确、sha256 还原；但 X1（吞中断+死 `emit(` ⇒ 绿）、X2/X3（合法写法被误杀）⇒ 应改 AST | 🟡 部分（N2） |
| LR-CLI-005 | 🟡→✅ | handbook §六 补 `set -m` + SIGINT=SIG_IGN 原因注；`set -m` 下 6/6 命中 trap 均 130+提示 | ✅ 闭合 |
| LR-CLI-006 | 🟢→✅ | 14 例 / 8 入口与实际一致（`14 passed`） | ✅ 闭合 |
| LR-CLI-008 | 🟢→🟢 | 引号风格差异**接受**：语义等价已证（48/48）；附条件 = 规范写「语义等价 + 各自 shell-quote」，并注明 `printf %q` 的 `$'...'` 非 POSIX | 🟢 接受（R1） |
| LR-CLI-009 | 🟡 | 用户裁定维持现状；实测 `hm check commit`（默认）✅ rc=0，同笔中文 subject 仅入 warning | 🟢 维持（不动 hash） |
| **SEC-1** | 🟡 | wrapper 修复只存在于 gitignored 生成物，仓内**无 tracked 模板/补丁片段**（上轮 Q2 附加约束② 未落地）⇒ `install.py --force` 重生成即静默退回 fd2 缺陷 | ⬜ 下一批（最高优先） |
| **N1** | 🟡 | `ENTRIES` 与自动发现集未对齐：D3 删掉 demo ⇒ 13 passed + 静态钉绿 + `hm check` 仍 8/8（两层同时失明） | ⬜ 下一批 |
| **N2** | 🟡 | 静态钉是正则「共现」判定：X1 假阴性、X2/X3 误杀 ⇒ 改 AST（`Try`/handler/`Call(emit)`） | ⬜ 下一批 |
| **N4** | 🟡 | 交接单数字口径：`test_cli+gitflow` 实为 **62**（非 64，基线同 62 非回归）、stderr 实为 **80B**（非 59B） | ⬜ 下一批 |
| **N5** | 🟢 | demo 无 `terminate`/`finally`：脚本化 `kill -INT <pid>` 打断 ⇒ `Popen` 起的 mcp-server 留活（终端 Ctrl-C 打整个 pgroup 则不会；静态判定，未端到端构造） | ⬜ 下一批 |
| **N6** | 🟢 | `hm check cli . --strict` 整体 ❌ 系既有 ⚠️ 项（help 打印规范 / tool 检查点）在 strict 下升红，基线同 ❌ ⇒「8/8」是行级判据 | ⬜ 下一批（文档） |

### 数据验证要点

- 复跑：`test_cli_interrupt.py` **14 passed**、全量 **429 passed / 2 deselected**（93.38s；基线 427 ⇒ +2 = 新钉 1 + demo 参数例 1，零回归）、`test_cli.py + test_gitflow.py` **62 passed**（申报期望 64 为笔误）、`cl007_guard_matrix.py` **6/6 PASS**；`py_compile` 三文件 rc=0。
- 门禁：`hm check cli` 中断收敛 baseline worktree `❌ 7/8（缺 mcp-protocol-demo.py）` → HEAD `✅ 8/8`；`--strict` **整体仍 ❌**（既有 ⚠️ 升红，与本笔无关）。
- wrapper 侧（**按「trap 是否真命中」分类，不只看 rc**）：现状 `>&3` ⇒ stdout 58B / stderr **80B**（命中 trap 的 7 例全同）；D4 `>&2` ⇒ stderr **0B**（命中 trap 的 7 例全同），信封 58B 不变。
- **机制修正（本审新增）**：缺陷条件不是「trap 恒不可写 fd2」，而是「信号落在 `2>/dev/null` 作用域内的长执行段」时 trap 在重定向仍生效的上下文运行。构造法：`_hold 2>/dev/null`（bash 函数内 `sleep 0.05` 循环）⇒ fd3 变体 2/2 = 80B、fd2 变体 2/2 = 0B（trap 均命中）。因此 D4 **只在 env 段窗口内红**，0.6s 窗口会「假绿 80B」（那时 `load_environment` 已结束）；外部命令 `sleep 4 2>/dev/null` 因 bash 延后 trap 至子进程结束而无法复现。
- 变异（在 `git worktree --detach 9b777b6` 副本执行，主工作树零改动）：D1 2F / D2 1F / D3 13P 全绿（⇒ N1）/ D4 6/6 0B；追加 X1 静态绿+行为红、X2 静态红、X3 静态红而行为绿；6 组变异后逐一 `git checkout --` 并复核 sha256 同值（`704b664c…` / `7adfcd37…` / `74722feb…`）。
- 预存窗口：launch→`trap … INT` 安装 **8.8–15.0ms**（n=6；当前负载 8.4 冷启离群 **348.2ms**），此窗口内 bash 按默认处置 `rc=130` 但零提示，属调度噪声（与 Q3 已接受的启动段同类；handbook 示例用 `sleep 3` 不会触到）。
- 安全：新增行凭据扫描零命中；`AGENTS.md`/`CLAUDE.md`/`.cli-registry.yaml`/crontab/`_verify()` 未动；`exec 3>&2` 在 `2>&-` 下不硬失败（rc=130、信封 58B 完好）。
- 收尾：`timestamp.json` / `overview.json` / `data/snapshot.json` 已 `git checkout` 还原；并发他线落下的未跟踪文件 `documents/ops/cl007-cli-interrupt-guard-v1.0-20261103.md` 未纳入本笔。

## 2026-11-29 — LLM-RADAR-CL018 采集器实体去重 设计评审 (de8f97e → 订正)

- **review者**: Security Reviewer (review profile, L2)
- **范围**: `[2/6] 设计评审` — 只读 `documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.0-20261129.md`（v1.0 / 270 行 / `de8f97e`）；需求源 `cache/draft/TODO-20261129.md:10`；未改源码/数据、未 push
- **Tracking**: RIG-1~RIG-4（P1）×4 + RIG-5~RIG-9（P2）×5 + SEC-1；待确认 Q4；findings_open 10
- **状态**: ⏳ CONDITIONAL PASS — 77/100 (B)（v1.1 修 4 项 P1 后 delta 复审）
- **报告**: documents/reviews/llm-radar-cl018-dedup-review-v1.0-20261129.md
- **实现 prompt**: ⬜ 未生成（COND ⇒ 方案 v1.1 + delta 复审通过后再出）
- **订正说明**: 本条覆盖同一步骤前一进程的 82/100 条目。本轮真跑 `merge_entities`（tmpdir 沙箱）发现 **D2-A「保先出现 id」在设计所依赖的入口路径不成立**（`_merge_single` 覆盖 `id`），据此下修方案正确性并新增 RIG-1/RIG-2；键碰撞、合并模拟、引用盘点等既有数字全部复现。

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| RIG-1 | 🟡 P1 | 入口名称命中经 `_merge_single`（L1870-1878，只跳 `updated_at`）覆盖主 id，L1763 丢弃字典键 ⇒ 实测 id 翻转为 `hy4-flash`，与 §3/T2 相反；连带 changelog 条目被存活过滤静默丢弃而 `stats.updated_this_period` 仍计数（实测 changelog 0 / updated 1）；同批两条同键到货时 `updated_this_period=2` | ⬜ 合并后强制 `updated['id']=old['id']` + T8 |
| RIG-2 | 🟡 P1 | 命中路径绕过 L1731-1746 的 14 天新鲜度过滤，且 `_merge_single` 对非空字段无新旧取舍（实测 hot 45→10、`last_event_date` 11-22→11-16）；D1-A 使该路径成为主路径 | ⬜ 入站更旧则不覆盖热度/日期 + 用例 |
| RIG-3 | 🟡 P1 | `alias_out` 只由 `_fuzzy_name_dedup` 写；入口分支（L1714-1719）丢弃 `item_id` 且无 alias 记录，而 hotspot `related_llms` 用抽取原始 id ⇒ 新到货变体引用悬空；A4 只查单一 `hy4-flash` | ⬜ 两处合并点共用 alias；A4 改守恒判据 |
| RIG-4 | 🟡 P1 | T6 断言 `len(llms)==76` 钉在 cron `40 * * * *` 每小时重写的活数据上，AGENTS.md §13.1 又以 pytest 为提交门禁 ⇒ 长期假红 | ⬜ T6 改不变式（键无重复 + stats 一致 + 目标键 1 条），条数断言移 frozen fixture |
| RIG-5 | 🟡 P2 | A3 内联键是简版（缺去括号/去后缀），与实现键不一致（`混元Hy4 flash（预览）`：`混元hy4flash` vs `混元hy4flash(预览)`）、`≤76` 不可证伪；A4 单 id 且无守恒 | ⬜ A3 调用实现键；A1/A2 与 T6 分离 |
| RIG-6 | 🟡 P2 | 键序把 NFKC/去空白排在去后缀之后 ⇒ 全角后缀与零宽尾字符漏归并（`智谱ＡＩ` vs `智谱AI`；`阿里 云\u200b`）；194 名两序 0 漂移 ⇒ 零回归 | ⬜ 改序 NFKC→去括号→去空白→去后缀→lower + 全角用例 |
| RIG-7 | 🟡 P2 | 删除全部空白引入**拼接型碰撞**（`Llama 3 8B` ≡ `Llama38B`），风险表未声明、T4 未钉；现行数据 0 命中 | ⬜ §7 增行 + 反向用例 |
| RIG-8 | 🟡 P2 | MCP 旁路 `scripts/llm-radar-mcp-server.py:142 merge_entities` 按 name 精确匹配、无尾部去重、自生成 id，经 `POST /api/submit` 暴露；crontab/registry 无该脚本（非调度路径） | ⬜ 旁路声明 + OBS-4；Q4 裁定（推荐登记） |
| RIG-9 | 🟡 P2 | 文档精度：OBS-2 误称 `hunyuan` 3 处无对应实体（实测 `id=hunyuan` 存在；悬空仅 `hunyuan-hy4` 1 处）/ 风险表实为 R1-R4 / stats 行号 L1836-1844 / D2 确定性需留存排序限定 / revert 未交代数据侧 / §2.1「类方法」措辞 | ⬜ 逐条改写 |
| SEC-1 | 🟡 | 键放宽使外部文本更易命中既有实体，`_merge_single`（L1873-1877）与 `_fuzzy_name_dedup`（L2317-2324）对非空字段无条件覆盖（含 name/描述）⇒ 污染面变宽未声明；建议修 RIG-2 的日期取舍同时收窄 | ⬜ 方案增安全声明；跨 provider 只并 id 另立项 |

### 通过 / 观察

| # | Severity | Title | Status |
|---|----------|-------|--------|
| O-1 | 🟢 | 根因成立且定位准确：`normalize`（L2265-2273）只有 `strip()`、无 NFKC，与内层 docstring L2266「去空格」不一致；6 处锚点仅 stats 行号偏 2 行 | 确认 |
| O-2 | 🟢 | 键碰撞可复现：完整五步键全量 52/31/34/77→76，仅 1 组碰撞=目标对（比 A3 简版键更强的判据） | 确认 |
| O-3 | 🟢 | 合并模拟与 §3/T2 逐字段吻合（id/hot 45/温热/2026-11-22/url/tier/provider/capabilities）；邻接 `混元Hy4` 键 `混元hy4` 保持独立 | 确认 |
| O-4 | 🟢 | 空键隐患实证：两条 `name=""` 现行并成 1 条（丢掉 `empty-b`）⇒ T7 必要；需补「两条都存活」断言 | 确认 |
| O-5 | 🟢 | 范围守界：未动前端/调度/保留窗口/`_verify()` 阈值；OBS-1/OBS-3 挂账合理；无新增依赖 | 确认 |
| O-6 | 🟢 | 既有回归面 15 例全绿（`15 passed in 0.03s`）；`_verify()` 不查引用完整性 ⇒ 悬空引用只能靠判据兜 | 确认 |

### 数据验证要点

- **碰撞复算**：完整五步键对现行 194 实体分组 ⇒ providers 52/0 dup、people 31/0、tools 34/0、llms 77→76 且唯一 dup 组 `混元hy4flash`；与方案 §0 一致。
- **合并规则**：设计键 + 现行合并循环 ⇒ `len=1`、`id=hunyuan-hy4-flash`、`hot 45`、`温热`、`2026-11-22`、`capabilities=[轻量推理,低成本]`，与 §3/T2 一致；`name` 由后到货覆盖（`混元 Hy4 flash`）。
- **真跑 `merge_entities`（tmpdir 沙箱）**：入口名称命中后 `id` 变 `hy4-flash`、`hot 45→10`、`led 11-22→11-16`、`changelog` 被过滤为空而 `updated_this_period=1`；同批两条同键到货终态 1 条但 `updated_this_period=2`。
- **键序**：`智谱ＡＩ` 设计序 `智谱ai` vs 前置 NFKC `智谱`（`智谱AI` 设计序即 `智谱`）⇒ 分裂；`阿里 云\u200b` 设计序 `阿里云` vs 前置 `阿里`；194 名两序 0 漂移。
- **引用面**：9 个 host-field 组合共 416 条 `related_*`、悬空 48（hotspots 86/73/110/16 → 7/12/5/1；llms.related_people 47/11；people 17/3、31/2；tools 10/5、26/2）；方案 §2.3 三行引用现场全对；`hunyuan`×3 并非悬空。
- **旁路**：`grep -rn merge_entities --include=*.py` ⇒ collector（1662/2525/3787）+ `scripts/llm-radar-mcp-server.py`（142/276/508/518/704），后者无 `_fuzzy_name_dedup`。
- **卫生**：探针只读 `data/snapshot.json`；`merge_entities` 探针在 tmpdir 运行（其 timestamp/overview 写入走模块级 DATA_DIR，已 checkout 还原）；提交前 `git status` 仅本笔三文件；未 push。

## 2026-11-29 — LLM-RADAR-CL018 采集器实体去重 delta 复审 v1.1 (970b9c9)

- **review者**: Security Reviewer (review profile, L2)
- **范围**: `[2/6] 设计评审 · delta` — 只核 v1.1 对 RIG-1~4 的修法与 §6 判据；受审件 `documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.1-20261129.md`；未改源码/测试/data、未 push
- **Tracking**: DR-1~DR-4（P1 残留）+ DR-5~DR-9（P2）+ SEC-2；findings_open 10
- **状态**: ⏳ CONDITIONAL PASS — 81/100 (B)（RIG-1 闭环；RIG-2/3/4 残留）
- **报告**: documents/reviews/llm-radar-cl018-delta-review-v1.1-20261129.md
- **实现 prompt**: ⬜ 未生成（COND ⇒ 方案 v1.2 复修后再出）
- **取证口径**: 评审期间他线在同一工作树实施（collector 112+/25−、tests 追加 CL018 段、data 被一轮真实采集改写）⇒ 源码取证固定用 `git show 970b9c9:llm-radar-collector.py`（sha256 d908ddda…，与 HEAD a7895d6 一致），沙箱跑在 tmpdir

### 发现摘要

| # | Severity | Title | Status |
|---|----------|-------|--------|
| DR-1 | 🟡 P1 | RIG-2 残留：`_best_date` 取三字段 max + 单一 stale 标志 ⇒ 多字段入站可绕过闸门。沙箱实测 old(hot42/led today-6) + 入站(hot10/led today-10/recent_activity_date today) ⇒ hot 42→10、led today-6→today-10、last_event 回退；**已落盘实现 ba4e215:1932-1947 沿用同一全局判定 ⇒ 缺陷已进入代码** | ⬜ 改逐字段锚 + T11 混合用例（[5/6] 必查） |
| DR-2 | 🟡 P1 | RIG-3 残留：T5 期望 `{'llms': {...}}`，而 `_fuzzy_name_dedup(items, alias_out)` 无 dim 参数、实测产出扁平 ⇒ 用例必红 | ⬜ T5 改断扁平；嵌套断言移 T9 |
| DR-3 | 🟡 P1 | RIG-3/Q1-A 残留：v1.1 §2 未写「内层 `normalize` 改调 `_entity_norm_key`」（v1.0 L106 有，复修丢失）⇒ 两处接入只落一处，T2/§3.1 去重层断言不可达 | ⬜ §2.1/§2.3.1 补一句显式替换 |
| DR-4 | 🟡 P1 | RIG-4 残留：T6a「键分组无重复 + 目标键 ≤1」与方案 §1.3 自身基线（llms 77/g76/dup1、目标键 2 条）矛盾 ⇒ [3/6] 首次跑必红，A1 的 27 passed 不可达 | ⬜ T6a 改规范形（dup ⊆ 目标组，组内 ids ∈ 两态）；合并后恰 1 条留 A3 |
| DR-5 | 🟡 P2 | A4-1 跨轮比较非不变量（416→423 实测 2 小时漂 7 条），且与「列表去重」在同列表双变体时互斥（当前 0 处） | ⬜ 改同轮 before/after，删「基线 416」 |
| DR-6 | 🟡 P2 | A4-2 写 `dangling(after)-dangling(before) == set()`，整数差与集合恒不等 | ⬜ 改 `== 0` + 新增悬空集合为空 |
| DR-7 | 🟡 P2 | T9 对 `tools.related_llms` 无期望；括注「仅当 tools 维存在同键合并才改写」若照字面实现会漏改（字段维度≠宿主维度） | ⬜ 写明按字段映射维度取表；T9 补断言 |
| DR-8 | 🟡 P2 | OBS-3 的 docstring 描述顺序（NFKC+空白+括号+后缀）与实际（NFKC→括号→空白→后缀）不符 | ⬜ 按 §2.1 表顺序写 |
| DR-9 | 🟡 P2 | §2.2.4 `id(c)` 身份依赖脆弱；L1855-1856 打印仍用原始 changelog 计数 ⇒ 去重后 stats 与提示语分叉 | ⬜ 显式轮次标记；打印同源 |
| SEC-2 | 🟡 | SEC-1 的「RIG-2 收窄污染面」承诺依托 RIG-2，DR-1 证明可绕过 ⇒ 外部文本覆盖既有实体事件字段的通道比声明更宽 | ⬜ 随 DR-1 修；R6 表述改逐字段判定 |

### 通过 / 观察

| # | Severity | Title | Status |
|---|----------|-------|--------|
| O-1 | 🟢 | **RIG-1 真闭环**：沙箱修前 id=hy4-flash/cl_upd=0/upd_this=1；修后 T8 六条断言全 True（id / changelog / stats 三一致） | 确认 |
| O-2 | 🟢 | RIG-2 字段清单与实测回退面一致（last_event*/recent_activity*/last_update* 共 9 字段各 129/31/35 条）；通用 `date` 仅在 hotspots（97）且 hotspots 无 `name`（0 条）⇒ 不入名键分支 | 确认 |
| O-3 | 🟢 | RIG-6/7/8/9 声明类全部落地；MCP 旁路行号复核一致（142/160/172-176/190、/api/submit 506/679/727） | 确认 |
| O-4 | 🟢 | Δ-1（时间衰减污染绝对热度断言）/ Δ-2（`_write_timestamp` L2022 写仓库根）质量高，与跑测脏 overview/timestamp 实测吻合 | 确认 |
| O-5 | 🟢 | **Δ-3 订正上轮评审错误**：stats 块实为 L1834-1843（上轮写 L1836-1844），已复核成立 | 确认（自我订正） |
| O-6 | 🟢 | by-id 分支不动 + OBS-5 裁量正确：实测同 id 回灌旧事件确实回退 hot 42→10，风险真实但与目标路径不同，分开处理合理 | 确认 |
| O-7 | ⚠️ | 过程：实施已在同一工作树并行推进，与「delta 复审后进 [3/6]」顺序冲突；建议 [5/6] 以 DR-1~4 为必查清单 | 观察 |

### 数据验证要点

- **回归面**：`pytest tests/test_dedup.py tests/test_merge.py -q` ⇒ `15 passed in 0.03s`；跑后脏 `overview.json`/`timestamp.json`，已 checkout 还原。
- **基线完整性**：HEAD 已漂到 `a7895d6`（data-only auto-push），collector blob sha256 与 `970b9c9` 同为 `d908ddda159c…52236d` ⇒ 锚点有效。
- **RIG-1**：修前 `id=hy4-flash cl_upd=0 upd_this=1`；§2.2.2 单独生效 ⇒ `id=hunyuan-hy4-flash cl_upd=1`；叠加 §2.2.3 ⇒ T8 六断言 True（hot 42 / led today / total_llms==len）。
- **DR-1**：混合字段入站 ⇒ hot 10、led today-10、last_event 为更旧值 ⇒ 与 RIG-2 承诺相反。
- **T10 计数**：同批两条同键到货 ⇒ 现行 `updated_this_period=2`，§2.2.4 (dim,id) 去重后 =1（断言可达）。
- **T5 形状**：传 `alias_out={}` 实测 `{'hy4-flash': 'hunyuan-hy4-flash'}`，与期望嵌套结构不一致。
- **活数据两态**：`970b9c9`/`a7895d6` 均 llms 77/g76/dup1（目标键 2 条）；工作树（他线跑过一轮）76/g76/dup0 ⇒ T6a 红绿取决于是否已跑采集。
- **引用面**：`a7895d6` 实测 refs_total 423（方案基线 416 已过期），9 组 host-field 中「同列表双变体」0 处 ⇒ A4-1 当前成立但前提未写明。
- **卫生**：探针只读；`merge_entities` 全在 tmpdir + 四个 writer 打桩；未改源码/数据、未 push。

## 2026-12-01 — LLM-RADAR-CL022 文档 frontmatter 存量缺键补齐 实现审计 (e427f10)

- **review者**: Security Reviewer (review profile, L2)
- **范围**: `[5/6] 实现审计` — 实施笔 `e427f10`（12 文件 / 39 键）vs 方案 v1.0（`61f1263`）+ 设计评审 DR-1~DR-4（`bfac5a7`）+ ops 核查（`40c33ad`）；全程只读，未改源码/数据、未 push
- **Tracking**: 无 🔴🟡；D1（DR-2「实施笔说明一句」未写）/ D2（DR-3 未 git mv、未标「已知 ⚠️」）P3 已声明偏差；O1~O5 🟢 观察；findings_open 0
- **状态**: ✅ PASS — 96/100 (A)
- **报告**: documents/reviews/llm-radar-cl022-impl-audit-v1.0-20261201.md
- **实现 prompt**: ⬜ 不适用（实现审计）

### 审计结论

- 一致性 ✅：39 行（topic 12 / version 12 / title 6 / type 5 / author 4）逐字命中方案 §2 表 12/12；既有键 removed=0 / changed=0；12 份新 frontmatter 无重复键；6 条新手册 `title` 与各自 H1 逐字相等（6/6）
- 不变量 ✅：`git show e427f10` 删除行 0；我独立按首处 `\n---\n` 切分比对，正文 12/12 逐字节相同
- 验收（DR-1 增量口径）✅：before 树 `git archive e427f10^` 导出 ⇒ 门禁 33/12/132 → impl 45/0/132（Δ+12）；独立 yaml 复算 ok14/miss12/keys39 → ok26/miss0/keys0；HEAD 现 46/0/133（+1 = ops 核查报告自身入库，与报告 §3 观察 3 一致）
- 范围 ✅：仅 12 份 `documents/` md（状态全 M，无新增/改名/模式变更）；12 份自实施后零漂移（`git diff e427f10..HEAD` 空）
- 安全 ✅：只追加 YAML 标量，12/12 `safe_load` 通过，无 `!!` tag / `: ` / ` #` 冲突、无重复键、无敏感信息；12 份均不入 docs-index（`EXCLUDED_DIRS` + 入口 ③ 只收根与 solutions 顶层）；`type: handoff` 的下游 `hm-handoff-docs` 的 ROOT 固定 hermes-manager ⇒ 本仓 handoff 无消费者，统计无变

### 数据验证要点

- 门禁：`hm check quality .` ⇒ Complete 46 / Issues 0 / rc=0 / Total 133；`hm check naming` ✅ 通过（本 loop 3 份新文档各 1 条 ⚠️：方案 / ops 核查 / 本报告；实施笔零新增文件 ⇒ 零新增 naming 噪声）
- 口径差异：ops 核查写 45/132、现 46/133 的差额 = `40c33ad` 报告自身；`1310275` 改的 `TODO-handoff.md` 在仓根，不在 `documents/` 扫描面
- `hm check all .` 9/11：2 红（CLI 规范 warning ×3 为 collector help 文案；页壳版本戳 web/ 缺 5 页）均为存量/结构，扫描面与 12 份 md 无交集
- 规范面残留：11/12 仍无 `tags`（`document-frontmatter.md` §3 要求 ≥2，门禁 `REQUIRED` 仅 6 键）；6 份既有 `title` ≠ H1 未被本笔扩大（`changed=0`）
- 卫生：before/impl 树均用 `git archive` 导出至 scratch，未 checkout、未写生产数据；审计后 `git status` 仅本笔三件，未 push

