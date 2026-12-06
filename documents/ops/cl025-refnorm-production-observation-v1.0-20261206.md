---
title: CL025 引用归一 · 生产端首轮观测（v1.0）
topic: cl025-related-ref-normalize
type: observation
version: 1.0
date: 2026-12-06
author: ops
profile: ops
status: closed
loop: LLM-RADAR-CL025
tags: [llm-radar, ref-normalize, production-observation, idempotency]
---

# CL025 引用归一 · 生产端首轮观测

留档原因：`cache/` 被 gitignore、`collector.log` 会随轮次滚动，这轮读数是「归一在生产真的跑过」的唯一证据；
代码与预演记录不足以为证（预演是快照副本上的模拟）。

## 1. 轮次事实（真采集，非跳过）

```
2026-12-06 18:40:02  === LLM Radar 数据采集 ===      真采集: 是
2026-12-06 18:41:54  引用归一: 修正 10 个 related_* 引用
2026-12-06 18:41:54  引用悬空: 仍有 23 个引用对不上现存实体（未改写）
2026-12-06 18:41:59  run_history 末条 success=True entities=39 kind=None
```

数据落库提交：`031ff52 auto-push@llm-radar: update data (41 changes)`（CI: Tests success / pages success）。

## 2. 与中午预演的差异（已查明，非偏差）

| 口径 | fixed | dangling | 引用总数 |
|:--|--:|--:|:--|
| 12-06 中午预演（fast-forward 前快照副本） | 9 | 23 | 447 → 447 |
| 12-06 18:41 生产实际轮次 | **10** | 23 | 450（本轮新实体带来 3 条新引用） |

差 1 条的唯一来源：本轮合并新实体后新增 3 条引用，其中 1 条唯一命中（显示名 → id）。
`dangling` 两轮都是 23 ⇒ 归一没有把任何「歧义 / 已归档 / 噪声」引用吞进 id，边界口径（CL025 决策 26）成立。

## 3. 幂等复验（对 18:41 之后的快照）

```
$ python3 cache/scratch/c1_refnorm_preview.py
fixed = 0 | still dangling = 23
refs before = 450 | after = 450
```

⇒ 同一快照再跑一次不改动任何引用，引用总数守恒（CL025 的 `if v in out` 去重 + 一对一映射生效）。

## 4. 复跑方式

```
cd ~/CodeSpace/llm-radar.lab
python3 cache/scratch/c1_refnorm_preview.py            # 只读预演（脚本在 scratch，不入库）
grep -E "引用归一|引用悬空" cache/logs/llm-radar-collector/collector.log | tail -4   # 生产端近轮读数
```

判据：`fixed` 单调不增（稳态应为 0），`dangling` 只随实体归档/噪声变化，引用总数不因归一而增减。
