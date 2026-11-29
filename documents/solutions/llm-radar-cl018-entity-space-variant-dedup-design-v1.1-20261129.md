---
title: LLM-RADAR-CL018 方案 v1.1 — 采集器实体去重（空格/全半角变体归一键）
topic: llm-radar-entity-space-variant-dedup
type: design
version: 1.1
date: 2026-11-29
author: ops
profile: ops
revision_of: documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.0-20261129.md
review_source: documents/reviews/llm-radar-cl018-dedup-review-v1.0-20261129.md
tags: [llm-radar, collector, dedup, entity-merge, design, design-revision, LLM-RADAR-CL018]
---

# CL018 方案 v1.1 · 采集器实体去重（空格/全半角变体归一键）

`[LLM-RADAR-CL018] [1/6] 方案复修 v1.1（design-revision, ops）@ 2026-11-29 17:35 CST`

> 目标仓：`/Users/jadenli/CodeSpace/llm-radar.lab`（以下路径均相对该仓）
> 基线：`HEAD = 90159bb`（评审订正笔）、`git status --short` 空、评审判定 **CONDITIONAL PASS 77/100**
> 受审件：v1.0（commit `de8f97e`）；评审：`documents/reviews/llm-radar-cl018-dedup-review-v1.0-20261129.md`
> 本步只改**方案文档层**：不动源码、测试、`data/*.json`，不 push。源码改动仍在 [3/6] dev 实施。
> 本文取代 v1.0 中与 §0 修订摘要冲突的表述；未列出的 v1.0 内容（根因、数据现场、决策方向）继续有效。

---

## 0. 修订摘要（v1.0 → v1.1）

评审 4 项 P1 全部落修，5 项 P2 同批落声明或判据修正；另记 2 处本轮回修时新发现的精度点（Δ-1/Δ-2）与 1 处对评审自身订正的再纠正（§1.2）。

| 编号 | 级别 | v1.0 缺陷（一句话） | v1.1 落点 | 判据 |
|:--|:--:|:--|:--|:--|
| RIG-1 | P1 | 名称命中分支合并后 `updated['id']` 被到货 id 覆盖 ⇒ 主 id 翻转、changelog 静默丢弃、stats 与 changelog 不一致 | §2.2.2（`_merge_single` 跳 `id`）+ §2.2.4（存活过滤与计数口径）+ §5 T8 | T8 三一致断言 |
| RIG-2 | P1 | 命中分支无新旧取舍；入站更旧即回退 `hot_score` / `*_date` / `last_event` | §2.2.3（`_merge_single_prefer_newer`）+ §5 T11 | T11 双向往返断言 |
| RIG-3 | P1 | `alias_out` 只覆盖尾部去重；入口吞掉的 `item_id` 无 alias ⇒ 新到货变体引用悬空 | §2.3（两处合并点共用同一 `alias_out`，按维度隔离）+ §5 T9 + §6 A4 守恒判据 | T9 + A4-1/2/3 |
| RIG-4 | P1 | T6 在 cron 每轮重写的活数据上钉 `len(llms)==76` ⇒ 长期假红 | §5 T6a（不变式，活数据不符则 skip）/ T6b（frozen fixture 条数） | T6a 不依赖活数据条数 |
| RIG-5 | P2 | A3 用简版内联键、A4 只测单 id ⇒ 判据弱于实现 | §6 A3 改为调用实现 `_entity_norm_key`；A4 改守恒判据；A5 降级口径 | §6 表 |
| RIG-6 | P2 | 键序把去后缀排在 NFKC/去空白之前 ⇒ 全角后缀、零宽尾字符漏归并 | §2.1 键序改 `NFKC → 去括号 → 去全部空白 → 去后缀 → lower` + T1 全角后缀用例 | T1 |
| RIG-7 | P2 | 去全部空白引入**拼接型碰撞**类（`Llama 3 8B` ≡ `Llama38B`），未声明未钉 | §2.1 边界声明 + §7 R5 + T4 反向用例（连字符/点号/邻接，**不**把拼接型写成负例） | T4 + 每轮键碰撞扫描 |
| RIG-8 | P2 | 第二条写路径 `scripts/llm-radar-mcp-server.py:142` 未声明 | §2.4 旁路声明 + §8 OBS-4（Q4 采纳评审推荐：登记，本回路不改） | 文档声明 |
| RIG-9 | P2 | 文档精度五处不一致（OBS-2 口径 / 风险表编号 / stats 行号 / D2 确定性 / 回退数据侧）+ 「类方法」误称 | §1.2 锚点复核 + §7 风险表 R1-R6 + §7 数据侧回退 + §8 OBS-2 + §2.1（实例方法） | §10 逐条对照 |
| SEC-1 | P2 | 键放宽使「外部文本 → 覆盖既有实体字段」的污染面变宽，方案未声明 | §7 R6 声明 + §8 OBS-6（可选收紧，不阻断） | 文档声明 |
| Δ-1 | 新 | `merge_entities` 在去重后统一跑 `_apply_time_decay`（L1775-1785）⇒ 断言绝对 `hot_score` 会随当日日期漂移 | §3.1 断言口径 + T8/T11 用相对日期 | T8/T11 |
| Δ-2 | 新 | `_write_timestamp`/`_write_overview` 写 `project_root` 下的仓库根文件（L2022/L2053），`temp_snapshot` 夹具隔离不到 ⇒ 新用例会脏 `overview.json`/`timestamp.json` | §5 注记（新用例 monkeypatch 两个 writer） | A1 跑后 `git status` 空 |
| Δ-3 | 新 | 评审 §2.2 把 stats 块订正为 `L1836-1844`，仓内实测为 **L1834-1843** | §1.2 | 见 §1.2 |

**结论**：v1.0 的方向（D1-A / D2-A / D3-A）与离线取证全部保留；v1.1 只补「实施后行为与方案承诺不一致」的四条硬条件与判据口径。delta 复审通过即可转 [3/6]。

---

## 1. 锚点复核（本轮逐行实测，2026-11-29 17:33 CST）

### 1.1 代码锚点（`llm-radar-collector.py`，3862 行，HEAD 90159bb）

| 用途 | 行号 | 实测内容 | 与 v1.0/评审 |
|:--|:--|:--|:--|
| 按 id 命中 | L1684 | `if item_id in existing:` | ✅ 一致 |
| 按名命中 | L1707-1713 | `item_name = item.get('name','')`；严格相等在 L1711 | ✅ 一致 |
| 名命中落库 | L1717-1719 | `updated = self._merge_single(old, item)` → `existing[old['id']] = updated` | ✅ 一致（RIG-1 机位） |
| 维度收尾 | L1763 | `snapshot[dimension] = list(existing.values())`（丢字典键） | ✅ 一致 |
| 尾部去重循环 | L1765-1773 | 四维（不含 hotspots）；L1769 调 `_fuzzy_name_dedup(snapshot.get(dim, []))` 单参 | ✅ 一致（RIG-3 机位） |
| 时间衰减 | L1775-1785 | 去重后对四维整体 `_apply_time_decay` | 🆕 Δ-1 |
| 留存段排序 | L1806-1811 | `len(kept) > 100` 时按日期倒序重排（「先出现」次序届时可变） | ✅ 一致（RIG-9d 依据） |
| changelog 存活过滤 | L1821-1831 | `active_ids[dim]` 由归并后实体构成；无 id 条目保留；`filtered[-100:]` | ✅ 一致（口径见 §2.2.4） |
| stats 块 | **L1834-1843** | `snapshot['stats'] = {` 起于 L1834、`}` 在 L1843；`new/updated_this_period` 由本地 `changelog` 计数 | ⚠️ v1.0 写 L1834-1839（偏 5 行）；评审订正为 L1836-1844（偏 2 行，方向相反） ⇒ 以本文为准 |
| `_merge_single` | L1870-1878 | 仅跳过 `updated_at`；非空无条件覆盖 | ✅ 一致（RIG-1/RIG-2 机位） |
| 建仓/归档 | L2058 / L2068 | `_archive_snapshot` / `_archive_items`（RIG-9e 恢复来源） | 🆕 依据 |
| `_verify` | L2136 | 入参是**抽取结果** `entities`，检查新鲜度/实体数/热点数/URL/字段完整性，**不查引用完整性** | ✅ 一致 |
| `_fuzzy_name_dedup` | L2250-2342 | 签名单参；合并分支 L2311-2335；分组写入 L2337-2339 | ✅ 一致 |
| 内层 `normalize` | L2265-2273 | 去括号 → `strip()` → 去后缀 → `strip().lower()` | ✅ 一致 |
| 别名表/后缀表 | L338-346 / L349 | `KNOWN_ALIASES` / `NORMALIZE_SUFFIXES`（含 `'AI'`，大小写敏感） | ✅ 一致 |
| 前端 chip | `index.html:534-539` | `findEntity` 找不到 ⇒ `return ''`（静默丢 chip） | ✅ 一致 |
| MCP 旁路 | `scripts/llm-radar-mcp-server.py:142/160/190/506/679/727` | 独立 `merge_entities`、名键 dict、自生成 id、`POST /api/submit` | ✅ 一致（OBS-4） |

### 1.2 对评审自身订正的再纠正（RIG-9c）

`grep -n "snapshot\['stats'\] = {" llm-radar-collector.py` → `1834:`；逐行读到 `}` 落在 L1843。
评审 §2.2 记作 `L1836-1844`，与仓内实测**不符**（偏移方向与 v1.0 相反）。v1.1 及其下游（T8、A3 脚本、[3/6] 注释）统一采用 **L1834-1843**。

### 1.3 键与碰撞复算（本轮独立复跑，非引用评审）

```text
# 新序键（§2.1）全量扫描 data/snapshot.json
providers n=52 groups=52 dup=0
people    n=31 groups=31 dup=0
tools     n=34 groups=34 dup=0
llms      n=77 groups=76 dup=1  {'混元hy4flash': ['hunyuan-hy4-flash','hy4-flash']}
# 两个候选新序（NFKC/去空白前置 vs 去后缀前置）之间：194 名 0 漂移（复核评审 §2.5 口径）
# 新序 vs 现行实现键：66/194 值不同 —— 差值全部来自「去内部空白」，属设计目标本身，不是回归
```

### 1.4 引用现场复算（9 组 host-field，全仓）

```text
people.related_providers  n=31  dangling=2      hotspots.related_providers n=110 dangling=5
people.related_llms       n=17  dangling=3      hotspots.related_people    n=73  dangling=12
tools.related_providers   n=26  dangling=2      hotspots.related_tools     n=16  dangling=1
tools.related_llms        n=10  dangling=5      hotspots.related_llms      n=86  dangling=7
llms.related_people       n=47  dangling=11
合计 refs=416  dangling=48
```

- `hy4-flash` 引用 **2 处**，均在 `hotspots.related_llms`：`tencent-hy4-flash-top-openrouter`、`tencent-hy4-flash-tops-openrouter`（第二个 id 含 `tops`，非笔误）。
- `hunyuan-hy4-flash` 引用 **1 处**：`hotspots.related_llms` ← `tencent-hy4-flash-openrouter`。
- `id='hunyuan'` 在 `llms[]` **存在** ⇒ v1.0 OBS-2 的「`hunyuan` 3 处无对应实体」不成立（RIG-9a，修正见 §8）。
- 真实悬空含 `hunyuan-hy4`（1 处，tools `workbuddy`），属既存、非本次引入。

---

## 2. 改动面细则（[3/6] 照此实施）

### 2.1 键函数（RIG-6 / RIG-7）

**新增** `LLMRadarCollector._entity_norm_key(self, name)` —— **实例方法**（v1.0 误称「类方法」，RIG-9f），插在 `_fuzzy_name_dedup` 之前（**L2250** 位置，原 L2250 及其后整体下移）。

顺序固定，**不得调换**（顺序即语义）：

| 步 | 操作 | 依据 |
|:--:|:--|:--|
| 0 | `n = str(name or '')` | 非 str / `None` 收敛，防 `re.sub` TypeError |
| 1 | `unicodedata.normalize('NFKC', n)` | 全半角统一；NFKC 后 `（）` 已折叠为 `()`、`　`→空格 |
| 2 | 去半角括号 `\(.*?\)`；中文括号 `（.*?）` 保留为幂等兜底 | 沿用现行 L2267-2268 语义 |
| 3 | 去**全部**空白：`[\s\u200b-\u200f\u2060\ufeff\u00ad]+` | 含 NBSP/U+3000/零宽/word-joiner/soft-hyphen（评审 §4 字符面） |
| 4 | 去 `NORMALIZE_SUFFIXES` 后缀（L349，沿用 L2270-2272，`len(n) > len(s)` 保护） | 保留 R4 语义 |
| 5 | `.lower()` | — |

空串返回 `''`；调用方**必须**先判空（§2.2.1 / T7）。

**键等价实测（本轮，可直接作为 T1 断言值）**

```text
混元Hy4 flash / 混元 Hy4 flash / 混元　Ｈｙ４　flash / 混元Hy4 flash（预览）  -> 混元hy4flash
混元Hy4                                                                  -> 混元hy4
智谱AI / 智谱ＡＩ                                                          -> 智谱
阿里 云\u200b / 阿里云                                                      -> 阿里
GPT-4 -> gpt-4        GPT4 -> gpt4        （连字符保留 ⇒ 不并，OBS-1）
Llama 3 8B -> llama38b  Llama38B -> llama38b  （拼接型碰撞 ⇒ 声明，R5）
```

**边界声明（RIG-7）**：去全部空白会把「有空格」与「无空格」的拼接写法并成一键（`Llama 3 8B` ≡ `Llama38B`），这与「全半角/大小写」不是同一风险面。现行 194 名 **0 命中**，但该类别会随新命名出现 ⇒ 写入 §7 R5，并保留每轮「全量键碰撞扫描」为人工复核口径（新增碰撞组 > 1 即停手复核）。

**已知残留（不改，登记口径）**：`NORMALIZE_SUFFIXES` 含大写 `'AI'`，而 `lower()` 是最后一步 ⇒ 小写 `ai` 结尾不被剥离（`混元hy4 flash ai` → `混元hy4flashai`）。既有语义，本回路不动，也不写进 T4 反向用例（避免锁死待改行为）。

### 2.2 合并阶段接入 + id 不变式 + 新旧取舍 + 计数口径

#### 2.2.1 入口名匹配（L1707-1713）

```python
key = self._entity_norm_key(item.get('name', ''))
matched = None
if key:                                    # 空键不参与分组（T7）
    for e in existing.values():
        if self._entity_norm_key(e.get('name', '')) == key:
            matched = e
            break
```

- 保留 `item_name` 非空前提已被 `if key` 涵盖；`existing.values()` 顺序即快照顺序 ⇒ 「先出现」主 id 语义不变。
- 精度注记（RIG-9 附带）：hotspots 的字段名是 `title`（L1448 模板），现行入口用 `item.get('name','')` ⇒ 名匹配对 hotspots **从不命中**。本回路不修（改字段映射会扩面），§2.3 的引用重映射不依赖它。

#### 2.2.2 id 不变式（RIG-1）

`_merge_single`（L1870-1878）跳过集从 `('updated_at',)` 扩为 `('id', 'updated_at')`：

```python
for key, value in new.items():
    if key in ('id', 'updated_at'):       # L1874
        continue
```

- 根因：`_merge_single` 的两个调用点（L1687 by-id、L1717 by-name）都以 `old` 为身份锚；by-id 时 `item['id'] == item_id` 本就无差，故该改动等价于「合并不改身份」，无副作用。
- 兜底：L1719 前加一行断言式赋值 `updated['id'] = old['id']`，防后续有人改动 `_merge_single` 时静默破防。
- 影响面确认：`_merge_single` 全仓仅这两处调用（`grep -n "_merge_single(" → L1687 / L1717 / L1870`）。

**实测对照（沙箱 `merge_entities`，同输入 `old=hunyuan-hy4-flash/42/2026-11-22`、`in=hy4-flash/10/2026-11-16`）**

```text
现状：ids=['hy4-flash']            changelog=[]                        updated_this_period=1   ← 静默不一致
修后：ids=['hunyuan-hy4-flash']    changelog=[('update', 'hunyuan-hy4-flash')]  updated_this_period=1
```

#### 2.2.3 新旧取舍（RIG-2）

新增 `_merge_single_prefer_newer(self, old, new)`，紧随 `_merge_single`（**L1879** 之后），**仅**用于 L1717（入口名键命中分支）：

```python
def _best_date(d):
    return max([(d.get(k) or '')[:10] for k in
                ('last_event_date', 'recent_activity_date', 'last_update_date')] + [''])

o_date, i_date = _best_date(old), _best_date(new)
stale = bool(i_date) and bool(o_date) and i_date < o_date
# stale=True  ⇒ 跳过 hot_score / hot_level / *_date / last_event / last_event_url
#             / recent_activity / recent_activity_url / last_update / last_update_url
# 其余字段仍按「非空覆盖」（保持 SEC-1 声明之外的既有语义）
```

- L1687（同 id 分支）**保持**现行无条件覆盖语义：该分支的同类问题（同 id 回灌旧事件）登记 **OBS-5**，不在本回路扩面（会触碰 `test_merge_existing_id` 既有断言）。
- 实测（沙箱）：入站更旧 ⇒ `hot_score` 不被拉低（42 → 衰减后 34）、`last_event_date` 保持 `2026-11-22`、`last_event` 保持；入站更新 ⇒ `hot=51`、`date=2026-11-28` 正常覆盖。

#### 2.2.4 changelog 存活过滤口径 + stats 计数口径（RIG-1 第三条）

**存活过滤**（L1821-1831，逻辑不改，只明确口径）：条目保留 iff
① 条目无 `id`（旧格式兼容），或 ② `e['id'] ∈ active_ids[e['dimension']]`，其中 `active_ids` 由**归并 + 留存之后**的五维实体 id 集合构成；最终 `filtered[-100:]` 截断。
⇒ 因 §2.2.2 保证 id 稳定，本轮 update 条目必落在 `active_ids` 内（仅当实体被留存段归档/截断时才丢）。

**stats 计数**（L1840-1841）：改为「**本轮 × 存活 × 按 (dimension,id) 去重**」三条件，避免 ①实体已归档却仍计数、②同一实体同轮两次 update 被计成 2：

```python
round_ids = {id(c) for c in changelog}                     # 本轮对象身份
kept_round = [c for c in snapshot['changelog'] if id(c) in round_ids]
upd_ids = {(c['dimension'], c['id']) for c in kept_round if c['type'] == 'update'}
new_ids = {(c['dimension'], c['id']) for c in kept_round if c['type'] == 'new'}
# stats: 'new_this_period': len(new_ids), 'updated_this_period': len(upd_ids)
```

**可验证判据（T8）**：`stats.updated_this_period == len([c for c in snapshot['changelog'] if c['type']=='update' and c['id']==实体id and c['dimension']=='llms']) == 1`，且该实体 id 不因合并改变。

### 2.3 引用重映射（RIG-3）

1. `_fuzzy_name_dedup(self, items, alias_out=None)`（L2250 签名）：在 L2311 合并分支内加
   `if alias_out is not None: alias_out[item['id']] = matched['id']`；`alias_out=None` 时零副作用 ⇒ 既有 8 例签名/行为不变。
2. `merge_entities` 在维度循环前（**L1674** 附近）建 `alias_out = {}`；L1769 改为
   `self._fuzzy_name_dedup(snapshot.get(dim, []), alias_out.setdefault(dim, {}))`；
   入口名键命中分支在 L1719 后加 `alias_out.setdefault(dimension, {})[item_id] = old['id']`。
   **两处合并点共用同一 `alias_out`，且按维度隔离**（tool 的别名不得改写 llms 侧引用）。
3. 重映射块插在 L1773 之后（五维全部处理完、hotspots 已在 snapshot 内，且早于时间衰减 L1775）：

```text
字段 → 维度映射（硬编码，不做模糊匹配）：
  related_providers→providers  related_people→people  related_tools→tools  related_llms→llms
遍历：providers / people / tools / llms / hotspots 五个维度的每个实体
改写：out = [alias.get(x, x) for x in v]，随后按首次出现去重保序（seen set）
守恒：改写是一对一替换 ⇒ 引用总数不变
```

4. 现场（§1.4 复算）：`hy4-flash` 2 处（均 hotspots.related_llms）→ 改写为 `hunyuan-hy4-flash`（实体存在 ⇒ 不产生悬空）；`tencent-hy4-flash-openrouter` 原有的 1 处 `hunyuan-hy4-flash` 不变。

### 2.4 明确不动的 + 旁路声明（RIG-8 / OBS-4）

**不动**：前端 `index.html` / `changelog.html`、调度（crontab）、`_verify()` 阈值与判据、数据保留窗口、`data/snapshot.json`（不手改，AGENTS.md Never Do）、`AGENTS.md`、`tests/conftest.py` 既有夹具语义。

**旁路声明（新增）**：仓内存在**第二条写 `data/snapshot.json` 的路径** ——
`scripts/llm-radar-mcp-server.py:142 merge_entities()`：按 `name`/`title` **精确匹配**建 dict（L160）、命中时保留原 id 并覆盖 8 个事件字段（L172-176，无日期取舍）、无尾部去重、无 `_verify`、L190 用 `name.lower().replace(" ","-")[:40]` 自生成 id、直写 `SNAPSHOT_PATH`，经 `POST /api/submit`（L506 / L679 / L727）暴露。
复核：`crontab -l | grep -i mcp` 空、仓内 `.yaml/.json/.sh` 无该脚本对应项 ⇒ 非调度路径。
⇒ **本回路的 `_entity_norm_key` 与 §2.2.3 取舍不覆盖该路径**，MCP 提交仍可能产生空格变体重复。**Q4 采纳评审推荐：登记 OBS-4，本回路不改**（`scripts/llm-radar-mcp-server.py:142` 不动）。

---

## 3. 合并结果与断言口径

### 3.1 两层结果不同，断言必须分层（Δ-1）

| 层 | 入口 | 主条目终值 | 可否断言绝对值 |
|:--|:--|:--|:--|
| 去重层 | `_fuzzy_name_dedup` | `id=hunyuan-hy4-flash, name=混元 Hy4 flash, hot=45, level=温热, date=2026-11-22` | ✅ 可（无衰减） |
| 合并层 | `merge_entities` | 同上，但随后跑 `_apply_time_decay`（L1775-1785）⇒ 42→34、45→37（以 2026-11-29 计） | ❌ **禁写死** |

⇒ T2 保持在去重层（v1.0 断言不变）；T8/T11/T10 在合并层，**一律用相对日期**（`today` / `today - N` 天），断言相对不变式：
`stale 入站 ⇒ out_hot == 旧值衰减后`、`out_date == 旧日期`；`新入站 ⇒ out_hot == 入站值`、`out_date == 入站日期`。
（`today` 用 `datetime.date.today().isoformat()`，与 `test_merge_existing_id` 现写法一致。）

### 3.2 留存段限定（RIG-9d）

D2-A「保先出现 id」的确定性有两个限定，写进方案便于 [5/6] 审计：
1. 仅当 §2.2.2 生效（本次修）；
2. 留存段 `kept.sort(...)`（L1806-1811，仅 `len(kept) > 100` 触发）会按日期重排，「先出现」次序届时可变。当前 52/31/34/77 均 < 100 未触发 ⇒ 现状成立，但不是不变式。

---

## 4. 决策裁定（评审 §3 / §10 + 本次采纳）

| 问题 | 裁定 | 硬条件（v1.1 已落） |
|:--|:--|:--|
| Q1 键函数接入范围 | **A**（入口 + 尾部两处） | 必须同批修 RIG-1（§2.2.2）；两处共用 `alias_out`（§2.3） |
| Q2 主 id 归属 | **A**（保先出现 id + 引用重映射） | 合并不改身份 + 留存排序限定（§3.2） |
| Q3 引用重映射范围 | **A**（五维 + 字段映射 + 维度隔离 + 保序去重 + 守恒判据） | §2.3 四句规格 + §6 A4 三条 |
| Q4 MCP 旁路 | **登记 OBS-4**（不改 `scripts/llm-radar-mcp-server.py:142`） | §2.4 旁路声明 + §8 OBS-4；[3/6] 工期不变 |

改动量估算：collector 约 +55 行（键函数 12 + 入口 3 + `_merge_single` 1 + `prefer_newer` 14 + alias 3 + 重映射 18 + stats 6）；测试 +12 例；新 fixture 1 个；无新增依赖（`unicodedata` 为 stdlib）。

---

## 5. 测试清单（12 例新增，全部离线、无网络无 API）

`test_dedup.py`（去重层，8 例）：T1 / T2 / T3 / T4 / T5 / T6a / T6b / T7
`test_merge.py`（合并层，4 例）：T8 / T9 / T10 / T11

| 编号 | 用例名 | 断言（可复跑） | 依据 |
|:--|:--|:--|:--|
| T1 | `test_norm_key_space_and_width_equivalence` | 四写法同键 `混元hy4flash`；**全角后缀**：`智谱ＡＩ`≡`智谱AI`→`智谱`、`混元Hy4 flash　ＡＩ`≡`混元Hy4 flash`→`混元hy4flash`、`阿里 云\u200b`≡`阿里云`→`阿里` | RIG-6 |
| T2 | `test_space_variant_merge_real_pair` | 读 fixture `target_pair` 两条真实记录 ⇒ `len==1`；`id==hunyuan-hy4-flash`；`name==混元 Hy4 flash`；`hot_score==45`；`hot_level==温热`；`last_event_date==2026-11-22` | §3.1 去重层口径 |
| T3 | `test_zero_width_and_multi_space` | `GPT   6.2  Astra` / `GPT 6.2 Astra` / `GPT\u200b6.2 Astra` 同键并合并 | v1.0 |
| T4 | `test_adjacent_model_not_merged` | `混元Hy4`（旗舰）与 `混元Hy4 flash`（轻量）保持 2 条；`GPT-4` vs `GPT4`、`GPT-6 Astra` vs `GPT-6.2 Astra` 保持 2 条。**不得**断言 `Llama 3 8B` ≠ `Llama38B`（按 R5 二者预期同键） | RIG-7 |
| T5 | `test_alias_out_dimension_scoped` | 传 `alias_out={}` ⇒ 得 `{'llms': {'hy4-flash': 'hunyuan-hy4-flash'}}`；不传参行为不变（向后兼容 8 例） | RIG-3 |
| T6a | `test_real_snapshot_invariants` | 读 `data/snapshot.json`（缺失则 `pytest.skip`）⇒ 仅断言不变式：四维键分组**无重复**、`stats.total_*` 与各数组长度一致、目标键在 `llms` 中**恰 0 或 1 条**、若 1 条则其 id ∈ 两条候选 id 集合。**不断言条数**；活数据与 frozen 基线条数不一致时**不报错** | RIG-4 |
| T6b | `test_frozen_20261129_counts` | 读 `tests/fixtures/cl018_names_20261129.json` ⇒ 四维条数 52/31/34/77、键分组数 52/31/34/76、碰撞组恰 1 且键为 `混元hy4flash`。纯离线、不读活数据 | RIG-4（条数断言迁出） |
| T7 | `test_empty_name_not_grouped` | 两条 `name==''`、id 不同 ⇒ 结果 **len==2**（现行实现产出 1 条，本用例即钉子）；断言空键不进 `alias_out` | v1.0 + 评审 §4 |
| T8 | `test_entry_key_hit_identity_and_stats_consistency` | 合并层：old = `hunyuan-hy4-flash`(hot 42, date=today)，入站 = `hy4-flash`(hot 10, date=today-6) ⇒ `len==1`、`id=='hunyuan-hy4-flash'`、`hot_score==42`、`last_event_date==today`；`changelog` 恰 1 条 `update` 且 `c.id == 实体id`；`stats.updated_this_period == 1`；`stats.total_llms == len(llms)` | RIG-1 + RIG-2 + §2.2.4 |
| T9 | `test_reference_remap_five_dims_and_isolation` | 快照含 `llms.related_people=[hy4-flash]`、`hotspots.related_llms=['hy4-flash']`、`tools.related_llms=['hy4-flash']` 且 `tools` 侧无 `hy4-flash` 实体 ⇒ 合并后：`llms.related_people` 与 `hotspots.related_llms` 均改写为主 id；`tools` 侧别名表隔离（由独立断言：仅当 tools 维存在同键合并才改写）；引用总数不变；列表去重保序 | RIG-3 / Q3 |
| T10 | `test_batch_same_key_two_arrivals` | 快照已有 `hunyuan-hy4-flash`；同批到货 `[hy4-flash, hunyuan-hy4-flash]` ⇒ 终态 1 条、`id=='hunyuan-hy4-flash'`、`stats.updated_this_period==1`（按 (dim,id) 去重计）；补一条空快照反向：同批两条到货 ⇒ 1 条且 id = 先到者 id（记录跨轮确定性边界） | 评审 §5.1 缺口 |
| T11 | `test_stale_inbound_not_regress_fields` | 入站更新方向：old hot 42/date=`today-6`，入站 hot 51/date=`today`／`last_event='新事件'` ⇒ 覆盖成功（hot 51、date today、last_event 新）；再跑入站更旧方向 ⇒ hot/date/last_event 均不回退 | RIG-2 |

**回归面**：`tests/test_dedup.py` 既有 8 例 + `tests/test_merge.py` 既有 7 例 = 15 必须全绿（本轮实测基线 15 passed）。

**新用例注记（Δ-2）**：合并层用例会触发 `_write_timestamp`（L2022）/`_write_overview`（L2053），二者写 **`project_root` 下的仓库根文件**，`temp_snapshot` 夹具（只换 `snapshot_path`/`data_dir`）隔离不到 ⇒ 用例内 `monkeypatch.setattr(collector, '_write_timestamp', lambda *a, **k: None)`、`'_write_overview'`、`'_archive_snapshot'`、`'_auto_push'` 全部置空，保证 A1 跑完 `git status --short` 仍为空。

**fixture 规格**（`tests/fixtures/cl018_names_20261129.json`，一次性生成、测试不重生成）：

```json
{"source": "data/snapshot.json @ 2026-11-29",
 "expected": {"providers": 52, "people": 31, "tools": 34, "llms": 77,
              "groups": {"providers": 52, "people": 31, "tools": 34, "llms": 76},
              "dup_key": "混元hy4flash"},
 "entities": {"providers": [["id", "name"], "..."], "people": [], "tools": [], "llms": []},
 "target_pair": [ {"id": "hunyuan-hy4-flash", "name": "混元Hy4 flash", "hot_score": 42,
                   "hot_level": "温热", "last_event_date": "2026-11-22"},
                  {"id": "hy4-flash", "name": "混元 Hy4 flash", "hot_score": 45,
                   "hot_level": "温热", "last_event_date": "2026-11-22"} ]}
```

---

## 6. 验收判据（RIG-5 对齐：判据必须调用实现本身）

解释器：`/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python`。

```bash
# A1 定向单测（离线）
cd ~/CodeSpace/llm-radar.lab
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q
# 期望: 27 passed（15 既有 + 12 新增），0 failed；跑后 git status --short 空（Δ-2 已隔离）

# A2 活数据不变式
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py -q -k real_snapshot
# 期望: 1 passed 或 1 skipped（skip 必在报告写原因；skip 不算失败、也不能顶替 A3）
```

```python
# A3 生产口径（重跑 `lr run --force` 后执行；判据与实现同源，严禁内联简版键）
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("lrc", "llm-radar-collector.py")
m = importlib.util.module_from_spec(spec); sys.modules["lrc"] = m; spec.loader.exec_module(m)
c = m.LLMRadarCollector()
key = c._entity_norm_key                      # ← 实现本身
d = json.load(open("data/snapshot.json", encoding="utf-8"))
g = [x for x in d["llms"] if key(x["name"]) == "混元hy4flash"]
print("group_size=", len(g), "total_llms=", len(d["llms"]),
      "stats.total_llms=", d["stats"]["total_llms"],
      "ids=", [x["id"] for x in g])
# 硬断言: group_size == 1  且  stats.total_llms == len(d['llms'])
#        且 g[0]['id'] in {'hunyuan-hy4-flash','hy4-flash'}（主 id 归属取决于当轮先后，见 §3.2）
```

```python
# A4 引用守恒（三条全过；before = data/history 中归并前最近一份快照）
pairs = [("people","related_providers","providers"), ("people","related_llms","llms"),
         ("tools","related_providers","providers"),  ("tools","related_llms","llms"),
         ("llms","related_people","people"),
         ("hotspots","related_providers","providers"), ("hotspots","related_people","people"),
         ("hotspots","related_tools","tools"),        ("hotspots","related_llms","llms")]
# A4-1 refs_total(after) == refs_total(before)              # 基线 416
# A4-2 dangling(after) - dangling(before) == set()          # 基线 48，不许新增
# A4-3 'hy4-flash' 不再作为任何 related_* 元素出现；
#      且 hunyuan-hy4-flash 实体的相关引用数 >= 归并前
```

| 判据 | v1.0 问题 | v1.1 口径 |
|:--|:--|:--|
| A1 | T6 钉活数据条数 ⇒ 下轮 cron 后必红 | 27 passed；条数移 T6b frozen fixture，T6a 只断言不变式 |
| A2 | 随 A1 | 1 passed 或 1 skipped |
| A3 | 内联简版键（缺去括号/去后缀）与实现键不一致，`≤76` 不可证伪 | 调 `c._entity_norm_key`；硬断言 `group_size==1` + `stats.total_llms==len(llms)` |
| A4 | 只查 `hy4-flash` 单 id，挡不住 id 翻转后的反向悬空 | 三条守恒：refs 总数相等、悬空增量 ∅、目标键残留 0 |
| A5 | 降级口径已明 | **降级只能记 CONDITIONAL，不得写 PASS**（A3 是唯一生产路径证据），并写未执行原因 + 替代证据（A1+A2+T6a/T6b+T10） |

---

## 7. 风险与回退

| 风险 | 处置 | 判据 |
|:--|:--|:--|
| **R1** 过度合并（键过于激进） | 只做「空白 / 全半角 / 大小写」三类，不碰标点；离线全量 52/31/34/77 仅 1 组碰撞 = 目标对 | T4 + 每轮全量键碰撞扫描 |
| **R2** 主 id 变更 / 引用悬空 | 合并不改身份（§2.2.2）+ 两处 alias_out（§2.3）+ 保先出现 id | T8 / T9 / T10 + A4 三条 |
| **R3** 数据文件不得手改 | 归并生效依赖下一轮采集（A3）；实施步不编辑 `data/snapshot.json` | git status |
| **R4** 既有去重语义被改坏 | 键函数保留「去括号 + 去后缀」原语义，仅增强空白/全半角；既有 8 例必绿 | A1 |
| **R5**（新增，RIG-7）拼接型碰撞 | 去全部空白使 `Llama 3 8B` ≡ `Llama38B`；现行 0 命中，写入声明 + 每轮键碰撞扫描（新增组 > 1 即停手复核）；T4 不把它写成负例 | 键扫描 |
| **R6**（新增，SEC-1）污染面变宽 | 键放宽使外部抽取文本更易命中既有实体，而 `_merge_single`（L1873-1877）与 `_fuzzy_name_dedup`（L2317-2324）对非空字段无条件覆盖。既有风险（严格同名即可触发），本次命中概率与字段覆盖面同时变宽。缓解：RIG-2 日期取舍收窄事件字段面；`confidence`/新鲜度门禁仍在。可选收紧（名键命中但 `provider_id` 不同 ⇒ 只并 id、不覆盖描述类字段）登记 **OBS-6**，另立项、不阻断 | 文档声明 + OBS-6 |
| **回退（代码）** | `git revert <impl-sha>` 单笔；无 schema / 依赖 / 数据迁移变更 | — |
| **回退（数据，RIG-9e）** | **revert 代码不会让被吞实体自动回来**。恢复来源：① `data/history/` 中**归并前一轮**的快照（`_archive_snapshot` L2058 归档的是当轮**合并后**快照 ⇒ 目标对两条并存只存在于更早一份）；② 等下一轮抽取重现。回退步骤：`git revert` → 从 history 取归并前 `snapshot.json` 覆盖 → 下一轮采集自然收敛 | 人工核对 `llms` 中两条 id 均存在 |

---

## 8. 观察项

- **OBS-1（连字符/点号变体不覆盖）**：不变。`Hy4-flash` 键 `混元hy4-flash` ≠ `混元hy4flash`；扩张到标点会引入 `GPT-4`/`GPT4` 类误并，需另立项 + 同款离线碰撞扫描。
- **OBS-2（既存悬空引用，口径修正 · RIG-9a）**：实测 `id='hunyuan'` 在 `llms[]` **存在** ⇒ v1.0「`hunyuan`（3 处）无对应实体」**不成立**；实际既存悬空为 `hunyuan-hy4`（1 处，tools `workbuddy`）。全仓 `related_*` 共 416 条、悬空 48 条（9 组 host-field 明细见 §1.4），与本次改动无关；`chip()`（`index.html:534-539`）静默丢 chip，`_verify()`（L2136）不查引用完整性 ⇒ 只能靠探针/验收判据兜。建议由数据质量项统一清理，不在本回路夹带。
- **OBS-3（`normalize` docstring 与实现不一致）**：不变。本次一并修正该 docstring（如实写「NFKC + 去全部空白 + 去括号 + 去后缀」），其余 docstring 不扫、不批量改。
- **OBS-4（新增 · MCP 旁路写路径，Q4 采纳登记）**：`scripts/llm-radar-mcp-server.py:142 merge_entities()` 按名精确匹配、无尾部去重、自生成 id（L190）、直写 `SNAPSHOT_PATH`、经 `POST /api/submit`（L506/L679/L727）暴露，非调度路径（crontab 无、仓内配置无）。本回路不改；若后续要收敛，复用 `_entity_norm_key` + §2.2.3 取舍，约 +20 行 + 独立单测。
- **OBS-5（新增）**：`merge_entities` 的 by-id 分支（L1684-1704）同样无新旧取舍（同 id 回灌旧事件会回退 `hot_score`/`last_event_date`）。本回路只修名键命中分支（RIG-2 范围），by-id 分支行为不变；`test_merge_existing_id` 仍绿。
- **OBS-6（新增 · SEC-1 可选收紧）**：名键命中但 `provider_id` 不同 ⇒ 只并 id、不覆盖描述类字段（name/description/family 等）。收益是收窄外部文本污染面，代价是需要额外的方向判定规则；另立项，不阻断本回路。

---

## 9. 后续步骤（6 步闭环）

| 步 | 内容 | 产物 |
|:--|:--|:--|
| 1/6 方案 | v1.0 评审 → **v1.1 复修（本文，ops）** | `...design-v1.1-20261129.md` |
| 2/6 设计评审 | delta 复审（只核 RIG-1~4 + §6 判据 + §5 测试清单） | review delta 报告 |
| 3/6 dev 实施 | `_entity_norm_key` + 两处接入 + 合并不改身份 + 新旧取舍 + 引用重映射 + T1-T11 + fixture | 源码 + 测试 |
| 4/6 ops 核查 | A1 / A2 / A4 复跑（离线） | 核查报告 |
| 5/6 实现审计 | 实现 vs 本方案逐条对账（尤其 §2.2.4 计数口径、§2.3 维度隔离） | 审计报告 |
| 6/6 收尾复盘 | A3 真实重跑 + 复盘 | retro |

---

## 10. 修订对照（评审 findings → 本文落点，便于 delta 复审逐条核）

| 编号 | 本文落点 | delta 复审只需核这一句 |
|:--|:--|:--|
| RIG-1 | §2.2.2 + §2.2.4 + T8 | `_merge_single` 跳过 `id`；stats 按 (dim,id) 去重且只计存活的本轮条目；T8 断言 id/changelog/stats 三者一致 |
| RIG-2 | §2.2.3 + T11 | 名键命中分支用 `_merge_single_prefer_newer`；入站更旧 ⇒ 不回退 hot/level/*_date/last_event*；by-id 分支不动（OBS-5） |
| RIG-3 | §2.3 + T9 + A4 | 两处合并点共用按维度隔离的 `alias_out`；重映射遍历五维、硬编码字段映射、保序去重、守恒；A4 三条 |
| RIG-4 | §5 T6a/T6b + A1/A2 | 活数据只断言不变式、条数移 frozen fixture、不符则 skip |
| RIG-5 | §6 全表 | A3 调 `_entity_norm_key`；A4 守恒；A5 降级只能 CONDITIONAL |
| RIG-6 | §2.1 + T1 | 键序 `NFKC→去括号→去空白→去后缀→lower`；194 名两序 0 漂移、碰撞仍 1 组 |
| RIG-7 | §2.1 边界 + §7 R5 + T4 | 拼接型碰撞声明 + 每轮扫描口径；T4 不写该负例 |
| RIG-8 | §2.4 + OBS-4 | 旁路声明落文档；本回路不改 `scripts/llm-radar-mcp-server.py:142` |
| RIG-9 | §1.2 / §1.4 / §3.2 / §7 回退 / §8 OBS-2 / §2.1 | 五处逐条：stats **L1834-1843**、OBS-2 修正、风险表 R1-R6（+ 2 条回退行）、D2 留存排序限定、回退数据侧恢复来源、「实例方法」 |
| SEC-1 | §7 R6 + OBS-6 | 污染面声明 + 缓解 + 可选收紧另立项 |

### 复跑清单（本文所有数字可独立重算）

```bash
cd ~/CodeSpace/llm-radar.lab
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q   # 15 passed（基线）
grep -n "snapshot\['stats'\] = {" llm-radar-collector.py            # 1834
grep -n "def _merge_single\|def _fuzzy_name_dedup" llm-radar-collector.py   # 1870 / 2250
git status --short                                                   # 期望空
```

### 附录 · 最小复算脚本（不依赖仓外文件，只读 + tmpdir）

```python
import importlib.util, json, sys, tempfile, pathlib, re, unicodedata
spec = importlib.util.spec_from_file_location("lrc", "llm-radar-collector.py")
m = importlib.util.module_from_spec(spec); sys.modules["lrc"] = m; spec.loader.exec_module(m)

# --- 1) 键碰撞（新序，§2.1）
WS = re.compile(r"[\s\u200b-\u200f\u2060\ufeff\u00ad]+")
def k(name):
    n = unicodedata.normalize("NFKC", str(name or ""))
    n = re.sub(r"\(.*?\)", "", n); n = re.sub(r"（.*?）", "", n); n = WS.sub("", n)
    for s in m.LLMRadarCollector.NORMALIZE_SUFFIXES:
        if n.endswith(s) and len(n) > len(s): n = n[: -len(s)]
    return n.lower()
d = json.load(open("data/snapshot.json", encoding="utf-8"))
for dim in ("providers", "people", "tools", "llms"):
    g = {}
    for it in d[dim]: g.setdefault(k(it["name"]), []).append(it["id"])
    print(dim, len(d[dim]), {x: y for x, y in g.items() if len(y) > 1})
# ⇒ llms 77 {'混元hy4flash': ['hunyuan-hy4-flash','hy4-flash']}；其余三维无碰撞

# --- 2) id 翻转复现（RIG-1 现状）与修复后对照
c = m.LLMRadarCollector(); c.api_key = "probe"; c._skip_push = True
for a in ("_print_ok","_print_err","_print_info","_print_warn"): setattr(c, a, lambda *s, **kw: None)
for a in ("_write_timestamp","_write_overview","_archive_snapshot","_auto_push"): setattr(c, a, lambda *s, **kw: None)
t = pathlib.Path(tempfile.mkdtemp()); c.data_dir = t; c.snapshot_path = t / "snapshot.json"
(t / "snapshot.json").write_text(json.dumps({"llms": [{"id": "hunyuan-hy4-flash",
    "name": "混元Hy4 flash", "hot_score": 42, "last_event_date": "2026-11-22"}],
    "changelog": [], "stats": {}}, ensure_ascii=False), encoding="utf-8")
out = c.merge_entities({"llms": [{"id": "hy4-flash", "name": "混元Hy4 flash",
                                  "hot_score": 10, "last_event_date": "2026-11-16"}]})
print(out["llms"][0]["id"], len(out["changelog"]), out["stats"]["updated_this_period"])
# 现状 ⇒ hy4-flash 0 1（id 翻转 + changelog 静默丢弃）；修 §2.2.2 后 ⇒ hunyuan-hy4-flash 1 1
```
