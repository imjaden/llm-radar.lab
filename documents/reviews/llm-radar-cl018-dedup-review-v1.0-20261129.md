---
title: LLM-RADAR-CL018 设计评审 — 采集器实体去重（空格/全半角变体归一键）
topic: llm-radar
type: review
version: 1.0
date: 2026-11-29
author: review
profile: review
tags: [llm-radar, collector, dedup, entity-merge, design-review, LLM-RADAR-CL018]
---

# LLM-RADAR-CL018 采集器实体去重 — review 报告 v1.0

`[LLM-RADAR-CL018] [2/6] 设计评审（design-review）@ 2026-11-29 16:56 CST`

- **日期**：2026-11-29
- **审查者**：Security Reviewer (review profile)
- **级别**：L2（`.review-level.yaml` level: L2，owner Jaden Li）
- **受审件**：`documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.0-20261129.md`
  （v1.0，commit `de8f97e`，270 行）
- **需求源**：`cache/draft/TODO-20261129.md:10`（CL018 条目：归并点在 `llm-radar-collector.py` 实体合并阶段，不在前端；
  验收 = 重跑采集后该组只剩 1 条 + 去重判据进 `tests/`）
- **方法**：源码逐行核对（`merge_entities` / `_fuzzy_name_dedup` / 留存 / changelog 过滤）+ 只读离线探针
  （importlib 加载 collector，禁网络、禁写盘）+ 现行 `data/snapshot.json` 全量键碰撞复算 + 合并规则探针
  （把目标对 name 强制等同后跑现行去重函数，验方案 §3/T2 预期）+ 关键词全仓旁路扫描
- **仓态**：`HEAD = de8f97e` / `git status --short` 空（评审结束复核），未改源码/数据，未 push
- **结论**：**CONDITIONAL PASS — 82/100**（方向与根因成立、证据可复现；5 项 🟡 须在 [3/6] 前落进方案或实施口径，
  其中 RIG-2 / RIG-3 若照原方案实施会留下"引用悬空类"缺口与"活数据假红"钉子）

---

## 1. 结论摘要

1. **根因判定正确且可复现**：现行 `_fuzzy_name_dedup` 内 `normalize()` 只有 `strip()`（`llm-radar-collector.py:2265-2273`），
   内部空格原样保留、无 NFKC ⇒ `混元hy4 flash` ≠ `混元 hy4 flash`；入口 `merge_entities:1706-1713` 为 `e.get('name') == item_name`
   严格相等 ⇒ 两条并存。方案 §1.2 的行号锚点我逐条核对：`1684`（按 id 命中）/`1706-1713`（按名命中）/`1769`（去重循环）/
   `2250`/`2265`/`1834`（stats 重算）**全部准确**，无漂移。
2. **离线碰撞结论独立复核通过**：我用方案的**完整**键（去英文/中文括号 → 去 `NORMALIZE_SUFFIXES` → NFKC → 去全部空白 → lower）
   对现行数据的 194 个实体重扫 —— `providers 52 / people 31 / tools 34` 组数不变，`llms 77 → 76`，
   **全量仅 1 组碰撞 = 目标对**（方案 §0 口径成立，且这是比方案 §6-A3 简化键更强的判据）。
3. **合并规则侧预期与方案一致**：把目标对两条记录的 `name` 强制等同后跑**现行** `_fuzzy_name_dedup`，产出
   `id=hunyuan-hy4-flash`、`hot_score=45`、`hot_level=温热`、`last_event_date=2026-11-22`、`tier=轻量`、`provider_id=tencent`、
   `capabilities=[轻量推理,低成本]` —— 与方案 §3 与 T2 断言逐字段吻合。⇒ 方案 §3 的"归并后长什么样"不是推演，规则侧已验证；
   与 `name=混元 Hy4 flash` 的差异**纯由键匹配**引入（实测 name 由后到货条目覆盖，见 3.3）。
4. **D1/D2/D3 三选 A 成立**（我同意），但 **D3-A 的收集点不完整**：方案只让 `_fuzzy_name_dedup` 写 `alias_out`，
   而 D1-A 下入口 `merge_entities:1706-1713` 的名称匹配分支**同样会丢弃 `item_id`**（`existing[old['id']] = updated`，
   `item_id` 永不入 `existing`）⇒ 新到货的重复实体在入口被吞、其 id 无 alias 记录，同批热点对它的引用**直接悬空**。
   A4 只测字面 `hy4-flash` 一个 id，不能证明该类闭合（RIG-2）。
5. **T6 钉在活数据上是钉子炸弹**：`data/snapshot.json` 由 cron `40 * * * *` 每小时重写，`llms` 条数随当轮数据变动，
   而 T6 断言 `len(llms)==76`。AGENTS.md 把 `pytest` 列为提交前门禁 ⇒ 下次采集后该用例必红，且是"真绿不了的假红"（RIG-3）。
6. **发现第二条写路径未在方案中声明**：`scripts/llm-radar-mcp-server.py:142 merge_entities()` 有自己的一套合并逻辑
   （按原始 `name` 精确匹配、**无** `_fuzzy_name_dedup` 兜底、直接写 `SNAPSHOT_PATH`），经 `POST /api/submit` 暴露（`:506-518`）。
   CL018 修完后该路径仍可重建空格变体重复 ⇒ "去重保证"有旁路（RIG-1，本机 crontab/`.cli-registry.yaml` 未见调度，非生产定时路径，
   故 🟡 而非 🔴）。
7. **安全面**：无凭据/密钥改动、正则为固定字面量（无外部拼接 ⇒ 无注入/ReDoS 面）、前端 `chip()` 走 `esc()`
  （`index.html:533/537`）⇒ 归并改写 name 不引入 XSS。🟡 一项：键放宽后"外部文本 → 命中既有实体 → 覆盖展示字段"的污染面变宽
  （实测 `_fuzzy_name_dedup` 对非空字段**无条件覆盖**，`name` 用后到货原文覆盖既有值），方案未声明（SEC-1）。

---

## 2. 评分表

| 维度 | 权重 | 得分 | 依据 |
|:---|:---:|:---:|:---|
| 需求对齐（归并点在合并阶段 / 验收可复跑） | 25 | 23 | 归并点确实落在 collector 合并阶段，§2.4 明确不动前端；扣 2：第二条写路径（MCP）未声明，验收口径"只剩 1 条"存在旁路解释空间（RIG-1） |
| 根因与证据 | 20 | 19 | 行号锚点 6 处全准；键碰撞复算与方案 §0 一致；扣 1：键顺序论证缺失，导致全角后缀漏归并（RIG-4） |
| 方案正确性 / 完整性 | 25 | 18 | 键函数单源 + 两处接入 + 空键守卫方向正确；扣 4：alias 收集点漏入口分支（RIG-2）；扣 3：引用重映射作用域未量化（RIG-5，实体自身也挂 `related_*`） |
| 测试与验收 | 15 | 10 | T1-T5/T7 覆盖到位、T4 反向用例合理；扣 3：T6 在活数据上钉条数（RIG-3）；扣 2：无"归并前后悬空引用数不增"断言（RIG-2 配套） |
| 风险与回退 | 10 | 8 | 风险表（R1-R4）扎实、离线扫描有据；扣 2：回退口径只写 `git revert`，未交代数据侧（归并已落盘）需从 `data/history`/`data/archive` 恢复 |
| 安全 | 5 | 4 | 无凭据面、固定正则、前端转义 ✅；扣 1：外部文本覆盖既有实体字段的风险面变宽而未声明（SEC-1） |
| **合计** | **100** | **82** | **CONDITIONAL PASS** |

---

## 3. 逐项回答请求 §4 / §9 待确认清单

### 3.1 Q1 = D1（键接入范围）：**取 A ✅**

同意"单源 `_entity_norm_key` + `merge_entities` 名称匹配 + `_fuzzy_name_dedup` 两处接入"。理由不只是"无中间抖动"：
`merge_entities` 的 `changelog` 在 `new_items` 循环内逐条 append（`:1747-1760`），若只在尾部兜底，每一轮都会先落一条 `new`
再被去重吞掉；而 `new_this_period` 直接由 `changelog` 里 `type=='new'` 计数（`:1841`）⇒ B 案会让"新增数"长期虚高。
A 案与方案 §2.2 的自述一致，无异议。

**补充口径（新增要求）**：两处必须共用**同一个** `alias_out` 收集器（见 RIG-2），否则 A 案的"入口接入"会制造一个 B 案没有的新缺口：
入口吞掉 `item_id` 后既不进 `existing`、也不进 alias 表。

### 3.2 Q2 = D2（主 id 归属）：**取 A ✅**

"保留先出现 id + 零启发式"是唯一可复现的选择，C 案破坏 id 稳定性（changelog/引用/`related_*` 全断）确实该否决；
B 案"按被引用最多选"会让主 id 随数据漂移，A4 这类判据将无法写死。

**限定条件（文档精度，非阻断）**：A 案的"确定性"只在不触发留存排序时成立。`merge_entities` 保留段的
`kept.sort(...)`（`len(kept) > 100` 分支）会按日期重排 ⇒ 若某维度超 100 条，"先出现"的顺序在轮次间可能变。
本仓 `llms=77 / providers=52 / tools=34 / people=31`，当前均 < 100 不触发，但方案把"确定性最强"写成无条件结论属于过强表述，
建议加一句限定（并入 RIG-6 文档项）。

### 3.3 Q3 = D3（引用重映射范围）：**取 A，但收口条件没写全 ✅→需补**

方向对（`index.html:534-535` `chip()` 找不到实体返回空串 ⇒ 静默丢 chip，实测存在同类悬空）。
但"范围"与"收集点"两处都需要在方案里写死，证据如下：

- **作用域不止 hotspots**（实测，读现行 `data/snapshot.json`，9 个 host/field 组合）：

  | host | 字段 | 引用数 | 其中悬空 |
  |:--|:--|--:|--:|
  | hotspots | related_llms | 86 | 7 |
  | hotspots | related_people | 73 | 12 |
  | hotspots | related_providers | 110 | 5 |
  | hotspots | related_tools | 16 | 1 |
  | llms | related_people | 47 | 11 |
  | people | related_llms | 17 | 3 |
  | people | related_providers | 31 | 2 |
  | tools | related_llms | 10 | 5 |
  | tools | related_providers | 26 | 2 |

  方案 §2.3 写"一次性重写快照内 `related_*` 四类"，字面够用，但实现提示落在"`merge_entities:1765-1773` 去重循环里按维度收集"，
  而该循环**只遍历 4 个实体维度、不含 hotspots** ⇒ dev 照字面实现极易只扫实体而漏 hotspots（或反之）。
  必须在方案里写成"遍历 `providers/people/tools/llms/hotspots` 五个维度的每个实体 + 按字段对应维度查别名表"。
- **别名表必须按维度隔离**：`related_providers` 只能查 providers 的 aliases；否则一个被吞的 tool id 有可能改写 llms 侧引用
  （字段名与维度靠约定对齐，代码里没有校验）。
- **收集点漏一处**（RIG-2）：入口 `:1706-1713` 合并分支同样丢弃 id。

### 3.4 新增待确认 Q4（我的提问，需 dev/用户裁定）

**MCP 旁路（`scripts/llm-radar-mcp-server.py:142`）本回路修，还是登记 OBS？**
- 推荐：**登记 OBS + 一句可判定依据**（是否仍有 agent 在用该端口；本机 crontab 与 `.cli-registry.yaml` 均无该脚本 ⇒ 当前非定时路径），
  把统一合并留后续立项 —— 与方案 OBS-2"不在本回路夹带"的处理口径一致，避免扩面。
- 若取"本回路修"：最小改法是让该脚本 `import` collector 的 `_entity_norm_key`（或直接复用 `LLMRadarCollector.merge_entities`），
  改动面从 +40 行升到 ~+60 行并需补该路径的单测，[3/6] 工期需相应调整。

---

## 4. 红 / 黄 / 绿清单

### 🔴 阻断项
无。（无不可逆数据/安全后果；RIG-2/RIG-3 均为"照原方案实施即产生缺陷"，属必须先改方案再实施，不需要否决方向。）

### 🟡 必须在 [3/6] 前处置（5 项）

| 编号 | 标题 | 证据 | 修正项 |
|:--|:--|:--|:--|
| **RIG-1** | 第二条写路径（MCP `/api/submit`）绕过去重，方案未声明 | `scripts/llm-radar-mcp-server.py:142-186` 自建合并：按 `name` 精确匹配、无尾部去重、直接写 `SNAPSHOT_PATH`；`:506-518` 经 `POST /api/submit` 暴露；crontab / `.cli-registry.yaml` 无该脚本 | 方案 §1.3 或 §2.4 增一行"旁路声明"，并在 §8 增 OBS-4；按 Q4 裁定选择"登记"或"复用键函数" |
| **RIG-2** | `alias_out` 收集点漏入口分支 ⇒ 新到货重复实体的引用会悬空 | `:1706-1713` 名称匹配后 `existing[old['id']] = updated`，`item_id` 不入 `existing`，当前也无任何 alias 记录 | §2.3 明确"两处合并点都写 alias_out"；A4 改判据为"归并前后五维 `related_*` 悬空总数**不增**（且目标 id 为 0）"，T5 增入口分支断言 |
| **RIG-3** | T6 在活数据上钉 `len(llms)==76` | `data/snapshot.json` 由 cron `:40` 每小时重写；留存上限 100 + 15 天窗口；AGENTS.md 要求提交前跑 pytest | T6 改为不变式断言（四维键集合无重复 + `stats.total_*` 与数组长度一致 + 目标对已归并），条数断言移到 frozen fixture；活数据只做 `pytest.skip` 或无条数断言 |
| **RIG-4** | 键顺序把 NFKC 排在"去后缀"之后 ⇒ 全角后缀静默漏归并 | 实测：`智谱ＡＩ` 按方案序 → `智谱ai`，`智谱AI` → `智谱`（不同键 ⇒ 不合并）；把 NFKC 前置 → 两者均 `智谱`。另：对现行 194 个真实名，两种顺序产出键**完全一致（0 漂移）** | §2.1 顺序改为 **NFKC → 去括号 → 去全部空白 → 去后缀 → lower**，并把"去空白早于去后缀"的理由（`阿里 云` 同样得 `阿里`）写进注释；T1 增全角后缀用例（`智谱ＡＩ` vs `智谱AI`） |
| **RIG-5** | 引用重映射作用域未量化，alias 表未要求按维度隔离 | 见 3.3 表：9 个 host/field 组合、`related_*` 共 416 条引用，悬空 48 条；去重循环 `:1765-1773` 不含 hotspots | §2.3 写死"五维全扫 + 字段→维度映射表 + 表内去重"；验收 A4 增加"各维度引用总数归并前后相等"（数量守恒，防止重写丢引用） |

### 🟡 文档精度（可并入同批，不单独阻断）（1 项）

| 编号 | 标题 | 修正项 |
|:--|:--|:--|
| **RIG-6** | D2-A"确定性最强"过强 | 加限定：某维度超 100 条触发留存排序时"先出现"顺序可变（当前四维均 <100，未触发）；同时 §7 回退行补一句"数据侧恢复走 `data/history/<week>.json` / `data/archive/`，`git revert` 只回代码" |

### 🟢 通过 / 观察（不阻断）

- **O-1 根因与键函数方向正确**：单源键 + 两处接入 + 空键守卫，均与需求书"去空格/全半角统一/小写"逐字对应。
- **O-2 空键守卫确有必要**（实证）：现行实现把两条 `name=""` 的条目并成 1 条（探针：2 条 → `len=1`，`hot_score` 取 20）。T7 是对既有隐患的有效钉。
- **O-3 合并后 name 会带原文空白**（实证）：`_fuzzy_name_dedup` 用后到货 `name` **原样**覆盖（`" OpenAI "` 覆盖 `"OpenAI"`）。
  建议 [3/6] 顺手在合并时对 `name` 做 `strip()`（1 行，不扩面），否则归并后展示层仍可能出现首尾空格。
- **O-4 行号锚点零漂移**：`1684 / 1706-1713 / 1769 / 2250 / 2265 / 1834` 与源码逐条吻合。
- **O-5 无新增依赖**：`unicodedata` 为 stdlib，方案 §4 自述成立。
- **O-6 既有 15 例基线可复现**：`tests/test_dedup.py` 8 例 + `tests/test_merge.py` 7 例，与方案 §5 计数一致（用例数按 `def test_` 逐条点数）。
- **O-7 前端不涉及 XSS 回归**：`chip()`/`esc()`（`index.html:533-537`）已转义，归并只改 name 来源、不改渲染路径。
- **O-8 OBS-1（连字符/点号不合并）划界正确**：与"只做空白/全半角/大小写"一致，避免 `GPT-4`/`GPT4` 误合并，且 T4 有反向钉。

---

## 5. 安全检查（本回路专项）

| 面 | 判定 | 依据 |
|:--|:--:|:--|
| 注入 / ReDoS | 🟢 | 新键只用固定字面量正则 `[\s\u200b\u200c\u200d\ufeff]+` 与 `re.sub(r'\(.*?\)')`，无外部拼接；name 不进 pattern |
| 凭据 / 密钥 | 🟢 | 改动面不含 `.env`/API key；探针只用 `api_key='x'` 桩，未打印任何真实值 |
| 前端 XSS | 🟢 | `esc()` 全路径转义（`:536` title 与 `:537` 文本） |
| 数据污染面（外部文本 → 命中既有实体） | 🟡 SEC-1 | 键放宽（去空白/全半角）使外部抽取的 name 更易命中既有实体；`_fuzzy_name_dedup` 对非空字段**无条件覆盖**（实测 `name` 被覆盖）。既有风险（精确同名已可）但宽度变大。**建议**：方案增一节声明该面 + 既有缓解（`_verify()` 新鲜度/实体数门禁、`confidence` 过滤），并把"名称命中但 `provider_id` 不同 ⇒ 只并 id、不覆盖 name/描述类字段"列为可选收紧项（需另立项，不阻断本回路） |
| 旁路写端点 | 🟢 登记 | `/api/submit` 的 CORS 为 `Access-Control-Allow-Origin: *`（`scripts/llm-radar-mcp-server.py:519-522` 附近），写端点仅 `api_key` 单一校验（`:89-94`）。属**既存**面、非本回路引入，登记随 RIG-1/OBS-4 一并处理，不扩面 |

---

## 6. 数据验证要点（可复跑；本次全部只读）

解释器统一 `/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python`。

1. **键碰撞全量复算（完整键，比 §6-A3 的简化键更强）**
   `providers 52 / people 31 / tools 34 / llms 77`（`stats` 同值）⇒ 键分组后 `dup_groups = {} / {} / {} / {'混元hy4flash': 2}`，
   目标对 = `('hunyuan-hy4-flash','混元Hy4 flash')` + `('hy4-flash','混元 Hy4 flash')`。**仅 1 组，与方案 §0 一致**。
2. **合并规则探针（规则侧，不加新键）**：把两条记录 `name` 强制等同后跑现行 `_fuzzy_name_dedup` ⇒ `len=1`，
   `id=hunyuan-hy4-flash / hot_score=45 / hot_level=温热 / last_event_date=2026-11-22 / tier=轻量 / provider_id=tencent`
   —— 与 §3、T2 断言吻合；`name` 由后到货条目覆盖（与方案 §3 期望 `混元 Hy4 flash` 一致）。
3. **键顺序对照**：`智谱ＡＩ` 方案序 `智谱ai` vs 前置 NFKC `智谱`；`智谱AI` 两序均 `智谱`；`阿里 云`/`腾讯　云`/`Open  AI` 两序同值；
   **194 个真实名两序 0 漂移** ⇒ RIG-4 的顺序调整对现行数据零风险。
4. **空键隐患实证**：两条 `name=""` ⇒ 现行实现 `len=1`（并了）；T7 必要。
5. **引用面盘点**：9 个 host/field 组合、共 416 条 `related_*`，悬空 48 条（按上表逐格相加：7+12+5+1+11+3+2+5+2；`hunyuan` ×3 与 `hunyuan-hy4` ×1 属方案 OBS-2 已声明的既存项，
   我复核 `hunyuan-hy4` 确实只出现在 tool `workbuddy`）。
6. **旁路确认**：`grep -rn "merge_entities" --include=*.py` 命中 `llm-radar-collector.py`（1662/2525/3787）与
   `scripts/llm-radar-mcp-server.py`（142/276/508/518/704）；后者的 `merge_entities` 无 `_fuzzy_name_dedup` 调用。
7. **卫生**：评审全程只读（`json.load` / importlib / 内存探针），结束 `git status --short` 空，`data/*` 未改动。

---

## 7. 治理合规

- 受审件 subject `docs@design: …(LLM-RADAR-CL018)` 符合 `type@scope: subject`；单笔 270 行新增、无并发夹带。
- 需求源（`cache/draft/TODO-20261129.md:10`）与方案 §2.4「不动前端 / 不动调度 / 不动 `_verify()` / 不手改数据」边界一致，
  未触碰 AGENTS.md「Ask First」四项。
- 本报告为 [2/6] 产物，未改源码/数据、未 push（按本次指令）。

---

## 8. 处置建议与优先顺序

1. **RIG-3（T6 活数据断言）** —— 先改测试规格，否则 [3/6] 落地即埋长期假红，会污染后续所有提交门禁。
2. **RIG-2（alias 收集点）+ RIG-5（作用域/维度隔离）** —— 两项同批改方案 §2.3 与 A4 判据，是 D3-A 真正闭合的前提。
3. **RIG-4（键顺序 NFKC 前置）** —— 零风险（194 名 0 漂移）、1 行顺序调整 + 1 个全角后缀用例。
4. **RIG-1 + Q4（MCP 旁路）** —— 先裁定"登记"还是"本回路修"，登记则只需方案加声明与 OBS 条目。
5. **RIG-6 + O-3** —— 文档限定语与 `name.strip()`，随手项。

以上 1-3 落进方案 **v1.1**；4 给 Q4 裁定即可；5 可并入同批。**v1.1 提交后转 [2/6] 复审（delta），复审通过再进 [3/6] dev 实施。**
