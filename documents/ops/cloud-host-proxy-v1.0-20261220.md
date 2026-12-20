# 云主机代理（mihomo）· 部署步骤、验证逻辑与必要性评估

> 状态：**方案（未实施）** · 2026-12-20 评估 · 对应观察项 **O-21**（云主机海外源）与议题「在云主机访问 Twitter」
> 订阅来源：跑路云订阅中心（`https://paoluz.link/subscribe`，2026-12-20 人工登录后取得订阅链接）
> 关联：`documents/pipeline/data-flow-v1.0-20260622.md`（两机分工）· `documents/ops/cl151-ensure-proxy-v1.0-20261024.md`（Mac 侧 FlClash 自愈）· `documents/ops/linux-deployment-v1.0-20260701.md`（云主机部署）

---

## 1. 现状（2026-12-20 实测）

| 项 | 实测 |
|:---|:---|
| 云主机出网（直连） | `x.com` / `twitter.com` / `github.com` / `huggingface.co` 全 `000`（8s 超时）；`google.com` 0.07s 失败；`baidu=200`、`mirrors.aliyun.com=301` ⇒ 仅国内可达 |
| 云主机进程/端口 | 无 `7890` 监听、无代理进程（clash/mihomo/v2ray 均无）、无 `*_proxy` env |
| 云主机采集结果 | 12-20 04:02 成功轮：**5/6 源**（`source_rate 0.833`，47 实体）— GitHub Trending 16 篇**成功**；HuggingFace Papers `ERR_CONNECTION_REFUSED` → 重试超时。12-19 两轮：4/6（0.667）。⇒ 不是「恒 4/6」，是「HF 恒败 + GitHub 偶通」 |
| Mac 侧（对照） | 系统代理在（`scutil --proxy`: HTTPEnable=1, 127.0.0.1:7890）；直连 x/hf 也超时，经 7890 则 `x=200`（0.75s）/`github=200` ⇒ Mac 的 Chrome 因**系统代理**走 7890 |
| FlClash 订阅 | 本机 FlClash profile DB：label `(∠・ω<)⌒Paoluz`，subType=meta，自动更新 24h；订阅 YAML 实测 **105 proxies / 368,662 B**，`mixed-port: 7890` / `allow-lan: false` / `mode: rule`；userinfo：download 5.78GB / total 343GB / expire 2027-12-18 |
| 跑路云站点教程 | `paoluz.link/tutorial` 仅 3 张卡（Windows/macOS → FlClash、iOS → Shadowrocket、Android → Clash for Android），**全页无 Linux 字样**；订阅中心客户端列表也无 Linux ⇒ **站点没有 Linux 客户端教程**，Linux 走 Clash Meta 内核（mihomo）自行装配 |
| 采集器代码 | `scripts/flclash_proxy.py`：非 Darwin 时 `is_running()` 恒 True、`ensure_ready()` 恒返回 ok（非 Darwin 跳过代理逻辑）；`_init_driver()` **未设** `--proxy-server` ⇒ 云端即装了代理，Chrome（Selenium）也不会用 |

## 2. 结合本仓任务项：必要性评估

| 任务项 / 分工 | 现状 | 装代理后的变化 | 必要性 |
|:---|:---|:---|:---|
| **O-21** 云主机海外源缺失 | 4/6 ~ 5/6；`_verify()` 阻断项只有「实体 4 维全 0 / 事件中位数新鲜度 >168h」⇒ `source_success_rate` 只记账不设门限，4/6 照常推送 | 云端 6/6（HF Papers 文章入快照） | **中低**：不阻断、不告警；数据完整性 +1~2 源 |
| 两机分工（data-flow）：Mac 主力 / 云兜底 | 云 04:00 夜补 + 16:00 白天兜底（CL036 共享 6h 节流） | 兜底轮也 6/6 | **低**：兜底职责是「不断档」，4-5/6 已达成；主数据由 Mac 6/6 覆盖 |
| X 热点采集（`twitter-collector.py`） | 仅 Mac；需登录态 CDP Chrome（`~/chrome-twitter-cdp`）；云主机无该 profile；1.8G 内存 | 仅网络可达 x.com；**仍需**把登录态 profile 搬上云 + Chrome/CDP 栈 | **高（若要 X 上云）**；但**当前无 CL/任务项要求 X 上云**，且搬 cookie 属凭据操作 |
| 「在云主机访问 Twitter」（本次议题） | 不可达 | `curl -x 127.0.0.1:7890 https://x.com` 200 | —（用户预期）；注意：这只解决「访问」 |

**结论（建议）**：从本仓任务项看，装 Clash 是**可选增强**而非必须 —— 现有 4-5/6 已过质量门禁、云兜底职责已成立、X 上云另有登录态与内存两笔账。若目标是「云主机 6/6 + 为将来 X 上云铺路」，则值得做（一次性成本见 §3）。另有一条**外部风险**需用户自决：在阿里云主机上常驻跨境代理客户端可能触碰服务条款/风控（本仓只记录、不评估合规）。

## 3. 复杂度分解

| 面 | 内容 | 量级 | 备注 |
|:---|:---|:---|:---|
| 订阅凭据 | 面板被 Cloudflare 盾挡（curl 403 / 无头浏览器 25s 未过）⇒ 需**可见 Chrome + 人工登录**（selenium attach `--remote-debugging-port=9333`）；面板 token 显示为掩码，须点「复制订阅链接」取剪贴板（126 字符） | 一次性 · S | 页面「授权状态」倒计时（~4min，可点刷新）只为面板展示；实测过头后复拉仍 200。token 只落 `600` 文件（本机 scratch 与云主机 `/etc/mihomo/config.yaml`），**不进 repo/文档/日志** |
| 云主机安装 | mihomo 二进制（`MetaCubeX/mihomo` latest v1.19.35，选 `linux-amd64-compatible`，云机 x86_64）+ 订阅 YAML → `/etc/mihomo/config.yaml` + systemd 单元 | 一次性 · S（~30 分钟） | 云机访问不了 GitHub ⇒ 二进制在本机经 7890 下 + 校 sha256 + scp |
| 采集器改造 | `_init_driver()`：当 `127.0.0.1:7890` 在监听（`socket` connect 判）加 `--proxy-server=http://127.0.0.1:7890`；`scripts/flclash_proxy.py` 非 Darwin 分支保持现状（不拉起 GUI 客户端） | S · 代码 1 处 + 测试 2 例 | Mac 侧同时命中 7890（与系统代理同端点，等价）⇒ 不改变 Mac 行为 |
| 长期运维 | ① 订阅每日更新（systemd timer：curl 订阅 → sha256 比对 → 变则 restart）；② mihomo 服务存活（Restart=on-failure，journalctl）；③ 机场到期（2027-12-18）/节点失效 | 常驻 · M | 多一个常驻服务 + 一份长期凭据 |
| 回退 | `systemctl disable --now mihomo`；`mv /etc/mihomo /etc/mihomo.bak` | S | 回到今天状态，无副作用（云端采集照常 4-5/6） |

**总评**：必要性 **中低** / 复杂度 **中**（一次性 S + 长期 M + 一条合规风险）。

## 4. 部署步骤（若实施）

> 不变式：token/订阅 URL 不出现在 repo、文档、日志、命令行回显；云端配置文件 `root:root 600`。

| # | 在哪 | 动作 |
|:-:|:---|:---|
| S0 | 本机 | 取订阅：`open -na "Google Chrome" --args --user-data-dir=<scratch>/paoluz-profile --remote-debugging-port=9333 https://paoluz.link/subscribe` → **人工登录** → 进入 `/subscribe` 点「复制订阅链接」→ `pbpaste` 落 `<scratch>/paoluz_sub_url.txt`（`chmod 600`）。实测脚本：`paoluz_attach.py`（selenium attach 9333） |
| S1 | 本机 | 经代理取 latest：`curl -s -x http://127.0.0.1:7890 https://api.github.com/repos/MetaCubeX/mihomo/releases/latest` → 取 `mihomo-linux-amd64-compatible-v1.19.35.gz` 的 `browser_download_url` → 下载 + `shasum -a 256` 记录 |
| S2 | 云主机 | `scp` 到 `/usr/local/bin/mihomo`（`chmod 755`）并 `./mihomo -v` 验版本 |
| S3 | 云主机 | `mkdir -p /etc/mihomo`；`curl -s -m 20 -x http://127.0.0.1:7890 -A "clash.meta/1.19.35" "$(cat sub_url)"` ← 注意：此时云端还没代理，需先**在 Mac 拉好**再 scp：本机 `curl -A clash.meta/1.19.35 <url> -o sub.yaml` → scp 到 `/etc/mihomo/config.yaml`（600）。订阅已带 `mixed-port: 7890` / `allow-lan: false` / `mode: rule` |
| S4 | 云主机 | `/etc/systemd/system/mihomo.service`：`ExecStart=/usr/local/bin/mihomo -d /etc/mihomo -f /etc/mihomo/config.yaml`、`Restart=on-failure`、`After=network-online.target` → `systemctl daemon-reload && systemctl enable --now mihomo` |
| S5 | 云主机 | 出网验证（§5 V1–V3） |
| S6 | 云主机（可选） | `/etc/systemd/system/mihomo-sub.service` + `.timer`（每日 03:30）：curl 订阅 → 与现行 config sha256 比对 → 变则备份 + 替换 + `systemctl restart mihomo`；脚本与订阅 URL 放 `/etc/mihomo/`（600） |
| S7 | 本仓 | 改 `_init_driver()` 加代理参数 + 2 例测试（7890 监听 ⇒ options 含 `--proxy-server`；不监听 ⇒ 不含）；跑 `tests/test_collect_interval.py` 等 + 全量 |
| S8 | 云主机 | 手动跑一轮：`./llm-radar-run.sh run`（或 `lr run`，会先 `_sync_remote` 拉新代码）→ 核 6/6（§5 V4） |
| S9 | 本仓 | 落本文件（状态改「已实施」）+ 台账 CL 登记 + 观察项 O-21 收口 |

## 5. 验证逻辑（V1–V7）

| # | 验证 | 命令 / 判据 | 期望 |
|:-:|:---|:---|:---|
| V1 | 服务在 | `ssh root@59.110.66.1 systemctl is-active mihomo` | `active`（rc 0） |
| V2 | 端口只听本机 | `ss -ltnp \| grep 7890` | `127.0.0.1:7890`（**不得** 0.0.0.0） |
| V3 | 经代理出网 | `curl -s -o /dev/null -m 10 -x http://127.0.0.1:7890 -w "%{http_code}" https://x.com`（同测 github / huggingface） | 200 / 200 / 200；直连对照仍 `000` |
| V4 | 云端采集 6/6 | `tail cache/logs/llm-radar-collector/collector.log` 看「抓取完成，6/6 个源成功」；`data/metrics.json` `source_success_rate == 1.0` 且 HuggingFace 文章数 > 0 | 6/6；`_verify()` 通过；auto-push 正常 |
| V5 | 节流未破（CL036 回归） | 下一 Mac 槽（`:40`）距上次成功 < 6h 应「跳过」；两机不重复抓取 | 只有 6h 节拍上的那一台真跑 |
| V6 | 本机回归 | `pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q -n0`（已知 O-19 单例红不计） | 新测试通过、无新增红；CI 绿 |
| V7 | 24h 稳态 | 次日 04:00 / 16:00 云轮仍 6/6；`journalctl -u mihomo -p err --since "24 hours ago"` 无输出 | 服务重启 0 次、源 6/6 |

**失败回退**：任一步失败 → `systemctl disable --now mihomo` + `mv /etc/mihomo /etc/mihomo.bak-YYYYMMDD` → 云主机回到 4-5/6 现态（无写入副作用，采集/推送不受影响）。

## 6. 未决 / 风险

1. **必要性待用户裁定**：本仓无强制任务项依赖；装它是为「云端 6/6 + 将来 X 上云」铺路。
2. **阿里云条款/风控**：云主机常驻跨境代理客户端属外部合规面，本仓只登记。
3. **订阅凭据长期性**：订阅链接含 token（实测 105 节点 / 343GB 配额，到期 2027-12-18）；若 token 失效需再次人工登录面板刷新。（失效表现：`/etc/mihomo/config.yaml` 拉取 4xx 或节点失效；采集退化为 4-5/6，不阻断。）
4. **X 采集上云是另一笔账**：需复制登录态 Chrome profile（cookie）+ Chrome/CDP 栈 + 云机 1.8G 内存评估；不在本方案内。

## 7. 已取证事实（复跑命令）

```bash
# 云主机直连对照（2026-12-20）
ssh root@59.110.66.1 'for u in https://x.com https://github.com https://huggingface.co; do curl -s -o /dev/null -m 8 -w "$u %{http_code}\n" "$u"; done'   # → 000 ×3
ssh root@59.110.66.1 'grep -E "抓取完成|GitHub Trending|HuggingFace" cache/logs/llm-radar-collector/collector.log | tail -5'                          # → 5/6，HF 失败
# 本机系统代理 / 经 7890
scutil --proxy | grep -E 'HTTPEnable|HTTPPort'        # → 1 / 7890
curl -s -m 10 -x http://127.0.0.1:7890 -o /dev/null -w '%{http_code}\n' https://x.com   # → 200
```
