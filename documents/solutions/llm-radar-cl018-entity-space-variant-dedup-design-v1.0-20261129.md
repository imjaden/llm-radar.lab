---
title: LLM-RADAR-CL018 方案 — 采集器实体去重：空格/全半角变体归一键
topic: llm-radar
type: design
version: 1.0
date: 2026-11-29
author: dev
profile: dev
tags: [llm-radar, collector, dedup, entity-merge, design, LLM-RADAR-CL018]
---

# CL018 方案 · 采集器实体去重（空格差异变体）

`[LLM-RADAR-CL018] [1/6] 方案（design）@ 2026-11-29 16:49 CST`

> 目标仓（本文档所在仓）：`/Users/jadenli/CodeSpace/llm-radar.lab`
> 开工基线：`HEAD = 2e39fa6` / `origin/main..HEAD = 0` / `git status --short` 空（16:49 实测）
> 本步**只出方案**：不改源码、不改数据文件、不 push。源码改动在 [3/6] dev 实施。

---

## 0. 结论先行

**一句话**：`llm-radar-collector.py` 的 `_fuzzy_name_dedup()` 内的 `normalize()` **只做首尾 `strip()`，不去内部空格**，
且不做全半角统一 —— 与它的 docstring 承诺（「去空格」）不符。结果是 `混元Hy4 flash` 与 `混元 Hy4 flash`
两个键不同，两个实体并存，中国榜各占一行。

**改法**：把 `normalize()` 提成单源键函数 `_entity_norm_key()`（`NFKC` 全半角统一 → 去全部空白 → 小写，
保留现有「去括号 / 去后缀」语义），在**实体合并阶段**（`merge_entities` 名称匹配 + `_fuzzy_name_dedup` 尾部兜底）
统一使用；并把被合并掉的 id 从 `related_*` 引用里重映射到主 id（否则热点卡片静默少一个模型 chip）。

**离线实测（本次取证）**：用新键对现行 `data/snapshot.json` 四个维度全量扫，`providers 52 / people 31 / tools 34` 组数不变，
`llms 77 → 76`，**全量只有 1 个碰撞组 = 本任务的目标对**，无误合并。

---

## 1. 根因（带行号锚点 + 实测数据）

### 1.1 数据现场

`data/snapshot.json` → `llms[]` 共 **77** 条，目标对按文件顺序第 12 / 第 54 位：

| 位置 | id | name | hot_score | last_event_date | updated_at |
|:--|:--|:--|:--|:--|:--|
| llms[12] | `hunyuan-hy4-flash` | `混元Hy4 flash` | 42 | 2026-11-22 | 2026-11-22T08:41:53 |
| llms[54] | `hy4-flash` | `混元 Hy4 flash` | 45 | 2026-11-22 | 2026-11-22T14:41:59 |

两条 `provider_id` 均为 `tencent`、`tier` 均为 `轻量`、`capabilities` 均为 `["轻量推理","低成本"]`，
`last_event` 都是「上线首日登顶 OpenRouter」的同一次事件 ⇒ **确定同一模型**。

### 1.2 为什么现有去重没兜住

| 环节 | 位置 | 现状 | 后果 |
|:--|:--|:--|:--|
| 合并入口（按 id） | `llm-radar-collector.py:1684` | `if item_id in existing` | 两个 id 不同（`hunyuan-hy4-flash` / `hy4-flash`）⇒ 不命中 |
| 合并入口（按名） | `llm-radar-collector.py:1707-1713` | `if e.get('name') == item_name` **严格相等** | 空格变体不等 ⇒ 当成新实体入库 |
| 尾部模糊去重 | `llm-radar-collector.py:2250-2342` | `normalize()` 见下 | 键不等 ⇒ 不合并 |
| 归一化实现 | `llm-radar-collector.py:2265-2273` | 去括号 → **`strip()`（仅首尾）** → 去后缀 → `strip().lower()` | 内部空格原样保留；无 `NFKC` 全半角统一 |

键演算（实测）：

```text
normalize("混元Hy4 flash") = "混元hy4 flash"
normalize("混元 Hy4 flash") = "混元 hy4 flash"     ← 差一个内部空格
normalize("hunyuan-hy4-flash") = "hunyuan-hy4-flash"
normalize("hy4-flash")         = "hy4-flash"        ← id 面也无法兜底
```

⇒ 第 4 行 docstring 写「去空格」，第 2269/2273 行只有 `strip()`。**实现与文档不一致是根因**，
不是「阈值/别名表没配」的问题（`KNOWN_ALIASES` 里也没有这条，且别名表是 id 级手工维护，不适合承载空格变体这类无限形态）。

### 1.3 影响面

- 数据：`stats.total_llms` 虚高 1（77 应为 76）；同一模型占 2 条 `llms[]`。
- 前端：中国榜按 `llms[]` 逐条渲染 ⇒ 同模型两行；首页模型数与卡片重复（**不改前端**，归并后自动收敛）。
- 引用：`related_llms` 中对 `hy4-flash` 有 2 处引用、对 `hunyuan-hy4-flash` 有 1 处（见 §2.3）⇒ 主 id 选择会影响引用是否悬空。
- `index.html:534-539`：`chip(id)` 找不到实体时返回空串 ⇒ 悬空引用**静默消失**（不报错、不留痕），所以引用重映射有必要。

---

## 2. 改动面（全部在 `llm-radar-collector.py` + `tests/test_dedup.py`）

### 2.1 归一化键（新增，单源）

**新增** `LLMRadarCollector._entity_norm_key(name)`（类方法，插在 `_fuzzy_name_dedup` 之前，约 `llm-radar-collector.py:2249` 位置）：

顺序固定（顺序影响语义，不得调换）：

1. 去英文括号 `(...)` 与中文括号 `（...）`（沿用现行 `2267-2268` 语义）
2. 去 `NORMALIZE_SUFFIXES` 常见后缀（沿用现行 `2270-2272`，每次去后 `strip()`）
3. `unicodedata.normalize('NFKC', n)` —— 全半角统一（`Ｈｙ４`→`Hy4`、`　`→空格、`－`→`-`）
4. `re.sub(r'[\s\u200b\u200c\u200d\ufeff]+', '', n)` —— 去**全部**空白（含全角空格、NBSP、零宽字符）
5. `.lower()`

**守卫**：键为空串时返回 `''`，且 `_fuzzy_name_dedup` 对空键条目**不做分组**（原样保留，避免「无名条目全并成一条」）。
现行代码在 `name=''` 时会把所有空名条目并到一起，属既存隐患，本次顺带堵住（有回归用例 T7）。

**边界（本方案不覆盖，写进 OBS-1）**：连字符/点号差异（`Hy4-flash` vs `Hy4 flash`：键分别 `混元hy4-flash` 与 `混元hy4flash`）
不合并 —— 任务书只要求「去空格 / 全半角统一 / 小写」，扩张到标点会带来 `GPT-4` vs `GPT4` 类误合并风险，需单独立项 + 数据取证。

### 2.2 合并阶段接入（两处，同一键）

| 位置 | 现状 | 改为 |
|:--|:--|:--|
| `llm-radar-collector.py:1707-1713`（`merge_entities` 名称匹配） | `e.get('name') == item_name` | `self._entity_norm_key(e.get('name','')) == key` 且 `key` 非空 |
| `llm-radar-collector.py:2265-2273`（`_fuzzy_name_dedup` 内 `normalize`） | 局部函数 | 删除局部函数，改调 `self._entity_norm_key`；`norm_name`/`norm_id` 同源 |

两处都接入的理由：只在尾部去重（2.2 第二行）也能保证**终态**正确，但每轮会先建一条重复实体再合并
（changelog 先落 `new` 再被过滤，`updated_this_period` 等中间计数有抖动）；入口也接入后同一轮内不产生重复实体。
离线扫描证明新键在现行数据上零额外碰撞（§1 结论），入口接入的增量风险为 0。

### 2.3 引用重映射（建议同批做，见 D3）

`_fuzzy_name_dedup` 增加**可选**参数 `alias_out=None`（默认 `None` ⇒ 既有 8 个单测签名零改动，向后兼容）：
合并发生时写 `alias_out[dropped_id] = primary_id`。`merge_entities` 在 `1765-1773` 的去重循环里按维度收集，
之后一次性重写快照内 `related_providers / related_people / related_tools / related_llms` 四类引用（含列表内去重）。

实测引用现场（`data/snapshot.json`，grep `hy4|hunyuan`）：

| 宿主 | 字段 | 值 | 归并后 |
|:--|:--|:--|:--|
| hotspot `tencent-hy4-flash-tops-openrouter` | related_llms | `hy4-flash` | → `hunyuan-hy4-flash` |
| hotspot `tencent-hy4-flash-top-openrouter` | related_llms | `hy4-flash` | → `hunyuan-hy4-flash` |
| hotspot `tencent-hy4-flash-openrouter` | related_llms | `hunyuan-hy4-flash` | 不变（主 id） |
| hotspot `yao-shunyu-hunyuan` / `tencent-hunyuan-response` / `tencent-yao-shunyu-tsinghua` | related_llms | `hunyuan` | **既存悬空**，非本次引入（OBS-2） |
| tool `workbuddy` | related_llms | `hunyuan-hy4` | **既存悬空**，非本次引入（OBS-2） |

### 2.4 明确不动的

前端 `index.html` / `changelog.html`、调度（crontab）、`_verify()` 质量门禁阈值、数据保留窗口、
`data/snapshot.json`（**不手改**，AGENTS.md Never Do；由下一次采集重写）、`AGENTS.md`。

---

## 3. 合并结果（离线模拟，实施后须与测试断言一致）

用新键 + 现行合并规则（保留先出现 id、取最高热、取最新日期、非空字段覆盖）对 77 条 `llms` 跑一遍：

```text
before 77 → after 76
主条目: id=hunyuan-hy4-flash  name=混元 Hy4 flash  hot_score=45  hot_level=温热
        last_event=腾讯混元 Hy4 flash 上线首日登顶 OpenRouter
        last_event_date=2026-11-22  last_event_url=https://www.infoq.cn/article/4iepgG5mZeWPZJ5fzzcB
邻接条目 hunyuan-4（混元Hy4，旗舰/多模态）保持独立 —— 键 `混元hy4` ≠ `混元hy4flash`
```

`stats.total_llms` 同步由 77 → 76（`merge_entities:1834-1839` 在去重之后重算，无需额外改动）。

---

## 4. 决策点（实施前请确认，推荐项已标 ★）

**D1 键函数接入范围**
- A ★ 单源 `_entity_norm_key`，`merge_entities` 名称匹配 + `_fuzzy_name_dedup` 两处都用 —— 终态稳、无中间抖动，改动 2 处约 +25 行
- B 只改 `_fuzzy_name_dedup` —— 面最小，但每轮先建重复实体再合并，changelog 计数抖动
- C 前端也按键归并 —— **否决**：任务书明确「不在前端」

**D2 主 id 归属**
- A ★ 保留先出现的 id（现行语义，本例 = `hunyuan-hy4-flash`）+ 引用重映射 —— 确定性最强，零启发式
- B 保留被引用最多的 id（本例 = `hy4-flash`，2 处引用）—— 少改引用，但语义随数据漂移，正则可复现性差
- C 按规范名重算 id —— **否决**：破坏 id 稳定性，历史 changelog/引用全断

**D3 引用重映射范围**
- A ★ `related_*` 四类 + 列表去重 —— 顺带修 2 个热点 chip，约 +15 行
- B 只处理 `related_llms` —— 当前数据里就够用，但同类问题下轮换维度又会漏
- C 不处理，只记 OBS —— 最省事，但 2 个热点卡片静默丢 chip

> 若三条都取 A，改动量 = collector 约 +40 行（含注释）+ 测试 +7 例；无新增依赖（仅标准库 `unicodedata`，已在 stdlib）。

---

## 5. 测试清单（`tests/test_dedup.py`，全部离线、无网络无 API）

| 编号 | 用例 | 断言 |
|:--|:--|:--|
| T1 | `test_norm_key_space_and_width_equivalence` | `_entity_norm_key("混元Hy4 flash") == _entity_norm_key("混元 Hy4 flash") == _entity_norm_key("混元　Ｈｙ４　flash") == "混元hy4flash"` |
| T2 | `test_space_variant_merge_real_pair` | 用 §1.1 的真实两条记录做输入 ⇒ `len==1`；`id=="hunyuan-hy4-flash"`；`name=="混元 Hy4 flash"`；`hot_score==45`；`hot_level=="温热"`；`last_event_date=="2026-11-22"` |
| T3 | `test_zero_width_and_multi_space` | `"GPT   6.2  Astra"` 与 `"GPT 6.2 Astra"`、`"GPT\u200b6.2 Astra"` 键相等并合并 |
| T4 | `test_adjacent_model_not_merged` | `混元Hy4`（旗舰）与 `混元Hy4 flash`（轻量）保持 2 条；`GPT-6 Astra` 与 `GPT-6.2 Astra` 保持 2 条（防过度合并） |
| T5 | `test_reference_remap_on_merge` | 传入 `alias_out={}` ⇒ 含 `{hy4-flash: hunyuan-hy4-flash}`；不带参数调用行为不变（向后兼容） |
| T6 | `test_real_snapshot_llms_no_duplicate_keys` | 读 `data/snapshot.json` 副本（文件缺失则 `pytest.skip`）⇒ 四维去重后 `len(llms)==76`、四维各自键集合无重复、`stats` 口径一致 |
| T7 | `test_empty_name_not_grouped` | 两条 `name==""` 的条目不被并成一条（空键守卫） |

回归面：`tests/test_dedup.py` 既有 **8 例**、`tests/test_merge.py` 既有 **7 例** 必须全绿
（本次实测基线 `15 passed in 0.03s`）。

---

## 6. 验收判据（可复跑；[5/6] 验收用）

解释器：`/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python`（`.cli-registry.yaml` env.conda = `py3.12`）。

```bash
# A1 定向单测（离线）
cd ~/CodeSpace/llm-radar.lab
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q
# 期望: 22 passed（15 既有 + 7 新增），0 failed

# A2 快照回放（离线，判据 T6）
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py -q -k real_snapshot
# 期望: 1 passed

# A3 生产口径：重跑采集后该组只剩 1 条（需 API key + 网络，放验收步执行）
lr run --force
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python - <<'PY'
import json,re,unicodedata
d=json.load(open('/Users/jadenli/CodeSpace/llm-radar.lab/data/snapshot.json'))
key=lambda n: re.sub(r'[\s\u200b\u200c\u200d\ufeff]+','',unicodedata.normalize('NFKC',n)).lower()
g=[m for m in d['llms'] if key(m['name'])=='混元hy4flash']
print('group_size=',len(g),'total_llms=',len(d['llms']),'stats=',d['stats']['total_llms'])
PY
# 期望: group_size= 1  total_llms= ?（≤76，随当轮数据）  stats 与 total_llms 一致

# A4 引用完整性
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python - <<'PY'
import json
d=json.load(open('/Users/jadenli/CodeSpace/llm-radar.lab/data/snapshot.json'))
bad=[(h['id'],x) for h in d['hotspots'] for x in h.get('related_llms',[]) if x=='hy4-flash']
print('dangling_hy4_flash_refs=',len(bad))
PY
# 期望: 0
```

**硬判据**：A1 全绿（0 failed）+ A2 绿 + A3 `group_size=1`。A3 需真实重跑，若当轮 API/网络不可用，
以 A1+A2+T6 作为「归并逻辑正确性」的判据，并在验收报告中如实标注「生产重跑未执行/失败原因」，**不得代填输出**。

> 注：全量 `pytest` 会写脏 `timestamp.json` / `overview.json` / `data/snapshot.json`（AGENTS.md §13.2）
> ⇒ 跑完立即 `git checkout -- timestamp.json overview.json data/snapshot.json`。本次基线跑（仅 dedup+merge）
> 实测脏了前两个，已还原，当前 `git status --short` 空。

---

## 7. 风险与回退

| 风险 | 处置 |
|:--|:--|
| R1 过度合并（键过于激进） | 只做「空白 / 全半角 / 大小写」三类，不碰标点；离线全量扫描 52/31/34/77 四维**仅 1 组碰撞**；T4 反向用例锁住邻接模型 |
| R2 主 id 变更导致引用悬空 | D2-A 保先出现 id + D3-A 引用重映射；A4 判据 `dangling=0` |
| R3 数据文件不得手改 | 归并逻辑生效依赖下一轮采集（A3）；实施步**不**编辑 `data/snapshot.json` |
| R4 既有去重语义被改坏 | 键函数保留「去括号 + 去后缀」原语义，仅增强空白/全半角；既有 8 例必绿 |
| 回退 | `git revert <impl-sha>` 单笔回退；无数据迁移、无 schema 变更、无外部依赖 |

---

## 8. 观察项

- **OBS-1（连字符/点号变体未覆盖）**：`Hy4-flash` 类写法本方案不合并（键 `混元hy4-flash` vs `混元hy4flash`）。
  建议另立项并在立项前跑同款离线碰撞扫描（本方案 §1 的脚本可直接复用），避免标点归一化引入 `GPT-4`/`GPT4` 误合并。
- **OBS-2（既存悬空引用）**：`related_llms` 中 `hunyuan`（3 处）、`hunyuan-hy4`（1 处）在 `llms[]` 中无对应实体，
  且与本次改动无关；前端 `chip()` 静默丢 chip。建议由下一轮数据质量项统一清理，不在本回路夹带。
- **OBS-3（`normalize` docstring 与实现不一致）**：本次改动会一并修正 docstring（如实写「去全部空白 + NFKC」），
  其余 docstring 不扫、不批量改。

---

## 9. 后续步骤（6 步闭环，本文件 = [1/6]）

| 步 | 内容 | 产物 |
|:--|:--|:--|
| 1/6 方案 | 本文档 | `documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.0-20261129.md` |
| 2/6 设计评审 | 按 §4 Q1-Q3 逐条裁定 | `documents/reviews/llm-radar-cl018-dedup-review-v1.0-*.md` |
| 3/6 dev 实施 | `_entity_norm_key` + 两处接入 + 引用重映射 + T1-T7 | 源码 + 测试 |
| 4/6 ops 核查 | 离线判据复跑（A1/A2/A4） | 核查报告 |
| 5/6 实现审计 | 实现 vs 方案逐条对账 | 审计报告 |
| 6/6 收尾复盘 | 真实重跑 A3 + 复盘 | retro |

**待确认清单（请逐条给 A/B/C）**
- Q1 = §4 D1（键接入范围）　推荐 A
- Q2 = §4 D2（主 id 归属）　　推荐 A
- Q3 = §4 D3（引用重映射）　　推荐 A
