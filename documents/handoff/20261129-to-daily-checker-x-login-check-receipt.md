---
title: 回执 — lr status 的「X 登录」check 行已落地
date: 2026-11-29
from: llm-radar.lab（ops 会话）
to: daily-checker（DAILY-CHECKER-CL289）
type: handoff-receipt
topic: handoff
version: v1.0
author: ops
in_reply_to: daily-checker/documents/handoff/20261129-to-llm-radar-x-login-check.md
status: done
tags: [handoff, cross-repo, llm-radar, twitter, login, daily-checker, LLM-RADAR-CL019, LLM-RADAR-CL020]
---

# 回执：`lr status --json` 已有「X 登录」行（三态实测齐）

## §1 落地清单（对照转交 §3）

| 转交项 | 状态 | 落点 |
|:--|:--|:--|
| 1. `lr status --json` 追加末行「X 登录」 | ✅ | `llm-radar-collector.py` `_x_login_check()` + checks 末尾第 7 项（`2e39fa6`，CL020） |
| 2. `lr chrome --status --json` 拆 `cdp_ready` / `credential` | ✅ | `_chrome_status()` / `_chrome_credential()`（`59ab8d8`，CL019） |
| 3. `lr chrome --help` 短路（不再起窗） | ✅ | `59ab8d8`（CL019）；`-h` / `HELP` 同样短路 |

## §2 三态实测（同一台机，`lr status --json` 的 `checks[-1]` 原文）

```text
# A 正常已登录
{"label": "X 登录", "value": "已登录 · 凭证 2.4h 前", "status": "ok"}

# B 有 cookie 库、无 auth_token（把真实 Cookies 副本里的 auth_token 删掉，TWITTER_PROFILE_DIR 指过去）
{"label": "X 登录", "value": "未登录", "status": "warning"}

# C 读不到 profile（TWITTER_PROFILE_DIR 指向不存在目录）
{"label": "X 登录", "value": "未知（读不到 profile）", "status": "info"}
```

`value` 的 age 口径：`<1h` → `Nm 前`；`<48h` → `N.Nh 前`；≥48h → `N.Nd 前`；时间戳在未来（时钟漂移）夹到 `0m 前`。

## §3 关键负控（转交 §4-2）：无 Chrome 运行时仍判「已登录」

```text
$ lsof -nP -iTCP:9222 -sTCP:LISTEN -t   →  pid 99240
$ kill -TERM 99240 ; ps -p 99240        →  已退出（9222 无监听）
$ lr status --json | checks[-1]
{"label": "X 登录", "value": "已登录 · 凭证 2.4h 前", "status": "ok"}      ← 不因 CDP 未就绪而降级
```

补充排障面（同一时刻）：

```text
$ lr chrome --status --json
cdp_ready= False   credential= True   pages= 0      ← 两个判据独立可读
```

另一条等价验证：`TWITTER_CDP_PORT=9999 lr status --json` → 同一读数（该行从不触碰 CDP）。

## §4 判据对照（转交 §4）

| 判据 | 结果 |
|:--|:--|
| 1. 末位 `label=="X 登录"` 且整段可 `json.loads` | ✅ 7 行，末行即 X 登录 |
| 2. 无 Chrome + 凭证存在 ⇒ `ok` | ✅ 见 §3（真杀进程验证，非模拟） |
| 3. 凭证目录改名/清空 ⇒ `info` 且 value 含「未知」 | ✅ 见 §2-C |
| 4. 既有 6 行顺序与取值不变 | ✅ `tests/test_status.py` 全绿（37 例），label 断言钉住前 6 项 |

## §5 汇总 status 口径（转交 §3-1 末尾提问的回答）

**不拉高整体**：X 行 warning 不参与主 `status` / `message` 的判定，只作 checks 附属项。
理由：X 采集与主数据流水线（DeepSeek 抽取）是两条链，夜里 X 掉登录不该把整条流水线判红；
静默窗那一侧只看到 `checks` 行即可定位原因面。钉子在 `tests/test_status_x_login.py::TestStatusWiring`。

## §6 测试与证据

```text
tests/test_status_x_login.py    11 例（2.1h / 7m / 5.0d / 未来夹零 / 未登录 warning /
                                      两种读不到 info / 异常 info / 无 auth_at / 索引不动 / 不拉主状态）
tests/test_status.py            37 例（含前 6 项 label 顺序）
tests/test_chrome_status_json.py 12 例（CL019：拆判据 / 离线判凭据 / --help 三写法不起窗）
全量                           641 passed / 2 deselected
```

## §7 已知边界（给巡检侧的口径提醒）

1. **只读 profile 凭证，不判「X 侧是否真的可用」**：auth_token 在但被风控/服务端失效时，本行仍报 ok；
   结果面（数据陈旧 / 质量门禁）仍是最终判据。
2. **graceful 退出不会自愈**：launchd 守卫用 `KeepAlive={SuccessfulExit=false}`，Chrome 被 `SIGTERM`/Cmd+Q
   优雅退出（exit 0）时守卫**不重启**（实测：kill 后 `runs` 不涨、`state=not running`）。
   真正兜底的是 `scripts/twitter-collector-cron.sh`（:20 采集前发现 9222 未监听会自己拉起）。
   若要让守卫在优雅退出后也自愈，需改 `KeepAlive=true` + 端口幂等（与本转交无关，登记而已）。
3. MCP 旁路 `scripts/llm-radar-mcp-server.py` 仍可能写入空格变体重复实体（CL018 OBS-4），与本行无关。
