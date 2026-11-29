---
title: LLM-RADAR-CL018 设计评审 — 采集器实体去重（空格/全半角变体归一键）
topic: llm-radar-entity-space-variant-dedup
type: review
version: 1.0
date: 2026-11-29
author: review
profile: review
tags: [llm-radar, collector, dedup, entity-merge, design-review, LLM-RADAR-CL018]
---

# LLM-RADAR-CL018 采集器实体去重 — review 报告 v1.0

`[LLM-RADAR-CL018] [2/6] 设计评审（design-review）@ 2026-11-29 CST`

- **审查者**：Security Reviewer（review profile，L2）
- **受审件**：`documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.0-20261129.md`
  （v1.0，commit `de8f97e`，1 file / +270 行）
- **需求源**：`cache/draft/TODO-20261129.md:10`（归并点在采集器合并阶段、不在前端；验收 = 重跑采集后该组只剩 1 条 + 判据进 `tests/`）
- **基线**：`HEAD = de8f97e`、`origin/main..HEAD = 1`、评审开始 `git status --short` 空
- **方法**：源码逐行核对 → 只读离线探针（importlib 加载 collector，禁网、不写 `data/`）→ 真跑 `merge_entities` 于 tmpdir 沙箱
  → 现行 `data/snapshot.json` 全量键碰撞/引用盘点复算。探针：`cache/scratch/cl018_probe{,2,3,4,5,6,7}.py`
- **说明**：本步为同一步骤的重跑；上一进程遗留的未提交草稿（同路径报告 + `.review-level.yaml` 一条）已逐条重算，
  本报告按本轮实测结论重写，`.review-level.yaml` 条目以本轮 findings 覆盖

---

## 1. 结论

**CONDITIONAL PASS — 77/100（B）**。方向、根因、离线取证三者均成立且可复现；但**照 v1.0 原样实施不会产出 §3/T2 承诺的结果**：
设计 D1-A / D2-A 依赖的 `merge_entities` 名称命中分支会把主 id 覆盖成到货方 id（`_merge_single` 不跳 `id`，实测已复现），
"保先出现 id"只在 `_fuzzy_name_dedup` 路径成立、在入口路径不成立。

- 🔴 阻断：无（无不可逆数据/安全问题）
- 🟡 P1 必须修（4 项）：RIG-1（id 覆盖）、RIG-2（旧数据回退）、RIG-3（alias 收集点漏入口）、RIG-4（T6 活数据钉子）
- 🟡 P2 建议同批（5 项）：RIG-5 判据弱于实现、RIG-6 键顺序、RIG-7 拼接型碰撞、RIG-8 MCP 旁路、RIG-9 文档精度
- 🟡 SEC-1：键放宽后"外部文本 → 覆盖既有实体字段"的污染面变宽，方案未声明

**处置**：v1.1 修 RIG-1~RIG-4 + 采纳 RIG-5/RIG-6 的测试与键序修正 → delta 复审 → 进 [3/6]。

---

## 2. 根因与取证复核

### 2.1 必跑命令（真实输出）

```text
$ /opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q
...............                                                          [100%]
15 passed in 0.03s

$ git show --stat de8f97e
commit de8f97e4000d5ca292616a731b6afb4a02a76e2b
 ...ity-space-variant-dedup-design-v1.0-20261129.md | 270 +++++++++++++++++++++
 1 file changed, 270 insertions(+)

$ git status --short          # 跑测后
 M overview.json
 M timestamp.json
$ git checkout -- overview.json timestamp.json    # 已还原；commit 前复核为空
```

跑测后的脏文件与方案 §6 注记一致（本次实测脏 `overview.json` + `timestamp.json`，`data/snapshot.json` 未被这两个测试改动）。

### 2.2 代码锚点逐条核对

| 方案锚点 | 实测 | 结论 |
|:--|:--|:--|
| `1684` 按 id 命中 `if item_id in existing` | L1684 | ✅ |
| `1707-1713` 按名匹配 `e.get('name') == item_name` | L1707-1713（严格相等在 L1711） | ✅ |
| `1765-1773` 尾部模糊去重循环 | L1765-1773 | ✅ |
| `2250-2342` `_fuzzy_name_dedup` | L2250-2342 | ✅ |
| `2265-2273` `normalize` | L2265-2273：去括号 → `strip()` → 去后缀 → `strip().lower()` | ✅ 无 NFKC、无内部空格处理 |
| `1834-1839` stats 重算 | `snapshot['stats'] = {` 实起于 L1836，止于 L1844 | 🟡 偏 2 行 |

根因定性**成立且用词准确**：L2266 内层 docstring 写"去括号、去后缀、去空格、小写"，实现只有 `strip()`（首尾）；
类级 docstring L2251-2260 只承诺"去括号后同名 / 去后缀后同名"，未承诺去空格 —— 所以"实现与 docstring 承诺不一致"针对的是内层 `normalize`，表述精确。
`KNOWN_ALIASES`（L338-346）确无该对，"别名表不适合承载空格变体"的判断成立。

键演算复核（复跑一致）：

```text
normalize("混元Hy4 flash")   = "混元hy4 flash"        normalize("混元 Hy4 flash") = "混元 hy4 flash"
normalize("hunyuan-hy4-flash") = "hunyuan-hy4-flash"  normalize("hy4-flash")     = "hy4-flash"
```

### 2.3 离线取证可复现（完整五步键，比 A3 简版键更强）

用方案 §2.1 的完整键（去括号 → 去后缀 → NFKC → 去全部空白 → lower）对现行快照全量分组：

```text
providers  n= 52  groups= 52  dup=0
people     n= 31  groups= 31  dup=0
tools      n= 34  groups= 34  dup=0
llms       n= 77  groups= 76  dup=1  {'混元hy4flash': [('hunyuan-hy4-flash','混元Hy4 flash'),
                                                       ('hy4-flash','混元 Hy4 flash')]}
```

⇒ 方案 §0 的"四维 52/31/34/77、仅 1 组碰撞 = 目标对"**可独立复现**。

目标对现场复核：`llms[12] hunyuan-hy4-flash / 混元Hy4 flash / hot 42 / 2026-11-22 / updated_at 08:41:53`；
`llms[54] hy4-flash / 混元 Hy4 flash / hot 45 / 2026-11-22 / 14:41:59`；`llms[11] hunyuan-4 / 混元Hy4 / 旗舰 / hot 10` —— 与 §1.1 完全一致。

合并规则侧（把现行 `_fuzzy_name_dedup` 的合并循环原样搬用、仅把键换成设计键）：

```text
len = 1
id = 'hunyuan-hy4-flash'   name = '混元 Hy4 flash'   hot_score = 45   hot_level = '温热'
last_event = '腾讯混元 Hy4 flash 上线首日登顶 OpenRouter'   last_event_date = '2026-11-22'
last_event_url = 'https://www.infoq.cn/article/4iepgG5mZeWPZJ5fzzcB'
tier = '轻量'   provider_id = 'tencent'   capabilities = ['轻量推理','低成本']
```

⇒ 与 §3 与 T2 断言**逐字段吻合**；`name` 确由后到货条目覆盖（这也意味着 name 不具跨轮确定性，见 RIG-9）。
邻接旗舰：`混元Hy4 → 混元hy4`，目标 `混元hy4flash`，两者不等 ⇒ §3"保持独立"成立。

空名隐患实证：两条 `name=""` 现行产出 `len=1`（`hot=20`，保留 `empty-a`，丢掉 `empty-b`）⇒ T7 是有效钉子。

### 2.4 引用现场（`related_*` 全量盘点）

方案 §2.3 三行**全对**：`tencent-hy4-flash-tops-openrouter` → `hy4-flash`、`tencent-hy4-flash-top-openrouter` → `hy4-flash`、
`tencent-hy4-flash-openrouter` → `hunyuan-hy4-flash`；`hy4-flash` 共 2 处引用、`hunyuan-hy4-flash` 1 处。

全仓盘点（只读）：

| host 维度 | 字段 | 引用数 | 悬空 |
|:--|:--|--:|--:|
| people | related_providers | 31 | 2 |
| people | related_llms | 17 | 3 |
| tools | related_providers | 26 | 2 |
| tools | related_llms | 10 | 5 |
| llms | related_people | 47 | 11 |
| hotspots | related_providers | 110 | 5 |
| hotspots | related_people | 73 | 12 |
| hotspots | related_tools | 16 | 1 |
| hotspots | related_llms | 86 | 7 |
| **合计** | | **416** | **48** |

关键事实：**`related_*` 不只挂在 hotspots 上**（`llms.related_people` 47 条，`people`/`tools` 侧另有 84 条），
且 `_verify()`（L2136 起：新鲜度 / 实体数 / 热点数 / URL / 完整性）**不检查引用完整性** ⇒ 悬空引用对质量门禁不可见，只能靠探针或验收判据兜。
另：`id='hunyuan'` 在 `llms[]` 中**存在**（name 混元），故 OBS-2 所述"`hunyuan`（3 处）无对应实体"不成立，实际悬空只有 `hunyuan-hy4`（1 处，tool `workbuddy`）—— 见 RIG-9。

### 2.5 键顺序敏感性（决定 RIG-6 的严重度）

| 输入 | 设计序（去后缀→NFKC→去空白） | NFKC/去空白前置 |
|:--|:--|:--|
| `智谱AI` | `智谱` | `智谱` |
| `智谱ＡＩ` | `智谱ai` ← **不等，漏归并** | `智谱` |
| `混元Hy4 flash　ＡＩ` | `混元hy4flashai` ← 漏归并 | `混元hy4flash` |
| `阿里 云\u200b` | `阿里云` ← 后缀未被识别 | `阿里` |
| `混元Hy4 flash（预览）` | `混元hy4flash` | `混元hy4flash` |

对现行 194 个真实名，两种顺序**键完全一致（0 漂移）** ⇒ 调整顺序零回归风险。
现行数据中 **0 条** name 含全角/多空格/首尾空白（全角后缀漏归并目前是**潜在**缺口，不是现存缺陷）。

---

## 3. Q1-Q3 逐条裁定

### Q1 = D1（键函数接入范围）：**取 A**，附两个硬条件

理由（不止"无中间抖动"）：
1. `new_this_period` 由本地 `changelog` 里 `type=='new'` 计数（L1843），B 案每轮先落 `new` 再被尾部吞掉 ⇒ 新增数长期虚高；
2. B 案下新实体先过 L1731-1746 的 14 天新鲜度过滤，过期变体会被**直接跳过**（`continue`），走不到尾部去重；
3. A 案让变体在同一轮内直接命中既有实体，语义更贴近"同一实体"。

硬条件（否则 A 案比 B 案更差）：
- **必须同时修 RIG-1**：入口命中后的落库动作 `existing[old['id']] = updated` 中，`updated['id']` 已被 `_merge_single` 覆盖为到货方 id，
  而 L1763 `snapshot[dim] = list(existing.values())` 丢弃字典键 ⇒ 主 id 翻转。不修，A 案的"保先出现 id"当场失效。
- **alias 收集器必须两处共用**（RIG-3）：入口吞掉 `item_id` 后既不进 `existing`，也无 alias 记录。

### Q2 = D2（主 id 归属）：**取 A**（保先出现 id + 引用重映射）

- C 案否决理由成立：重算 id 断 `changelog.id`、`related_*`、前端跳转；且 `existing_changelog` 过滤（L1821-1832）按 id 存活判定，重算即全灭。
- B 案否决理由成立：主 id 随引用数漂移，A4 这类判据无法写死。
- **但 A 案的"确定性最强"当前不成立**，两处限定：
  1. 入口命中路径的 id 覆盖（RIG-1）—— 必须在合并后强制 `updated['id'] = old['id']`；
  2. 留存段 `kept.sort(...)`（`len(kept) > 100` 分支，L1806-1811）按日期重排，"先出现"次序届时可变；当前 52/31/34/77 均 < 100 未触发，方案应写入该限定。
- 附带：主 **id** 可稳定，但**记录内容不单调** —— `_merge_single` 对非空字段无条件覆盖且不比较日期（RIG-2）。

### Q3 = D3（引用重映射范围）：**取 A**，收口条件需写死

方向正确（`index.html:534-539` `chip()` 找不到实体返回空串 ⇒ 静默丢 chip）。A 优于 B/C 的理由成立。
但"范围"必须落成四句可执行规格，否则 dev 按字面实现会漏：

1. **遍历五个维度的每个实体**（`providers/people/tools/llms/hotspots`）—— `related_*` 有 47 条挂在 `llms`、84 条挂在 `people`/`tools`，
   而方案给的收集提示落在 L1765-1773 的四维去重循环（不含 hotspots），字面执行容易只扫一侧；
2. **字段 → 维度映射表**（`related_providers→providers` 等），不做模糊匹配；
3. **alias 表按维度隔离**：tool 的别名不得改写 llms 侧引用（字段名与维度靠约定对齐，代码无校验）；
4. **列表内去重但保序**，验收加"引用总数归并前后相等"（防重写丢引用）。

---

## 4. 键语义与过度合并风险

- **顺序不可按 v1.0 写**：`去后缀` 必须排在 `NFKC` 与 `去全部空白` 之后，否则 `智谱ＡＩ` / `阿里 云\u200b` 漏归并（§2.5 实测）。
  建议 `NFKC → 去括号(中/英) → 去全部空白 → 去后缀 → lower`；括号在 NFKC 后只剩半角形态，可省一条正则。
- **字符覆盖**：Python str 的 `\s` 已覆盖 NBSP(U+00A0)、表意空格(U+3000)、U+2007/U+202F/U+2028；显式补 `\u200b\u200c\u200d\ufeff` 正确。
  仍缺 `\u2060`（word joiner）、`\u00ad`（soft hyphen）、`\u180e` ⇒ 建议 `[\s\u200b-\u200f\u2060\ufeff\u00ad]+`（P2）。
  `strip()` 吃 NBSP/U+3000 但吃不掉零宽字符，这正是"去后缀须后置"的机理。
- **过度合并（方案未声明的新风险类）**：删除全部空白会产生**拼接型碰撞**，与"全半角/大小写"不是同一风险面 ——
  `Llama 3 8B` 与 `Llama38B` 键同为 `llama38b`。现行数据 0 命中（全量扫描已证），但该类别会随新命名出现，应显式声明 + 反向用例（RIG-7）。
- **T4 评估**：能挡 `GPT-4`/`GPT4`（连字符保留）与 `混元Hy4`/`混元Hy4 flash`（`混元hy4` vs `混元hy4flash`）；
  挡不住拼接型与全角后缀（后者需先修 RIG-6 才会同键）。
- **空键守卫（T7）**：方向对且必要（§2.3 实测 2→1）。补两点：守卫须同时跳过 `norms[name]/norms[norm_name]/norms[norm_id]` 三处写入，
  并断言"两条空名、id 不同 ⇒ 两条都存活"（现行实现丢掉 `empty-b`）。
- **name 类型**：`item.get('name','')` 在值为 `None` 时会把 `None` 传进 `re.sub` 抛 `TypeError`；现行数据 0 条非 str，
  但入口接入后由外部抽取文本驱动，建议键函数首行 `str(name or '')`（1 行，P2）。

---

## 5. 测试清单与验收判据充分性

### 5.1 T1-T7 对 D1/D2/D3 行为分支的覆盖

| 分支 | 现有用例 | 判定 |
|:--|:--|:--|
| 键等价（空格/全角/零宽） | T1、T3 | ✅ |
| 尾部去重合并结果 | T2 | ✅（覆盖 D2-A 的 dedup 侧） |
| 反向过度合并 | T4 | 🟡 缺拼接型与全角后缀（RIG-6/RIG-7） |
| alias 产出与向后兼容 | T5 | 🟡 只测 `_fuzzy_name_dedup`，入口分支零覆盖（RIG-3） |
| 空键守卫 | T7 | 🟡 需补 id 索引断言 |
| **D1 入口接入（`merge_entities`）** | **无** | 🔴 缺口：合并后主 id、changelog 类型/条数、`stats.updated_this_period` 一致性全无断言 |
| **D3 快照级重映射** | **无** | 🔴 缺口：无实体宿主（`llms.related_people`）、无维度隔离、无守恒断言 |
| 同批两条同键到货 | 无 | 🟡 实测可产出中间重复（id 覆盖 + 字典键残留），最终靠尾部去重收敛，应钉 |

补三条（进 [3/6]）：
- **T8**：`merge_entities` 入口合并 ⇒ `len==1`、`id=='hunyuan-hy4-flash'`、`changelog` 恰 1 条 `update` 且其 id 与实体 id 一致、`stats.updated_this_period==1`；
- **T9**：重映射覆盖 `llms.related_people` 与 `hotspots.related_llms` 两处宿主 + tool 别名不得改写 llms 引用（维度隔离）；
- **T10**：同批两条同键到货（先变体 id 后主 id）⇒ 终态 1 条且 id 稳定。

### 5.2 验收判据

| 判据 | 问题 | 修正 |
|:--|:--|:--|
| A1（22 passed） | T6 若按 v1.0 钉活数据条数，下一次 cron 采集后整个 A1 变红，掩盖真实回归 | T6 改不变式（RIG-4），或 `-k "not real_snapshot"` 分离 |
| A2（`-k real_snapshot`） | 随 T6 规格联动 | 同上 |
| A3（重跑采集 + 内联键） | **内联键是简版**（只有 NFKC+去空白+lower，缺去括号/去后缀）：实测 `混元Hy4 flash（预览）` 实现键 `混元hy4flash` vs 判据键 `混元hy4flash(预览)` ⇒ 可能报 `group_size=0` 而实现已归并；`≤76` 不可证伪 | 判据改为**调用实现本身**（`_entity_norm_key`）或读 `stats`；硬条件写 `group_size==1 且 stats.total_llms==len(llms)` |
| A4（只查 `hy4-flash`） | 单 id 断言挡不住 id 翻转后的反向悬空（`hunyuan-hy4-flash` 消失） | 改"五维 `related_*` 悬空总数归并前后**不增**，目标键下悬空 0，引用总数守恒" |
| A3 降级口径 | 已明确"不得代填输出"、可用 A1+A2+T6 替代，方向正确 | 再补一句：降级只能记 **CONDITIONAL**，不得写 PASS —— A3 是唯一的生产路径证据 |
| 脏文件还原 | 与实测一致（`overview.json` / `timestamp.json`） | 🟢 充分 |

---

## 6. Findings（本批引入 / 由本批放大）

### 🟡 P1 必须在 v1.1 修（4 项，按处理顺序）

**RIG-1 · 入口名称命中覆盖主 id（设计前提被代码现状否定）**
证据（tmpdir 沙箱真跑 `merge_entities`）：

```text
沙箱快照 llms: [hunyuan-hy4-flash / 混元Hy4 flash / hot 42 / 2026-11-22]
到货:          [hy4-flash / 同名 / hot 10 / 2026-11-16]
merge_entities 后: id='hy4-flash'  name='混元Hy4 flash'  hot=10  led='2026-11-16'
设计 D2-A 期望 id='hunyuan-hy4-flash' → 一致 = False
```

机理：`_merge_single`（L1870-1878）只跳 `updated_at`，`id` 被到货值覆盖；L1719 `existing[old['id']] = updated` 的字典键在 L1763 被丢弃。连带后果：
(a) 主 id 变成变体 id，使 `hunyuan-hy4-flash` 的 1 处引用反向悬空，而 A4 只看 `hy4-flash` 恰好漏判；
(b) changelog 条目以 `old['id']` 入账、却按翻转后的 id 做存活过滤（L1821-1832）⇒ 条目被**静默丢弃**，而 `stats.updated_this_period` 仍按本地
`changelog` 计数 ⇒ 两者不一致（实测：`changelog` 0 条、`updated_this_period` 1）；
(c) 同批两条同键到货时，字典键残留会让中间态出现两个同键条目（实测终态 1 条、但 `updated_this_period=2`）。
**修**：合并后强制 `updated['id'] = old['id']`（或 `_merge_single` 跳过 `id`），并加 T8 断言 id / changelog / stats 三者一致。

**RIG-2 · 入口命中路径绕过 14 天新鲜度过滤，字段合并无新旧取舍**
证据：`_merge_single(主条目 hot45/11-22, 旧到货 hot10/11-16)` ⇒ `hot_score 45→10`、`last_event_date 11-22→11-16`、`last_event` 同步回退。
现行属既存行为（严格同名才触发），但 D1-A 把"键相同即命中"变为主路径 ⇒ **旧事件回退热度与日期**的频率显著上升；
且 L1731-1746 的新鲜度过滤只在"新增"分支生效，命中分支不设闸。
**修**：命中分支加"入站日期更旧 ⇒ 不覆盖 `hot_score`/`*_date`/`last_event`"（或复用去重循环"取最高热 + 取最新日期"的语义），并加用例。

**RIG-3 · alias 收集点漏入口分支 ⇒ 新到货变体的引用悬空**
证据：L1714-1719 命中后 `item_id` 永不入 `existing`，当前也无任何 alias 记录；而热点 `related_llms` 用的正是抽取段产出的**原始 id**
（现值 `hy4-flash` 即证明引用取自抽取 id），hotspots 在 L1675 循环里最后处理、其引用不做改写。
**修**：两处合并点共用同一 `alias_out`；A4 改守恒判据（§5.2）。

**RIG-4 · T6 在活数据上钉 `len(llms)==76`**
证据：`data/snapshot.json` 由 crontab `40 * * * *` 的采集器每轮重写并 auto-push（AGENTS.md §3/§11），llms 条数随当轮数据浮动；
AGENTS.md §13.1 又把 `pytest` 列为提交前门禁 ⇒ 该用例会成为长期假红，且与新代码无关。
**修**：T6 只断言不变式（四维键集合无重复、`stats.total_*` 与数组长度一致、目标键恰好 1 条），条数断言移到 frozen fixture；
活数据不匹配则 `pytest.skip`。

### 🟡 P2 建议同批（5 项）

| 编号 | 问题 | 修正 |
|:--|:--|:--|
| **RIG-5** | A3 用简版内联键、A4 只测单 id、无守恒断言 ⇒ 判据弱于实现，存在"实现错但判据绿" | 见 §5.2 |
| **RIG-6** | 键序把 NFKC/去空白排在去后缀之后 ⇒ 全角后缀与零宽尾字符漏归并（`智谱ＡＩ`、`阿里 云\u200b`）；194 名两序 0 漂移 ⇒ 零回归 | §2.1 顺序改 `NFKC → 去括号 → 去全部空白 → 去后缀 → lower`，T1 增全角后缀用例 |
| **RIG-7** | 删除全部空白引入**拼接型碰撞**类（`Llama 3 8B` ≡ `Llama38B`），方案未声明、T4 未钉 | §7 风险表增一行 + 反向用例；保留"全量键碰撞扫描"作为每轮口径 |
| **RIG-8** | 第二条写路径未声明：`scripts/llm-radar-mcp-server.py:142 merge_entities()` 按 `name` 精确匹配、无尾部去重、自生成 id（`name.lower().replace(" ","-")`）、直接写 `SNAPSHOT_PATH`，经 `POST /api/submit` 暴露（crontab 与 `.cli-registry.yaml` 均无该脚本 ⇒ 非调度路径） | §2.4 增"旁路声明" + OBS-4；**Q4 请裁定**：本回路修（复用 `_entity_norm_key`，+~20 行 + 单测）或登记 OBS（推荐登记，理由同 OBS-2 口径） |
| **RIG-9** | 文档精度五处：(a) OBS-2 称 `hunyuan` 3 处引用无对应实体 —— 实测 `llms` 中 `id='hunyuan'` **存在**，实际悬空仅 `hunyuan-hy4` 1 处；(b) 题面称 R1-R5，风险表实为 R1-R4 + 回退行；(c) stats 行号实为 L1836-1844；(d) D2"确定性最强"需加留存排序限定；(e) 回退只写 `git revert`，未交代数据侧（归并已落盘，回滚代码不会让被吞实体自动回来，需从 `data/history`/`data/archive` 或下一轮抽取恢复）；另 §2.1 写"类方法"但用法是实例方法 | 逐条改写 |

### 🟢 通过项（摘）

- 范围守界 ✅：未动前端/调度/数据保留窗口/`_verify()` 阈值；`data/*.json` 不手改；OBS-1（连字符/点号不并）、OBS-3（docstring 修正）挂账合理、不夹带。
- 无新增依赖 ✅（`unicodedata` stdlib）；无凭据面；正则为固定字面量、name 不进 pattern ⇒ 无注入/ReDoS 面。
- 既有回归面 ✅：`test_dedup.py` 8 例 + `test_merge.py` 7 例 = 15，实测全绿。
- §0/§1/§2.3/§3 的数据与现场数字本轮全部复现（除 OBS-2 一处口径，见 RIG-9）。

---

## 7. 安全检查（本回路专项）

| 面 | 判定 | 依据 |
|:--|:--:|:--|
| 注入 / ReDoS | 🟢 | 固定字面量正则，无外部拼接；name 只作被匹配串 |
| 凭据 / 密钥 | 🟢 | 改动面不涉 `.env`/API key；探针用桩值，未打印真实凭据 |
| 前端 XSS | 🟢 | `esc()` 覆盖 `chip()` 文本与 title（`index.html:533-539`），归并不改渲染路径 |
| 数据污染面 | 🟡 **SEC-1** | 键放宽使外部抽取文本更易命中既有实体；`_fuzzy_name_dedup`（L2317-2324）与 `_merge_single`（L1873-1877）对非空字段**无条件覆盖**（含 name/描述类字段）。既有风险（精确同名已可触发），但命中概率与字段覆盖面同时变宽，方案未声明。**建议**：方案增一节声明该面 + 既有缓解（`confidence`/新鲜度门禁），并把"名称键命中但 `provider_id` 不同 ⇒ 只并 id、不覆盖描述类字段"列为可选收紧（另立项，不阻断本回路）。修 RIG-2 的日期取舍可同时收窄该面 |
| 旁路写端点 | 🟢 登记 | MCP `/api/submit` 属既存面、非本回路引入，随 RIG-8/OBS-4 处理 |

---

## 8. 范围、风险与回退

- 风险表 R1-R4 论证扎实（R1 用离线扫描、R2 用 A4、R3 不手改数据、R4 保留去括号/去后缀语义）；缺 RIG-7 拼接型碰撞与 SEC-1 污染面两条。
- 回退：单笔 `git revert` 对**代码**成立（无 schema/依赖变更）；对**数据**不成立 —— 归并一旦落盘，被吞实体只能靠下一轮抽取重现或从 `data/history`/`data/archive` 恢复，需在 §7 写明。

---

## 9. 评分

| 维度 | 权重 | 得分 | 依据 |
|:--|:--:|:--:|:--|
| 需求对齐 | 25 | 22 | 归并点在合并阶段、不动前端；扣 3：MCP 旁路未声明、A3 判据与实现不一致 |
| 根因与证据 | 20 | 19 | 6 处锚点复核、键碰撞与合并模拟全部复现；扣 1：键序论证缺失（RIG-6） |
| 方案正确性/完整性 | 25 | 15 | 单源键 + 两处接入 + 空键守卫方向对；扣 4：RIG-1（id 覆盖使 D2-A 前提不成立）、扣 3：RIG-3、扣 2：RIG-2、扣 1：RIG-7 |
| 测试与验收 | 15 | 9 | T1-T5/T7 可用；扣 3：RIG-4、扣 2：RIG-5、扣 1：缺 D1/D3/顺序用例 |
| 风险与回退 | 10 | 8 | R1-R4 扎实；扣 2：拼接碰撞类 + 回退数据侧 |
| 安全 | 5 | 4 | 无凭据/注入面；扣 1：SEC-1 未声明 |
| **合计** | **100** | **77** | **CONDITIONAL PASS（B）** |

---

## 10. 是否可进入 [3/6]

**暂不进入**。条件与顺序：

1. **RIG-1**（先修）—— 不改，[3/6] 产出与 §3/T2 相反，且 A4 恰在盲区；
2. **RIG-4 + RIG-5** —— 测试与验收规格同批改，否则 [3/6] 一落地就埋假红门禁与弱判据；
3. **RIG-3**（含 §5.2 守恒判据）与 **RIG-2** —— D3-A 真正闭合的前提；
4. **RIG-6**（1 行顺序 + 1 条用例，零回归）、**RIG-7/RIG-8/RIG-9/SEC-1**（声明与文档）；
5. v1.1 提交后做 **delta 复审**（只核 4 项 P1 与 §5.2 判据），通过即转 [3/6] dev 实施。

**待确认（Q4）**：MCP 旁路（`scripts/llm-radar-mcp-server.py:142`）本回路修，还是登记 OBS-4？
推荐**登记**：非调度路径，且改动会扩面到另一脚本与独立单测，与 OBS-2 的处理口径一致；若选择本回路修，[3/6] 工期需相应调整。

---

## 11. 复跑清单（本文所有数字可独立重算）

```bash
cd /Users/jadenli/CodeSpace/llm-radar.lab
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q   # 15 passed
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe.py    # 键碰撞/目标对/引用盘点/空名/键序
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe2.py   # 设计键下的合并结果 + A3 简版键偏差
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe3.py   # 194 名两序漂移 / 顺序敏感用例 / 空名
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe4.py   # §2.3 引用现场 / OBS-2 核对
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe5.py   # _merge_single 新旧取舍
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe6.py   # merge_entities 主 id 翻转（RIG-1）
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python cache/scratch/cl018_probe7.py   # 同批两条同键到货
git status --short   # 期望空
```

探针均只读 `data/snapshot.json`；涉及 `merge_entities` 的两个探针在 tmpdir 沙箱内运行（其 `timestamp/overview` 写入走模块级 DATA_DIR，
故跑后按 AGENTS.md §13.2 立即 `git checkout --` 还原），未改源码与仓内数据。`cache/` 在 `.gitignore` 内，探针不入库 ⇒ 附录给出等价最小判据。

### 附录 · 最小复算脚本（不依赖 scratch 文件）

```python
# key.py —— 设计键（v1.0 原序）与建议序，两函数可互换对比
import importlib.util, json, re, sys, unicodedata
spec = importlib.util.spec_from_file_location("lrc", "llm-radar-collector.py")
m = importlib.util.module_from_spec(spec); sys.modules["lrc"] = m; spec.loader.exec_module(m)
WS = re.compile(r"[\s\u200b\u200c\u200d\ufeff]+")
def k(name):                      # v1.0 序
    n = re.sub(r"\(.*?\)", "", name); n = re.sub(r"（.*?）", "", n); n = n.strip()
    for s in m.LLMRadarCollector.NORMALIZE_SUFFIXES:
        if n.endswith(s) and len(n) > len(s): n = n[: -len(s)]
    return WS.sub("", unicodedata.normalize("NFKC", n)).lower()
d = json.load(open("data/snapshot.json"))
for dim in ("providers", "people", "tools", "llms"):
    g = {}
    for it in d[dim]: g.setdefault(k(it["name"]), []).append(it["id"])
    print(dim, len(d[dim]), {x: y for x, y in g.items() if len(y) > 1})
# ⇒ llms 77 {'混元hy4flash': ['hunyuan-hy4-flash', 'hy4-flash']}；其余三维无碰撞

# merge.py —— 真跑入口命中（沙箱，验证 RIG-1）
c = m.LLMRadarCollector(); c.api_key = "probe"; c._skip_push = True
for a in ("_print_ok", "_print_err", "_print_info", "_print_warn"): setattr(c, a, lambda s: None)
import tempfile, pathlib
t = pathlib.Path(tempfile.mkdtemp()); c.data_dir = t; c.snapshot_path = t / "snapshot.json"
(t / "snapshot.json").write_text(json.dumps({"llms": [{"id": "hunyuan-hy4-flash", "name": "混元Hy4 flash",
    "hot_score": 42, "last_event_date": "2026-11-22"}], "changelog": [], "stats": {}}), encoding="utf-8")
out = c.merge_entities({"llms": [{"id": "hy4-flash", "name": "混元Hy4 flash", "hot_score": 10,
    "last_event_date": "2026-11-16"}]})
print(out["llms"][0]["id"], out["llms"][0]["hot_score"], out["llms"][0]["last_event_date"],
      len(out["changelog"]), out["stats"]["updated_this_period"])
# ⇒ hy4-flash 10 2026-11-16 0 1   （期望 hunyuan-hy4-flash 42 2026-11-22 1 1）
```
