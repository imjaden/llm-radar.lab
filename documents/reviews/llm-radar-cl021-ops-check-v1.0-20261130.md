---
title: LLM-RADAR-CL021 [4/6] ops 核查记录（AC-1 / AC-2 真机沙箱）
topic: llm-radar-chromedriver-drift
type: review
version: 1.0
date: 2026-11-30
author: ops
profile: ops
loop: LLM-RADAR-CL021
impl_commit: a481d08
tags: [llm-radar, chromedriver, ops-check, ac, LLM-RADAR-CL021]
---

# CL021 [4/6] ops 核查 · AC-1 / AC-2 复跑

`[LLM-RADAR-CL021] [4/6] ops 核查（ops）@ 2026-11-30 15:44 CST`

> 被核查实施笔：`a481d08 fix@collector: fail fast on chromedriver version drift with push-channel parity`
> 环境：Chrome `158.0.8127.36`；沙箱 = `~/.hermes/profiles/ops/cache/scratch/cl021/sandbox`（collector + scripts + data/metrics 副本），**未写生产数据**。

## A1 定向单测

```
pytest tests/test_driver_gate.py -q -n0        → 19 passed in 1.92s   （16 个用例函数，含 3 个参数化）
pytest tests/ -m "not selenium" --ignore=tests/test_cli.py …  → 661 passed, 2 deselected in 114.95s
```
跑后 `git checkout -- timestamp.json overview.json data/snapshot.json data/twitter.json`，工作树干净。

## A2 AC-1 漂移场景（合成 HOME 只放 156 驱动，本机 Chrome 158）

```
$ HOME=<home156> LLM_RADAR_ALERT_CHANNEL=none … python3 llm-radar-collector.py run --force
rc=2                                     ← 期望 2 ✓
real 1.78                                ← 期望 <5.0 ✓（端到端含 import）
❌ chromedriver 版本漂移: Chrome 158.0.8127.36 vs 驱动 156.0.8078.47
   （…/home156/.wdm/…/156.0.8078.47/chromedriver-mac-arm64/chromedriver，来源 wdm） ⇒ 本轮不采集（0 次重试）
ℹ️  修法: chromedriver-manager upgrade --all（或等 ops cron … ≤1h 自动补齐）

grep -c 'chromedriver 版本漂移'  → 1     ← 单条 ✓
grep -c 'Selenium 初始化失败'    → 0     ← 不再 6 次拉起 ✓
grep -c '重启驱动重试'            → 0     ✓
```

指标形状（沙箱 `data/metrics.json`）：

```
last_error.kind             = driver_version_mismatch        ✓
run_history[-1].error_kind  = driver_version_mismatch        ✓
source_health.qbitai        = (consecutive_fails=0, last_skipped='driver_version_mismatch')   ✓
全部 source_health consecutive_fails == 0                     ✓（漂移轮不推进降级）
```

## A3 AC-2 匹配场景不回归（合成 HOME 放 158 驱动）

```
$ HOME=<home158> … python3 llm-radar-collector.py run __no_such_source__ --force
rc=1                                     ← 期望 1（全源失败 ≠ 漂移）✓
grep -c 'chromedriver 版本漂移'   → 0     ← gate 放行 ✓
grep -c '[1/3] 抓取新闻源'        → 1     ← 确实进入抓取阶段 ✓
❌ 未知新闻源: __no_such_source__ / ❌ 所有新闻源抓取失败
real 2.79
```

真实环境闸门读数（不起浏览器，只跑 `--version`）：

```
_driver_gate() → {'ok': True, 'blocked': False, 'source': 'stable',
                  'driver_major': 158, 'chrome_major': 158}
```
⇒ 稳定指针 `~/Library/Application Support/llm-radar/chromedriver/chromedriver` 已被候选序接纳（方案 B2 生效）。

## A4 生产面抽查

```
lr status  → 数据新鲜 … | 质量 success | 0 ahead / 0 behind
metrics.run_history[-1] = 2026-11-30T10:32:59 success=True entities=32 source_rate=1.0
last_error = None                      ← 正常轮无漂移留痕
```

## 结论

**AC-1 / AC-2 全过，无回归。** 判据逐条：rc 语义（2/1/0）、单条告警、0 次重试、<5s、typed reason、源健康不被污染、匹配场景放行。
未覆盖项：真实 `lr run --force` 全链路（6 源 + LLM 抽取）不在本步重启，理由 = 生产 cron 每半小时自跑，且 A2/A3 已覆盖 gate 的两条分支；下次 cron 轮次自然验证（`run_history` 的 `error_kind=null` 即为证据）。
