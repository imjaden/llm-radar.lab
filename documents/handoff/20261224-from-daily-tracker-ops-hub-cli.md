# 转交项 · daily-tracker → llm-radar · 同步 ops-hub CLI 用法与现状口径（20261224）

> 来源：daily-tracker DAILY-TRACKER-CL122（用户「全采推荐」放行）
> 你的对应文档：`documents/ops/cloud-host-proxy-v1.0-20261220.md` §10「查云主机任务列表与执行记录（ops-hub · 127.0.0.1:8088）」
> 与 `cache/knowledge-src/cloud-host-proxy.md` 对应段落
> 参考：daily-tracker `documents/daily-tracker-cloud-tasks-handbook-v1.0-20261224.md`（HB7）

## 新增系统级 CLI

daily-tracker 新增 `ops-hub`（`~/.local/bin/ops-hub`，脚本 `daily-tracker/scripts/ops_hub/ops_hub_cli.py`）：

| 命令 | 说明 |
|:--|:--|
| `ops-hub tunnel status｜start｜stop` | 按需起 / 检查 / 关 SSH 隧道（127.0.0.1:18088 → 云主机 127.0.0.1:8088，幂等复用） |
| `ops-hub open [tasks｜runs｜panel]` | 按需起隧道并打开浏览器（默认 tasks） |
| `ops-hub nav [--json]` | 按需起隧道并输出 URL；`--json` = `{"status":"ok","data":{"url":…,"port":18088},"error":null}` |
| `ops-hub status` | 隧道 / 远端 `/healthz` 状态 |

## 请更新 §10 的过时口径

1. 面板访问：由手敲 `ssh -N -L 18088:127.0.0.1:8088 root@59.110.66.1` 改为 `ops-hub open`（按需起隧道 + 打开
   `http://127.0.0.1:18088/tasks`）；等效手工命令保留 `ops-hub tunnel start` / `ops-hub tunnel stop` / `ops-hub nav --json`。
2. 主机 crontab：原文「两行」→ 现为 **4 行**：`llm-radar-collector`（0 4,16 * * *）+ ops-hub `drain`（*/2）+ `enqueue-due`（13 * * * *）+ `export`（*/5）。
3. 原文「面板暂不显示 mihomo（/api/services 属 CL115 待实施）」**已过时**：CL115/CL117 已实施，`/api/services` 只读白名单
   （systemctl/ss/crontab 缓存 30s）在；两页 `tasks.html` / `runs.html`（`/tasks` `/runs`）已上线；任务列含「外部 crontab」只读分区，
   可见 llm-radar 的两行 cron。
4. 两页行为（CL121）：点在首列进入分栏模式，左侧表格只保留首列；标题 `任务列表 · ops-hub · v1.0(20261222)` / `执行记录 · ops-hub · v1.0(20261222)`。
5. tasks 表仍只有 `evernote_sync` 一条（准确，可保留）。
