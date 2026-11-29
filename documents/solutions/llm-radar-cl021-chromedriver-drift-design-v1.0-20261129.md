---
title: LLM-RADAR-CL021 方案 v1.0 — chromedriver 版本漂移（fail-fast + typed reason）
topic: llm-radar-chromedriver-drift
type: design
version: 1.0
date: 2026-11-29
author: dev
profile: dev
sources:
  - cache/draft/TODO-20261129.md
  - llm-radar-collector.py
  - llm-radar-run.sh
  - cache/system-command/lr-wrapper.sh
  - scripts/chromedriver_bootstrap.py
  - scripts/llm-radar-preflight.py
  - data/metrics.json
tags: [llm-radar, collector, chromedriver, selenium, fail-fast, metrics, design, LLM-RADAR-CL021]
---

# CL021 方案 · chromedriver 跟随 Chrome 自更新

`[LLM-RADAR-CL021] [1/6] 方案（design, dev）@ 2026-11-29 19:52 CST`

> 目标仓：`~/CodeSpace/llm-radar.lab`（下文路径均相对该仓，绝对路径按规范脱敏为 `~`）
> 基线：`HEAD = 9ad33ab`（`docs@ops: register the chromedriver version drift as LLM-RADAR-CL021`），`git status --short` 空。
> 本步只改**方案文档层**：不动源码、不动 tests、不动 `data/*.json`、不 push。源码改动在 [3/6] dev 实施。
> 需求原文：`cache/draft/TODO-20261129.md:9`「待办」节（登记笔 `9ad33ab`）。

---

## 0. 结论摘要（先给答案）

1. **唯一推荐：候选 B（fail-fast + typed reason `driver_version_mismatch`）**，并把候选 A 的「下载装驱动」能力**留在既有 ops 层**（`script-miner` 的 `chromedriver-manager` + `scripts/chromedriver_bootstrap.py` + ops cron 每小时 `:05` 的 `llm-radar-chromedriver-guard`），**不在 collector 里重写下载逻辑**。
2. 关键判据一：**A 的下载能力已经存在且可用**（`chromedriver-manager check --json` 实测 `verdict=compatible, chrome_version=158.0.8127.36`）；本次事故的断点不是「没有自动装驱动」，而是 **`lr` 入口绕过了 `llm-radar-run.sh:66-73` 的守卫**，且 collector 的候选序**根本不看**守卫产出的稳定指针路径。所以「把 ① 再实现一遍」是重复建设，真正缺的是**判定 + 短路 + 可读出口**。
3. 关键判据二：**「全源失败仍 rc=0」根因已实测复现**（§3.3 沙箱：6 源级的失败一路走到 `return False`，`main()` 丢弃返回值 ⇒ `sys.exit(None)` ⇒ rc 0）。
4. 关键判据三：短路落点必须**早于 `_sync_remote()`**（内含 `git fetch`，`timeout=90`，`llm-radar-collector.py:507`），否则 AC 的 5s 阈值不可保证；实测 gate 自身开销 **0.66s**（§3.5），余量充足。

---

## 1. 现状评估（逐条取证）

### 1.1 驱动解析链：不匹配只 warn，仍返回

`_resolve_chromedriver`（`llm-radar-collector.py:1061-1102`）的候选序为：

1. `$CHROMEDRIVER` / `$CHROMEDRIVER_PATH`（`:1068-1070`，环境变量优先，最高）
2. `~/.wdm/drivers/chromedriver/*/*/chromedriver-*/chromedriver`，按 4 段版本号**新→旧**（`:1071-1077`）
3. `shutil.which('chromedriver')`（`:1078-1080`）

随后逐个**实跑 `--version` 验明正身**（`_driver_major_version`，`:1019-1037`，regex 在 `:1035`，只认 `ChromeDriver <主版本>.`，拒同名 CLI wrapper），再与 `_chrome_major_version()`（`:1039-1060`）比对；**全部不匹配时取 `probed[0]` 并只打印一行 ⚠️ 仍返回**：

```
llm-radar-collector.py:1100-1101
print(f'... ⚠️  chromedriver 主版本 {major} 与本机 Chrome {want} 不匹配, 仍尝试使用: {c}',
      file=cls._log_stream())
return c
```

实测（合成 HOME：只放 149/154/156 三版驱动，本机真实 Chrome 158）：

```
chrome major = 158
⚠️  chromedriver 主版本 156 与本机 Chrome 158 不匹配, 仍尝试使用: <HOME>/.wdm/.../156.0.8078.47/chromedriver-mac-arm64/chromedriver
resolved = <HOME>/.wdm/.../156.0.8078.47/...
resolve+probe cost = 656.4 ms
```

⇒ **关键缺口 1**：解析层「知道」不匹配，但**没有把它变成一个可短路的状态**，返回值仍是「一个注定用不起来的路径」。

### 1.2 候选序缺一个成员：守卫产出的稳定指针路径

`llm-radar-run.sh:66-73` 已实现采集前置守卫：调 `scripts/chromedriver_bootstrap.py --resolve --deadline 60`，成功则 `export CHROMEDRIVER="$_drv"`（注入到候选序第 1 位）。

但 `_resolve_chromedriver` 的候选集里**没有**那条稳定指针 `~/Library/Application Support/llm-radar/chromedriver/chromedriver`（`chromedriver_bootstrap.py:34` 的 `STABLE`）。⇒ 守卫的成果**只能**通过 `$CHROMEDRIVER` 环境变量被看见。

⇒ **关键缺口 2**：`lr` 入口（`cache/system-command/lr-wrapper.sh:29,146`）**直接 exec collector**，完全没有守卫段；也就是说 `lr run` 走进来时候选序里既没有稳定指针、也没有 `$CHROMEDRIVER`，只能吃 `~/.wdm` 的新→旧扫描结果 —— 这正是 2026-11-29 18:56 的现场。

现场复算（只读取证）：

```
$ ls ~/.wdm/drivers/chromedriver/mac-arm64/
148.0.7778.178  149.0.7827.155  149.0.7827.197  151.0.7922.76  152.0.7977.65
154.0.8037.92   156.0.8078.47   158.0.8127.36
# 目录 mtime：156 = 2026-10-23 19:12:51，158 = 2026-11-29 18:59:05（事故后 3 分钟手工补装）
# 158 目录内二进制 mtime = 2026-11-12 07:51:42 ⇒ 18:59 那次只是把已有二进制落到 wdm 布局
$ "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --version
Google Chrome 158.0.8127.36
$ echo "CHROMEDRIVER=$CHROMEDRIVER"      # 交互 shell 下为空
$ which chromedriver                      # 空（PATH 上无同名二进制）
```

⇒ 18:56 时 `~/.wdm` 最高为 156、Chrome 为 158，与需求描述一致；**事故后手工动作 = 把 158 驱动补进 `~/.wdm`**。

### 1.3 重试结构的真实数量级（需求里的「6 次」要拆开算）

- `SOURCES`（`:238`）共 **6 个源**：`qbitai / jiqizhixin / infoq / 36kr / github-trending / huggingface`；`fetch_source`（`:1271-1281`）**只走 Selenium**。
- `fetch_all`（`:1285`）对每个源调一次 `fetch_source`，源间固定 `time.sleep(2)`（`:1344`，且**在最后一个源之后也 sleep**）⇒ **固定开销 6×2 = 12s**。
- 每源内部：`_selenium_extract`（`:1149`）先 `driver = self._init_driver()`（`:1154`），失败即 `return None`（`:1155-1156`）——**不走** `:1161` 的 `for attempt in range(2)`（那层重试只在 driver 已就绪、页面操作抛异常时触发）。
- `_init_driver`（`:1104-1138`）名义上是「单例」：成功才赋值 `self._driver`（`:1127`），守卫是 `hasattr(self,'_driver') and self._driver`（`:1106`）⇒ **失败时 `self._driver` 根本没被赋值，下一源会从头再来一遍** `_resolve_chromedriver()` + `webdriver.Chrome()`。

⇒ **真实口径**：**6 次驱动初始化尝试**（= 6 次 `chromedriver` 进程拉起 + 6 次 `SessionNotCreatedException`），**外加 6 次 ⚠️ 版本不匹配提示**、**外加固定 12s sleep**；不是「单源重试 6 次」。耗时账 ≈ `12s（sleep）+ 6×握手失败(0.1–1s 量级) + 6×0.66s 解析` ≈ **16–24s**，与「只在日志里可读、看不出多少次」的体感吻合。
（握手失败单次耗时**未实测**：按纪律本步不起浏览器，故只给区间并标注估算。）

### 1.4 rc=0 的根因链（逐行）

| 步 | 位置 | 行为 |
|:--|:--|:--|
| 1 | `run()` `:2604-2608` | `if not fetch_results:` → `_print_err('所有新闻源抓取失败')` → `_note_error('fetch', ...)` → `_observe(False, ...)` → `return False` |
| 2 | `main()` `:3905-3909`（`command == 'run'` 分支） | `collector.run(source_keys, force=force)` —— **返回值被丢弃**，无 `sys.exit` |
| 3 | `main()` 函数体末尾 | 无 `return` ⇒ 隐式 `None` |
| 4 | `:3971` | `sys.exit(main())` ⇒ `sys.exit(None)` ⇒ **rc = 0** |

对照：`_cmd_chrome`（`:3478-3626`）有完整的 `return 0/1/2` 并 `sys.exit(_cmd_chrome(args))`（`:3882`）——**同一仓里已有正确范式，`run` 分支是漏网**。

### 1.5 失败分类留痕现状（能记「失败」，记不出「为什么」）

- `_ERR_KINDS`（`:378-379`）：`auth / auth_missing / model / quota / network / parse / empty / fetch / merge / other` —— **没有驱动类**。
- `_note_error`（`:397-408`）：kind 不在白名单会被降级成 `'other'`；detail 脱敏 + 截断 120 字。
- `_observe`（`:2459`）落盘：`run_history.append({time, success, entities, source_rate})`（`:2540-2545`），**没有 reason/kind 字段**；失败时 `metrics['last_error'] = self._last_error or {kind:'other',...}`（`:2481-2483`）。
- 源级：`source_health[key].consecutive_fails/last_result/last_time`；**`ok is None` 即「跳过」分支**（`:2494-2497`）只记 `last_skipped` / `last_skipped_time`，**不推进失败计数** ⇒ 天然适合承载「本轮没跑」这种状态。
- `first_success_today`（`:187`）只读 `run_history[].success` ⇒ 给 `run_history` **加字段是安全 additive**。
- 实测 18:56 那轮（`data/metrics.json`）：

```
run_history[-3:]
  {"time": "2026-11-29T17:42:11.786501", "success": true,  "entities": 34, "source_rate": 1.0}
  {"time": "2026-11-29T18:56:58.952838", "success": false, "entities": 34, "source_rate": 0.0}   ← 失败被记下了
  {"time": "2026-11-29T19:01:04.438562", "success": true,  "entities": 42, "source_rate": 1.0}
last_error: null   consecutive_fails: 0        # 19:01 的成功已按 :2478 清根因留痕
```

⇒ **metrics 侧其实「记到了失败」，缺的是失败类别与 rc**。18:56 那轮的 `last_error` 被下一轮成功覆盖，事后不可追溯 —— 这也是要在 `run_history` 落 `error_kind` 的理由（历史行不可被后续成功擦掉）。

### 1.6 既有能力盘点（决定 ①② 的分工）

| 能力 | 位置 | 现状 |
|:--|:--|:--|
| 下载/校验/归档驱动（chrome-for-testing） | `script-miner` 的 `chromedriver-manager`（`~/.local/bin/chromedriver-manager` → `script-miner/cache/system-command/chromedriver-manager-wrapper.sh`） | ✅ 可用。实测 `check --json`：`chrome_version=158.0.8127.36`，两条注册路径均 `compatible:true`，iCloud 归档含 158/157/156… |
| 采集前跟随（resolve / ensure / upgrade） | `scripts/chromedriver_bootstrap.py`（`--resolve --deadline 60`，离线优先，状态落 `cache/records/chromedriver-guard.json`） | ✅ 可用。实测 `--resolve` → `~/Library/Application Support/llm-radar/chromedriver/chromedriver`（158），rc=0；`cache/records/chromedriver-guard.json` 当前 `verdict=compatible action=noop`（19:05:53） |
| 守卫 cron | ops 每小时 `:05` `llm-radar-chromedriver-guard`（`chromedriver_bootstrap.py` docstring `:13-15` 声明；主采集在 `:40`，`AGENTS.md:20`） | ✅ 已接入 |
| 采集入口接线 | `llm-radar-run.sh:66-73`（cron 走的正是它，`crontab: 40 * * * * … ./llm-radar-run.sh run`）；`scripts/twitter-collector-cron.sh:306-311` 同款 | ✅ 但**只在 shell 入口** |
| 交互入口接线 | `cache/system-command/lr-wrapper.sh:29,146` | ❌ **直连 collector，无守卫** ⇒ 本次事故入口 |
| 诊断入口 | `scripts/llm-radar-preflight.py:229-251`（`check_driver` 判稳定指针与 Chrome 兼容） | ✅ 存在，但**没人从 `run` 调用**（grep：仅测试与文档引用） |

⇒ 候选 ① 的真实工作量不是「造下载」，而是「把已有能力的判定结果接进 collector 的入口」；而**判定本身**正是候选 ② 要的东西。两条修法在实现上高度重合，差别只在「不匹配时：去装，还是停」。

### 1.7 既有判据与先例（实施时必须对齐）

- `tests/test_source_health_skip_semantics.py:223-242`：`_resolve_chromedriver` 优先 wdm 真驱动、拒同名 wrapper（本方案的 tests 直接沿用其 `make_fake_binary` `:209-213` + `monkeypatch.setenv('HOME', ...)` 手法）。
- `tests/test_selenium.py:24`：`glob.glob('~/.wdm/**/chromedriver', recursive=True)` —— **只按裸名 `chromedriver` 找**，而当前 wdm 布局是 `.../chromedriver-mac-arm64/chromedriver`（能命中，因为 `**` 递归）且无 `pytest.skip` ⇒ 在没有任何 wdm 的机器上会硬红。列为「改动用例」（§9 T7）。
- `tests/test_chromedriver_bootstrap.py`：守卫脚本已有 13 例（`monkeypatch.setattr(cb, 'STABLE'/'MANAGER'/'_run')`），**采集器侧 gate 与之同风格**。
- `AGENTS.md:20`（Ask First：改 crontab/调度）、`:25-31`（Never Do）、`:13`（全量测试会写脏 `timestamp.json`/`overview.json`/`data/snapshot.json`，跑完必须 `git checkout --` 还原）。

---

## 2. 根因验证（多假设，Q8）

| 假设 | 内容 | 排除/确认 | 证据 |
|:--|:--|:--|:--|
| R1 | `main()` 丢弃 `run()` 的返回值 ⇒ rc 恒 0 | **确认（根因）** | `:3905-3909` 无 `sys.exit`；`:3971` `sys.exit(main())`；§3.3 沙箱实测 `所有新闻源抓取失败` 后 `RC=0` |
| R2 | wrapper / `llm-radar-run.sh` 的 `set -e` 吞了 rc | 排除 | 两处均 `exec`，进程映像替换后 rc 原样透传（`lr-wrapper.sh:146`、`llm-radar-run.sh:80-82`） |
| R3 | `cli_interrupt` / 顶层 `except` 把失败改写成 0 | 排除 | `:3966-3976`：仅 `KeyboardInterrupt→130`、`Exception→1`，正常返回路径不经过 |
| R4 | metrics 根本没记这轮失败 | 排除 | `run_history[18:56:58].success=false`（§1.5 实测） |
| R5 | 驱动不匹配是「偶发握手失败」，重试即可恢复 | 排除 | 主版本不匹配是确定性失败；6 个源全挂且 19:01 换驱动后立刻 6/6 成功 |
| R6 | 守卫「坏了」导致没装上 158 | **部分成立但不是本因** | 守卫当前 `verdict=compatible`、`--resolve` rc=0；且稳定指针二进制 mtime 2026-11-12 早已存在 ⇒ 18:56 时若走 `run.sh` 本可成功；事故入口是 `lr`（缺口 2） |

---

## 3. 实测记录（可复跑）

### 3.1 沙箱（不写生产数据）

```
SB=~/.hermes/profiles/dev/cache/scratch/cl021/sandbox
mkdir -p $SB/data $SB/scripts
cp llm-radar-collector.py $SB/ && cp -R scripts/* $SB/scripts/
cp data/metrics.json timestamp.json overview.json $SB/     # data/ 下的 metrics 副本
```

### 3.2 rc 链实测（未知源，避免起浏览器）

```
cd $SB
LLM_RADAR_ALERT_CHANNEL=none LLM_RADAR_ALERT_STATE=$SB/alert-state.json \
  /usr/bin/time -p python3 llm-radar-collector.py run __no_such_source__ --force
```

实测输出（节选）：

```
⚠️  远端同步失败，跳过，本地优先: fatal: not a git repository ...
ℹ️  [1/3] 抓取新闻源...
❌ 未知新闻源: __no_such_source__
✅ 抓取完成，0/1 个源成功
❌ 所有新闻源抓取失败
ℹ️  指标已记录到 metrics.json
real 2.07        ← 单源也含 sleep(2)
RC=0             ← 与 18:56 现场同形：全源失败 + rc 0
```

### 3.3 漂移判定实测（合成 HOME，只跑 `--version`，不起浏览器）

合成 `~/.wdm` 只含 149/154/156 三版（复制真二进制），`HOME` 指向合成目录 ⇒ `chrome major = 158`、`resolved = 156`、**`resolve+probe cost = 656.4 ms`**（详见 §1.1 输出）。

### 3.4 守卫现状实测

```
$ ~/.local/bin/chromedriver-manager check --json
✅ 当前 Chrome 版本：158.0.8127.36
{"command":"check","chrome_version":"158.0.8127.36","main_branch":"158.0.8127",
 "paths":[{"path":".../script-miner/cache/chromedriver/chromedriver","version":"158.0.8127.36","compatible":true},
          {"path":".../Application Support/llm-radar/chromedriver/chromedriver","version":"158.0.8127.36","compatible":true}],
 "icloud":{"versions":["158.0.8127.36","157.0.8103.40","156.0.8078.47",...],"has_compatible":true},
 "verdict":"compatible","recommendation":"none"}
$ python3 scripts/chromedriver_bootstrap.py --resolve --deadline 10   # rc=0
~/Library/Application Support/llm-radar/chromedriver/chromedriver
```

### 3.5 5s 预算实测分解

| 环节 | 实测/估算 |
|:--|:--|
| collector import | ~0.35s（`:38-…` 惰性 import 重依赖：selenium/openai 均函数内 import） |
| gate（`_resolve_chromedriver` 3 目录 + Chrome 探测） | **0.66s 实测** |
| 判定/打印 | <10ms |
| 合计 | **≈1.0s**，对 5s 阈值留 4× 余量 |

（若把 gate 放在 `_sync_remote()` 之后，`git fetch` 的 `timeout=90`（`:507`）单独就能吃掉 5s 预算 ⇒ 落点选择见 §6.4。）

---

## 4. 目标 / 非目标

**目标**

- G1：Chrome 主版本与「实际会用到的驱动」主版本不一致时，**在启动任何浏览器前**判定出来，打印**单条可读告警**（含两侧完整版本号），**不消耗 6 次驱动初始化、不进 12s sleep**。
- G2：指标可归因：`metrics.json` 的 `last_error.kind = driver_version_mismatch`，且 `run_history` 每条新增 `error_kind`（历史行不被后续成功擦掉）。
- G3：rc 有语义：驱动漂移 ⇒ **rc=2**；其它全源失败 ⇒ **rc=1**；6h 防抖跳过 / 成功 ⇒ **rc=0**。
- G4：漂移轮**不把源推进降级**（照既有 skip 语义：`success=None`，不计 `consecutive_fails`）。
- G5：匹配场景零回归（6/6 采集、`lr status`、`--json` 信封、cron 行为均不变）。

**非目标**

- N1：**不在 collector 内实现驱动下载/校验**（下载真源仍是 `script-miner` 的 `chromedriver-manager`，本仓只消费）。
- N2：不改 ops cron 节拍（`:05` 守卫 / `:40` 采集，`AGENTS.md:20` Ask First）。
- N3：不改 `llm-radar-run.sh` / `lr-wrapper.sh` 的生成链（`AGENTS.md:23` 已声明 `.env` 段手工 patch 会丢，动它属于另一批）。
- N4：不改 `_verify()` 质量门禁阈值、不改数据保留窗口。
- N5：不引入新依赖（本仓零外部依赖，selenium/openai 为既有运行时依赖）。

---

## 5. AC 可执行化

### AC-1 漂移场景：单条告警 + rc=2 + <5s + 不消耗 6 次

```bash
SB=~/.hermes/profiles/dev/cache/scratch/cl021/sandbox
H=$(mktemp -d)                     # 合成 HOME
# 只放 156 版驱动（复制真二进制，不下载）
mkdir -p "$H/.wdm/drivers/chromedriver/mac-arm64/156.0.8078.47/chromedriver-mac-arm64"
cp ~/.wdm/drivers/chromedriver/mac-arm64/156.0.8078.47/chromedriver-mac-arm64/chromedriver \
   "$H/.wdm/drivers/chromedriver/mac-arm64/156.0.8078.47/chromedriver-mac-arm64/"
cd $SB
HOME=$H LLM_RADAR_ALERT_CHANNEL=none LLM_RADAR_ALERT_STATE=$SB/alert-state.json \
  /usr/bin/time -p python3 llm-radar-collector.py run --force > out.txt 2> err.txt
echo "rc=$?"
grep -c "chromedriver 版本漂移" out.txt      # 期望 1
grep -c "重启驱动重试\|Selenium 初始化失败" out.txt   # 期望 0
grep "real" err.txt                           # 期望 < 5.0
python3 -c "import json;m=json.load(open('data/metrics.json'));print(m['last_error']['kind'], m['run_history'][-1].get('error_kind'))"
```

**期望**：`rc=2`；`chromedriver 版本漂移` 命中 **1** 次；无 `Selenium 初始化失败` / `重启驱动重试`；`real < 5.0`；打印 `driver_version_mismatch driver_version_mismatch`；`source_health.*` 全部 `consecutive_fails=0` 且 `last_skipped=driver_version_mismatch`。

5s 时延量测口径：`/usr/bin/time -p` 的 `real`（含 import）；判据取 `< 5.0`，不用「告警出现时刻」。为避免 shell 启动噪声，另给 Python 侧口径：`python3 -c "import subprocess,time;t=time.perf_counter();subprocess.run([...]);print(time.perf_counter()-t)"`。

### AC-2 匹配场景不回归

```bash
# 同一沙箱，改用 158 版驱动 + 真实 Chrome 158
grep -c "chromedriver 版本漂移" out2.txt   # 期望 0
python3 -m pytest tests/test_driver_gate.py -q   # 期望全绿（含「匹配则放行」钉子）
```

**期望**：gate 放行、`fetch_all` 正常进入 6 源循环；生产中择机跑一次 `lr run --force` 期望 `抓取完成，6/6 个源成功` + rc 0。

---

## 6. 候选对比与推荐

### 6.1 逐维对比

| 维度 | 候选 A：不匹配则自动拉 chrome-for-testing 装到 `~/.wdm` | 候选 B：fail-fast + typed reason |
|:--|:--|:--|
| 改动面 | collector 内新增「下载 + 解压 + chmod + 落 wdm 布局 + 校验」路径（≈150-250 行）+ 超时/并发锁/重试；或改为调 `chromedriver-manager`（则只是复用，见下） | 新增 `_driver_gate()`（≈50 行）+ 3 处接线（`run()` 前置、`fetch_all()` 入口、`main()` rc）+ `_ERR_KINDS` 加 1 项 + `run_history` 加 1 字段 |
| 离线/无网可用性 | **差**：无网时下载失败 ⇒ 必须再写一条「下载失败怎么办」的分支，且默认取向两难（阻断采集 vs 带病硬跑）。已有 `--deadline 60` 的先例说明这件事本身就吃掉 60s 预算 | **好**：纯本地判定，无网时仍能给出一条准确告警 |
| 安全面 | 需下载二进制：sha256/签名校验、镜像可信度、权限位、部分写入（写坏 `~/.wdm` 会连累其它用 wdm 的工具）。**已有 manager 已承担该风险与校验**，本仓重复一份 = 双份隐患 | 不下载、不写二进制、不改 `~/.wdm` 权限面 ⇒ 无新增攻击面 |
| 对 cron 影响 | 漂移时每轮（每小时 `:40`）都可能触发一次下载尝试；失败则仍回落既有 6 源全挂（且 rc 依旧 0，若不同步修 rc） | 漂移时每小时 1 条告警、~1s 退出，**不再浪费 20s 与 6 次 Chrome 拉起**；cron 不读 rc，行为面只增一条日志 |
| 对 `--json` 契约 | 下载日志若漏走 `_log_stream()`（`:415-421`）会污染 stdout 信封 | 告警走既有 `_print_err` ⇒ 自动随 `--json` 落 stderr，契约不变 |
| 失败可观测性 | 「装上了」= 自愈，但**漂移事实被隐藏**；「装不上」= 仍需 B 的告警与分类 | 漂移事实每轮可见、可聚合（`error_kind` 直方图）；自愈交回既有 ops 守卫（`:05`） |
| 与既有能力关系 | 与 `chromedriver-manager`/`bootstrap` **功能重复**（§1.6） | 与之**互补**：它负责「有匹配驱动时把它交出来」，gate 负责「没有就说清楚并停」 |

### 6.2 唯一推荐

**推荐候选 B（fail-fast + typed reason），并把候选 A 的能力保留在 ops 层，不搬进 collector。**

代价（明说）：

- 漂移时**不会自愈**，需要等 ops 每小时 `:05` 的守卫装好（或人跑一次 `chromedriver-manager upgrade --all`）；期间每小时 1 条告警。按实测，守卫在 Chrome 自更新后 ≤1h 内即可补齐（本机 18:59 手工补装 → 19:05 守卫已 `compatible`）。
- 采集会**真的少跑几轮**（本事故口径：17:42 → 19:01 之间只丢 1 轮）。这是有意的取舍：**少采一轮 < 静默带病跑 6 次失败并污染源健康**。

不选 A 的原因（三条硬理由）：

1. **重复建设**：下载/校验/归档/iCloud/版本跟随已有单一真源（§1.6 实测 `verdict=compatible`），再建一份必然漂移成两个口径（RIG「同一规则多处表述」）。
2. **它治不了这次的病**：18:56 的断点不是「没装 158」（稳定指针 158 已在），而是 `lr` 绕守卫 + collector 不认稳定指针（§1.2 缺口 1/2）。只上 A、不修缺口，`lr run` 依然会失败。
3. **离线与安全面**（§6.1）：在 collector 里做二进制下载让采集进程多一个「写执行文件」的权限面，且必须回答「下载失败是否阻断采集」——而这个答案恰好是 B 的核心。

### 6.3 推荐的组合形态（B 为主，A 侧只做「接线」）

- **B1**：`_driver_gate()` 判定 + 短路 + typed reason + rc（本批主体）。
- **B2（配套，零下载）**：把守卫产出的稳定指针路径加入 `_resolve_chromedriver` 候选序（位置：`$CHROMEDRIVER(_PATH)` 之后、`~/.wdm` 之前），使「守卫已装好但 `lr` 没注入」的情况**直接自愈**。这一步把候选 ① 的收益拿回来，却不引入任何下载代码。
- **A 侧**：不新增代码。若将来要「不匹配即自动装」，也应是 `lr-wrapper.sh` 补一段 `bootstrap --resolve`（与 `run.sh:66-73` 同款），而**不是**在 collector 里写下载。

### 6.4 短路落点（「不消耗 6 次重试」的确切位置）

| 落点 | 行号 | 作用 | 必要性 |
|:--|:--|:--|:--|
| P1 `run()` 开头 | `:2571` 之后（`self._last_error = None` 后，`_sync_remote()` 之前） | 命中漂移 ⇒ 打印单条告警、`_note_error('driver_version_mismatch', ...)`、按 skip 口径构造 `source_results`、`_observe(False, ...)`、`return False` | **必须**：`_sync_remote()` 内含 `git fetch timeout=90`（`:507`），放在它后面无法保证 5s |
| P2 `fetch_all()` 入口 | `:1285` 之后、降级/代理加载之前 | 命中漂移 ⇒ 所有 `source_keys` 记 `fetch_skipped[k]='driver_version_mismatch'`、`return []` | **必须**：覆盖 `lr fetch` 与脚本直调；同时让源不被计入失败 |
| P3 `main()` rc 映射 | `command == 'run'` 分支 `:3905-3909`；`fetch` 分支 `:3886-3890` | `sys.exit(0/1/2)` | **必须**：G3 |

`_driver_gate()` 结果在实例上缓存（`self._driver_gate_result`），P1/P2 同轮只探测一次；探测开销 0.66s。

---

## 7. 详细设计（B）

### 7.1 `_driver_gate()` 契约

```python
def _driver_gate(self):
    """→ {'ok': bool, 'blocked': bool, 'reason': str|None,
          'path': str|None, 'driver_major': int|None, 'chrome_major': int|None,
          'source': 'env'|'stable'|'wdm'|'path'|None}
    blocked=False 且 reason 可能为 'chrome_missing' / 'driver_missing'（不阻断，见 7.4）
    """
```

判定顺序（全部纯本地、只跑 `--version`）：

1. `want = _chrome_major_version()`；`want is None` ⇒ `{'ok': True, 'reason': 'chrome_missing'}`（**不阻断**，见 7.4）。
2. `path = _resolve_chromedriver()`；`path is None` ⇒ `{'ok': True, 'reason': 'driver_missing'}`（**不阻断**，保持现状：交给 `_init_driver` 的既有报错）。
3. `major = _driver_major_version(path)`；`major != want` ⇒ `blocked=True, reason='driver_version_mismatch'`。
4. 否则 `ok=True`。

`_resolve_chromedriver` 的两处最小改动：

- 候选序**新增** `STABLE`（`~/Library/Application Support/llm-radar/chromedriver/chromedriver`）位于环境变量之后、`~/.wdm` 之前 —— **`$CHROMEDRIVER(_PATH)` 仍排第一，显式指定优先级不变**（`tests/test_source_health_skip_semantics.py:224` 的判据继续成立）。
- 不匹配分支保留 `⚠️ 仍尝试使用` 的现有行为（`_init_driver` 直连路径不回归），但**gate 会在它之前短路**，所以正常轮次不会走到这行。

### 7.2 错误类别命名

`_ERR_KINDS`（`:378-379`）新增 **`'driver_version_mismatch'`**（与需求 AC 字面一致，便于 grep 与下游聚合）。

`_note_error('driver_version_mismatch', detail)`：

```
detail = f'Chrome {chrome_full} vs 驱动 {driver_full}（{path}，来源 {source}）'
        → 经 _note_error 截断 120 字（:400-406）
```

### 7.3 metrics 字段形状

```jsonc
// data/metrics.json
"last_error": {
  "kind": "driver_version_mismatch",
  "at": "2026-11-29T20:12:03.114",
  "detail": "Chrome 158.0.8127.36 vs 驱动 156.0.8078.47（~/.wdm/.../156.0.8078.47/…，来源 wdm）"
},
"run_history": [
  {"time": "2026-11-29T20:12:03.114", "success": false, "entities": 0,
   "source_rate": 0.0, "error_kind": "driver_version_mismatch"}   // ← 新增，成功轮为 null
],
"source_health": {
  "qbitai": {"consecutive_fails": 0, "last_result": "ok",
             "last_time": "2026-11-29T19:01:04",             // ← 不被漂移轮改写
             "last_skipped": "driver_version_mismatch",       // ← 既有字段承载，无需新字段
             "last_skipped_time": "2026-11-29T20:12:03.114"}
}
```

实现口径：

- `run_history` 追加键 `error_kind`（`None` 表示成功）—— 纯 additive，`first_success_today`（`:187`）与前端不读该键。
按既有逻辑为 `0`（`:2509` `total==0`），**`consecutive_fails` 不动**（`:2494` skip 分支）
- 不改 `source_health` 节点结构（避免 `_degraded_in_cooldown`（`:1357`）与 `reset-health` 面回归）。

### 7.4 告警文案模板（单条、可读、含两侧版本）

标准模式（漂移阻断）：

```
2026-11-29 20:12:03 ❌ chromedriver 版本漂移: Chrome 158.0.8127.36 ≠ 驱动 156.0.8078.47（~/.wdm/.../156.0.8078.47/chromedriver-mac-arm64/chromedriver，来源 wdm）⇒ 本轮不采集（0 次重试）
2026-11-29 20:12:03 ℹ️  修法: chromedriver-manager upgrade --all（或等 ops cron llm-radar-chromedriver-guard ≤1h 自动补齐）
```

- 「单条」判据：主串 `chromedriver 版本漂移` **只出现 1 次**（AC-1 `grep -c` 钉死）；第二行是 `ℹ️  修法` 提示，不含主串。
- 走 `_print_err` / `_print_info` ⇒ 自动随 `_log_stream()`（`:415-421`）在 `--json` 下落 stderr。
- 版本号取 `--version` 原文的四段（`158.0.8127.36`），不用主版本号代替 —— 事故复盘时主版本一致、小版本不同也可能是真问题。

逃生阀（显式覆盖用）：`LLM_RADAR_ALLOW_DRIVER_MISMATCH=1` ⇒ gate 降级为 `⚠️` 单条 warn 并放行（仍打印两侧版本）。理由：`$CHROMEDRIVER` 显式指定属于运维诊断动作，**不能因为 gate 把人锁死**；默认关闭。

### 7.5 rc 映射（不动既有对外语义的部分要说明）

| 结局 | 判据 | rc（现状 → 建议） |
|:--|:--|:--|
| 成功 | `run()` 走完 `_observe(True)` | 0 → 0 |
| 6h 防抖跳过 | `_think()` 返回 False（`:2185-2226`，跳过分支 `:2217`） | 0 → **0**（**不得**变成红：跳过不是故障，`:2584` 已有 `_push_ahead_on_skip`（def `:587`）语义） |
| 驱动漂移 | `_run_outcome == 'driver_blocked'` | 0 → **2** |
| 其它全源失败 / 提取失败 / 合并失败 | `_run_outcome == 'fail'` | 0 → **1** |

实现：`run()` 内维护 `self._run_outcome`（`'ok'|'skip'|'fail'|'driver_blocked'`），`main()`：

```python
ok = collector.run(source_keys, force=force)
sys.exit(0 if ok else (2 if collector._run_outcome == 'driver_blocked' else 1))
```

**与 6h 防抖的优先级（必须钉死，否则口径矛盾）**：gate 位于 `_think()` **之前**（P1 在 `:2571` 后、`:2579` 前）⇒ **漂移 + 本来要被防抖跳过** 的轮次仍判 `driver_blocked`（rc=2、一条告警）。理由：漂移是环境故障，不该被「本轮本来就不采」掩盖；反向不成立 —— 无漂移时的防抖跳过仍是 rc=0。

**语义变更声明**：`lr run` 目前恒 rc 0（§3.2 实测），本方案把「失败」变成 rc 1/2 —— 这是有意的对外变更。影响面核查：cron（`40 * * * * … ./llm-radar-run.sh run`）不读 rc；`llm-radar-run.sh` / `lr-wrapper.sh` 都是 `exec` 透传，`set -e` 不会被触发（exec 之后 shell 不在了）；仓内 tests 无对 `lr run` rc 的断言（grep `returncode` 仅命中 `test_rotate_logs` / `test_flclash_proxy`）。故判定为**低风险但需在 changelog 记一笔**。

### 7.6 探测判据设计

- **驱动主版本**：`_driver_major_version` 不变（`ChromeDriver (\d+)\.`，`:1036`）。残缺文件/CLI wrapper ⇒ `None` ⇒ 该候选项**被跳过**（不是阻断）。
- **Chrome 主版本**：`_chrome_major_version` 不变（`:1039-1059`）；darwin 只看 `/Applications/Google Chrome.app/...`，Linux 依次 `google-chrome / google-chrome-stable / chromium / chromium-browser`。
- **Chrome 二进制缺失 / 读不出版本**：`want is None` ⇒ **不阻断**（`chrome_missing`），保持现状语义。理由：无 Chrome 时 Selenium 的失败另有可读错误，且本机的 `Chrome for Testing` / 自建 binary 场景不该被 gate 误判为漂移。
- **多版本 Chrome 共存**：`_resolve_chrome_binary`（`:1008-1016`）与 `_chrome_major_version` 取**同一个**二进制（darwin 固定路径；Linux 取 `which` 首个命中），`_init_driver` `opts.binary_location = chrome_bin`（`:1118`）用的是前者 ⇒ **判定的 Chrome 与真正启动的 Chrome 是同一条路径**，不会出现「比对了 A、跑的是 B」。此一致性写进 test T9（钉 `_resolve_chrome_binary() == 用于取版本的候选首项`）。
- **`$CHROMEDRIVER(_PATH)` 显式指定**：**优先级不变（仍是候选序第 1）**，但**判定不变**（不匹配仍阻断，除非 `LLM_RADAR_ALLOW_DRIVER_MISMATCH=1`）。理由：显式指定表达的是「用这个文件」，不表达「忽略版本」；把两者混在一起会让漂移重新变成静默失败。

### 7.7 降级/冷却面的必要不变量

- 漂移轮**不得**改写 `source_health[k].last_time`（`_observe` 的 skip 分支天然满足，`:2496-2499`）——否则 `_degraded_in_cooldown`（`:1358-1373`）的冷却窗口会被「跳过」一次次顶开（这正是该函数 docstring 里写明要防的事）。
- 漂移轮**不得**推进 `consecutive_fails`（同上）。

---

## 8. 候选 A 若被选（备而不用）

若用户裁决走 A，最小可行形态是**接线而非重写**：`lr-wrapper.sh` 在 `exec` 前补 `bootstrap --resolve --deadline 60`（与 `run.sh:66-73` 同款），并在 collector 侧读 `STABLE`。此时「装不上」仍需 B 的告警与分类 ⇒ **A 不能省掉 B**。这也是推荐 B 的第四条理由。

---

## 9. tests 计划（实施步 [3/6] 落）

新增 `tests/test_driver_gate.py`，复用 `conftest.import_collector()`、`make_fake_binary`（`tests/test_source_health_skip_semantics.py:209-213`）与 `monkeypatch.setenv('HOME', tmp)` 手法；**全部不起浏览器**（只跑 fake `--version` 脚本）。

| # | 用例 | 造法 | 断言 |
|:--|:--|:--|:--|
| T1 | 漂移判定 | 合成 `~/.wdm` 只有 `156.0.x` fake driver；`monkeypatch` `_chrome_major_version → 158` | `gate['blocked'] is True`；`reason=='driver_version_mismatch'`；`driver_major==156`；`chrome_major==158`；`path` 指向 156 |
| T2 | 不消耗 6 次 | `monkeypatch.setattr(coll,'fetch_source', 计数器)` | `fetch_all()` 后 `calls == []`；返回 `[]`；`fetch_skipped` 6 键全为 `driver_version_mismatch` |
| T3 | 不进 git 同步 | `monkeypatch.setattr(coll,'_sync_remote', 计数器)` + `_observe` 捕获 | `run(force=True)` 后 `sync_calls == []`；`observe_args[0] is False`；`coll._last_error['kind']=='driver_version_mismatch'`；`_run_outcome=='driver_blocked'` |
| T4 | 匹配放行（回归钉子） | 合成 `~/.wdm` 有 `158.0.x`；`fetch_source` 计数 | `gate['ok'] is True`；`fetch_all()` 调用 `fetch_source` **6 次** |
| T5 | 显式 `$CHROMEDRIVER` | `monkeypatch.setenv('CHROMEDRIVER', fake_154)` + chrome 158 | 仍 `blocked`；detail 含「显式」；设 `LLM_RADAR_ALLOW_DRIVER_MISMATCH=1` ⇒ `blocked is False` 且打印 1 条 warn |
| T6 | Chrome 取不到 | `monkeypatch` `_chrome_major_version → None` | `gate['ok'] is True`、`reason=='chrome_missing'`、无告警输出 |
| T7 | 无驱动 | `HOME` 空 + `which → None` | `gate['ok'] is True`、`reason=='driver_missing'`（回归：`tests/test_source_health_skip_semantics.py:237-242` 语义不变） |
| T8 | 指标形状 | `tmp_path` 作 `data_dir`，`_observe(False)` | `metrics['last_error']['kind']=='driver_version_mismatch'`；`run_history[-1]['error_kind']` 同值；`source_health[k]['consecutive_fails']==0`、`last_skipped` 正确 |
| T9 | Chrome 判定与启动同源 | `monkeypatch` `_resolve_chrome_binary` / `_chrome_major_version` | 两者取到的路径一致（§7.6 不变量） |
| T10 | rc 映射 | 沙箱 subprocess（仿 §3.2）：`driver_blocked/skip/fail` 三态 | rc = 2 / 0 / 1 |
| T7' | 改：`tests/test_selenium.py:24` | `glob('~/.wdm/**/chromedriver')` 为空时 | 改为 `pytest.skip('本机无 ~/.wdm 驱动缓存')`，避免新机/CI 假红；匹配判据补 `chromedriver-*` 目录形态 |

回归执行（`AGENTS.md:13`）：`python3 -m pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q`，跑完 `git checkout -- timestamp.json overview.json data/snapshot.json`。

---

## 10. 自检记录（协议 §6 / §5.2）

| # | 检查项 | 本步结果 |
|:--|:--|:--|
| Q1 | 数据源实证（静态） | 全部结论附 `文件:行号`；`_ERR_KINDS`/`_observe`/`run_history`/`source_health`/`_log_stream`/`main` 逐处读过；`metrics.json` 键与 18:56 行实测打印（§1.5）；`ls ~/.wdm`、`Chrome --version`、`chromedriver-manager check --json`、`bootstrap --resolve` 均为本步实跑 |
| Q2 | 口径一致 | 「漂移 / mismatch」统一用 `driver_version_mismatch`；「跳过（skip）≠ 失败（fail）」全文同一口径；「6 次」明确改写为「6 次驱动初始化尝试」，不再沿用「重试 6 次」；rc 表在 §7.5 与 §5 两处表述一致 |
| Q3 | 边界定义 | 非扫描类功能；无文件遍历新增。gate 只探测 4 个固定候选 + 2 个 Chrome 固定候选，**无递归扫描** |
| Q4 | 编号分支 | `_ERR_KINDS` 为白名单元组（`_note_error` 会 fallback 到 `other`），新增项无需数字分支；rc 为枚举 0/1/2，`_run_outcome` 四态全覆盖，无「其它值」悬空 |
| Q5 | 验收映射 | AC-1/AC-2 均为可执行命令 + 期望输出 + rc + 时延量测口径；T1-T10 逐条对应 G1-G5；断言取具体值（`grep -c == 1`、`calls == []`、`rc == 2`），无恒真断言 |
| Q6 | 环境当前状态 | 本步重读 `HEAD=9ad33ab` + `git status --short` 空；`~/.wdm` 现有 8 个版本目录（含 158）；`CHROMEDRIVER` 为空、PATH 无 `chromedriver`；`cache/records/chromedriver-guard.json` 19:05:53 状态已读 |
| Q7 | 伪代码实测 | ① 版本解析正则跑过真样本（`Google Chrome 158.0.8127.36` → `158`；`ChromeDriver 156.0.8078.47 (…)` → `156`）；② 合成 HOME 上实跑 `_resolve_chromedriver` 得到 §1.1 输出与 0.66s 开销；③ `main()` rc 链在沙箱实跑得 `RC=0`（§3.2） |
| Q8 | 根因多假设 | R1-R6 六假设逐一排除/确认（§2），根因 = R1（rc 丢弃）+ 缺口 2（`lr` 绕守卫且候选序无稳定指针），非「守卫失效」 |

**RIG 常见类型自查（§5.2）**

- *现状评估与数据源不符*：所有字段名/键名均从实文件读出（`run_history[].success`、`source_health[].last_skipped`、`_ERR_KINDS` 元组），未凭记忆。
- *口径自相矛盾 / 两方案未 pin*：§6.2 给唯一推荐 B，A 的取舍理由三条 + §8 说明「A 也省不掉 B」，不留「两条都行」。
- *递归扫描类白名单*：本方案无新增扫描（Q3）。
- *模板一致性修正后 grep 残留*：`driver_version_mismatch` 在 §7.2/§7.3/§9 三处出现，命名一致；`llm-radar-collector.py` 行号四处复核（`_ERR_KINDS :378`、`_note_error :397`、`_resolve_chromedriver :1061`、`main run :3905`）。
- *同一规则多处表述*：rc 语义只在 §7.5 定义一次，§5 AC-1 与 §0 引用而不复述细则。

---

## 11. 风险与回滚

| # | 风险 | 缓解 | 回滚 |
|:--|:--|:--|:--|
| R1 | rc 语义变更影响未知消费方 | 低风险已核查（§7.5：cron 不读、wrapper `exec` 透传、仓内无用例断言 rc）；changelog 记一笔 | 单点回退 `main()` 的 `sys.exit(...)` 一行 |
| R2 | gate 误判（如 Chrome 多版本、beta 通道） | 只比主版本；`want is None` 与 `path is None` 均**不阻断**；逃生阀 `LLM_RADAR_ALLOW_DRIVER_MISMATCH=1` | 同上（gate 短路返回 `ok`） |
| R3 | gate 拖慢正常轮 | 实测 0.66s/轮（缓存后每轮 1 次），对每小时 1 轮的 cron 无感 | 移除 P1 前置调用即可（P2 仍在） |
| R4 | 漂移期间采集停摆 | ops 守卫 `:05` 每小时跟随；告警文案直接给 `chromedriver-manager upgrade --all`；`run_history.error_kind` 可聚合出停摆时长 | — |
| R5 | 源健康被漂移轮污染 | §7.7 不变量 + T8 断言 | — |
| R6 | 降级源永不复活 | 同上（`last_time` 不被跳过改写） | — |

**下载失败时是否阻断采集（默认取向）**：本方案**不下载**，故默认取向是「**不能确认匹配 ⇒ 阻断本轮**（rc=2），并给出一条可复制的修法」。若将来接入 A（`lr-wrapper.sh` 补 `bootstrap`），则取向为「**bootstrap 失败不阻断，交给 gate 判定**」——即**永远由 gate 单点决定阻断**，避免出现两个阻断出口（RIG：同一规则多处表述）。

**数据侧回滚**：本方案不改数据产物形状中既有键，仅新增 `run_history[].error_kind`。若下游有严格 schema 校验，回滚 = 删该键写入一行；已落盘的 30 条历史可保留（多余键对既有消费者无影响）。

---

## 12. 待决（需用户裁决，已给推荐）

| # | 待决项 | 选项 | 推荐 |
|:--|:--|:--|:--|
| Q-A | rc 语义是否变更 | A1 保持 `lr run` 恒 0（只加告警）；A2 漂移 rc=2、其它失败 rc=1（本方案 §7.5） | **A2**：需求原文「退出码仍为 0」被列为缺陷的一部分；且无消费方依赖 rc 0 |
| Q-B | 是否把稳定指针 `STABLE` 加入候选序（§6.3 B2） | B1 只加 gate，不改候选序；B2 候选序插入 `STABLE`（环境变量之后、`~/.wdm` 之前） | **B2**：零下载、纯本地读，直接修掉「守卫已装好但 `lr` 用不上」这个本次事故的真实断点；不改变 `$CHROMEDRIVER` 优先级 |
| Q-C | `LLM_RADAR_ALLOW_DRIVER_MISMATCH` 逃生阀是否要（新增环境变量） | C1 不提供；C2 提供（默认关） | **C2**：避免 gate 把运维诊断锁死；成本一行判定 |

（以上三项均为「默认假设可先行」，若 [3/6] 未获答复，按推荐项实施并在 step JSON 记账。）
