---
title: LLM-RADAR-CL018 设计本轮 delta 复审 — 采集器实体去重 v1.1（RIG-1~4 复修）
topic: llm-radar-entity-space-variant-dedup
type: review
version: 1.1
date: 2026-11-29
author: review
profile: review
tags: [llm-radar, collector, dedup, entity-merge, design-review, delta-review, LLM-RADAR-CL018]
---

# LLM-RADAR-CL018 采集器实体去重 — delta 复审报告 v1.1

`[LLM-RADAR-CL018] [2/6] 设计评审（design-review · delta）@ 2026-11-29 CST`

- **审查者**：Security Reviewer（review profile，L2）
- **受审件**：`documents/solutions/llm-radar-cl018-entity-space-variant-dedup-design-v1.1-20261129.md`
  （v1.1，commit `970b9c9`，475 行 / 37.7 KB）
- **被修订稿**：`...-design-v1.0-20261129.md`（`de8f97e`）
- **判决源**：`documents/reviews/llm-radar-cl018-dedup-review-v1.0-20261129.md`（CONDITIONAL PASS 77/100，P1×4 = RIG-1~4）
- **需求源**：`cache/draft/TODO-20261129.md:10`
- **复审范围**：只核 4 项 P1 修法与 §6 判据可执行性；不重开 D1/D2/D3 方向，不评 P2 的取舍口味
- **方法**：静态逐行核对锚点 → tmpdir 沙箱真跑 `merge_entities`（把 v1.1 §2.2.2 / §2.2.3 伪代码原样转成 monkeypatch）→ 活数据不变式复算 → 判据逐条形式审查

---

## 1. 结论

**CONDITIONAL PASS — 81/100（B）**。v1.1 是真实推进：**RIG-1 已闭环并经沙箱实测证实**（修前 id 翻转 + changelog 静默丢弃，修后 T8 六条断言全过），
P2 的「声明类」项（RIG-7 / RIG-8 / RIG-9 / SEC-1）与 Δ-1/Δ-2/Δ-3 三处新增精度点均落地且**其中 Δ-3 订正了上轮评审自身的行号错误**。

但按「PASS = 4 项 P1 修法可执行 + 判据可证伪 + 无新增 P1」的口径，**尚不满足**：

- 🔴 阻断：无（无不可逆 / 无凭据面 / 不改数据）
- 🟡 **P1 残留 4 项**（DR-1~DR-4）：RIG-2 有可绕过的缺口（实测复现旧值回退）、RIG-3 的 T5 断言与签名语义矛盾 + 尾部键替换未写进实施口径、RIG-4 的 T6a 与方案自身基线矛盾（首次跑必红）
- 🟡 P2 5 项（DR-5~DR-9）：A4 两条判据的定义问题、T9 期望缺口、stats 口径与打印口径分叉、docstring 措辞
- 🟡 SEC-2：SEC-1 的「污染面收窄」承诺依托 RIG-2，RIG-2 有洞 ⇒ 承诺未兑现

**处置**：4 项 P1 残留均为 1~3 行级别的规格补丁，改完可直接进 [3/6]，无需再开一轮完整设计评审（建议 v1.2 只改本节 §10 列出的四处，delta 复审 2 轮只看这四处）。

---

## 2. 基线完整性与取证口径（本轮特殊情况，必须先读）

本轮开工时 `HEAD` 已不是派发单所写的 `970b9c9`，且**另有会话在同一工作树实施**。处理方式与影响如下：

| 事实 | 实测 | 处置 |
|:--|:--|:--|
| HEAD 漂移 | `a7895d6 auto-push@llm-radar: update data (37 changes)`（data-only，3 文件） | 核对 collector blob：`git show 970b9c9:llm-radar-collector.py` 与 `a7895d6:` 的 sha256 同为 `d908ddda159c…52236d` ⇒ 代码基线未变，锚点仍有效 |
| 并发实施 | 评审期间 `llm-radar-collector.py` 出现 112+/25−（mtime 18:41:33），`tests/test_dedup.py`、`tests/test_merge.py`、`tests/fixtures/` 同时被改 | **不读、不评、不动**他线 WIP。本轮所有源码取证固定用 `cache/scratch/baseline_collector.py`（sha256 同上），沙箱跑在 tmpdir |
| 活数据漂移 | `a7895d6` 的 `data/snapshot.json`：providers 53 / tools 35 / llms 77（dup=1）；工作树已被他线一次真实采集改为 llms 76（dup=0） | 涉及"活数据"的结论同时给两组数字，并指明取哪一份 |
| 跑测脏文件 | 本会话跑 pytest 后 `M overview.json` / `M timestamp.json`（与上轮一致） | 已 `git checkout --` 还原（18:42）；之后这两个文件再次变脏系他线运行所致，非本轮产物 |

**影响**：本轮所有数字可按 §11 独立重算；**但 T6a 的红绿恰好依赖"工作树是否已跑过真实采集"——这本身就是 DR-4 的问题所在**（见 §4 RIG-4）。

---

## 3. 必跑命令（真实输出）

```text
$ cd /Users/jadenli/CodeSpace/llm-radar.lab
$ /opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q
...............                                                          [100%]
15 passed in 0.03s

$ git status --short          # 跑测后
 M overview.json
 M timestamp.json
$ git checkout -- overview.json timestamp.json     # 已还原

$ git log --oneline -3
a7895d6 auto-push@llm-radar: update data (37 changes)
970b9c9 docs@ops: CL018 方案 v1.1 复修 — RIG-1~4 全落 + P2 同批声明/判据对齐 (LLM-RADAR-CL018)
90159bb audit@review: CL018 设计评审订正 77/B（P1×4）(LLM-RADAR-CL018)

$ grep -n "snapshot\['stats'\] = {" llm-radar-collector.py
1834:
$ grep -n "def _merge_single\|def _fuzzy_name_dedup" llm-radar-collector.py
1870:    def _merge_single(self, old, new):
2250:    def _fuzzy_name_dedup(self, items):
```

**Δ-3 复核（v1.1 订正上轮评审）**：stats 块实起 `L1834`、`}` 落 `L1843`。上轮评审写的 `L1836-1844` 是错的，
v1.1 §1.2 的再纠正**成立**，本文与后续 [3/6]/[5/6] 一律采用 `L1834-1843`。（上轮报告 §2.2 该行据此作废。）

---

## 4. 四项 P1 逐条裁（复审的唯一核心）

| 编号 | v1.1 落点 | 裁 | 一句话依据 |
|:--|:--|:--:|:--|
| RIG-1 主 id 归属 | §2.2.2（`_merge_single` 跳 `id` + L1719 兜底）+ §2.2.4 计数口径 + T8 | ✅ **闭环** | 沙箱实测：修前 `id=hy4-flash, changelog=0, updated=1`；修后 T8 全 6 条断言 True |
| RIG-2 新旧取舍 | §2.2.3 `_merge_single_prefer_newer` + T11 | 🟡 **残留（DR-1）** | 单字段场景成立，**多字段混合入站可绕过**：实测 hot 42→10、`last_event_date` today-6→today-10 |
| RIG-3 alias 守恒 | §2.3 两处共用 `alias_out` + 维度隔离 + T9 + A4 | 🟡 **残留（DR-2/DR-3）** | 设计方向对；但 T5 期望形状与签名语义矛盾，且"尾部键函数替换"未写进 [3/6] 实施口径 |
| RIG-4 活数据钉子 | §5 T6a 不变式 / T6b frozen + A1/A2 | 🟡 **残留（DR-4）** | T6a 的「无重复 + 目标键 ≤1」与方案 §1.3 自身基线（dup=1、目标键 2 条）矛盾 ⇒ 首次跑必红 |

### 4.1 RIG-1 —— 闭合（证据）

- 机位核对：`_merge_single` 全仓仅 2 个调用点（`L1687` by-id / `L1717` by-name）+ 定义 `L1870`，v1.1 §2.2.2 的"无副作用"论证成立（by-id 时 `item['id'] == item_id`）。
- 沙箱真跑（同一输入 `old=hunyuan-hy4-flash/42/d-6`、入站 `hy4-flash/10/d-12`）：

```text
baseline   : id=hy4-flash            cl_upd=0  upd_this=1     ← 复现上轮 RIG-1
rig1-only  : id=hunyuan-hy4-flash    cl_upd=1  upd_this=1     ← §2.2.2 单独生效
T8 场景    : id=hunyuan-hy4-flash hot=42 led=today cl_upd=1 upd_this=1 total_llms==len
T8 全部断言 = True
```

- changelog 不再被吞的机理对得上：条目本就以 `old['id']` 入账（`L1723`），修 `id` 后 `active_ids`（`L1821-1823`）包含该 id ⇒ 存活过滤通过。
- **T8 的三一致断言可证伪**（id / changelog / `stats.updated_this_period`），是本轮最扎实的一条。

### 4.2 RIG-2 —— 残留 DR-1：stale 闸按"三字段取 max"判定，可被多字段入站绕过

先确认 v1.1 做对的部分：

- **字段清单与实测回退面一致**：全量实体字段盘点（`a7895d6`）⇒ `last_event/last_event_date/last_event_url` 各 129、`recent_activity*` 各 31、`last_update/last_update_date/last_update_url` 各 35；
  v1.1 §2.2.3 的跳过集恰好覆盖这 9 个字段。通用 `date` 字段仅出现在 `hotspots`（97 条），而 `hotspots` **无 `name` 字段（0 条，`title` 97 条）** ⇒ 永不进入名键命中分支，不入清单是对的。
- **单字段 stale 场景成立**：T8 场景下 hot 42 保住、日期 today 保住。

**缺口**（沙箱实测，把 §2.2.3 伪代码逐字实现后跑真 `merge_entities`）：

```text
old  : id=hunyuan-hy4-flash hot=42 last_event_date=today-6  last_event=旧事件A
入站 : id=hy4-flash          hot=10 last_event_date=today-10 last_event=更旧事件B
                             recent_activity_date=today      recent_activity=今日动态
实际 : hot=10  last_event_date=today-10  last_event=更旧事件B
期望（RIG-2 口径）: hot=42  last_event_date=today-6  last_event=旧事件A
```

机理：`_best_date(new)` 取三字段 **max** ⇒ 入站 `recent_activity_date=today` 抬高了 `i_date`，`stale=False` ⇒ 整组事件字段（含更旧的 `last_event*`）被无条件覆盖。
即：**只要入站任意一个日期字段比旧值新，就能顺带把更旧的事件字段灌回来**——这正是 RIG-2 要关闭的回退路径，只是换了个入口。

**修（改哪里）**：把"全局一个 stale 标志"改成逐字段判定。

```text
对每个 *_date / 事件文本 / hot 字段分别定"新旧锚"：
  hot_score / hot_level           ← 以 last_event_date 为锚（缺失时取三字段 max）
  last_event / _url / _date       ← 以 last_event_date 为锚
  recent_activity / _url / _date  ← 以 recent_activity_date 为锚
  last_update / _url / _date      ← 以 last_update_date 为锚
锚：入站锚更旧（严格 <）⇒ 该组整组跳过；入站无锚 ⇒ 视为更旧（保守），除非旧值也缺失
```

**判据长什么样（T11 追加一条）**：`old{last_event_date=today-6, hot=42, last_event='A'}` + 入站 `{last_event_date=today-10, last_event='B', recent_activity_date=today, hot=10}`
⇒ 断言 `hot==42`、`last_event_date==today-6`、`last_event=='A'`，且 `recent_activity_date==today`（该组应按新值进入）。

### 4.3 RIG-3 —— 残留 DR-2（T5 断言形状）+ DR-3（尾部键替换未入实施口径）

做对的部分：两处合并点共用 `alias_out`、按维度隔离（`alias_out.setdefault(dimension, {})`）、重映射遍历五维 + 硬编码字段映射 + 保序去重 + 守恒，四句规格齐；
入口分支补 alias 的位置（`L1719` 之后）与实际代码吻合。

**DR-2 · T5 的期望值不可能成立**。§2.3.1 的签名是 `_fuzzy_name_dedup(self, items, alias_out=None)` 且由调用方传入**本维**字典（`alias_out.setdefault(dim, {})`），
函数本身不知道 `dimension`。因此"传 `alias_out={}` ⇒ 得 `{'llms': {'hy4-flash': ...}}`"与签名语义矛盾。沙箱按 v1.1 伪代码打桩实测：

```text
传 alias_out={} 实测产出 = {'hy4-flash': 'hunyuan-hy4-flash'}
T5 期望         = {'llms': {'hy4-flash': 'hunyuan-hy4-flash'}}
一致 = False
```

⇒ 按方案原样实现，T5 必红，dev 只能二选一（改签名或改断言），**判据不可执行**。
**修**：T5 断扁平 `{'hy4-flash': 'hunyuan-hy4-flash'}`；嵌套形状改在 T9/T8 断言 `alias_out['llms']`（merge 层）。

**DR-3 · 尾部去重从未被要求改用新键**。v1.1 §2.1 只写"新增 `_entity_norm_key`，插在 `_fuzzy_name_dedup` 之前"，§2.3.1 只给内层函数**加参数**，
**没有任何一句要求把内层 `normalize`（`L2265-2273`）改成调用 `_entity_norm_key`**。而：

- v1.0 `L106` 明写「删除局部函数，改调 `self._entity_norm_key`；`norm_name`/`norm_id` 同源」——**v1.1 复修时丢了这一行**；
- v1.1 自身仍以"Q1 = A（入口 + 尾部**两处**）"记账（§4/§10），T2 与 §3.1「去重层」也都在**去重层**断言 `len==1`。

实测旧 `normalize` 下两键仍不等（`混元hy4 flash` vs `混元 hy4 flash`）⇒ 只做入口接入时 T2 必红。
（v1.1 第 22 行虽写"未列出的 v1.0 内容继续有效"，但 §2 标题自称"[3/6] 照此实施"，靠跨文档考古才能补出这一步，属实施口径缺陷。）

**修（改哪里）**：§2.1 末尾或 §2.3.1 加一句——「`_fuzzy_name_dedup` 内层 `normalize` 删除，`norm_name`/`norm_id` 改调 `self._entity_norm_key`（空键不分组，见 T7）」。
**验证**：T2 用 fixture 两条真实记录跑 `_fuzzy_name_dedup` ⇒ `len==1` 且 `ids==['hunyuan-hy4-flash']`（沙箱已验证该键替换下成立）。

### 4.4 RIG-4 —— 残留 DR-4：T6a 与方案自身基线互相矛盾，首次跑必红

方向是对的：条数断言迁出活数据（T6b frozen）、T6a 只断不变式、活数据缺失则 `pytest.skip`、A2 用 `-k real_snapshot` 对齐命名。

问题是 T6a 的**不变式本身在当前基线上不成立**：

```text
§2.1 新序键 × data/snapshot.json
970b9c9（方案自证基线）: providers=52/g52/dup0 people=31/g31/dup0 tools=34/g34/dup0 llms=77/g76/dup1
a7895d6（本轮 HEAD）    : providers=53/g53/dup0 people=31/g31/dup0 tools=35/g35/dup0 llms=77/g76/dup1
worktree（他线已跑一轮）: providers=54/g54/dup0 people=31/g31/dup0 tools=35/g35/dup0 llms=76/g76/dup0
```

即：方案 §1.3 自己写着"llms 77 → 76、dup=1"，而 T6a 断言"四维键分组**无重复** + 目标键恰 0 或 1 条"。
⇒ [3/6] 落地后第一次 `pytest`（数据还是 `a7895d6` 那份）**T6a 必红**，A1 的"27 passed"达不到；要等一次真实 `lr run` 把变体并掉才转绿。
这仍是"红绿由环境/时序决定"，只是从"随条数漂移"换成了"随是否已跑过采集漂移"。

**修（改哪里）**：把 T6a 的第一条改为**规范形断言**，第二条保留为生产口径判据。

```python
dups = {k: sorted(v) for k, v in groups.items() if len(v) > 1}
assert set(dups) <= {"混元hy4flash"}                      # 只允许已知目标组
if "混元hy4flash" in dups:
    assert dups["混元hy4flash"] in (["hunyuan-hy4-flash"],                 # 已并
                                    ["hunyuan-hy4-flash", "hy4-flash"])    # 未并（首轮前）
# stats 与数组长度一致（两条都保留）
for d in ("providers", "people", "tools", "llms"):
    assert snap["stats"][f"total_{d}"] == len(snap[d])
```

「合并后恰 1 条」留给 A3（生产路径，跑完 `lr run --force` 才判）——这与 A5 已定的"降级只能 CONDITIONAL"口径自洽。
**判据长什么样**：改后 A1 在 `a7895d6` 与"已并"两种数据上都应 27 passed（可用 `git show a7895d6:data/snapshot.json` 造两份夹具各跑一次验证）。

---

## 5. P2 落地核对（RIG-5~9 + SEC-1）

| 编号 | v1.1 落点 | 裁 | 备注 |
|:--|:--|:--:|:--|
| RIG-5 判据同源 | §6 A3 改调 `c._entity_norm_key` + 硬断言；A4 三条；A5 降级只能 CONDITIONAL | ✅ | 判据真正"调用实现本身"；A3 可证伪（`group_size==1` + `stats.total_llms==len`）。实测 `LLMRadarCollector()` 在无 API key 下可构造，脚本可跑 |
| RIG-6 键序 | §2.1 序改 `NFKC → 去括号 → 去全部空白 → 去后缀 → lower` + T1 全角后缀用例 | ✅ | 顺序与上轮建议一致；`\u2060/\u00ad` 补入字符类 |
| RIG-7 拼接型碰撞 | §2.1 边界声明 + §7 R5 + T4 明确**不**写该负例 + 每轮扫描 | ✅ | 声明与判据分开处理，正确（负例会把待改行为锁死） |
| RIG-8 MCP 旁路 | §2.4 旁路声明 + §8 OBS-4 + Q4 裁定"登记不改" | ✅ | 行号复核一致：`scripts/llm-radar-mcp-server.py:142` 定义、`L160` 名键 dict、`L172-176` 覆盖事件字段、`L190` 自生成 id、`/api/submit` 在 `506/679/727` |
| RIG-9 文档精度 | §1.2 / §1.4 / §3.2 / §7 回退 / §8 OBS-2 / §2.1 实例方法 | ✅ | 五处逐条落实；**Δ-3 订正了上轮评审的行号错误**（L1834-1843），已复核成立 |
| SEC-1 污染面 | §7 R6 + §8 OBS-6 | 🟡 | 声明到位，但"RIG-2 收窄此面"的承诺因 DR-1 打折 ⇒ 见 §7 SEC-2 |
| Δ-1 时间衰减 | §3.1 断言分层 + T8/T11 用相对日期 | ✅ | 实测：去重层可断绝对值，合并层被 `_apply_time_decay`（`L1775-1785`）改写，禁写死是对的 |
| Δ-2 写盘隔离 | §5 注记 monkeypatch 四个 writer | ✅ | 与本会话跑测脏 `overview.json`/`timestamp.json` 的实测一致 |

---

## 6. 判据可执行性（A1~A5）

| 判据 | 裁 | 说明 |
|:--|:--:|:--|
| A1 `27 passed` | 🟡 | 15 既有 + 12 新增 = 27 算术正确；但受 DR-4 影响，在 `a7895d6` 数据上 T6a 必红 ⇒ 达不到 27 |
| A2 `-k real_snapshot` | ✅ | T6a 名 `test_real_snapshot_invariants` 与该表达式匹配；"1 passed 或 1 skipped" + skip 须写原因，口径正确 |
| A3 生产口径 | ✅ | 调用实现键，硬断言 `group_size==1` 且 `stats.total_llms==len(llms)`；`g[0]['id'] in {两候选}` 与 §3.2 留存限定自洽 |
| A4 引用守恒 | 🟡 | 三条方向对，但 A4-1 与 A4-2 有两处定义问题（DR-5 / DR-6） |
| A5 降级口径 | ✅ | "降级只能记 CONDITIONAL，不得写 PASS"写死，并给了替代证据组合 |

**DR-5 · A4-1「refs_total(after) == refs_total(before)」跨轮比较不是不变量**。设计里 `before` 取"`data/history` 中归并前最近一份快照"，
那是**上一轮采集**的快照；两轮之间引用总数本来就会变——实测 416（方案 §1.4 基线）→ **423**（`a7895d6` 实测），2 小时内就漂了 7 条。
⇒ 该判据会对与本次改动无关的新闻量波动报红。**修**：改成同轮 before/after（在重映射前后各数一次，或比对 `generated_at` 相同的一份副本），并把"基线 416"这句删掉。
另：**A4-1（严格相等）与 §2.3 的"列表内去重保序"在语义上互斥**——若某条 `related_*` 同时含两个变体，去重会让总数下降。当前实测 0 处（9 组 host-field 全扫），故 A4-1 现在成立，但应写明"A4-1 以'无同列表双变体'为前提"或改为 `refs_total(after) == refs_total(before) - removed_dupes`。

**DR-6 · A4-2 类型错**：条文写作 `dangling(after) - dangling(before) == set()`，左侧是整数差、右侧是 `set()`，永远不等。**修**：`== 0`，并另加"新增悬空集合为空"（`set(after) - set(before) == set()`）。

---

## 7. 安全检查（本回路专项）

| 面 | 判定 | 依据 |
|:--|:--:|:--|
| 注入 / ReDoS | 🟢 | 键函数正则为固定字面量，`name` 只作被匹配串；`str(name or '')` 已消化 `None` |
| 凭据 / 密钥 | 🟢 | 改动面不涉 `.env`/API key；本轮探针用桩值，未打印任何凭据 |
| 前端 XSS | 🟢 | 归并不改渲染路径；`chip()` 的 `esc()` 覆盖不变 |
| **污染面收窄承诺** | 🟡 **SEC-2（新增）** | SEC-1 的缓解被写成"RIG-2 日期取舍可同时收窄该面"（§7 R6）。但 DR-1 证明：入站只要带一个更新的 `recent_activity_date`，就能把更旧的 `last_event` / `last_event_url` / `hot_score` 一起写回既有实体 ⇒ **"收窄"在生产路径上可被绕过**。外部抽取文本 → 覆盖既有实体事件字段的通道比声明更宽。**修**：随 DR-1 一起修；R6 的表述改为"逐字段新旧判定后收窄"，不要写成一个全局 stale 闸（否则声明与实现不符） |
| 旁路写端点 | 🟢 登记 | MCP `/api/submit` 属既存面，OBS-4 覆盖，行号复核一致 |

---

## 8. Findings 汇总（本轮新增 / 上轮未闭合）

### 🟡 P1（4 项，进 [3/6] 前必须改；按处理顺序）

| # | 归属 | 问题 | 修法（改哪里 + 判据长什么样） |
|:--|:--|:--|:--|
| **DR-1** | RIG-2 残留 | `_best_date` 取三字段 max、单一 stale 标志 ⇒ 多字段入站可把更旧事件字段写回（实测 hot 42→10、`last_event_date` today-6→today-10、`last_event` 回退）。**已落盘实现 `ba4e215:1937-1946` 采用同一全局判定 ⇒ 该缺陷已进入代码** | §2.2.3 改**逐字段锚**（见 §4.2 代码块）；T11 追加混合字段用例，断言 hot/`last_event*` 保持旧值且 `recent_activity_date` 按新值进入 |
| **DR-2** | RIG-3 残留 | T5 期望 `{'llms': {...}}`，而 `_fuzzy_name_dedup(items, alias_out)` 无 `dim` 参数、实测产出扁平 ⇒ 用例必红 | T5 改断扁平字典；嵌套形状移到 T9（断言 `alias_out['llms'] == {'hy4-flash': 'hunyuan-hy4-flash'}`） |
| **DR-3** | RIG-3 / Q1-A 残留 | v1.1 §2 未写"内层 `normalize` 改调 `_entity_norm_key`"（v1.0 L106 有，复修丢失）⇒ "两处接入"只落一处，T2/§3.1 的去重层断言不可达 | §2.1 或 §2.3.1 补一句显式替换（含空键不分组）；判据 = T2 在 fixture 上 `len==1`、`ids==['hunyuan-hy4-flash']` |
| **DR-4** | RIG-4 残留 | T6a「键分组无重复 + 目标键 ≤1」与方案 §1.3 自身基线（dup=1、目标键 2 条）矛盾 ⇒ [3/6] 首次跑必红，A1 的 27 passed 不可达 | T6a 改**规范形**：`dup 组 ⊆ {混元hy4flash}` 且该组 ids ∈ {两条并存, 仅主 id}；"合并后恰 1 条"留给 A3；用 `git show a7895d6:data/snapshot.json` 与已并数据各跑一次证两态皆绿 |

### 🟡 P2（5 项，可同批或 [4/6] 前改）

| # | 问题 | 修法 |
|:--|:--|:--|
| **DR-5** | A4-1 跨轮比较非不变量（416→423 实测漂移 7 条）；且与"列表去重"在出现同列表双变体时互斥 | 改同轮 before/after；删"基线 416"；注明以"无同列表双变体"为前提（当前实测 0 处） |
| **DR-6** | A4-2 写 `dangling(after) - dangling(before) == set()`，整数差 vs 集合恒不等 | 改 `== 0`，并列式加 `set(after) - set(before) == set()` |
| **DR-7** | T9 对 `tools.related_llms` 无期望；括注"仅当 tools 维存在同键合并才改写"若按字面实现，会把宿主为 tools、字段为 `related_llms` 的引用漏改 | 写明：别名表按**字段映射维度**取（`related_llms → llms`），与宿主维度无关；T9 补 `tools.related_llms` 断言（应改写为主 id） |
| **DR-8** | OBS-3 要求 docstring 写「NFKC + 去全部空白 + 去括号 + 去后缀」，与实际顺序（NFKC → 去括号 → 去空白 → 去后缀）不符 | 按 §2.1 表顺序写 docstring（NFKC 后再去括号可省一条中文括号正则） |
| **DR-9** | §2.2.4 的 `round_ids = {id(c) for c in changelog}` 依赖对象身份（`extend` 后未深拷贝才成立），且 `L1855-1856` 的打印仍用原始 `changelog` 计数 ⇒ 去重后 stats 与提示语可能不一致 | 改用显式标记（如 `_round` 键）或按 (dim,id,type,date) 归并；打印同步改用去重后的计数 |

### 🟢 通过项（摘）

- **RIG-1 真闭环**，是本轮最有价值的进展，且沙箱证据可复现（§4.1）。
- **Δ-1/Δ-2 两个新发现质量高**：`_apply_time_decay` 会污染绝对热度断言、`_write_timestamp/_write_overview` 写仓库根（`L2022/L2053`）导致新用例脏工作树——后者与本会话跑测脏 `overview.json`/`timestamp.json` 完全对上。
- **Δ-3 主动订正评审错误**（stats L1834-1843），核实无误，值得保留记录。
- by-id 分支不动、登记 OBS-5 的裁量正确：实测同 id 回灌旧事件确实回退（hot 42→10），说明这是真实风险而不是想象，但与本回路目标路径不同，分开处理合理。
- 范围守界：仍未动前端/调度/`_verify()` 阈值/保留窗口；`data/*.json` 不手改；MCP 旁路按裁定登记。

### ⚠️ 过程观察（不影响判决，但 [5/6] 要用）

评审期间发现**实施已在同一工作树并行推进**（`llm-radar-collector.py` 112+/25−、`tests/test_merge.py` 已追加 "CL018：合并层" 段、`tests/fixtures/` 新建、`data/snapshot.json` 已被一轮真实采集改写）。
这与"delta 复审通过后再进 [3/6]"的顺序不符，风险是本报告 DR-1~DR-4 不会进入实现。
**建议 [5/6] 实现审计以本报告 DR-1~DR-4 为必查清单**。已提交的实现为 `ba4e215 feat@merge: collapse space and width variants…`（collector 146+/…，fixtures 826 行，测试 +222 行），存在性核对（非代码评审）：`_entity_norm_key` 在 `L2319`、`_fuzzy_name_dedup` 内层已改为调用它（`L2357`，即 DR-3 的接线已被补上）、`alias_out` 三处接线齐（`L1676/L1724/L1774/L1792`）；**但 `_merge_single_prefer_newer`（`L1932-1947`）仍是「`_best_event_date` 取 max + 单一 stale 标志」的全局判定 ⇒ DR-1 已进入代码，属运行时行为缺陷而非文档措辞问题**，[5/6] 与 [4/6] 必须按 §4.2 的逐字段锚复核。

---

## 9. 评分

| 维度 | 权重 | 得分 | 依据 |
|:--|:--:|:--:|:--|
| 需求对齐 | 25 | 22 | 归并点仍在合并阶段；MCP 旁路声明 + A3 同源判据到位；扣 3：T6a 与自身基线矛盾使 A1 不可达（-1）、两处接入只写死一处（-2） |
| 根因与证据 | 20 | 18 | 锚点逐行复核一致、Δ-3 订正评审错误、键/引用复算可独立重现；扣 2：新旧判定的多字段场景未推理（DR-1） |
| 方案正确性/完整性 | 25 | 18 | RIG-1 闭环（+3）、alias 两处共用+维度隔离（+2）；扣 4：DR-1、扣 2：DR-3、扣 1：DR-7 |
| 测试与验收 | 15 | 10 | T8/T10/T11 与 T6a/T6b 拆分设计合理、Δ-2 隔离到位；扣 2：DR-4、扣 1：DR-2、扣 1：DR-5/DR-6、扣 1：DR-9 |
| 风险与回退 | 10 | 9 | R5/R6 新增、数据侧回退路径（history/下轮重现）补齐；扣 1：DR-5 的跨轮口径 |
| 安全 | 5 | 4 | 无凭据/注入面；扣 1：SEC-2（RIG-2 洞口使污染面收窄承诺与实现不符） |
| **合计** | **100** | **81** | **CONDITIONAL PASS（B）** |

---

## 10. 是否可进入 [3/6]

**暂不进入**（可快速转绿）。四处最小改动，改完做 delta 复审 2 轮（只核这四处 + §6 两条判据），通过即转 [3/6]：

1. **DR-1**（§2.2.3 逐字段锚 + T11 混合用例）——安全面同步受益（SEC-2）；
2. **DR-3**（§2 补一句尾部键替换）——否则 T2/§3.1 不可达；
3. **DR-4**（T6a 改规范形 + 两态各跑一次）；
4. **DR-2**（T5 断言改扁平）、**DR-5/DR-6**（A4-1 同轮、A4-2 改 `== 0`）、**DR-7**（T9 补 `tools.related_llms`）。

**无需再改**：D1/D2/D3 方向、RIG-1 修法、RIG-6/RIG-7/RIG-8/RIG-9 的声明、Δ-1/Δ-2 口径、OBS-4/OBS-5/OBS-6 记账。

---

## 11. 复跑清单（本文所有数字可独立重算）

```bash
cd /Users/jadenli/CodeSpace/llm-radar.lab
# 0) 固定基线 blob（绕开他线 WIP）
git show 970b9c9:llm-radar-collector.py > cache/scratch/baseline_collector.py
shasum -a 256 cache/scratch/baseline_collector.py   # d908ddda159c…52236d

# 1) 既有回归面
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python -m pytest tests/test_dedup.py tests/test_merge.py -q
# ⇒ 15 passed；跑后 git status 若脏 overview.json/timestamp.json 则 checkout --

# 2) P1 逐项复现（沙箱，tmpdir，只读 blob）
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python \
  /Users/jadenli/.hermes/profiles/review/cache/scratch/cl018_delta_probe1.py   # RIG-1 修前/修后、T8、DR-1、T5
/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python \
  /Users/jadenli/.hermes/profiles/review/cache/scratch/cl018_delta_probe2.py   # T10 计数、by-id、活数据、A4、字段盘点

# 3) 活数据两态（DR-4 的证据）
git show a7895d6:data/snapshot.json | grep -o '"id": "hy4-flash"\|"id": "hunyuan-hy4-flash"'
# ⇒ 两者都在（dup=1）；工作树（他线已跑一轮）只剩后者
```

**探针卫生**：两份探针只读 `data/snapshot.json` 与 `baseline_collector.py`（`git show` 副本，sha256 与 `970b9c9`/`a7895d6` 一致）；
`merge_entities` 全部跑在 `tempfile.mkdtemp()` 内并 monkeypatch 四个 writer；未改源码、测试、`data/*.json`，未 push。

---

## 附 · 本轮对上一轮评审的自我订正

| # | 上轮写法 | 本轮实测 | 处置 |
|:--|:--|:--|:--|
| a | stats 块 `L1836-1844`（review v1.0 §2.2） | `snapshot['stats'] = {` 在 `L1834`、`}` 在 `L1843` | v1.1 §1.2 的订正**成立**，采纳 `L1834-1843`；RIG-9c 视为已闭 |
| b | 建议"两处合并点共用 alias_out"但未区分 alias 表的**宿主维度**与**字段维度** | `related_*` 天然跨维度（`tools.related_llms` 指向 llms） | 本轮补 DR-7，明确按字段映射维度取表 |

NEXT=design-revision
