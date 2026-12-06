---
title: 回执 · llm-radar 登录探测对齐 login-check-contract v1.0（三态 + rc 0/2 + 四字段）
topic: login-check-contract
type: handoff-receipt
version: 1.0
date: 2026-12-06
author: ops
profile: ops
status: closed
target_repo: hermes-manager
reply_to: documents/handoff/20261206-to-llm-radar-login-contract.md
tags: [handoff-receipt, login-check, llm-radar, chrome-status, tri-state, rc-semantics]
---

# 回执 · `lr chrome --status` 对齐登录巡检契约 v1.0

对齐对象：`hermes-manager` 仓 `skills-governance/login-check-contract.md` §7 六条判据 + 转交件 §5 回执要求。
本仓实现面：`llm-radar-collector.py`（`_chrome_status` / `_chrome_credential` / `_cmd_chrome`）+ `scripts/llm-radar-preflight.py`。
**未改**：`cdp_ready` / `credential` / `auth_at` / `auth_expires_at` / `cookies` / `detail` 全部保留原样。

## 1. §7 判据实测（2026-12-06 17:45–17:46，rc 不走管道）

`PY=/opt/homebrew/Caskroom/miniconda/base/envs/py3.12/bin/python3.12`

| # | 判据 | 实测 | 期望 | 判 |
|:--|:--|:--|:--|:--:|
| ① | 五行齐 + `logged` 三值 | `provider=x · logged=True · kind=cookie · checked_at=2026-12-06T17:45:38+08:00 · evidence=profile 或 CDP 侧存在 auth_token`；`isinstance(logged,bool)` 成立 | 五行齐，logged ∈ {true,false,null} | ✅ |
| ② | 跑通就 0 | `rc=0`（已登录） | 0 | ✅ |
| ④ | 两源都用尽 ⇒ 2 | `--port 19999 --profile /tmp/lr-empty` → `rc=2`，`logged=None`，`evidence=cookie 库与 CDP 均不可读，无法判定` | 2 + null | ✅ |
| ⑤ | 双源并集不许改坏 | `--port 9222 --profile /tmp/lr-empty` → `logged=True`、`source_mismatch=True`、`rc=0` | true + 0 | ✅ |

补充人读面（同源同结论）：

```
$ ... chrome --status
CDP 127.0.0.1:9222: 就绪（page target 4）
凭据: 已登录（auth_token 写入 2026-11-29T08:18:58Z；有效至 2027-11-29T08:18:58Z）
契约: logged=True · provider=x · kind=cookie · checked_at=2026-12-06T17:46:17+08:00
```

preflight 已改为读同一判据（不再自己探 CDP）：

```
$ ... scripts/llm-radar-preflight.py
[ok  ] x_login  auth_token       profile 或 CDP 侧存在 auth_token
```

## 2. 三态穷举（单测，`tests/test_login_contract.py`）

| 场景 | 期望 | 用例 |
|:--|:--|:--|
| profile 有 auth_token、CDP 未起 | `logged=True` / rc 0 | `test_profile_has_token_cdp_down` |
| **profile 可读但无 token、CDP 未起**（最日常的掉登录） | `logged=False` / rc 0 | `test_profile_readable_without_token_cdp_down_is_false_not_null` |
| **库坏 + CDP 可读无 token**（混态） | `logged=False` / rc 0 | `test_cdp_readable_without_token_profile_broken_is_false` |
| 库坏 + CDP 未起 | `logged=None` / rc 2 | `test_both_sources_unreadable_is_null_and_rc2` |
| CDP 就绪但读异常 + 库坏 | `logged=None` / rc 2 | `test_cdp_read_error_counts_as_unreadable` |
| **库坏 + CDP 有 token**（并集回归钉子） | `logged=True` / rc 0 | `test_profile_broken_but_cdp_has_token_is_true_and_rc0` |

另钉：`checked_at` 是**探测时刻**且带 `+08:00` 偏移、`!= auth_at`；六个旧字段仍在。
`tests/test_login_contract.py` 10 例 + `tests/test_chrome_status_json.py` 12 例 = **22 passed**（-n0）；
`tests/test_preflight.py` 31 例（含新增「判不了 ⇒ warn、不催扫码」）。

## 3. `rc==1 ⇒ 未登录` 的调用点清点

```
grep -rn "chrome --status" --include=*.py --include=*.sh .
  → scripts/llm_radar_alert.py:134   只把 `lr chrome --status` 写进修复建议文本，不读 rc
  → scripts/llm-radar-preflight.py   改为直接调 `_chrome_status()`，不读 rc
  → 其余命中全在 cache/closed-loop/*.md 与 TODO 历史文档（叙述用，不执行）
⇒ **无代码依赖 rc==1**；daily-checker 侧的「rc=1 当成巡检失败」随本次改为 0 自动解除。
```
`_chrome_state(port)` 保留未删（preflight 已不再调用；如需清理另开笔，不在本次顺手改）。

## 4. 改动面

```
llm-radar-collector.py             +41 −6   （_chrome_credential 加 db_readable；_chrome_status 三态 + 四字段；
                                             _cmd_chrome rc 0/2；人读面加契约行；两处 docstring 标注契约版本）
scripts/llm-radar-preflight.py     +14 −8   （check_x_login 改读 _chrome_status().logged）
tests/test_chrome_status_json.py    +4 −2   （未登录从 rc=1 改 rc=0 + logged=False）
tests/test_chrome_network_gate.py   +5 −4   （零副作用用例的桩补 db_readable，rc 1 → 0）
tests/test_preflight.py            +22 −8   （x_login 三个桩改 _chrome_status，另加「判不了 ⇒ warn」一例）
tests/test_login_contract.py      +178（新） 三态穷举 + 并集钉子 + 字段钉
```
契约版本标注：**模块头 docstring** 加 `契约: login-check-contract v1.0（provider/logged/kind/evidence/checked_at + rc 0/2）`
（契约 §8.2 要求写在模块 docstring，便于 `grep -r "login-check-contract"` 找齐实现方）；`_chrome_status` / `_chrome_credential` 函数 docstring 同标。
脚本 `Version: 1.0(2026-06-11)` **未动**（本次是对齐契约，不是新版本特性）；对外可识别口径 = 模块头契约行 + 本笔 commit。
`_chrome_state()`（`chrome --wait` 轮询用）仍返回 bool 且有测试钉住 —— 它是 CDP-only 的等待循环，不参与三态派生，本次未改。

## 5. 边界说明（未做 / 不改）

- 未改 cookie 名规则、未改 CDP 探测实现、未动 interact 登录流程的 rc。
- 未删除 `_chrome_state`（保留兼容，preflight 已不依赖它）。
- 未改 `lr status` 的 `checks`（那是巡检面，与本契约的 `--status` 探测面分离；CL024 的「驱动一致性」行与之无关）。
- 回退方式：单笔提交，`git revert <sha>` 即可；无数据文件、无产物依赖。

## 6. 核实（2026-12-06）

发件方按 §1 四条判据（① ② ④ ⑤）+ 单测复跑后于 2026-12-06 回「已核实」。
台账侧：`LLM-RADAR-CL026` 置已验证；draft 记「已核实 · 2026-12-06 · 笔 23a5158 + 684a85f」。
后续若契约升版，本回执按版本另出（不原地改写）。

## 7. 结论

**§7 四条 llm-radar 判据全过（① ② ④ ⑤）+ 三态穷举 6 例；主套件 `683 passed / 2 deselected`（118.7s）**；
未登录现在是 `logged=false` 且 rc=0，两源都用尽才是 `null`/rc=2，双源并集未被改坏。
